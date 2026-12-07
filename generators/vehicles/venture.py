# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Procedural generator: Siemens Venture passenger cars, VIA Rail variant (unbranded).

Two variants share one carbody family:

* ``coach`` — intermediate car, flat ends with gangway diaphragms at both ends;
* ``cab_car`` — same body with the SCV-42 cab section at the No. 1 (+X) end and a
  gangway at the No. 2 end (secondary source: the cab section is the locomotive nose).

Frame (docs/COORDINATES.md): Blender metres, +X = No. 1 end, +Z up, origin on top of rail
midway between the bogie centres. Length, width, height, floor height, door width, truck
centres come from the vehicle specifications (manufacturer data sheet). Window, door and
livery positions are photo-derived estimates (references/venture/reference-sheet.md).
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
from generators.core.regions import apply_regions, halfspace, line_xz
from generators.core.shapes import add_box, add_cylinder, tube_along
from generators.materials.library import load_livery, role_materials
from generators.vehicles import charger
from generators.vehicles.bogie import BogieParams, build_bogie
from generators.vehicles.charger import (_abs_y_le, _band, _convex_yz, _xmax, _xmin, _ymax, _ymin, _zmax, _zmin,
                                         LAYOUT as CAB)
from railwayassets.registry import vehicle_spec_path

SPEC_IDS = {"coach": "via-rail.siemens-venture-coach", "cab_car": "via-rail.siemens-venture-cab-car"}
PREFIX = {"coach": "VCOACH", "cab_car": "VCAB"}

BODY_ROLES = ["paint_primary", "paint_secondary", "accent", "accent_line", "mask", "roof", "rear_end",
              "glass", "lamp_housing", "underframe"]
DETAIL_ROLES = ["lamp_white", "lamp_red", "chrome", "plastic", "seam", "handrail", "paint_secondary", "paint_primary",
                "underframe", "skirt", "grille", "roof_equipment", "hose", "pilot", "coupler", "interior", "rubber",
                "bogie_frame", "spring", "damper", "brake", "wheel", "wheel_tread", "axle"]

#: photo-derived side layout (z above top of rail, x in metres), see the reference sheet
VLAYOUT = dict(
    body_bottom=1.10,          # bottom edge of the painted body side (floor 1.296 per data sheet)
    pinstripe=(1.90, 1.95),    # thin yellow line under the window band
    band=(1.95, 3.02),         # dark window band
    window=(2.06, 2.83),       # side window glazing
    window_w=1.20, window_pitch=1.70, window_chamfer=0.10,
    roof_z=3.72,               # top of the yellow band / start of the silver roof
    body_end_gap=0.45,         # coupler face to body end wall (gangway diaphragm fills it)
    door_end_gap=0.62,         # body end wall to door leaf (No. 2 end)
    door_z=(1.30, 3.30),
    door_window=dict(dx=0.17, z0=2.12, z1=2.95),
    first_window_x=-10.45,     # rear edge of the first side window behind the door
)


def _v(spec, group, name):
    return float(spec[group][name]["value"])


# ----------------------------------------------------------------------------- body
def _cross_section(half_w, z_top):
    R = 0.56
    zc = z_top - R + 0.01
    zs = np.linspace(zc, z_top, 9)
    shoulder = [(z, (half_w - R) + math.sqrt(max(R * R - (z - zc) ** 2, 0.0))) for z in zs]
    zb = VLAYOUT["body_bottom"]
    return [(zb, half_w - 0.03), (1.5, half_w - 0.008), (3.0, half_w)] + shoulder


def _flat_end(x_end, z_top, sign):
    """Tip points of a flat, gangway-type car end (roof edge rounded back)."""
    zb = VLAYOUT["body_bottom"]
    return [(zb, sign * x_end), (z_top - 0.40, sign * x_end), (z_top - 0.20, sign * (x_end - 0.05)),
            (z_top - 0.07, sign * (x_end - 0.15)), (z_top, sign * (x_end - 0.35))]


def cab_shift(spec):
    """x offset from the SCV-42 frame to the cab-car frame (both noses at length/2 - 0.37)."""
    L_loco = _v(json.loads(vehicle_spec_path(charger.SPEC_ID).read_text()), "geometry", "length_over_couplers")
    return (_v(spec, "geometry", "length_over_couplers") - L_loco) / 2


