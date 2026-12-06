# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Procedural generator: Siemens Charger family, VIA Rail SCV-42 variant (unbranded).

Coordinate frame (see docs/COORDINATES.md): Blender metres, +X = No. 1 (cab) end, +Z up,
origin on top of rail at the vehicle centre. The model is built from:

* ``BodyProfile`` — a lofted analytic carbody (plan contours stacked in height);
* planar material regions (``generators.core.regions``) for the livery: every boundary is
  an exact plane/surface intersection, so liveries are role swaps, not textures;
* role-tagged detail parts (pilot, couplers, underframe, roof equipment, bogies).

Dimensions are taken from ``specifications/vehicles/via-rail.siemens-scv42.json`` where
verified; feature positions without a published value are photo-derived estimates
(references/scv-42/reference-sheet.md lists them with their confidence).
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from generators.core import bl
from generators.core.body import BodyProfile, bulge_field, recess_field
from generators.core.builder import PartBuilder
from generators.core.regions import apply_regions, halfspace, line_xz, line_yz
from generators.core.shapes import (add_box, add_cylinder, add_lathe, frame_matrix, merge_into, prism,
                                    rounded_rect, tube_along)
from generators.core.surface_ops import front_point
from generators.materials.library import load_livery, role_materials
from generators.vehicles.bogie import BogieParams, build_bogie
import json

from railwayassets.registry import vehicle_spec_path

SPEC_ID = "via-rail.siemens-scv42"

BODY_ROLES = ["paint_primary", "paint_secondary", "accent", "accent_line", "mask", "roof", "rear_end",
              "glass", "lamp_housing", "underframe"]


def _v(spec, group, name):
    return float(spec[group][name]["value"])


# ----------------------------------------------------------------------------- body shape
def body_profile(spec) -> BodyProfile:
    """Carbody surface. Length/width/height from the specification; nose shape photo-derived."""
    L = _v(spec, "geometry", "length_over_couplers")
    half_w_max = _v(spec, "geometry", "width") / 2 - 0.044      # body skin inside the max width envelope
    z_top = 4.27                                                # carbody roof (roof equipment reaches the spec height)
    R = 0.56
    zs = np.linspace(3.70, z_top, 9)
    shoulder = [(z, (half_w_max - R) + math.sqrt(max(R * R - (z - 3.71) ** 2, 0.0))) for z in zs]
    x_end = L / 2 - 0.37                                        # nose tip behind the coupler face
    return BodyProfile(
        z_bottom=1.12, z_top=z_top,
        half_width=[(1.12, half_w_max - 0.025), (1.5, half_w_max - 0.005), (3.0, half_w_max)] + shoulder,
        front_tip=[(1.12, x_end - 0.16), (1.35, x_end - 0.02), (1.65, x_end), (1.95, x_end - 0.10),
                   (2.40, x_end - 0.30), (2.95, x_end - 0.57), (3.95, x_end - 1.40), (4.12, x_end - 1.66),
                   (4.22, x_end - 1.97), (4.27, x_end - 2.32)],
        front_depth=[(1.12, 0.85), (1.6, 0.95), (2.4, 1.05), (3.0, 1.15), (3.95, 1.30), (4.27, 1.5)],
        front_exp=[(1.12, 2.8), (2.4, 2.6), (3.0, 2.3), (4.27, 2.0)],
        rear_tip=[(1.12, -L / 2 + 0.35), (3.85, -L / 2 + 0.35), (4.05, -L / 2 + 0.40), (4.18, -L / 2 + 0.50),
                  (4.27, -L / 2 + 0.70)],
        rear_depth=[(0, 0.18), (5, 0.18)], rear_exp=[(0, 5.0), (5, 5.0)], roof_crown=0.03,
        front_sculpt=[recess_field(_mask_poly(), depth=0.09, blend=0.07),
                      bulge_field((1.16, 1.50), (0.42, 0.55), 0.07), bulge_field((-1.16, 1.50), (0.42, 0.55), 0.07)])


def _mask_poly():
    m = LAYOUT["mask"]
    return [(-m["hw0"], m["z0"]), (m["hw0"], m["z0"]), (m["hw1"], m["z1"]), (-m["hw1"], m["z1"])]


