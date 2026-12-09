# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Procedural generator: Bombardier BiLevel passenger coach, GO Transit style (unbranded).

Frame (docs/COORDINATES.md): Blender metres, +X = No. 1 end, +Z up, origin on top of rail midway between the
truck centres. Length, width, height, floor heights and truck wheelbase come from the vehicle specification
(Wikipedia values, see specifications/vehicles/go-transit.bilevel-coach.json). Window, door, livery-band and
lowered-belly positions are ESTIMATED from one openly licensed Commons photograph (commons-go-bl1). That
photograph is an oblique view from one end, so distances along the car were perspective-corrected with a
projective model (calibrated on the far/near end heights); the original numbers are in
references/go-transit/bilevel-reference-sheet.md.
"""
from __future__ import annotations

import json
import math

import bmesh
import numpy as np

from generators.core import bl
from generators.core.body import BodyProfile
from generators.core.builder import PartBuilder
from generators.core.regions import apply_regions
from generators.core.shapes import add_box, add_cylinder, tube_along
from generators.materials.library import load_livery, role_materials
from generators.vehicles import venture
from generators.vehicles.bogie import BogieParams, build_bogie
from generators.vehicles.venture import (_both_sides, _chamfer_outline, _chamfer_rect_xz, _side_ribbon,
                                         build_gangway_end)
from generators.vehicles.charger import _xmax, _xmin, _ymax, _ymin, _zmax, _zmin
from railwayassets.registry import vehicle_spec_path
from generators.vehicles import mp40  # registers the GO finishes (paint_go_green / paint_go_white)

SPEC_IDS = {"coach": "go-transit.bilevel-coach", "cab_car": "go-transit.bilevel-cab-car"}
PREFIX = {"coach": "BLC", "cab_car": "BLCAB"}

BODY_ROLES = ["paint_primary", "paint_secondary", "accent", "accent_line", "mask", "roof", "rear_end",
              "glass", "lamp_housing", "underframe", "grille"]
DETAIL_ROLES = venture.DETAIL_ROLES

#: ESTIMATED from the photograph; p = metres from the No. 1 (+X) end wall, z above top of rail
LAYOUT = dict(
    body_end_gap=venture.VLAYOUT["body_end_gap"],
    z_bottom=1.25, z_top=4.76,
    band_white=(2.45, 3.08),            # white middle band
    roof_cap_z=4.35,                    # white roof edge above this height
    upper_window=(3.68, 4.28),
    lower_window=(1.68, 2.25),
    mid_window=(2.45, 2.82),            # intermediate-level (vestibule) windows
    door_z=(0.62, 2.78),
    upper=[(1.54, 2.60, "vent"), (4.33, 5.50), (5.77, 7.00), (7.29, 8.55), (8.84, 10.15), (10.44, 11.77),
           (12.08, 13.42), (13.77, 15.14), (15.48, 16.96), (17.29, 18.71)],
    lower=[(7.50, 8.72), (9.06, 10.31), (10.67, 11.95), (12.32, 13.65), (14.00, 15.41)],
    mid=[(0.59, 1.32), (1.61, 2.73), (3.04, 3.78), (19.84, 20.90), (21.30, 22.87), (23.29, 24.36)],
    doors=[(5.11, 6.32), (16.59, 17.99)],
    belly_top=(3.6, 19.4), belly_bottom=(4.5, 18.5),   # p range of the lowered belly at z=1.28 and z=0.40
    belly_z=(0.40, 1.28), belly_split=0.95,            # white sill below, body colour above
    hvac=[(2.2, 3.2), (21.0, 3.2)],                    # roof units (p, length)
)

#: cab end (ESTIMATED from Commons photographs of cab cars 325 and 372, front three-quarter view; heights from
#: the roof-to-rail span of the car in the photograph). The cab replaces the +X end vestibule.
CAB = dict(
    nose_over=0.10,                    # nose tip ahead of the coach end wall (m)
    windshield=(2.62, 4.02),           # z range of the windshield glass
    windshield_hw=1.02,                # half width at the glass
    windshield_depth=1.7,              # glass region reaches this far behind the tip
    board_z=(4.10, 4.34),              # destination / number boards (dark band above the glass)
    lamp_z=1.95, lamp_y=0.92,          # headlamp pair
    marker_z=2.35,
    bumper_z=(0.88, 1.20),             # cab-end sill / skirt (dark)
    door_p=(2.55, 3.40),               # cab side door, from the nose end wall
    door_window_z=(2.05, 3.10),
    upper_from_p=5.5,                  # upper-level window row starts behind the cab block
    mid_from_p=3.9,                    # coach intermediate windows kept only behind this p
)


def _v(spec, group, name):
    return float(spec[group][name]["value"])


def lengths(spec):
    L = _v(spec, "geometry", "length_over_couplers")
    x_end = L / 2 - LAYOUT["body_end_gap"]
    return L, x_end, 2 * x_end


def X(spec, p):
    """x of the point p metres from the +X end wall."""
    return lengths(spec)[1] - p


def body_profile(spec, kind="coach") -> BodyProfile:
    _, x_end, _ = lengths(spec)
    half_w = _v(spec, "geometry", "width") / 2
    zb, zt = LAYOUT["z_bottom"], LAYOUT["z_top"]
    hw = [(zb, half_w - 0.03), (1.6, half_w - 0.005), (3.9, half_w), (4.25, half_w - 0.025), (4.50, half_w - 0.14),
          (4.66, half_w - 0.40), (zt, half_w - 0.66)]

    def flat(sign):
        return [(zb, sign * x_end), (zt - 0.45, sign * x_end), (zt - 0.22, sign * (x_end - 0.04)),
                (zt - 0.08, sign * (x_end - 0.12)), (zt, sign * (x_end - 0.30))]
    common = dict(z_bottom=zb, z_top=zt, half_width=hw, rear_tip=flat(-1), rear_depth=[(0, 0.15), (6, 0.15)],
                  rear_exp=[(0, 5.0), (6, 5.0)], roof_crown=0.03)
    if kind == "coach":
        return BodyProfile(front_tip=flat(+1), front_depth=[(0, 0.15), (6, 0.15)], front_exp=[(0, 5.0), (6, 5.0)], **common)
    xn = x_end + CAB["nose_over"]
    zb = 1.00
    common["z_bottom"] = zb
    common["half_width"] = [(zb, half_w - 0.10), (1.25, half_w - 0.03)] + hw[1:]
    # side-view nose: bulged lower fairing, raked windshield, rounded roof edge
    front_tip = [(zb, xn - 0.30), (1.4, xn - 0.04), (2.0, xn), (2.5, xn - 0.12), (3.2, xn - 0.40),
                 (4.15, xn - 0.78), (4.45, xn - 0.95), (zt - 0.12, xn - 1.15), (zt, xn - 1.45)]
    return BodyProfile(front_tip=front_tip,
                       front_depth=[(zb, 1.0), (2.0, 1.15), (3.2, 1.25), (4.4, 1.35), (zt, 1.5)],
                       front_exp=[(zb, 2.6), (2.0, 2.8), (3.2, 3.2), (zt, 3.0)], **common)


def livery_regions(mi, spec, kind="coach", prof=None):
    _, x_end, _ = lengths(spec)
    z0, z1 = LAYOUT["band_white"]
    R = []
    R.append((mi["paint_secondary"], [[_zmin(LAYOUT["roof_cap_z"])]]))
    R.append((mi["paint_secondary"], _both_sides([_zmin(z0), _zmax(z1)])))
    cab = kind == "cab_car"
    if cab:
        # white cab fairing (GO-inspired front), dark sill, windshield glass, boards, lamp housings
        xf = X(spec, CAB["door_p"][1] + 0.6)
        R.append((mi["paint_secondary"], [[_xmin(xf)]]))
        R.append((mi["underframe"], [[_xmin(xf), _zmax(CAB["bumper_z"][1])]]))
        hw = CAB["windshield_hw"]
        xg = x_end + CAB["nose_over"] - CAB["windshield_depth"]
        R.append((mi["mask"], [[_xmin(xg), _zmin(CAB["board_z"][0]), _zmax(CAB["board_z"][1]), _ymax(hw + 0.05), _ymin(-hw - 0.05)]]))
        R.append((mi["glass"], [[_xmin(xg), _zmin(CAB["windshield"][0]), _zmax(CAB["windshield"][1]), _ymax(hw), _ymin(-hw)]]))
        R.append((mi["rear_end"], [[_xmax(-x_end + 0.05)]]))
    else:
        R.append((mi["rear_end"], [[_xmax(-x_end + 0.05)], [_xmin(x_end - 0.05)]]))
    wins = []
    c = 0.07
    for w in upper_windows(kind):
        if len(w) == 3:
            continue
        wins += _both_sides(_chamfer_rect_xz(X(spec, w[1]), X(spec, w[0]), *LAYOUT["upper_window"], c))
    for a, b in LAYOUT["lower"]:
        wins += _both_sides(_chamfer_rect_xz(X(spec, b), X(spec, a), *LAYOUT["lower_window"], c))
    for a, b in mid_windows(kind):
        wins += _both_sides(_chamfer_rect_xz(X(spec, b), X(spec, a), *LAYOUT["mid_window"], c))
    for a, b in LAYOUT["doors"]:
        xm = 0.5 * (X(spec, a) + X(spec, b))
        for dx in (-0.30, 0.30):
            wins += _both_sides(_chamfer_rect_xz(xm + dx - 0.10, xm + dx + 0.10, 1.00, 2.45, 0.04))
    R.append((mi["glass"], wins))
    vent = [w for w in upper_windows(kind) if len(w) == 3]
    if vent:
        vent = vent[0]
        R.append((mi["grille"], _both_sides(_chamfer_rect_xz(X(spec, vent[1]), X(spec, vent[0]), 3.45, 4.30, 0.03), y=0.5)))
    return R


def upper_windows(kind):
    if kind == "coach":
        return LAYOUT["upper"]
    return [w for w in LAYOUT["upper"] if len(w) == 2]      # no roof-vent panel on the cab block


def mid_windows(kind):
    if kind == "coach":
        return LAYOUT["mid"]
    return [w for w in LAYOUT["mid"] if w[0] >= CAB["mid_from_p"]]


def build_body(spec, mats, col, name, n_levels=90, contour=(12, 120, 12), kind="coach"):
    prof = body_profile(spec, kind)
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
    apply_regions(bm, livery_regions(mi, spec, kind, prof))
    bm.to_mesh(ob.data); bm.free()
    bl.set_smooth_by_angle(ob, 30)
    return ob, prof


def _prism(spec, z0, z1, hw):
    """Lowered-belly slab: trapezoid in x-z (sloped ends) extruded across the car."""
    def xz(z):
        t = (z - LAYOUT["belly_z"][0]) / (LAYOUT["belly_z"][1] - LAYOUT["belly_z"][0])
        a = LAYOUT["belly_bottom"][0] + t * (LAYOUT["belly_top"][0] - LAYOUT["belly_bottom"][0])
        b = LAYOUT["belly_bottom"][1] + t * (LAYOUT["belly_top"][1] - LAYOUT["belly_bottom"][1])
        return X(spec, a), X(spec, b)       # (+x end, -x end)
    (xa0, xb0), (xa1, xb1) = xz(z0), xz(z1)
    poly = [(xb0, z0), (xa0, z0), (xa1, z1), (xb1, z1)]

    def fn(bm):
        lo = [bm.verts.new((x, -hw, z)) for x, z in poly]
        hi = [bm.verts.new((x, hw, z)) for x, z in poly]
        bm.faces.new(lo[::-1]); bm.faces.new(hi)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return fn


class _Skin:
    """Side surface seen by details: the carbody above the sill, the lowered belly slab below it."""
    def __init__(self, prof):
        self.prof = prof

    def side_y(self, z):
        return self.prof.side_y(z) if z >= 1.6 else self.prof.side_y(1.6) - 0.03


def build_side_details(spec, prof, pb, kind="coach"):
    full = prof
    prof = _Skin(prof)
    _, x_end, Lb = lengths(spec)
    c = 0.07
    for s in (1, -1):
        for w in upper_windows(kind):
            if len(w) == 3:
                continue
            _side_ribbon(pb, prof, _chamfer_outline(X(spec, w[1]), X(spec, w[0]), *LAYOUT["upper_window"], c), 0.03, s, "rubber")
        for a, b in LAYOUT["lower"]:
            _side_ribbon(pb, prof, _chamfer_outline(X(spec, b), X(spec, a), *LAYOUT["lower_window"], c), 0.03, s, "rubber")
        for a, b in mid_windows(kind):
            _side_ribbon(pb, prof, _chamfer_outline(X(spec, b), X(spec, a), *LAYOUT["mid_window"], c), 0.03, s, "rubber")
        if kind == "cab_car":
            da, db = CAB["door_p"]
            x0, x1 = X(spec, db), X(spec, da)
            _side_ribbon(pb, prof, _chamfer_outline(x0 - 0.01, x1 + 0.01, 1.35, 3.30, 0.05), 0.012, s, "seam")
            _side_ribbon(pb, prof, _chamfer_outline(X(spec, db - 0.18), X(spec, da + 0.18), *CAB["door_window_z"], 0.05), 0.02, s, "rubber")
            pb.add("handrail", tube_along, np.array([(x0 - 0.05, s * (prof.side_y(1.8) + 0.03), 1.45), (x0 - 0.05, s * (prof.side_y(3.0) + 0.03), 3.1)]), 0.014, 8)
            pb.add("underframe", add_box, (x1 - x0 + 0.12, 0.16, 0.04), center=(0.5 * (x0 + x1), s * (prof.side_y(1.5) - 0.06), 1.12))
        for a, b in LAYOUT["doors"]:
            x0, x1 = X(spec, b), X(spec, a)
            z0, z1 = LAYOUT["door_z"]
            _side_ribbon(pb, prof, _chamfer_outline(x0 - 0.01, x1 + 0.01, z0, z1, 0.05), 0.012, s, "seam")
            xm = 0.5 * (x0 + x1)
            pb.add("seam", add_box, (0.012, 0.004, z1 - z0 - 0.05), center=(xm, s * (prof.side_y(1.8) + 0.003), 0.5 * (z0 + z1)))
            for dx in (-0.30, 0.30):
                _side_ribbon(pb, prof, _chamfer_outline(xm + dx - 0.10, xm + dx + 0.10, 1.00, 2.45, 0.04), 0.02, s, "rubber")
            for xh in (x0 - 0.06, x1 + 0.06):               # grab rails at the door edges
                path = np.array([(xh, s * (prof.side_y(1.3) + 0.03), 0.70), (xh, s * (prof.side_y(2.0) + 0.03), 1.00),
                                 (xh, s * (prof.side_y(2.6) + 0.03), 2.60)])
                pb.add("handrail", tube_along, path, 0.014, 8)
            # lowered-level step plate
            pb.add("underframe", add_box, (x1 - x0 + 0.12, 0.16, 0.04), center=(xm, s * (prof.side_y(1.5) - 0.06), 0.46))
            pb.add("chrome", add_box, (x1 - x0 + 0.12, 0.16, 0.012), center=(xm, s * (prof.side_y(1.5) - 0.06), 0.486))
        # riveted-panel vertical joints (estimated pitch)
        for p in np.arange(1.9, Lb - 1.0, 1.9):
            pb.add("seam", add_box, (0.010, 0.004, 2.7), center=(X(spec, p), s * (prof.side_y(2.4) + 0.002), 3.15))
    return pb


def build_belly(spec, prof, pb):
    hw = prof.side_y(1.6) - 0.03
    pb.add("paint_secondary", _prism(spec, LAYOUT["belly_z"][0], LAYOUT["belly_split"], hw))
    pb.add("paint_primary", _prism(spec, LAYOUT["belly_split"], LAYOUT["belly_z"][1], hw))
    return pb


def build_roof(spec, prof, pb, kind="coach"):
    zt = prof.z_top + prof.roof_crown
    if kind == "cab_car":
        xh = X(spec, 3.2)
        for k, y in enumerate((-0.30, -0.10, 0.10, 0.30)):          # horn cluster
            pb.add("chrome", add_cylinder, 0.045, 0.08, center=(xh, y, zt + 0.045), segments=12)
        pb.add("roof_equipment", add_box, (0.5, 1.0, 0.05), center=(xh, 0, zt + 0.01), bevel=0.01)
        pb.add("plastic", add_cylinder, 0.012, 0.08, center=(X(spec, 6.0), 0.5, zt + 0.05), segments=8)
    for p, ln in [h for h in LAYOUT["hvac"] if kind == "coach" or h[0] > 10]:
        xc = X(spec, p + ln / 2)
        pb.add("roof_equipment", add_box, (ln, 1.5, 0.05), center=(xc, 0, zt + 0.010), bevel=0.015)
        for k in range(4):
            pb.add("grille", add_box, (0.45, 0.55, 0.02), center=(xc - 0.9 + 0.6 * k, 0.4, zt + 0.040))
            pb.add("grille", add_box, (0.45, 0.55, 0.02), center=(xc - 0.9 + 0.6 * k, -0.4, zt + 0.040))
    return pb


def build_underframe(spec, prof, pb):
    L, x_end, _ = lengths(spec)
    tc = _v(spec, "geometry", "truck_centres")
    pb.add("underframe", add_box, (2 * x_end - 0.2, 2 * prof.side_y(1.3) - 0.14, 0.10), center=(0, 0, 1.20))
    # equipment boxes under the belly between the trucks
    for x, sx in ((-6.5, 2.4), (-1.5, 3.0), (4.0, 2.2)):
        pb.add("underframe", add_box, (sx, 2.0, 0.30), center=(x, 0, 0.55), bevel=0.04)
    for s in (1, -1):
        pb.add("underframe", add_cylinder, 0.16, 1.5, center=(6.5, s * 0.60, 0.60), axis="x", segments=18, bevel=0.03)
        pb.add("hose", tube_along, np.array([(-x_end, s * 0.95, 1.05), (x_end, s * 0.95, 1.05)]), 0.018, 8)
    return pb


def build_cab_front(spec, prof, pb):
    """Lamps, wipers, end sill, pilot and coupler on the cab nose. Positions are placed on the analytic surface."""
    L, x_end, _ = lengths(spec)
    xn = x_end + CAB["nose_over"]
    zc = _v(spec, "couplers", "height_above_rail")
    fx = prof.front_x
    for s in (1, -1):
        y = s * CAB["lamp_y"]
        pb.add("lamp_housing", add_box, (0.10, 0.34, 0.16), center=(fx(y, CAB["lamp_z"]) - 0.01, y, CAB["lamp_z"]), bevel=0.03)
        pb.add("lamp_white", add_cylinder, 0.055, 0.03, center=(fx(y, CAB["lamp_z"]) + 0.02, y - s * 0.07, CAB["lamp_z"]), axis="x", segments=16)
        pb.add("lamp_red", add_cylinder, 0.04, 0.03, center=(fx(y, CAB["marker_z"]) + 0.02, y, CAB["marker_z"]), axis="x", segments=12)
        # wiper (estimated): arm and blade across the glass
        yw = s * 0.45
        zw = CAB["windshield"][0] + 0.10
        pb.add("handrail", tube_along, np.array([(fx(yw, zw) + 0.012, yw, zw), (fx(yw + s * 0.28, zw + 0.55), yw + s * 0.28, zw + 0.55)]), 0.008, 6)
        # nose handrail (grab iron) beside the cab door side
    for y in (-0.30, 0.0, 0.30):          # centre headlight cluster
        pb.add("lamp_white", add_cylinder, 0.045, 0.03, center=(fx(y, 3.05) + 0.02, y, 3.05) if False else (fx(y, 2.40) + 0.02, y, 2.40), axis="x", segments=12)
    # end sill, pilot skirt and coupler
    z0, z1 = CAB["bumper_z"]
    pb.add("underframe", add_box, (0.45, 2.7, z1 - z0), center=(xn - 0.20, 0, 0.5 * (z0 + z1)), bevel=0.03)
    pb.add("pilot", add_box, (0.06, 2.6, 0.30), center=(xn - 0.06, 0, 0.62), bevel=0.02)
    pb.add("coupler", add_box, (0.70, 0.22, 0.20), center=(xn - 0.40, 0, zc))
    pb.add("coupler", add_box, (0.22, 0.40, 0.28), center=(L / 2 - 0.11, 0.03, zc), bevel=0.04)
    for s in (1, -1):
        pb.add("hose", tube_along, np.array([(xn - 0.35, s * 0.42, 0.98), (xn - 0.05, s * 0.42, 0.78), (xn, s * 0.38, 0.66)]), 0.026, 10)
    return pb


def build_interior(spec, prof, col, mats, name, kind="coach"):
    _, x_end, _ = lengths(spec)
    hw = prof.side_y(2.4)
    pb = PartBuilder(name)
    x_front = x_end - 0.15 if kind == "coach" else X(spec, CAB["door_p"][1] + 0.6) 
    xc = 0.5 * (x_front - x_end + 0.15)
    ln = x_front + x_end - 0.15
    pb.add("interior", add_box, (ln, 2 * hw - 0.14, 2.9), center=(xc, 0, 3.05))
    pb.add("interior", add_box, (ln, 2 * hw - 0.14, 1.5), center=(xc, 0, 1.5))
    if kind == "cab_car":                      # driver's cab volume behind the windshield (dark proxy, not furnished)
        xe = x_end + CAB["nose_over"] - 1.30     # stays inside the rounded nose
        pb.add("interior", add_box, (xe - x_front, 2.30, 2.2), center=(0.5 * (xe + x_front), 0, 3.15))
    return [pb.to_object(col, mats)]


# --------------------------------------------------------------------------- doors variant (TransitOps)
DOOR_SIDES = (("L", 1), ("R", -1))


def door_openings(spec, prefix=PREFIX["coach"]):
    """Passenger doorways: two per side (LAYOUT["doors"], estimated), each a bi-parting pair of panels.

    Doorway n (n = 1 nearer the No. 1 end) on side L/R is node ``<P>_door_<L|R>_<n>`` (an empty at the doorway centre
    on the body side); its panels ``..._a`` (towards -X) and ``..._b`` (towards +X) are children."""
    z0, z1 = LAYOUT["door_z"]
    out = []
    for side, s in DOOR_SIDES:
        for n, (pa, pb_) in enumerate(LAYOUT["doors"], start=1):
            x0, x1 = X(spec, pb_), X(spec, pa)
            xm = 0.5 * (x0 + x1)
            y = s * _door_surface_y(spec)
            out.append(dict(id=f"{prefix}_door_{side}_{n}", side=side, sign=s, index=n, x0=x0, x1=x1, z0=z0, z1=z1,
                            rest=(xm, y, 0.5 * (z0 + z1)),
                            panels=[dict(id=f"{prefix}_door_{side}_{n}_a", x0=x0, x1=xm, dir=-1),
                                    dict(id=f"{prefix}_door_{side}_{n}_b", x0=xm, x1=x1, dir=+1)]))
    return out


def _door_surface_y(spec):
    return _Skin(body_profile(spec)).side_y(0.5 * sum(LAYOUT["door_z"]))


def panel_open_offset(p, sign, direction, width, plug_out, plug_fraction):
    """Panel translation (vehicle frame) for open fraction p: out by ``plug_out``, then slide ``direction`` * width."""
    p = min(max(p, 0.0), 1.0)
    out = plug_out * min(p / plug_fraction, 1.0)
    slide = width * max(0.0, (p - plug_fraction) / (1.0 - plug_fraction))
    return (direction * slide, sign * out, 0.0)


def split_doors(sources, spec, col, mats, root, P):
    """Cut every doorway out of the body and the side-detail meshes (exact planes at the panel edges) and rebuild it
    as two panel objects (copied faces, solidified 30 mm inwards) under an empty per doorway; add a dark door well."""
    import bpy
    ops = door_openings(spec, P)
    z0, z1 = LAYOUT["door_z"]
    xs = sorted({x for o in ops for x in (o["x0"], o["x1"], o["panels"][0]["x1"])})

    def inside(f, s, xa, xb):
        c = f.calc_center_median()
        return xa < c.x < xb and z0 < c.z < z1 and s * c.y > 1.0
    bms = {}
    for ob in sources:
        bm = bmesh.new(); bm.from_mesh(ob.data)
        for co, no in [((x, 0, 0), (1, 0, 0)) for x in xs] + [((0, 0, z0), (0, 0, 1)), ((0, 0, z1), (0, 0, 1))]:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, dist=1e-6)
        bms[ob.name] = (ob, bm)
    well = PartBuilder(f"{P}_door_wells")
    nodes = []
    for o in ops:
        s = o["sign"]
        grp = bl.empty(o["id"], loc=o["rest"], col=col, parent=root)
        for pnl in o["panels"]:
            parts = []
            cen = np.array([0.5 * (pnl["x0"] + pnl["x1"]), o["rest"][1], o["rest"][2]])
            for ob, bm in bms.values():
                lb = bm.copy()
                bmesh.ops.delete(lb, geom=[f for f in lb.faces if not inside(f, s, pnl["x0"], pnl["x1"])], context="FACES")
                if not lb.faces:
                    lb.free(); continue
                for v in lb.verts:
                    v.co -= type(v.co)(cen)
                me = bpy.data.meshes.new(pnl["id"])
                lb.to_mesh(me); lb.free()
                for m in ob.data.materials:
                    me.materials.append(m)
                po = bpy.data.objects.new(pnl["id"], me)
                col.objects.link(po)
                parts.append(po)
            po = bl.join(parts, pnl["id"])
            po.location = tuple(cen)
            sol = po.modifiers.new("solidify", "SOLIDIFY")
            sol.thickness, sol.offset = 0.03, -1.0
            bl.apply_modifier(po, sol)
            po.parent = grp
            po.matrix_parent_inverse = grp.matrix_world.inverted()
            pnl["object"] = po
        well.add("interior", add_box, (o["x1"] - o["x0"], 0.02, z1 - z0),
                 center=(0.5 * (o["x0"] + o["x1"]), s * (abs(o["rest"][1]) - 0.08), 0.5 * (z0 + z1)))
        nodes.append(grp)
    for ob, bm in bms.values():
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if any(inside(f, o["sign"], o["x0"], o["x1"]) for o in ops)],
                         context="FACES")
        bm.to_mesh(ob.data); bm.free()
    w = well.to_object(col, mats)
    w.parent = root
    return nodes


def build(kind: str = "coach", livery_id: str = "go-transit-inspired", weathering: bool = False, lod: int = 0,
          name: str | None = None, x_offset: float = 0.0, flip: bool = False, separate_doors: bool = False):
    """Build a BiLevel car in the current scene; returns (root, info)."""
    spec_id = SPEC_IDS[kind]
    spec = json.loads(vehicle_spec_path(spec_id).read_text())
    P = name or PREFIX[kind]
    livery = load_livery(livery_id)
    mats = role_materials(livery, sorted(set(BODY_ROLES + DETAIL_ROLES)), weathering=weathering, prefix="")
    col = bl.collection(P)
    root = bl.empty(P, col=col, kind="ARROWS", size=1.0)
    res = {0: (90, (12, 120, 12)), 1: (48, (8, 60, 8)), 2: (22, (6, 24, 6))}[lod]
    body, prof = build_body(spec, mats, col, f"{P}_body", n_levels=res[0], contour=res[1], kind=kind)
    body.parent = root
    objs = build_interior(spec, prof, col, mats, f"{P}_interior", kind) if lod <= 1 else []
    det = PartBuilder(f"{P}_details")
    build_side_details(spec, prof, det, kind)
    build_belly(spec, prof, det)
    build_roof(spec, prof, det, kind)
    if kind == "cab_car":
        build_cab_front(spec, prof, det)
    d_ob = det.to_object(col, mats, smooth_angle=40)
    ufr = PartBuilder(f"{P}_underframe")
    build_underframe(spec, prof, ufr)
    if kind == "coach":
        build_gangway_end(spec, ufr, +1)
    build_gangway_end(spec, ufr, -1)
    u_ob = ufr.to_object(col, mats, smooth_angle=40)
    for o in objs + [d_ob, u_ob]:
        o.parent = root
    door_nodes = split_doors([body, d_ob], spec, col, mats, root, P) if separate_doors else []
    door_meshes = {c.name for g in door_nodes for c in g.children}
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
            if o.type == "MESH" and o.name != body.name and o.name not in door_meshes:
                m = o.modifiers.new("decimate", "DECIMATE")
                m.ratio = ratio
                m.use_collapse_triangulate = True
                bl.apply_modifier(o, m)
    root.location.x = x_offset
    if flip:
        root.rotation_euler.z = math.pi
    return root, dict(spec_id=spec_id, kind=kind, livery=livery_id, lod=lod, profile=prof, materials=mats, root=root)