def body_profile(spec, kind) -> BodyProfile:
    L = _v(spec, "geometry", "length_over_couplers")
    half_w = _v(spec, "geometry", "width") / 2 - 0.044
    z_top = 4.20
    x_end = L / 2 - VLAYOUT["body_end_gap"]
    common = dict(z_bottom=VLAYOUT["body_bottom"], z_top=z_top, half_width=_cross_section(half_w, z_top),
                  rear_tip=_flat_end(x_end, z_top, -1), rear_depth=[(0, 0.18), (5, 0.18)], rear_exp=[(0, 5.0), (5, 5.0)],
                  roof_crown=0.03)
    if kind == "coach":
        return BodyProfile(front_tip=_flat_end(x_end, z_top, +1), front_depth=[(0, 0.18), (5, 0.18)],
                           front_exp=[(0, 5.0), (5, 5.0)], **common)
    # cab end: SCV-42 nose control points (relative to its tip), raised to this car's roof height
    xn = L / 2 - 0.37
    zt = z_top

    def zz(z):  # map loco nose heights onto this body (equal below the windscreen, scaled above)
        return z if z <= 3.0 else 3.0 + (z - 3.0) * (zt - 3.0) / (4.27 - 3.0)
    front_tip = [(1.12, xn - 0.16), (1.35, xn - 0.02), (1.65, xn), (1.95, xn - 0.10), (2.40, xn - 0.30),
                 (2.95, xn - 0.57), (zz(3.95), xn - 1.40), (zz(4.12), xn - 1.66), (zz(4.22), xn - 1.97), (zt, xn - 2.32)]
    front_tip[0] = (VLAYOUT["body_bottom"], xn - 0.16)
    return BodyProfile(front_tip=front_tip,
                       front_depth=[(1.12, 0.90), (1.6, 1.00), (2.4, 1.10), (3.0, 1.20), (3.95, 1.34), (zt, 1.52)],
                       front_exp=[(1.12, 2.8), (2.4, 2.6), (3.0, 2.3), (zt, 2.0)],
                       front_sculpt=[recess_field(charger._mask_poly(), depth=0.09, blend=0.07),
                                     bulge_field((1.18, 1.50), (0.42, 0.55), 0.07),
                                     bulge_field((-1.18, 1.50), (0.42, 0.55), 0.07)], **common)


def window_xs(kind, dx):
    """Left (rear) edges of the side windows."""
    w, p = VLAYOUT["window_w"], VLAYOUT["window_pitch"]
    x_last = 11.55 if kind == "coach" else 4.95 + dx   # cab car: windows end ahead of the cab swath
    xs = []
    x = VLAYOUT["first_window_x"]
    while x + w <= x_last + 1e-6:
        xs.append(x); x += p
    return xs


def door_x(spec):
    """(x0, x1) of the side door leaf at the No. 2 (-X) end."""
    L = _v(spec, "geometry", "length_over_couplers")
    x0 = -(L / 2 - VLAYOUT["body_end_gap"] - VLAYOUT["door_end_gap"])
    return x0, x0 + _v(spec, "geometry", "side_door_width")


def _chamfer_rect_xz(x0, x1, z0, z1, c):
    return [_xmin(x0), _xmax(x1), _zmin(z0), _zmax(z1),
            halfspace((1, 0, 1), (x1 - c, 0, z1)), halfspace((-1, 0, 1), (x0 + c, 0, z1)),
            halfspace((1, 0, -1), (x1 - c, 0, z0)), halfspace((-1, 0, -1), (x0 + c, 0, z0))]


def _both_sides(poly, y=1.0):
    return [poly + [_ymin(y)], poly + [_ymax(-y)]]


