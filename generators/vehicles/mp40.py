# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Procedural generator: MPI MP40PH-3C diesel-electric locomotive, GO Transit variant (unbranded).

Frame (docs/COORDINATES.md): Blender metres, +X = No. 1 (cab) end, +Z up, origin on top of rail
midway between the truck centres. Length, width, height, truck centres, truck wheelbase and wheel
diameter come from ``specifications/vehicles/go-transit.mp40ph-3c.json`` (secondary sources, see
docs/GO_TRANSIT.md). Everything else (nose shape, roof louvre pods, doors, livery boundaries) is
photo-derived and ESTIMATED: see references/go-transit/reference-sheet.md.

Construction mirrors the SCV-42/Venture generators: a lofted ``BodyProfile`` carbody, planar
material regions for the livery (so liveries are role swaps), role-tagged detail parts and two
powered bogies from ``bogie.py`` (used unmodified).
"""
from __future__ import annotations

import copy
import json
import math

import bmesh
import numpy as np

from generators.core import bl
from generators.core.body import BodyProfile, bulge_field, recess_field
from generators.core.builder import PartBuilder
from generators.core.regions import apply_regions, halfspace, line_yz, line_xz
from generators.core.shapes import add_box, add_cylinder, tube_along
from generators.core.surface_ops import front_point
from generators.materials import library
from generators.materials.library import load_livery, role_materials
from generators.vehicles import charger
from generators.vehicles.bogie import BogieParams, build_bogie
from generators.vehicles.charger import _lamp, _xmax, _xmin, _ymax, _ymin, _zmax, _zmin
from railwayassets.registry import vehicle_spec_path

SPEC_ID = "go-transit.mp40ph-3c"
PREFIX = "MP40"

#: finishes added for the GO-inspired colour scheme (colours are visual estimates from photographs)
library.FINISHES.setdefault("paint_go_green", dict(color=(0.006, 0.18, 0.058), metallic=0.10, roughness=0.36, coat=0.30, coat_roughness=0.12))
library.FINISHES.setdefault("paint_go_white", dict(color=(0.52, 0.54, 0.52), metallic=0.05, roughness=0.40, coat=0.25, coat_roughness=0.15))
library.FINISHES.setdefault("paint_mesh_dark", dict(color=(0.012, 0.016, 0.016), metallic=0.55, roughness=0.55))

BODY_ROLES = ["paint_primary", "paint_secondary", "accent", "accent_line", "mask", "roof", "rear_end",
              "glass", "lamp_housing", "underframe", "grille"]
DETAIL_ROLES = ["lamp_white", "lamp_red", "chrome", "plastic", "seam", "handrail", "paint_secondary", "paint_primary",
                "underframe", "grille", "roof_equipment", "fuel_tank", "hose", "pilot", "coupler", "interior",
                "rubber", "bogie_frame", "spring", "damper", "brake", "wheel", "wheel_tread", "axle", "mask", "accent"]

#: photo-derived layout (metres). ``n`` = distance behind the nose tip, ``r`` = distance ahead of the rear wall.
LAYOUT = dict(
    body_bottom=1.22,
    z_top=4.58,
    side_vertical_to=3.50,                # side wall is vertical up to here; louvred chamfer above
    nose_behind_coupler=0.65,             # nose tip to coupler face
    rear_behind_coupler=0.35,
    band=(1.90, 2.80),                    # white side band
    windshield=dict(z0=3.40, z1=3.96, hw0=1.26, hw1=1.16, n=2.35),
    mullions=(0.0, 0.62, -0.62),          # y of the three windshield posts
    cab_window=dict(n0=2.60, n1=1.20, z0=3.34, z1=3.92),
    door=dict(n0=3.60, n1=2.72, z0=1.45, z1=3.92),
    door_window=dict(dn=0.10, z0=2.95, z1=3.80),
    v_apex=(0.0, 1.95), v_top=(1.62, 3.30),
    cap_z=4.00, cap_n=4.30,
    boards=dict(y=0.66, z=3.20, w=0.46, h=0.20),
    headlight=dict(z=3.20, w=0.58, h=0.20),
    lamps=dict(outer=(1.15, 2.25), inner=(0.82, 2.25)),
    bumper_z=1.78,
    pods=[(0.45, 2.40), (2.60, 3.70), (3.90, 6.60), (6.90, 9.40), (10.0, 13.3)],   # r-ranges of roof louvre panels
    pod_z=(3.78, 4.34),
    small_louvre=(15.1, 16.6),
    engine_doors=[(2.6, 5.1), (10.7, 12.7)],
)


def _v(spec, group, name):
    return float(spec[group][name]["value"])


def x_ends(spec):
    L = _v(spec, "geometry", "length_over_couplers")
    return L / 2 - LAYOUT["nose_behind_coupler"], -L / 2 + LAYOUT["rear_behind_coupler"]


# ----------------------------------------------------------------------------- body
def body_profile(spec) -> BodyProfile:
    xn, xr = x_ends(spec)
    hw = _v(spec, "geometry", "width") / 2 - 0.018
    zb, zt = LAYOUT["body_bottom"], LAYOUT["z_top"]
    half = [(zb, hw - 0.03), (1.5, hw - 0.008), (3.0, hw), (3.5, hw), (3.8, hw - 0.04), (4.1, hw - 0.16), (4.35, hw - 0.42),
            (4.52, hw - 0.74), (zt, hw - 0.90)]
    tip = [(zb, xn - 0.45), (1.45, xn - 0.12), (1.70, xn), (2.10, xn - 0.08), (2.60, xn - 0.30), (3.00, xn - 0.62),
           (3.30, xn - 0.98), (3.60, xn - 1.48), (3.90, xn - 2.05), (4.20, xn - 2.68), (4.45, xn - 3.30), (zt, xn - 3.85)]
    return BodyProfile(
        z_bottom=zb, z_top=zt, half_width=half, front_tip=tip,
        front_depth=[(zb, 1.00), (2.0, 1.28), (3.0, 1.55), (3.9, 1.75), (zt, 1.85)],
        front_exp=[(zb, 2.7), (2.4, 2.45), (3.5, 2.2), (zt, 2.0)],
        rear_tip=[(zb, xr), (3.9, xr), (4.15, xr + 0.04), (4.35, xr + 0.12), (zt, xr + 0.30)],
        rear_depth=[(0, 0.16), (5, 0.16)], rear_exp=[(0, 5.0), (5, 5.0)], roof_crown=0.03,
        front_sculpt=[bulge_field((1.10, 2.25), (0.45, 0.35), 0.05), bulge_field((-1.10, 2.25), (0.45, 0.35), 0.05)])


def skin_y(prof, x, z):
    """Half-width of the carbody skin at (x, z): straight side wall, or the rounded nose contour ahead of it."""
    b = float(prof.b(z))
    xs = float(prof.xt(z)) - float(prof.D(z))
    if x <= xs:
        return b
    t = (x - xs) / float(prof.D(z))
    if t >= 1.0:
        return 0.0
    n = float(prof.n(z))
    return b * (1.0 - t ** n) ** (1.0 / n)


def livery_regions(mi, spec, prof):
    xn, xr = x_ends(spec)
    N = lambda n: xn - n          # noqa: E731  x of a point n behind the nose tip
    R = lambda r: xr + r          # noqa: E731  x of a point r ahead of the rear wall
    b0, b1 = LAYOUT["band"]
    reg = []
    # roof (top) and rear end
    reg.append((mi["roof"], [[_zmin(4.46), _xmax(N(4.3)), _xmin(R(0.25))]]))
    reg.append((mi["rear_end"], [[_xmax(R(0.04))]]))
    # side pods: dark mesh panels on the roof chamfer
    z0, z1 = LAYOUT["pod_z"]
    for a, c in LAYOUT["pods"]:
        reg.append((mi["grille"], [[_xmin(R(a)), _xmax(R(c)), _zmin(z0), _zmax(z1), _ymin(0.9)],
                                   [_xmin(R(a)), _xmax(R(c)), _zmin(z0), _zmax(z1), _ymax(-0.9)]]))
    a, c = LAYOUT["small_louvre"]
    reg.append((mi["grille"], [[_xmin(R(a)), _xmax(R(c)), _zmin(3.92), _zmax(4.10), _ymin(0.9)],
                               [_xmin(R(a)), _xmax(R(c)), _zmin(3.92), _zmax(4.10), _ymax(-0.9)]]))
    # white side band; tapering wedge from the cab door to the nose
    dn0 = LAYOUT["door"]["n0"]
    reg.append((mi["paint_secondary"], [[_zmin(b0), _zmax(b1), _xmax(N(dn0)), _xmin(R(0.12)), _ymin(1.0)],
                                        [_zmin(b0), _zmax(b1), _xmax(N(dn0)), _xmin(R(0.12)), _ymax(-1.0)]]))
    wedge_top = line_xz((N(dn0), b1), (N(0.15), b0 + 0.02), (N(dn0 + 1.0), b0 + 0.3))
    reg.append((mi["paint_secondary"], [[_zmin(b0), _xmin(N(dn0)), wedge_top, _ymin(1.0)],
                                        [_zmin(b0), _xmin(N(dn0)), wedge_top, _ymax(-1.0)]]))
    # nose: white V shield, white roof cap
    ax, az = LAYOUT["v_apex"]; tx, tz = LAYOUT["v_top"]
    vl = line_yz((tx, tz), (ax, az), (0.0, 3.0))
    vr = line_yz((-tx, tz), (-ax, az), (0.0, 3.0))
    reg.append((mi["paint_secondary"], [[vl, vr, _xmin(N(1.75))]]))
    reg.append((mi["paint_secondary"], [[_zmin(LAYOUT["cap_z"]), _xmin(N(LAYOUT["cap_n"]))]]))
    # black chin below the bumper
    reg.append((mi["mask"], [[_zmax(LAYOUT["bumper_z"] - 0.06), _xmin(N(1.15))]]))
    # windshield frame + glass
    w = LAYOUT["windshield"]
    glass_poly = [line_yz((w["hw0"], w["z0"]), (w["hw1"], w["z1"]), (0.0, 3.7)),
                  line_yz((-w["hw0"], w["z0"]), (-w["hw1"], w["z1"]), (0.0, 3.7)),
                  _zmin(w["z0"]), _zmax(w["z1"]), _xmin(N(2.9))]
    frame = [line_yz((w["hw0"] + 0.07, w["z0"] - 0.06), (w["hw1"] + 0.07, w["z1"] + 0.06), (0.0, 3.7)),
             line_yz((-w["hw0"] - 0.07, w["z0"] - 0.06), (-w["hw1"] - 0.07, w["z1"] + 0.06), (0.0, 3.7)),
             _zmin(w["z0"] - 0.06), _zmax(w["z1"] + 0.06), _xmin(N(2.9))]
    reg.append((mi["mask"], [frame]))
    reg.append((mi["glass"], [glass_poly]))
    for y in LAYOUT["mullions"]:
        reg.append((mi["mask"], [[_ymin(y - 0.035), _ymax(y + 0.035), _zmin(w["z0"]), _zmax(w["z1"]), _xmin(N(2.9))]]))
    # number boards + headlight housing (black plates; numerals are not modelled)
    bd, hl = LAYOUT["boards"], LAYOUT["headlight"]
    for s in (1, -1):
        y0 = s * bd["y"]
        reg.append((mi["mask"], [[_ymin(y0 - bd["w"] / 2), _ymax(y0 + bd["w"] / 2), _zmin(bd["z"] - bd["h"] / 2),
                                  _zmax(bd["z"] + bd["h"] / 2), _xmin(N(1.9))]]))
    reg.append((mi["lamp_housing"], [[_ymin(-hl["w"] / 2), _ymax(hl["w"] / 2), _zmin(hl["z"] - hl["h"] / 2),
                                      _zmax(hl["z"] + hl["h"] / 2), _xmin(N(1.9))]]))
    # cab side windows and door window
    cw, dr, dw = LAYOUT["cab_window"], LAYOUT["door"], LAYOUT["door_window"]
    for lim in (_ymin(1.2), _ymax(-1.2)):
        reg.append((mi["glass"], [[_xmin(N(cw["n0"])), _xmax(N(cw["n1"])), _zmin(cw["z0"]), _zmax(cw["z1"]), lim]]))
        reg.append((mi["glass"], [[_xmin(N(dr["n0"]) + dw["dn"]), _xmax(N(dr["n1"]) - dw["dn"]), _zmin(dw["z0"]), _zmax(dw["z1"]), lim]]))
    # rear end door window (dark glass)
    reg.append((mi["glass"], [[_xmax(R(0.04)), _ymin(0.55), _ymax(0.95), _zmin(2.55), _zmax(3.35)]]))
    return reg


def build_body(spec, mats, col, name, n_levels=90, contour=(20, 140, 72)):
    prof = body_profile(spec)
    v, f = prof.build(n_levels=n_levels, n_rear=contour[0], n_side=contour[1], n_front=contour[2])
    ob = bl.mesh_object(name, v, f, col=col, smooth=False)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    ob.data.materials.clear()
    for r in BODY_ROLES:
        ob.data.materials.append(mats[r])
    mi = {r: i for i, r in enumerate(BODY_ROLES)}
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for fc in bm.faces:
        fc.material_index = mi["paint_primary"]
    apply_regions(bm, livery_regions(mi, spec, prof))
    bm.to_mesh(ob.data); bm.free()
    bl.set_smooth_by_angle(ob, 30)
    return ob, prof


# ----------------------------------------------------------------------------- details
def _ribbon(pb, prof, outline_xz, width, side, role, proud=0.003):
    o = np.asarray(outline_xz, float)
    c = o.mean(axis=0)
    outer = c + (o - c) * (1 + width / np.maximum(np.abs(o - c).max(axis=0), 1e-6))

    def fn(bm):
        ov = [bm.verts.new((x, side * (skin_y(prof, x, z) + proud), z)) for x, z in outer]
        iv = [bm.verts.new((x, side * (skin_y(prof, x, z) + proud), z)) for x, z in o]
        n = len(ov)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((ov[i], ov[j], iv[j], iv[i]) if side > 0 else (iv[i], iv[j], ov[j], ov[i]))
    pb.add(role, fn)


def _rect(x0, x1, z0, z1, c=0.04):
    return [(x0 + c, z0), (x1 - c, z0), (x1, z0 + c), (x1, z1 - c), (x1 - c, z1), (x0 + c, z1), (x0, z1 - c), (x0, z0 + c)]


def build_front_details(spec, prof, pb):
    xn, _ = x_ends(spec)
    lam = LAYOUT["lamps"]
    for s in (1, -1):
        _lamp(pb, prof, s * lam["outer"][0], lam["outer"][1], 0.085, "lamp_white")
        _lamp(pb, prof, s * lam["inner"][0], lam["inner"][1], 0.06, "lamp_red")
    hl = LAYOUT["headlight"]
    for dy in (-0.14, 0.14):
        _lamp(pb, prof, dy, hl["z"], 0.075, "lamp_white")
    # bumper plate across the nose
    pts = []
    for y in np.linspace(-1.42, 1.42, 15):
        p, n = front_point(prof, y, LAYOUT["bumper_z"], offset=0.012)
        pts.append(p)
    pb.add("chrome", tube_along, np.array(pts), 0.05, 6)
    # wipers (three arms, parked)
    for y0 in (-0.95, -0.30, 0.30, 0.95):
        pts = []
        for t in np.linspace(0, 1, 6):
            y = y0 + (0.12 * t)
            z = LAYOUT["windshield"]["z0"] + 0.05 + 0.40 * t
            p, n = front_point(prof, y, z, offset=0.02)
            pts.append(p)
        pb.add("plastic", tube_along, np.array(pts), 0.007, 5)
    # roof-front marker/strobe rack
    zr = prof.z_top + prof.roof_crown
    pb.add("plastic", add_box, (0.30, 0.55, 0.10), center=(xn - 3.75, 0, zr + 0.04), bevel=0.02)
    return pb


def build_side_details(spec, prof, pb):
    xn, xr = x_ends(spec)
    N = lambda n: xn - n          # noqa: E731
    R = lambda r: xr + r          # noqa: E731
    dr, cw, dw = LAYOUT["door"], LAYOUT["cab_window"], LAYOUT["door_window"]
    for s in (1, -1):
        b = prof.side_y(2.4)
        # window frames
        _ribbon(pb, prof, _rect(N(cw["n0"]), N(cw["n1"]), cw["z0"], cw["z1"], 0.06), 0.035, s, "rubber")
        _ribbon(pb, prof, _rect(N(dr["n0"]) + dw["dn"], N(dr["n1"]) - dw["dn"], dw["z0"], dw["z1"], 0.05), 0.03, s, "rubber")
        # cab door seam + grab rails either side (stainless)
        _ribbon(pb, prof, _rect(N(dr["n0"]), N(dr["n1"]), dr["z0"], dr["z1"], 0.04), 0.012, s, "seam")
        for x in (N(dr["n0"]) - 0.10, N(dr["n1"]) + 0.10):
            path = np.array([(x, s * skin_y(prof, x, 1.55), 1.55), (x, s * (skin_y(prof, x, 1.62) + 0.05), 1.62),
                             (x, s * (skin_y(prof, x, 3.55) + 0.05), 3.55), (x, s * skin_y(prof, x, 3.62), 3.62)])
            pb.add("handrail", tube_along, path, 0.016, 8)
        # entry steps below the door
        xc = 0.5 * (N(dr["n0"]) + N(dr["n1"]))
        for zst in (0.45, 0.82):
            pb.add("underframe", add_box, (0.70, 0.32, 0.04), center=(xc, s * (b - 0.17), zst))
        for x in (N(dr["n0"]) + 0.04, N(dr["n1"]) - 0.04):
            pb.add("underframe", add_box, (0.04, 0.34, 0.90), center=(x, s * (b - 0.17), 0.72))
        # mirror ahead of the cab door
        xm = N(cw["n0"]) + 0.12
        pb.add("paint_primary", add_box, (0.10, 0.06, 0.50), center=(xm, s * (skin_y(prof, xm, 3.62) + 0.03), 3.62), bevel=0.015)
        # engine-room access doors (double leaf) and body panel seams
        for a, c in LAYOUT["engine_doors"]:
            _ribbon(pb, prof, _rect(R(a), R(c), 1.55, 3.45, 0.03), 0.012, s, "seam")
            pb.add("seam", add_box, (0.012, 0.004, 1.90), center=(R((a + c) / 2), s * (b + 0.002), 2.50))
            pb.add("chrome", add_box, (0.03, 0.02, 0.14), center=(R(a + 0.12), s * (b + 0.012), 2.40))
        for r in (0.05, 6.8, 9.7, 13.7, 14.9):
            pb.add("seam", add_box, (0.012, 0.004, 1.95), center=(R(r), s * (b + 0.002), 2.52))
        # roof louvre pod frames (thin ribs standing proud of the chamfer)
        z0, z1 = LAYOUT["pod_z"]
        for a, c in LAYOUT["pods"]:
            ym = lambda z: prof.side_y(z)   # noqa: E731
            for x in (R(a), R(c)):
                pb.add("paint_primary", add_box, (0.035, 0.035, z1 - z0 + 0.04),
                       center=(x, s * (0.5 * (ym(z0) + ym(z1)) + 0.012), 0.5 * (z0 + z1)),
                       rot=_chamfer_rot(prof, z0, z1, s))
    return pb


def _chamfer_rot(prof, z0, z1, s):
    from mathutils import Matrix
    dy = prof.side_y(z1) - prof.side_y(z0)
    ang = math.atan2(dy, z1 - z0)        # tilt of the chamfer from vertical
    return Matrix.Rotation(s * -ang, 3, "X")


def build_roof(spec, prof, pb):
    xn, xr = x_ends(spec)
    R = lambda r: xr + r          # noqa: E731
    zt = prof.z_top + prof.roof_crown
    # radiator fan hatches / roof hatches (low raised panels with seams) along the flat roof
    for a, c in ((1.0, 4.0), (5.0, 8.6), (10.2, 13.0)):
        pb.add("roof_equipment", add_box, (c - a, 1.15, 0.05), center=(R((a + c) / 2), 0, zt + 0.015), bevel=0.012)
        for k in range(1, 5):
            pb.add("seam", add_box, ((c - a) * 0.92, 0.010, 0.006), center=(R((a + c) / 2), -0.50 + 0.25 * k, zt + 0.042))
    # exhaust stack housing and cooling-fan stacks
    pb.add("roof_equipment", add_box, (1.60, 0.90, 0.10), center=(R(14.2), 0, zt + 0.03), bevel=0.02)
    pb.add("grille", add_box, (1.30, 0.62, 0.02), center=(R(14.2), 0, zt + 0.085))
    # horn cluster
    xh = R(16.0)
    pb.add("roof_equipment", add_box, (0.30, 0.22, 0.06), center=(xh, 0, zt + 0.02))
    for dy, ln in ((-0.07, 0.26), (0.0, 0.32), (0.07, 0.22)):
        pb.add("chrome", add_cylinder, 0.032, ln, center=(xh + ln / 2, dy, zt + 0.08), axis="x", segments=14, radius2=0.05)
    # antennas (top of the whip = specification height)
    h = _v(spec, "geometry", "height")
    for x, y in ((R(6.5), 0.45), (R(9.1), -0.45), (R(17.0), 0.30)):
        pb.add("roof_equipment", add_cylinder, 0.06, 0.03, center=(x, y, zt + 0.012), segments=16)
        pb.add("plastic", add_cylinder, 0.012, h - zt - 0.03, center=(x, y, zt + 0.03 + (h - zt - 0.03) / 2), segments=8)
    return pb


def build_underframe(spec, prof, pb):
    L = _v(spec, "geometry", "length_over_couplers")
    tc = _v(spec, "geometry", "truck_centres")
    zb = LAYOUT["body_bottom"]
    pb.add("underframe", add_box, (L - 1.0, 2.80, 0.14), center=(-0.05, 0, zb - 0.07))
    # fuel tank between the trucks (black, rounded; extent from photographs)
    def tank(bm):
        add_box(bm, (6.4, 2.60, 0.66), center=(0.4, 0, 0.82), bevel=0.14, segments=3)
    pb.add("fuel_tank", tank, smooth=False)
    # air reservoirs, equipment boxes near the trucks
    for s in (1, -1):
        pb.add("underframe", add_cylinder, 0.20, 1.5, center=(-4.2, s * 0.80, 0.90), axis="x", segments=24, bevel=0.03)
        pb.add("underframe", add_box, (1.0, 0.55, 0.50), center=(3.9, s * 0.90, 0.92), bevel=0.03)
        pb.add("underframe", add_box, (1.2, 0.50, 0.50), center=(-2.6, s * 0.95, 0.92), bevel=0.03)
    for s in (1, -1):
        pb.add("hose", tube_along, np.array([(-9.6, s * 1.15, 1.0), (9.4, s * 1.15, 1.0)]), 0.02, 8)
    # skirts under the carbody sides between the trucks
    for s in (1, -1):
        pb.add("paint_primary", add_box, (tc - 3.3, 0.03, 0.12), center=(0.0, s * (prof.side_y(zb) - 0.01), zb - 0.04))
    return pb


def build_interior(spec, prof, col, mats, name):
    xn, _ = x_ends(spec)
    ip = copy.copy(prof)
    ip.front_tip = [(z, x - 0.09) for z, x in prof.front_tip]
    ip.half_width = [(z, b - 0.07) for z, b in prof.half_width]
    ip.z_bottom, ip.z_top = 1.9, prof.z_top - 0.12
    ip.rear_tip = [(1.0, xn - 5.0), (5.0, xn - 5.0)]
    ip.front_sculpt = []
    ip.__post_init__()
    v, f = ip.build(n_levels=30, cap_rings=4, n_rear=8, n_side=12, n_front=36)
    ob = bl.mesh_object(name, v, f, col=col, smooth=False, mats=[mats["interior"]])
    pb = PartBuilder(name + "_furniture")
    pb.add("interior", add_box, (0.6, 2.0, 0.40), center=(xn - 2.0, 0, 2.50), bevel=0.05)
    for s in (1, -1):
        pb.add("interior", add_box, (0.5, 0.5, 0.9), center=(xn - 3.2, s * 0.55, 2.35), bevel=0.06)
    return [ob, pb.to_object(col, mats)]


# ----------------------------------------------------------------------------- assembly
def build(livery_id: str = "go-transit-inspired", weathering: bool = False, lod: int = 0):
    """Build the MP40PH-3C in the current (reset) scene; returns (root, info)."""
    spec = json.loads(vehicle_spec_path(SPEC_ID).read_text())
    livery = load_livery(livery_id)
    mats = role_materials(livery, sorted(set(BODY_ROLES + DETAIL_ROLES)), weathering=weathering, prefix="")
    col = bl.collection(PREFIX)
    root = bl.empty(PREFIX, col=col, kind="ARROWS", size=1.0)
    res = {0: (90, (20, 140, 72)), 1: (48, (10, 60, 40)), 2: (22, (6, 20, 18))}[lod]
    body, prof = build_body(spec, mats, col, f"{PREFIX}_body", n_levels=res[0], contour=res[1])
    body.parent = root
    objs = []
    if lod <= 1:
        objs += build_interior(spec, prof, col, mats, f"{PREFIX}_cab_interior")
    det = PartBuilder(f"{PREFIX}_details")
    build_front_details(spec, prof, det)
    build_side_details(spec, prof, det)
    build_roof(spec, prof, det)
    d_ob = det.to_object(col, mats, smooth_angle=40)
    ufr = PartBuilder(f"{PREFIX}_underframe")
    build_underframe(spec, prof, ufr)
    charger.build_end(prof, spec, ufr, front=True)
    charger.build_end(prof, spec, ufr, front=False)
    u_ob = ufr.to_object(col, mats, smooth_angle=40)
    for o in objs + [d_ob, u_ob]:
        o.parent = root
    tc = _v(spec, "geometry", "truck_centres")
    wb = _v(spec, "geometry", "bogie_wheelbase")
    rw = _v(spec, "geometry", "wheel_diameter_new") / 2
    for b, x in (("A", tc / 2), ("B", -tc / 2)):
        bp = BogieParams(wheelbase=wb, wheel_radius=rw, powered=True, name=f"{PREFIX}_bogie_{b}")
        build_bogie(bp, x, col, mats, parent=root)
    if lod > 0:
        ratio = {1: 0.45, 2: 0.12}[lod]
        for o in list(col.all_objects):
            if o.type == "MESH" and o.name != f"{PREFIX}_body":
                m = o.modifiers.new("decimate", "DECIMATE")
                m.ratio = ratio
                m.use_collapse_triangulate = True
                bl.apply_modifier(o, m)
    info = dict(spec_id=SPEC_ID, livery=livery_id, lod=lod, profile=prof, materials=mats, root=root)
    return root, info