# ----------------------------------------------------------------------------- livery regions
def _xmin(a): return halfspace((-1, 0, 0), (a, 0, 0))
def _xmax(a): return halfspace((1, 0, 0), (a, 0, 0))
def _zmin(a): return halfspace((0, 0, -1), (0, 0, a))
def _zmax(a): return halfspace((0, 0, 1), (0, 0, a))
def _ymin(a): return halfspace((0, -1, 0), (0, a, 0))
def _ymax(a): return halfspace((0, 1, 0), (0, a, 0))


def _abs_y_le(p0, p1):
    """|y| <= line through front-view points p0=(y,z), p1 (convex: both half-spaces)."""
    zc = 0.5 * (p0[1] + p1[1])
    return [line_yz(p0, p1, (0.0, zc)), line_yz((-p0[0], p0[1]), (-p1[0], p1[1]), (0.0, zc))]


def _band(p_in, p_out, side):
    """line_in <= side*y <= line_out on one side."""
    zc = 0.5 * (p_in[0][1] + p_in[1][1])
    s = side
    a = [(s * p_in[0][0], p_in[0][1]), (s * p_in[1][0], p_in[1][1])]
    b = [(s * p_out[0][0], p_out[0][1]), (s * p_out[1][0], p_out[1][1])]
    return [line_yz(a[0], a[1], (s * 5.0, zc)), line_yz(b[0], b[1], (0.0, zc))]


def _convex_yz(points, extra=()):
    pts = np.asarray(points, float)
    c = pts.mean(axis=0)
    hs = [line_yz(tuple(pts[i]), tuple(pts[(i + 1) % len(pts)]), tuple(c)) for i in range(len(pts))]
    return hs + list(extra)


def _convex_xz(points, extra=()):
    pts = np.asarray(points, float)
    c = pts.mean(axis=0)
    hs = [line_xz(tuple(pts[i]), tuple(pts[(i + 1) % len(pts)]), tuple(c)) for i in range(len(pts))]
    return hs + list(extra)


#: photo-derived livery / feature layout (front view y,z and side view x,z), metres
LAYOUT = dict(
    windshield=dict(z0=3.06, z1=3.92, hw0=1.00, hw1=0.80),
    frame=dict(z0=2.84, z1=4.00, hw0=1.13, hw1=0.90),
    mask=dict(z0=1.62, z1=2.90, hw0=0.80, hw1=1.02),
    band_out=((1.42, 2.84), (1.19, 4.00)),
    band_z0=2.72,
    cab_rear_x=6.75,
    diagonal=((5.90, 4.10), (8.95, 1.30)),
    diagonal_width=0.10,
    window_band_z=3.02,
    roof_z=4.00,
    pocket=dict(x=10.05, hw=0.80, z0=0.95, z1=1.60),
    door=dict(x0=7.35, x1=8.15, z0=1.30, z1=3.95),
    door_window=dict(x0=7.47, x1=8.03, z0=3.02, z1=3.72),
    cab_window=dict(x0=8.27, x1=8.80, z0=3.08, z1=3.86),
    lamp_housing=[(1.10, 2.72), (1.34, 2.72), (1.41, 2.60), (1.38, 2.10), (1.27, 1.98), (1.13, 2.07)],
    lamps=dict(head_upper=[(0.27, 2.955)], head_centre=(0.0, 2.72), marker_white=(1.27, 2.50), marker_red=(1.24, 2.20)),
)