def livery_regions(mi, spec, kind, prof):
    """(material_index, [polytopes]) in increasing priority; base colour is paint_primary."""
    L = _v(spec, "geometry", "length_over_couplers")
    x_end = L / 2 - VLAYOUT["body_end_gap"]
    zr = VLAYOUT["roof_z"]
    b0, b1 = VLAYOUT["band"]
    p0, p1 = VLAYOUT["pinstripe"]
    w0, w1 = VLAYOUT["window"]
    dx = cab_shift(spec) if kind == "cab_car" else 0.0
    X = lambda a: a + dx                                   # noqa: E731  SCV-42 frame -> this car
    # side livery runs from the rear end to x_front (coach: front end; cab car: the swath diagonal)
    if kind == "coach":
        lim = [_xmax(x_end - 0.10)]
    else:
        # rear edge of the dark cab swath: rear-top to front-bottom (photo 076)
        lim = [line_xz((X(5.30), zr + 0.4), (X(6.10), VLAYOUT["body_bottom"] - 0.2), (-20.0, 2.0))]
    rear = [_xmin(-x_end + 0.10)]
    R = []
    R.append((mi["roof"], [[_zmin(zr), _xmax(x_end if kind == "coach" else X(6.75))]]))
    R.append((mi["accent"], _both_sides([_zmin(b1), _zmax(zr)] + lim + rear)))
    R.append((mi["paint_secondary"], _both_sides([_zmin(b0), _zmax(b1)] + lim + rear)))
    R.append((mi["accent"], _both_sides([_zmin(p0), _zmax(p1)] + lim + rear)))
    R.append((mi["rear_end"], [[_xmax(-x_end + 0.05)]] + ([[_xmin(x_end - 0.05)]] if kind == "coach" else [])))
    if kind == "cab_car":
        # dark swath between the diagonal and the cab seam, body bottom to roof shoulder
        seam = X(7.25)
        diag = line_xz((X(5.30), zr + 0.4), (X(6.10), VLAYOUT["body_bottom"] - 0.2), (20.0, 2.0))
        R.append((mi["paint_secondary"], _both_sides([diag, _xmax(seam), _zmax(4.05)])))
        # cab: SCV-42 front livery (A-pillar bands, charcoal frame/mask/visor, lamp housings)
        Lw, Lf, Lm = CAB["windshield"], CAB["frame"], CAB["mask"]
        L1 = ((Lf["hw0"] + 0.04, Lf["z0"]), (Lf["hw1"] + 0.04, Lf["z1"]))
        L2 = ((CAB["band_out"][0][0] + 0.06, CAB["band_out"][0][1]), (CAB["band_out"][1][0] + 0.06, CAB["band_out"][1][1]))
        zb = CAB["band_z0"]
        R.append((mi["accent"], [_band(L1, L2, +1) + [_zmin(zb), _xmin(X(6.75))], _band(L1, L2, -1) + [_zmin(zb), _xmin(X(6.75))]]))
        R.append((mi["mask"], [
            _abs_y_le((Lf["hw0"], Lf["z0"]), (Lf["hw1"], Lf["z1"])) + [_zmin(Lf["z0"]), _zmax(Lf["z1"]), _xmin(X(7.5))],
            _abs_y_le((Lm["hw0"], Lm["z0"]), (Lm["hw1"], Lm["z1"])) + [_zmin(Lm["z0"]), _zmax(Lm["z1"]), _xmin(X(9.0))],
            _abs_y_le(*L1) + [_zmin(Lf["z1"] - 0.001), _xmin(X(6.75))],
        ]))
        lh = CAB["lamp_housing"]
        R.append((mi["lamp_housing"], [_convex_yz(lh, [_xmin(X(9.0))]), _convex_yz([(-y, z) for y, z in lh], [_xmin(X(9.0))])]))
        cw = CAB["cab_window"]
        R.append((mi["glass"], [
            _abs_y_le((Lw["hw0"], Lw["z0"]), (Lw["hw1"], Lw["z1"])) + [_zmin(Lw["z0"]), _zmax(Lw["z1"]), _xmin(X(7.5))],
        ] + _both_sides([_xmin(X(cw["x0"]) - 0.30), _xmax(X(cw["x1"])), _zmin(cw["z0"]), _zmax(cw["z1"])], 1.25)))
        pk = CAB["pocket"]
        R.append((mi["underframe"], [[_xmin(X(pk["x"]) - 0.02), _ymax(pk["hw"] + 0.003), _ymin(-pk["hw"] - 0.003),
                                      _zmax(pk["z1"] + 0.003)]]))
    # side windows + door window
    wins = []
    c = VLAYOUT["window_chamfer"]
    for x in window_xs(kind, dx):
        wins += _both_sides(_chamfer_rect_xz(x, x + VLAYOUT["window_w"], w0, w1, c))
    d0, d1 = door_x(spec)
    dw = VLAYOUT["door_window"]
    wins += _both_sides(_chamfer_rect_xz(d0 + dw["dx"], d1 - dw["dx"], dw["z0"], dw["z1"], 0.06))
    R.append((mi["glass"], wins))
    return R


