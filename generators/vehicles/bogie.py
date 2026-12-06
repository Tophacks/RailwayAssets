# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic two-axle locomotive/passenger bogie generator (parametric, role-tagged).

Dimensions come from the vehicle specification where known (wheelbase, wheel diameter,
gauge); component shapes and sizes not documented by the manufacturer are visual
approximations from photographs and are listed as such in the asset metadata.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import bmesh
import numpy as np
from mathutils import Matrix, Vector

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box, add_cylinder, add_lathe, helix_spring, tube_along, prism

#: wheel back-to-back distance for 1435 mm gauge [m] (AAR / UIC nominal 1360 mm)
BACK_TO_BACK = 1.360


@dataclass
class BogieParams:
    wheelbase: float = 3.0
    wheel_radius: float = 0.5585
    powered: bool = True
    axlebox_y: float = 1.08          # outboard axlebox lateral position [m] (visual estimate)
    frame_top: float = 1.02
    secondary: str = "flexicoil"     # 'flexicoil' (loco) or 'airspring' (coach)
    tread_brakes: bool = True
    disc_brakes: bool = False
    sanders: bool = True             # sand pipes (locomotives only)
    name: str = "bogie"


def wheel_profile(r: float):
    """(radius, y) surface profile of a wheel centred on y = 0 (inner face at -), flange inside."""
    hw = 0.0675  # half of 135 mm rim width
    fl = 0.028   # flange height
    return [(0.10, -0.09), (0.30, -0.075), (r - 0.06, -hw), (r + fl - 0.004, -hw),
            (r + fl, -hw + 0.008), (r + fl - 0.006, -hw + 0.024), (r + 0.004, -hw + 0.042),
            (r, -hw + 0.06), (r - 0.0045, hw), (r - 0.012, hw + 0.002), (r - 0.06, hw),
            (0.32, 0.045), (0.12, 0.06), (0.10, 0.10)]


def build_wheelset(name, r, col, mats, brake_disc=False):
    pb = PartBuilder(name)
    yw = BACK_TO_BACK / 2 + 0.0675
    for s in (1, -1):
        prof = wheel_profile(r)
        if s < 0:
            prof = [(a, -b) for a, b in prof][::-1]
        tmp = bmesh.new()
        add_lathe(tmp, prof, center=(0, s * yw, 0), axis="y", segments=64)
        mi_w, mi_t = pb.role_index("wheel"), pb.role_index("wheel_tread")
        for f in tmp.faces:
            c = f.calc_center_median()
            f.material_index = mi_t if math.hypot(c.x, c.z) > r - 0.02 and abs(abs(c.y) - yw) < 0.08 else mi_w
            f.smooth = True
        from generators.core.shapes import merge_into
        merge_into(pb.bm, tmp)
    pb.add("axle", add_cylinder, 0.085, 2.0 * (BACK_TO_BACK / 2 + 0.30), axis="y", segments=24, smooth=True)
    if brake_disc:
        for s in (1, -1):
            pb.add("brake", add_cylinder, 0.32, 0.11, center=(0, s * 0.33, 0), axis="y", segments=40)
    ob = pb.to_object(col, mats, smooth_angle=40)
    return ob


def _frame_outline():
    return np.array([(-2.05, 0.83), (-1.0, 0.80), (-0.70, 0.52), (0.70, 0.52), (1.0, 0.80), (2.05, 0.83),
                     (2.05, 1.00), (0.95, 1.00), (0.62, 0.74), (-0.62, 0.74), (-0.95, 1.00), (-2.05, 1.00)])