def livery_regions(mi, profile):
    """List of (material_index, [polytopes]) in increasing priority."""
    Lw, Lf, Lm = LAYOUT["windshield"], LAYOUT["frame"], LAYOUT["mask"]
    xc = LAYOUT["cab_rear_x"]
    L1 = ((Lf["hw0"], Lf["z0"]), (Lf["hw1"], Lf["z1"]))
    L2 = LAYOUT["band_out"]
    (dx0, dz0), (dx1, dz1) = LAYOUT["diagonal"]
    d = np.array([dx1 - dx0, dz1 - dz0]); d /= np.linalg.norm(d)
    nrm = np.array([d[1], -d[0]])  # points to front-bottom? ensure via keep point instead
    w = LAYOUT["diagonal_width"] / 2
    p_a0, p_a1 = np.array([dx0, dz0]) + w * nrm, np.array([dx1, dz1]) + w * nrm
    p_b0, p_b1 = np.array([dx0, dz0]) - w * nrm, np.array([dx1, dz1]) - w * nrm
    front_bottom = (12.0, 0.0)
    rear_top = (0.0, 6.0)
    regions = []
    # silver lower cab front/cheeks (ahead of + below the diagonal, below the window band)
    regions.append((mi["paint_primary"], [[line_xz(tuple(p_a0), tuple(p_a1), front_bottom), _zmax(LAYOUT["window_band_z"]), _xmin(4.0)]]))
    # roof
    regions.append((mi["roof"], [[_zmin(LAYOUT["roof_z"]), _xmax(9.6), _xmin(-10.35)]]))
    # rear end face
    regions.append((mi["rear_end"], [[_xmax(-10.30), _zmax(3.85)], [halfspace((1, 0, -0.83), (-10.30, 0, 3.85))]]))
    # diagonal light line (both sides), from roof shoulder down to body bottom
    mid = (0.5 * (dx0 + dx1), 0.5 * (dz0 + dz1))
    strip = [line_xz(tuple(p_a0), tuple(p_a1), mid), line_xz(tuple(p_b0), tuple(p_b1), mid), _zmax(LAYOUT["roof_z"] + 0.02)]
    regions.append((mi["accent_line"], [strip + [_ymin(0.9)], strip + [_ymax(-0.9)]]))
    # yellow A-pillar / roof bands
    zb = LAYOUT["band_z0"]
    regions.append((mi["accent"], [_band(L1, L2, +1) + [_zmin(zb), _xmin(xc)],
                                   _band(L1, L2, -1) + [_zmin(zb), _xmin(xc)]]))
    # charcoal: windshield frame + lamp band, mask, visor over the roof
    regions.append((mi["mask"], [
        _abs_y_le((Lf["hw0"], Lf["z0"]), (Lf["hw1"], Lf["z1"])) + [_zmin(Lf["z0"]), _zmax(Lf["z1"]), _xmin(7.5)],
        _abs_y_le((Lm["hw0"], Lm["z0"]), (Lm["hw1"], Lm["z1"])) + [_zmin(Lm["z0"]), _zmax(Lm["z1"]), _xmin(9.0)],
        _abs_y_le(*L1) + [_zmin(Lf["z1"] - 0.001), _xmin(xc)],
    ]))
    # lamp housings
    lh = LAYOUT["lamp_housing"]
    regions.append((mi["lamp_housing"], [_convex_yz(lh, [_xmin(9.0)]), _convex_yz([(-y, z) for y, z in lh], [_xmin(9.0)])]))
    # glazing: windshield, cab side windows, door windows
    cw, dw = LAYOUT["cab_window"], LAYOUT["door_window"]
    regions.append((mi["glass"], [
        _abs_y_le((Lw["hw0"], Lw["z0"]), (Lw["hw1"], Lw["z1"])) + [_zmin(Lw["z0"]), _zmax(Lw["z1"]), _xmin(7.5)],
        [_xmin(cw["x0"]), _xmax(cw["x1"]), _zmin(cw["z0"]), _zmax(cw["z1"]), _ymin(1.25)],
        [_xmin(cw["x0"]), _xmax(cw["x1"]), _zmin(cw["z0"]), _zmax(cw["z1"]), _ymax(-1.25)],
        [_xmin(dw["x0"]), _xmax(dw["x1"]), _zmin(dw["z0"]), _zmax(dw["z1"]), _ymin(1.25)],
        [_xmin(dw["x0"]), _xmax(dw["x1"]), _zmin(dw["z0"]), _zmax(dw["z1"]), _ymax(-1.25)],
    ]))
    # coupler pocket interior
    pk = LAYOUT["pocket"]
    regions.append((mi["underframe"], [[_xmin(pk["x"] - 0.02), _ymax(pk["hw"] + 0.003), _ymin(-pk["hw"] - 0.003), _zmax(pk["z1"] + 0.003)]]))
    return regions