def build_body(spec, kind, mats, col, name, n_levels=90, contour=(20, 140, 20)):
    prof = body_profile(spec, kind)
    v, f = prof.build(n_levels=n_levels, n_rear=contour[0], n_side=contour[1], n_front=contour[2])
    ob = bl.mesh_object(name, v, f, col=col, smooth=False)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    if kind == "cab_car":
        pk = CAB["pocket"]
        x = pk["x"] + cab_shift(spec)
        cb = bmesh.new()
        add_box(cb, (1.5, 2 * pk["hw"], pk["z1"] - pk["z0"]), center=(x + 0.75, 0, 0.5 * (pk["z0"] + pk["z1"])))
        bl.boolean(ob, bl.bm_object("pocket_cut", cb, col=col, smooth=False))
    ob.data.materials.clear()
    for r in BODY_ROLES:
        ob.data.materials.append(mats[r])
    mi = {r: i for i, r in enumerate(BODY_ROLES)}
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for fc in bm.faces:
        fc.material_index = mi["paint_primary"]
    apply_regions(bm, livery_regions(mi, spec, kind, prof))
    bm.to_mesh(ob.data); bm.free()
    bl.set_smooth_by_angle(ob, 30)
    return ob, prof


# ----------------------------------------------------------------------------- side details
def _side_ribbon(pb, prof, outline_xz, width, side, role, proud=0.003):
    """Thin flat ribbon following the body side (y = b(z)) around a closed x-z outline."""
    o = np.asarray(outline_xz, float)
    c = o.mean(axis=0)
    inner = o
    outer = c + (o - c) * (1 + width / np.maximum(np.abs(o - c).max(axis=0), 1e-6))

    def fn(bm):
        ov = [bm.verts.new((x, side * (prof.side_y(z) + proud), z)) for x, z in outer]
        iv = [bm.verts.new((x, side * (prof.side_y(z) + proud), z)) for x, z in inner]
        n = len(ov)
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((ov[i], ov[j], iv[j], iv[i]) if side > 0 else (iv[i], iv[j], ov[j], ov[i]))
    pb.add(role, fn)


def _chamfer_outline(x0, x1, z0, z1, c):
    return [(x0 + c, z0), (x1 - c, z0), (x1, z0 + c), (x1, z1 - c), (x1 - c, z1), (x0 + c, z1), (x0, z1 - c), (x0, z0 + c)]


def build_side_details(spec, kind, prof, pb, separate_doors: bool = False):
    dx = cab_shift(spec) if kind == "cab_car" else 0.0
    w0, w1 = VLAYOUT["window"]
    c = VLAYOUT["window_chamfer"]
    d0, d1 = door_x(spec)
    dz0, dz1 = VLAYOUT["door_z"]
    dw = VLAYOUT["door_window"]
    for s in (1, -1):
        for x in window_xs(kind, dx):
            _side_ribbon(pb, prof, _chamfer_outline(x, x + VLAYOUT["window_w"], w0, w1, c), 0.035, s, "rubber")
        if not separate_doors:   # original part order (keeps the founder-approved exports byte-identical)
            _side_ribbon(pb, prof, _chamfer_outline(d0 + dw["dx"], d1 - dw["dx"], dw["z0"], dw["z1"], 0.06), 0.03, s, "rubber")
        # door leaf seam (plug door) + handle + step
        _side_ribbon(pb, prof, _chamfer_outline(d0 - 0.012, d1 + 0.012, dz0, dz1, 0.05), 0.012, s, "seam")
        b = prof.side_y(2.0)
        if not separate_doors:
            pb.add("handrail", add_box, (0.03, 0.03, 0.30), center=(d1 - 0.10, s * (b + 0.02), 2.05), bevel=0.01)
        else:   # dark door well behind the leaf (seen when open; LOD2 has no interior proxy)
            pb.add("interior", add_box, (d1 - d0, 0.02, dz1 - dz0), center=(0.5 * (d0 + d1), s * (prof.side_y(2.3) - 0.06), 0.5 * (dz0 + dz1)))
        for x in (d0 - 0.09, d1 + 0.09):
            path = np.array([(x, s * prof.side_y(1.45), 1.40), (x, s * (prof.side_y(1.5) + 0.06), 1.45),
                             (x, s * (b + 0.06), 2.85), (x, s * b, 2.90)])
            pb.add("handrail", tube_along, path, 0.014, 8)
        pb.add("underframe", add_box, (d1 - d0 + 0.10, 0.26, 0.04), center=(0.5 * (d0 + d1), s * (prof.side_y(1.1) - 0.10), 1.02))
        pb.add("chrome", add_box, (d1 - d0 + 0.10, 0.26, 0.012), center=(0.5 * (d0 + d1), s * (prof.side_y(1.1) - 0.10), 1.045))
        # body-side panel seams (estimated module joints)
        for xs in (-6.0, -0.4, 5.2):
            if kind == "cab_car" and xs > 4.0:
                continue
            pb.add("seam", add_box, (0.010, 0.004, 2.45), center=(xs + 0.6, s * (prof.side_y(2.4) + 0.002), 2.36))
        if kind == "cab_car":
            # mirror box behind the cab side window (photo 076), cab body seam
            xm = CAB["cab_window"]["x0"] + dx - 0.45
            pb.add("paint_primary", add_box, (0.10, 0.07, 0.55), center=(xm, s * (prof.side_y(3.5) + 0.045), 3.45), bevel=0.015)
            pb.add("seam", add_box, (0.010, 0.004, 2.60), center=(7.25 + dx, s * (prof.side_y(2.4) + 0.002), 2.45))
    return pb