def build_bogie_frame(p: BogieParams, col, mats):
    pb = PartBuilder(p.name + "_frame")
    a = p.wheelbase / 2
    ya = p.axlebox_y
    # side frames: fish-belly prisms in the x-z plane, extruded across y
    outline = _frame_outline()
    outline[:, 0] *= a / 1.5
    for s in (1, -1):
        def side(bm, s=s):
            m = Matrix(((1, 0, 0, 0), (0, 0, 1, s * ya - 0.11), (0, 1, 0, 0), (0, 0, 0, 1)))
            # map local (x, y=z, z=depth) -> world (x, y, z)
            m = Matrix(((1, 0, 0, 0), (0, 0, 1, s * ya - 0.11), (0, 1, 0, 0), (0, 0, 0, 1)))
            prism(bm, outline, 0.22, m)
        pb.add("bogie_frame", side)
        # axleboxes + primary springs + primary dampers
        for x in (-a, a):
            pb.add("bogie_frame", add_box, (0.38, 0.24, 0.30), center=(x, s * ya, p.wheel_radius), bevel=0.03)
            pb.add("bogie_frame", add_cylinder, 0.10, 0.06, center=(x, s * (ya + 0.14), p.wheel_radius), axis="y", segments=20)
            for dx in (-0.30, 0.30):
                pb.add("spring", helix_spring, 0.085, 0.022, 0.24, 4.5, center=(x + dx, s * ya, p.wheel_radius + 0.05 - 0.27 + 0.27))
            # tread brake unit outboard of each wheel
            if p.tread_brakes:
                xe = x + math.copysign(p.wheel_radius + 0.16, x)
                pb.add("brake", add_box, (0.22, 0.30, 0.26), center=(xe, s * 0.74, p.wheel_radius + 0.05), bevel=0.02)
                pb.add("brake", add_cylinder, 0.09, 0.18, center=(xe + math.copysign(0.10, x), s * 0.74, p.wheel_radius + 0.10), axis="x", segments=16)
        # secondary suspension
        if p.secondary == "flexicoil":
            for dx in (-0.36, 0.36):
                pb.add("spring", helix_spring, 0.15, 0.032, 0.36, 4.0, center=(dx, s * ya, 0.76), segments_per_turn=20)
                pb.add("bogie_frame", add_cylinder, 0.17, 0.03, center=(dx, s * ya, 0.75), segments=24)
            pb.add("damper", add_cylinder, 0.045, 0.34, center=(0.0, s * (ya + 0.06), 0.93), segments=14)
        else:
            for dx in (0.0,):
                pb.add("rubber", add_lathe, [(0.0, 0.0), (0.26, 0.0), (0.33, 0.08), (0.31, 0.18), (0.22, 0.22), (0.0, 0.22)],
                       center=(dx, s * ya, 0.78), axis="z", segments=36, smooth=True)
        # yaw damper (horizontal, outside)
        pb.add("damper", add_cylinder, 0.05, 0.9, center=(-0.55, s * (ya + 0.16), 0.90), axis="x", segments=14)
        # sand pipe toward the leading wheel
        if p.sanders:
            pb.add("hose", tube_along, np.array([(a - 0.6, s * 0.72, 0.95), (a - 0.75, s * 0.72, 0.6), (a - 0.62, s * 0.72, 0.15)]), 0.018, 8)
    # transoms
    for x in (-0.45, 0.45):
        pb.add("bogie_frame", add_box, (0.32, 2 * ya - 0.1, 0.24), center=(x * a / 1.5, 0, 0.66), bevel=0.02)
    # traction motors + gear cases (frame mounted)
    if p.powered:
        for x, sgn in ((-a, 1), (a, -1)):
            pb.add("bogie_frame", add_cylinder, 0.30, 0.86, center=(x + sgn * 0.62, -0.08, 0.55), axis="y", segments=28, bevel=0.02)
            pb.add("bogie_frame", add_box, (0.70, 0.22, 0.58), center=(x + sgn * 0.25, 0.48, 0.52), bevel=0.04)
    # traction link / pivot
    pb.add("bogie_frame", add_box, (0.5, 0.5, 0.12), center=(0, 0, 0.84), bevel=0.02)
    pb.add("damper", add_cylinder, 0.05, 1.0, center=(0, 0.0, 0.70), axis="x", segments=12)
    return pb.to_object(col, mats, smooth_angle=40)


def build_bogie(p: BogieParams, x_centre: float, col, mats, parent=None):
    """Returns the bogie pivot empty. Children: frame + wheelset pivots (rotate about local y)."""
    piv = bl.empty(p.name, loc=(x_centre, 0, 0), col=col, parent=parent, kind="ARROWS", size=0.5)
    fr = build_bogie_frame(p, col, mats)
    fr.parent = piv
    a = p.wheelbase / 2
    for i, x in enumerate((a, -a)):
        wpiv = bl.empty(f"{p.name}_axle{i + 1}", loc=(x, 0, p.wheel_radius), col=col, parent=piv, kind="SINGLE_ARROW", size=0.3)
        ws = build_wheelset(f"{p.name}_wheelset{i + 1}", p.wheel_radius, col, mats, brake_disc=p.disc_brakes)
        ws.parent = wpiv
    return piv