def build_body(spec, mats, col, n_levels=90, contour=(20, 110, 72)):
    prof = body_profile(spec)
    v, f = prof.build(n_levels=n_levels, n_rear=contour[0], n_side=contour[1], n_front=contour[2])
    ob = bl.mesh_object("SCV42_body", v, f, col=col, smooth=False)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    # coupler pocket (boolean)
    pk = LAYOUT["pocket"]
    cb = bmesh.new()
    add_box(cb, (1.5, 2 * pk["hw"], pk["z1"] - pk["z0"]), center=(pk["x"] + 0.75, 0, 0.5 * (pk["z0"] + pk["z1"])))
    cut = bl.bm_object("pocket_cut", cb, col=col, smooth=False)
    bl.boolean(ob, cut)
    # regions
    ob.data.materials.clear()
    for r in BODY_ROLES:
        ob.data.materials.append(mats[r])
    mi = {r: i for i, r in enumerate(BODY_ROLES)}
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for fc in bm.faces:
        fc.material_index = mi["paint_secondary"]
    apply_regions(bm, livery_regions(mi, prof))
    bm.to_mesh(ob.data); bm.free()
    bl.set_smooth_by_angle(ob, 30)
    return ob, prof


# ----------------------------------------------------------------------------- surface-mounted parts
def _oriented(bm_fn, origin, normal, up=(0, 0, 1)):
    def fn(bm, *a, **k):
        tmp = bmesh.new()
        bm_fn(tmp, *a, **k)
        bmesh.ops.transform(tmp, matrix=frame_matrix(origin, normal, up), verts=tmp.verts)
        merge_into(bm, tmp)
    return fn


def _lamp(pb, prof, y, z, r, role, bezel=0.018, proud=0.012):
    p, n = front_point(prof, y, z, offset=0.0)
    lens = [(0.0, proud + 0.012), (r * 0.7, proud + 0.010), (r, proud), (r, 0.0)]
    rim = [(r + bezel, proud * 0.6), (r + bezel, -0.01), (r, -0.01), (r, proud)]

    def add_lens(bm):
        add_lathe(bm, [(a, b) for a, b in lens], axis="z", segments=32, close=False)

    def add_rim(bm):
        add_lathe(bm, rim, axis="z", segments=32, close=False)
    pb.add(role, _oriented(add_lens, p, n), smooth=True)
    pb.add("chrome", _oriented(add_rim, p, n), smooth=True)


def build_front_details(prof, pb: PartBuilder):
    lam = LAYOUT["lamps"]
    for y, z in lam["head_upper"]:
        for s in (1, -1):
            _lamp(pb, prof, s * y, z, 0.07, "lamp_white")
    _lamp(pb, prof, *lam["head_centre"], 0.075, "lamp_white")
    for s in (1, -1):
        _lamp(pb, prof, s * lam["marker_white"][0], lam["marker_white"][1], 0.075, "lamp_white")
        _lamp(pb, prof, s * lam["marker_red"][0], lam["marker_red"][1], 0.055, "lamp_red")
    # windscreen wipers (parked, near-vertical arms from the lower frame)
    for s in (1, -1):
        y0, z0 = s * 0.42, 3.10
        pts = []
        for t in np.linspace(0, 1, 8):
            y = y0 - s * 0.15 * t
            z = z0 + 0.62 * t
            p, n = front_point(prof, y, z, offset=0.02)
            pts.append(p)
        pb.add("plastic", tube_along, np.array(pts), 0.008, 6)
    # interior cab shell behind the glazing
    return pb