def build_door_trim(prof, pb, s, d0, d1):
    """Door-window rubber and handle: part of the door leaf (moves with it in the doors variant)."""
    dw = VLAYOUT["door_window"]
    _side_ribbon(pb, prof, _chamfer_outline(d0 + dw["dx"], d1 - dw["dx"], dw["z0"], dw["z1"], 0.06), 0.03, s, "rubber")
    b = prof.side_y(2.0)
    pb.add("handrail", add_box, (0.03, 0.03, 0.30), center=(d1 - 0.10, s * (b + 0.02), 2.05), bevel=0.01)


# ----------------------------------------------------------------------------- doors (articulated variant)
DOOR_SIDES = (("L", 1), ("R", -1))      # L = +Y (left when facing the No. 1 / +X end), R = -Y


def door_leaves(spec, kind):
    """Passenger door leaves of the model: one plug-sliding leaf per side at the No. 2 (-X) end.

    Positions in the vehicle frame (Blender: +X No. 1 end, +Y left, +Z up, origin top of rail midway
    between bogie centres). ``open_offset(p)`` gives the leaf translation for the 0..1 open parameter."""
    d0, d1 = door_x(spec)
    z0, z1 = VLAYOUT["door_z"]
    prof = body_profile(spec, kind)
    out = []
    for side, s in DOOR_SIDES:
        out.append(dict(id=f"{PREFIX[kind]}_door_{side}_1", side=side, sign=s, index=1, x0=d0, x1=d1, z0=z0, z1=z1,
                        y_surface=s * prof.side_y(0.5 * (z0 + z1)),
                        rest=(0.5 * (d0 + d1), s * prof.side_y(0.5 * (z0 + z1)), 0.5 * (z0 + z1))))   # node origin
    return out


def door_open_offset(p: float, sign: int, width: float, plug_out: float, plug_fraction: float):
    """Leaf translation (dx, dy, dz) in the vehicle frame for open parameter p in [0, 1]: the leaf first
    moves straight out by ``plug_out`` (0 <= p <= plug_fraction), then slides along +X by ``width``."""
    p = min(max(p, 0.0), 1.0)
    out = plug_out * min(p / plug_fraction, 1.0)
    slide = width * max(0.0, (p - plug_fraction) / (1.0 - plug_fraction))
    return (slide, sign * out, 0.0)