def build_interior(prof, spec, col, mats):
    """Dark cab interior volume visible through the glazing (inset copy of the cab surface)."""
    import copy
    ip = copy.copy(prof)
    ip.front_tip = [(z, x - 0.09) for z, x in prof.front_tip]
    ip.half_width = [(z, b - 0.07) for z, b in prof.half_width]
    ip.z_bottom = 1.9
    ip.z_top = prof.z_top - 0.10
    ip.rear_tip = [(1.0, LAYOUT["cab_rear_x"]), (5.0, LAYOUT["cab_rear_x"])]
    ip.front_sculpt = []
    ip.__post_init__()
    v, f = ip.build(n_levels=30, cap_rings=4, n_rear=8, n_side=12, n_front=36)
    ob = bl.mesh_object("SCV42_cab_interior", v, f, col=col, smooth=False, mats=[mats["interior"]])
    # console + seats (simple blocks)
    pb = PartBuilder("SCV42_cab_furniture")
    pb.add("interior", add_box, (0.6, 2.2, 0.35), center=(8.75, 0, 2.55), bevel=0.05)
    for s in (1, -1):
        pb.add("interior", add_box, (0.5, 0.5, 0.9), center=(7.9, s * 0.55, 2.35), bevel=0.06)
    fu = pb.to_object(col, mats)
    return [ob, fu]


def build_side_details(prof, pb: PartBuilder):
    D = LAYOUT["door"]
    for s in (1, -1):
        b = prof.side_y(2.5)
        # door seam (thin dark ribbon just proud of the skin) + door window frame
        o = rounded_rect(D["x1"] - D["x0"], D["z1"] - D["z0"], 0.06, 4)
        o_in = rounded_rect(D["x1"] - D["x0"] - 0.025, D["z1"] - D["z0"] - 0.025, 0.05, 4)
        xc, zc = 0.5 * (D["x0"] + D["x1"]), 0.5 * (D["z0"] + D["z1"])

        def seam(bm, o=o, o_in=o_in, s=s, xc=xc, zc=zc):
            yy = s * (b + 0.0025)
            ov = [bm.verts.new((xc + x, yy, zc + z)) for x, z in o]
            iv = [bm.verts.new((xc + x, yy, zc + z)) for x, z in o_in]
            n = len(ov)
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((ov[i], ov[j], iv[j], iv[i]))
        pb.add("seam", seam)
        # grab handles beside the door
        for x in (D["x0"] - 0.10, D["x1"] + 0.10):
            path = np.array([(x, s * b, 1.55), (x, s * (b + 0.07), 1.60), (x, s * (b + 0.07), 3.35), (x, s * b, 3.40)])
            pb.add("handrail", tube_along, path, 0.016, 8)
        # mirror box ahead of the door
        xm = D["x1"] + 0.20
        pb.add("paint_secondary", add_box, (0.10, 0.07, 0.55), center=(xm, s * (b + 0.045), 3.55), bevel=0.015)
        # cab entry steps below the door
        for zst in (0.42, 0.78):
            pb.add("underframe", add_box, (0.62, 0.30, 0.04), center=(xc, s * (b - 0.16), zst))
        for x in (D["x0"] + 0.06, D["x1"] - 0.06):
            pb.add("underframe", add_box, (0.04, 0.32, 0.85), center=(x, s * (b - 0.16), 0.70))
        # body panel seams on the long side (estimated module boundaries)
        for xs in (-9.4, -5.6, -1.3, 2.2, 5.0):
            pb.add("seam", add_box, (0.012, 0.004, 2.55), center=(xs, s * (b + 0.002), 2.45))
    return pb


def _louvre_panel(pb, x0, x1, z0, z1, side, b, slat_pitch=0.045, role="grille"):
    yy = side * b
    # recessed dark backing + frame + angled slats
    pb.add(role, add_box, (x1 - x0, 0.02, z1 - z0), center=(0.5 * (x0 + x1), side * (b - 0.02), 0.5 * (z0 + z1)))
    for (cx, cz, sx, sz) in ((0.5 * (x0 + x1), z1, x1 - x0 + 0.04, 0.03), (0.5 * (x0 + x1), z0, x1 - x0 + 0.04, 0.03),
                             (x0, 0.5 * (z0 + z1), 0.03, z1 - z0), (x1, 0.5 * (z0 + z1), 0.03, z1 - z0)):
        pb.add("paint_secondary", add_box, (sx, 0.03, sz), center=(cx, yy, cz))
    n = int((z1 - z0) / slat_pitch)
    for i in range(1, n):
        z = z0 + i * (z1 - z0) / n
        rot = Matrix.Rotation(side * math.radians(35), 3, "X")
        pb.add(role, add_box, (x1 - x0 - 0.02, 0.004, slat_pitch * 0.9), center=(0.5 * (x0 + x1), side * (b - 0.005), z), rot=rot)