def split_doors(body, spec, kind, prof, col, mats, P):
    """Cut each door leaf out of the body shell (exact planes at the leaf edges) into its own object named
    ``<P>_door_<L|R>_1``, origin at the leaf centre so its node translation is the animation channel."""
    import bpy
    d0, d1 = door_x(spec)
    z0, z1 = VLAYOUT["door_z"]
    bm = bmesh.new(); bm.from_mesh(body.data)
    for co, no in (((d0, 0, 0), (1, 0, 0)), ((d1, 0, 0), (1, 0, 0)), ((0, 0, z0), (0, 0, 1)), ((0, 0, z1), (0, 0, 1))):
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, dist=1e-6)
    bm.faces.ensure_lookup_table()

    def in_leaf(f, s):
        c = f.calc_center_median()
        return d0 < c.x < d1 and z0 < c.z < z1 and s * c.y > 1.0
    leaves = []
    for side, s in DOOR_SIDES:
        lb = bm.copy()
        bmesh.ops.delete(lb, geom=[f for f in lb.faces if not in_leaf(f, s)], context="FACES")
        cen = np.array([0.5 * (d0 + d1), s * prof.side_y(0.5 * (z0 + z1)), 0.5 * (z0 + z1)])   # LOD-independent pivot
        for v in lb.verts:
            v.co -= type(v.co)(cen)
        me = bpy.data.meshes.new(f"{P}_door_{side}_1")
        lb.to_mesh(me); lb.free()
        for m in body.data.materials:
            me.materials.append(m)
        ob = bpy.data.objects.new(f"{P}_door_{side}_1", me)
        col.objects.link(ob)
        ob.location = tuple(cen)
        sol = ob.modifiers.new("solidify", "SOLIDIFY")
        sol.thickness, sol.offset = 0.03, -1.0
        bl.apply_modifier(ob, sol)
        trim = PartBuilder(f"{P}_door_{side}_1_trim")
        build_door_trim(prof, trim, s, d0, d1)
        t_ob = trim.to_object(col, mats, smooth_angle=40)
        t_ob.parent = ob
        t_ob.matrix_parent_inverse = ob.matrix_world.inverted()
        leaves.append(ob)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if in_leaf(f, 1) or in_leaf(f, -1)], context="FACES")
    bm.to_mesh(body.data); bm.free()
    return leaves


def build_roof(spec, kind, prof, pb):
    L = _v(spec, "geometry", "length_over_couplers")
    zt = prof.z_top + prof.roof_crown
    x_end = L / 2 - VLAYOUT["body_end_gap"]
    # HVAC unit in the lowered roof section over the door end (photo 008): flush grille panels
    xa = -x_end + 1.15
    pb.add("roof_equipment", add_box, (2.6, 1.9, 0.03), center=(xa + 1.3, 0, zt - 0.005), bevel=0.01)
    for k in range(4):
        pb.add("grille", add_box, (0.50, 0.70, 0.02), center=(xa + 0.35 + 0.62 * k, 0.45, zt + 0.012))
        pb.add("grille", add_box, (0.50, 0.70, 0.02), center=(xa + 0.35 + 0.62 * k, -0.45, zt + 0.012))
    # longitudinal roof flutes (seams) and transverse roof panel joints
    x_fwd = x_end - 0.4 if kind == "coach" else 6.75 + cab_shift(spec) - 0.4
    b_top = prof.side_y(prof.z_top)
    for y in (-0.9, -0.45, 0.0, 0.45, 0.9):
        z = prof.z_top + prof.roof_crown * (1 - (y / b_top) ** 2)
        pb.add("seam", add_box, (x_fwd - (xa + 2.75), 0.012, 0.006), center=(0.5 * (x_fwd + xa + 2.75), y, z + 0.001))
    # antennas on the cab car roof (estimated positions)
    if kind == "cab_car":
        for x, y, h in ((6.2 + cab_shift(spec), 0.35, 0.05), (5.6 + cab_shift(spec), -0.35, 0.05)):
            pb.add("roof_equipment", add_cylinder, 0.06, 0.03, center=(x, y, zt + 0.0), segments=16)
            pb.add("plastic", add_cylinder, 0.012, h, center=(x, y, zt + h / 2 + 0.01), segments=8)
    return pb