def _x_panel(pb, x0, x1, z0, z1, side, b):
    """Mesh-filled panel with diagonal bracing (photo: large X-braced side grille)."""
    yy = side * b
    pb.add("grille", add_box, (x1 - x0, 0.02, z1 - z0), center=(0.5 * (x0 + x1), side * (b - 0.015), 0.5 * (z0 + z1)))
    t = 0.05
    for (cx, cz, sx, sz) in ((0.5 * (x0 + x1), z1, x1 - x0 + t, t), (0.5 * (x0 + x1), z0, x1 - x0 + t, t),
                             (x0, 0.5 * (z0 + z1), t, z1 - z0), (x1, 0.5 * (z0 + z1), t, z1 - z0)):
        pb.add("paint_secondary", add_box, (sx, 0.035, sz), center=(cx, yy, cz))
    for a0, a1 in (((x0, z0), (x1, z1)), ((x0, z1), (x1, z0))):
        path = np.array([(a0[0], yy, a0[1]), (a1[0], yy, a1[1])])
        pb.add("paint_secondary", tube_along, path, 0.022, 4)


def build_grilles(prof, pb):
    for s in (1, -1):
        b = prof.side_y(3.0)
        _louvre_panel(pb, 3.55, 4.95, 3.50, 3.98, s, b)          # upper louvre behind the cab (photo 050)
        _x_panel(pb, -8.10, -6.95, 1.80, 3.70, s, b)              # X-braced radiator intake (photo 036/043)
        _louvre_panel(pb, -6.70, -6.20, 1.95, 3.60, s, b)         # tall louvre (photo 036/043)
        _louvre_panel(pb, -5.95, -5.45, 1.95, 3.60, s, b)
    return pb


def build_roof(prof, pb):
    zt = prof.z_top + prof.roof_crown
    # radiator / cooling fan housing over the rear third
    pb.add("roof_equipment", add_box, (4.2, 2.1, 0.12), center=(-7.3, 0, zt + 0.02), bevel=0.04)
    for x in (-8.35, -6.25):
        pb.add("grille", add_cylinder, 0.78, 0.03, center=(x, 0, zt + 0.09), segments=48)
        pb.add("roof_equipment", add_cylinder, 0.82, 0.05, center=(x, 0, zt + 0.07), segments=48, radius2=0.80)
        for k in range(12):
            a = k * math.pi / 6
            path = np.array([(x, 0, zt + 0.11), (x + 0.78 * math.cos(a), 0.78 * math.sin(a), zt + 0.11)])
            pb.add("roof_equipment", tube_along, path, 0.012, 4)
    # dynamic brake grid hatch (mesh top) and engine hatches with seams
    pb.add("grille", add_box, (2.8, 1.7, 0.10), center=(-3.4, 0, zt + 0.03), bevel=0.02)
    for x in (-1.6, 0.4, 2.4):
        pb.add("seam", add_box, (0.015, 2.0, 0.012), center=(x, 0, zt + 0.004))
    # exhaust stack
    pb.add("roof_equipment", add_box, (0.55, 0.40, 0.14), center=(-0.6, 0.0, zt + 0.05), bevel=0.03)
    pb.add("grille", add_box, (0.42, 0.28, 0.02), center=(-0.6, 0.0, zt + 0.12))
    # horn cluster, antennas (top of antennas = maximum height in the specification envelope)
    pb.add("roof_equipment", add_box, (0.25, 0.22, 0.08), center=(5.6, 0.0, zt + 0.03))
    for i, (dy, ln) in enumerate(((-0.07, 0.24), (0.0, 0.30), (0.07, 0.20))):
        pb.add("chrome", add_cylinder, 0.035, ln, center=(5.6 + ln / 2, dy, zt + 0.10), axis="x", segments=14, radius2=0.055)
    for x, y, h in ((4.2, 0.35, 0.18), (3.6, -0.35, 0.15)):
        pb.add("roof_equipment", add_cylinder, 0.06, 0.03, center=(x, y, zt + 0.015), segments=16)
        pb.add("plastic", add_cylinder, 0.012, h, center=(x, y, zt + h / 2 + 0.02), segments=8)
    # roof walkway-free: grab rail along the eave (estimated)
    return pb


def build_underframe(prof, spec, pb):
    L = _v(spec, "geometry", "length_over_couplers")
    # main sill / headstocks
    pb.add("underframe", add_box, (L - 0.95, 2.70, 0.14), center=(-0.05, 0, 1.06))
    # fuel tank between the bogies (span from photos; capacity in spec)
    def tank(bm):
        add_box(bm, (7.9, 2.55, 0.62), center=(-0.35, 0, 0.71), bevel=0.12, segments=3)
    pb.add("fuel_tank", tank, smooth=False)
    for xs in (-3.0, -0.4, 2.2):
        pb.add("underframe", add_box, (0.05, 2.58, 0.64), center=(xs, 0, 0.71))
    # air reservoirs + equipment boxes ahead of / behind the tank
    for s in (1, -1):
        pb.add("underframe", add_cylinder, 0.20, 1.3, center=(-4.9, s * 0.75, 0.80), axis="x", segments=24, bevel=0.03)
        pb.add("underframe", add_box, (0.9, 0.5, 0.45), center=(4.25, s * 0.85, 0.80), bevel=0.03)
    # brake pipe / main reservoir pipe runs
    for s, z in ((1, 0.98), (-1, 0.98)):
        pb.add("hose", tube_along, np.array([(-9.9, s * 1.2, z), (9.9, s * 1.2, z)]), 0.02, 8)
    return pb


def build_end(prof, spec, pb, front: bool):
    """Pilot, snowplow, coupler and hoses at one end (front: +x cab end)."""
    sgn = 1 if front else -1
    xf = _v(spec, "geometry", "length_over_couplers") / 2
    zc = _v(spec, "couplers", "height_above_rail")

    def X(x):
        return sgn * x
    # headstock blocks either side of the coupler opening
    for s in (1, -1):
        pb.add("underframe", add_box, (0.40, 0.42, 0.34), center=(X(xf - 0.78), s * 1.02, 0.98), bevel=0.03)
    # snowplow: V in plan, raked in elevation
    tip = xf - 0.12
    wing = xf - 0.42
    zb, zt = 0.13, 0.74

    def plow(bm):
        P = []
        for yy in np.linspace(-1.36, 1.36, 13):
            t = abs(yy) / 1.36
            xb = tip - (tip - wing) * t ** 1.4
            P.append([(X(xb), yy, zb), (X(xb - 0.30), yy, zt)])
        P = np.array(P)
        from generators.core.shapes import add_grid
        Q = np.concatenate([P, P[:, ::-1] + np.array([-sgn * 0.03, 0, 0])], axis=1)
        add_grid(bm, P)
        back = P.copy(); back[:, :, 0] -= sgn * 0.025
        add_grid(bm, back, flip=True)
    pb.add("pilot", plow)
    pb.add("pilot", add_box, (0.05, 2.5, 0.12), center=(X(wing - 0.35), 0, zt + 0.02))
    # coupler: shank + knuckle head (simplified AAR type) + yoke
    pb.add("coupler", add_box, (0.75, 0.22, 0.20), center=(X(xf - 0.55), 0, zc))
    pb.add("coupler", add_box, (0.22, 0.42, 0.30), center=(X(xf - 0.11), 0.03, zc), bevel=0.04)
    pb.add("coupler", add_box, (0.10, 0.12, 0.28), center=(X(xf - 0.05), -0.13, zc), bevel=0.02)
    pb.add("coupler", add_box, (0.40, 0.08, 0.06), center=(X(xf - 0.40), 0.22, zc + 0.19))  # uncoupling lever
    # air hoses (brake pipe, main reservoir) + MU cable receptacles
    for s, role in ((1, "hose"), (-1, "hose")):
        y0 = s * 0.45
        path = np.array([(X(xf - 0.55), y0, 0.98), (X(xf - 0.25), y0, 0.80), (X(xf - 0.15), y0 * 0.9, 0.62),
                         (X(xf - 0.22), y0 * 0.85, 0.55)])
        pb.add(role, tube_along, path, 0.028, 10)
        pb.add("chrome", add_box, (0.06, 0.08, 0.05), center=(X(xf - 0.22), y0 * 0.85, 0.53))
        pb.add("underframe", add_box, (0.12, 0.16, 0.16), center=(X(xf - 0.45), s * 0.78, 1.0), bevel=0.02)
    # anti-climber / bumper bar below the cab body
    if not front:
        # rear end marker lamps (white over red), rear door handrails
        x_r = -(xf - 0.355)
        for s in (1, -1):
            for z, role, r in ((2.55, "lamp_white", 0.07), (2.30, "lamp_red", 0.06)):
                pb.add(role, add_cylinder, r, 0.03, center=(x_r - 0.01, s * 1.15, z), axis="x", segments=24)
                pb.add("chrome", add_cylinder, r + 0.015, 0.02, center=(x_r + 0.005, s * 1.15, z), axis="x", segments=24)
            path = np.array([(x_r, s * 0.95, 1.6), (x_r - 0.07, s * 0.95, 1.65), (x_r - 0.07, s * 0.95, 3.2), (x_r, s * 0.95, 3.25)])
            pb.add("handrail", tube_along, path, 0.016, 8)
    return pb