def build_underframe(spec, kind, prof, pb):
    L = _v(spec, "geometry", "length_over_couplers")
    tc = _v(spec, "geometry", "truck_centres")
    x_end = L / 2 - VLAYOUT["body_end_gap"]
    hw = prof.side_y(VLAYOUT["body_bottom"])
    # floor / sole bar under the body
    pb.add("underframe", add_box, (2 * x_end - 0.2, 2 * hw - 0.10, 0.10), center=(0, 0, 1.06))
    # equipment skirts between the bogies (dark, with ribbed brackets: photo 008)
    xs0, xs1 = -tc / 2 + 2.0, tc / 2 - 2.0
    for s in (1, -1):
        pb.add("skirt", add_box, (xs1 - xs0, 0.03, 0.46), center=(0.5 * (xs0 + xs1), s * (hw - 0.05), 0.84))
        for x in np.linspace(xs0 + 0.3, xs1 - 0.3, 14):
            pb.add("underframe", add_box, (0.06, 0.07, 0.30), center=(x, s * (hw - 0.02), 0.95))
    # equipment boxes / reservoirs behind the skirts
    for x, sx in ((-4.0, 2.4), (-0.6, 3.0), (3.2, 2.2)):
        pb.add("underframe", add_box, (sx, 2.2, 0.42), center=(x, 0, 0.82), bevel=0.04)
    for s in (1, -1):
        pb.add("underframe", add_cylinder, 0.17, 1.6, center=(5.6, s * 0.65, 0.84), axis="x", segments=20, bevel=0.03)
    # brake pipe runs
    for s in (1, -1):
        pb.add("hose", tube_along, np.array([(-x_end, s * 0.95, 0.98), (x_end, s * 0.95, 0.98)]), 0.018, 8)
    return pb


def build_gangway_end(spec, pb, sign):
    """Coupler, end sill and gangway diaphragm at a flat car end (sign +1: No. 1 end)."""
    L = _v(spec, "geometry", "length_over_couplers")
    xf = L / 2
    zc = _v(spec, "couplers", "height_above_rail")
    xb = xf - VLAYOUT["body_end_gap"]
    X = lambda a: sign * a  # noqa: E731
    # diaphragm (rubber bellows) from the end wall to just inside the coupler face
    gl = xf - 0.01 - (xb - 0.05)
    for k in range(5):
        w = 1.40 if k % 2 == 0 else 1.34
        pb.add("rubber", add_box, (gl / 5, w, 2.45 if k % 2 == 0 else 2.40),
               center=(X(xb - 0.05 + gl * (k + 0.5) / 5), 0, 2.48), bevel=0.02)
    pb.add("rubber", add_box, (0.03, 1.46, 2.52), center=(X(xf - 0.025), 0, 2.48), bevel=0.01)
    # end sill / anti-climber and draft gear
    pb.add("underframe", add_box, (0.35, 2.4, 0.22), center=(X(xb - 0.10), 0, 1.02), bevel=0.02)
    pb.add("coupler", add_box, (0.70, 0.22, 0.20), center=(X(xf - 0.50), 0, zc))
    pb.add("coupler", add_box, (0.22, 0.40, 0.28), center=(X(xf - 0.11), 0.03, zc), bevel=0.04)
    pb.add("coupler", add_box, (0.10, 0.12, 0.26), center=(X(xf - 0.05), -0.13, zc), bevel=0.02)
    # hoses + jumper cables
    for s in (1, -1):
        path = np.array([(X(xb - 0.1), s * 0.42, 0.98), (X(xf - 0.25), s * 0.42, 0.80), (X(xf - 0.15), s * 0.38, 0.66)])
        pb.add("hose", tube_along, path, 0.026, 10)
        pb.add("underframe", add_box, (0.12, 0.16, 0.16), center=(X(xb - 0.05), s * 0.80, 1.20), bevel=0.02)
    # end-of-train marker lamps are not modelled (carried by the cab car only)
    return pb


def build_interior(spec, kind, prof, col, mats, name):
    """Dark interior proxy behind the glazing (passenger saloon; cab volume for the cab car)."""
    L = _v(spec, "geometry", "length_over_couplers")
    x_end = L / 2 - VLAYOUT["body_end_gap"]
    hw = prof.side_y(2.4)
    pb = PartBuilder(name)
    xf = x_end - 0.15 if kind == "coach" else 6.6 + cab_shift(spec)
    pb.add("interior", add_box, (xf + x_end - 0.15, 2 * hw - 0.14, 2.30), center=(0.5 * (xf - x_end + 0.15), 0, 2.45))
    # seat-back rows (dark, visible as silhouettes through the windows)
    for x in window_xs(kind, cab_shift(spec) if kind == "cab_car" else 0.0):
        for s in (1, -1):
            pb.add("seam", add_box, (0.10, 1.0, 0.75), center=(x + 0.25, s * (hw - 0.65), 2.05))
    objs = [pb.to_object(col, mats)]
    if kind == "cab_car":
        ip = copy.copy(prof)
        ip.front_tip = [(z, x - 0.09) for z, x in prof.front_tip]
        ip.half_width = [(z, b - 0.07) for z, b in prof.half_width]
        ip.z_bottom, ip.z_top = 1.9, prof.z_top - 0.10
        ip.rear_tip = [(1.0, 6.75 + cab_shift(spec)), (5.0, 6.75 + cab_shift(spec))]
        ip.front_sculpt = []
        ip.__post_init__()
        v, f = ip.build(n_levels=30, cap_rings=4, n_rear=8, n_side=12, n_front=36)
        objs.append(bl.mesh_object(name.replace("interior", "cab_interior"), v, f, col=col, smooth=False, mats=[mats["interior"]]))
    return objs