# ----------------------------------------------------------------------------- assembly
DETAIL_ROLES = ["lamp_white", "lamp_red", "chrome", "plastic", "seam", "handrail", "paint_secondary", "underframe",
                "grille", "roof_equipment", "fuel_tank", "hose", "pilot", "coupler", "interior", "bogie_frame",
                "spring", "damper", "brake", "wheel", "wheel_tread", "axle", "rubber"]


def build(livery_id: str = "via-rail-venture-2022-inspired", weathering: bool = False, lod: int = 0):
    """Build the SCV-42 in the current (reset) scene; returns (root, info)."""
    spec = json.loads(vehicle_spec_path(SPEC_ID).read_text())
    livery = load_livery(livery_id)
    mats = role_materials(livery, sorted(set(BODY_ROLES + DETAIL_ROLES)), weathering=weathering, prefix="")
    col = bl.collection("SCV42")
    root = bl.empty("SCV42", col=col, kind="ARROWS", size=1.0)
    res = {0: (90, (20, 110, 72)), 1: (48, (10, 50, 40)), 2: (22, (6, 20, 18))}[lod]
    body, prof = build_body(spec, mats, col, n_levels=res[0], contour=res[1])
    body.parent = root
    objs = [body]
    if lod <= 1:
        objs += build_interior(prof, spec, col, mats)
    det = PartBuilder("SCV42_details")
    build_front_details(prof, det)
    build_side_details(prof, det)
    if lod == 0:
        build_grilles(prof, det)
    build_roof(prof, det)
    d_ob = det.to_object(col, mats, smooth_angle=40)
    ufr = PartBuilder("SCV42_underframe")
    build_underframe(prof, spec, ufr)
    build_end(prof, spec, ufr, front=True)
    build_end(prof, spec, ufr, front=False)
    u_ob = ufr.to_object(col, mats, smooth_angle=40)
    for o in objs[1:] + [d_ob, u_ob]:
        o.parent = root
    tc = _v(spec, "geometry", "truck_centres")
    wb = _v(spec, "geometry", "bogie_wheelbase")
    rw = _v(spec, "geometry", "wheel_diameter_new") / 2
    bogies = []
    for name, x in (("SCV42_bogie_A", tc / 2), ("SCV42_bogie_B", -tc / 2)):
        bp = BogieParams(wheelbase=wb, wheel_radius=rw, powered=True, name=name)
        bogies.append(build_bogie(bp, x, col, mats, parent=root))
    if lod > 0:
        ratio = {1: 0.45, 2: 0.12}[lod]
        for o in list(col.all_objects):
            if o.type == "MESH" and o.name != "SCV42_body":
                m = o.modifiers.new("decimate", "DECIMATE")
                m.ratio = ratio
                m.use_collapse_triangulate = True
                bl.apply_modifier(o, m)
    info = dict(spec_id=SPEC_ID, livery=livery_id, lod=lod, profile=prof, materials=mats, root=root)
    return root, info