# ----------------------------------------------------------------------------- assembly
def build(kind: str = "coach", livery_id: str = "via-rail-venture-2022-inspired", weathering: bool = False, lod: int = 0,
          name: str | None = None, x_offset: float = 0.0, flip: bool = False, separate_doors: bool = False):
    """Build a Venture car in the current scene; returns (root, info).

    ``separate_doors`` builds the articulated doors variant (exported as ``<asset>.doors.lod*.glb``): door
    leaves are cut out of the body as their own nodes. The default (False) is the founder-approved geometry."""
    spec_id = SPEC_IDS[kind]
    spec = json.loads(vehicle_spec_path(spec_id).read_text())
    P = name or PREFIX[kind]
    livery = load_livery(livery_id)
    mats = role_materials(livery, sorted(set(BODY_ROLES + DETAIL_ROLES)), weathering=weathering, prefix="")
    col = bl.collection(P)
    root = bl.empty(P, col=col, kind="ARROWS", size=1.0)
    res = {0: (90, (20, 150, 72 if kind == "cab_car" else 20)), 1: (48, (10, 64, 40 if kind == "cab_car" else 10)),
           2: (22, (6, 24, 18 if kind == "cab_car" else 6))}[lod]
    body, prof = build_body(spec, kind, mats, col, f"{P}_body", n_levels=res[0], contour=res[1])
    body.parent = root
    objs = []
    if lod <= 1:
        objs += build_interior(spec, kind, prof, col, mats, f"{P}_interior")
    det = PartBuilder(f"{P}_details")
    build_side_details(spec, kind, prof, det, separate_doors)
    build_roof(spec, kind, prof, det)
    if kind == "cab_car":
        build_cab_front(prof, det)
    d_ob = det.to_object(col, mats, smooth_angle=40)
    leaves = split_doors(body, spec, kind, prof, col, mats, P) if separate_doors else []
    for lf in leaves:
        lf.parent = root
    ufr = PartBuilder(f"{P}_underframe")
    build_underframe(spec, kind, prof, ufr)
    build_gangway_end(spec, ufr, -1)
    if kind == "coach":
        build_gangway_end(spec, ufr, +1)
    else:
        charger.build_end(prof, spec, ufr, front=True)
    u_ob = ufr.to_object(col, mats, smooth_angle=40)
    for o in objs + [d_ob, u_ob]:
        o.parent = root
    tc = _v(spec, "geometry", "truck_centres")
    wb = _v(spec, "geometry", "bogie_wheelbase")
    rw = _v(spec, "geometry", "wheel_diameter_new") / 2
    for b, x in (("A", tc / 2), ("B", -tc / 2)):
        bp = BogieParams(wheelbase=wb, wheel_radius=rw, powered=False, secondary="airspring", tread_brakes=False,
                         disc_brakes=True, sanders=False, axlebox_y=1.05, name=f"{P}_bogie_{b}")
        build_bogie(bp, x, col, mats, parent=root)
    if lod > 0:
        ratio = {1: 0.45, 2: 0.12}[lod]
        for o in list(col.all_objects):
            if o.type == "MESH" and o.name != body.name and o not in leaves:
                m = o.modifiers.new("decimate", "DECIMATE")
                m.ratio = ratio
                m.use_collapse_triangulate = True
                bl.apply_modifier(o, m)
    root.location.x = x_offset
    if flip:
        root.rotation_euler.z = math.pi
    info = dict(spec_id=spec_id, kind=kind, livery=livery_id, lod=lod, profile=prof, materials=mats, root=root)
    return root, info


def build_cab_front(prof, pb):
    """Lamps and wipers on the cab nose (positions from the SCV-42 layout; surface from this profile)."""
    return charger.build_front_details(prof, pb)
