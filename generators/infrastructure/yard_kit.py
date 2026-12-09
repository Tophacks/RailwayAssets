# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Yard kit (Blender): light yard track and generic service facilities in the yard frame (lead along +x, y left).
Dimensions are passed in by the caller from the yard spec; the defaults are generic placeholders, not standards."""
from __future__ import annotations

import numpy as np

from generators.core.shapes import add_box, add_cylinder
from generators.infrastructure import station_kit as kit

GAUGE = 1.435
RAIL_HALF = GAUGE / 2 + 0.0349
BALLAST = [(-2.9, -0.75), (-1.75, -0.30), (-1.45, -0.25), (1.45, -0.25), (1.75, -0.30), (2.9, -0.75)]
RAIL = [(-0.035, -0.17), (0.035, -0.17), (0.035, 0.0), (-0.035, 0.0)]


def yard_track(pb, alignment, tie_spacing=2.0, ds=5.0, rails=True):
    """Ballast prism, two rails (simplified box section) and, if ``tie_spacing`` > 0, sleepers at that spacing."""
    L = alignment.length
    pb.add("ballast", kit.sweep_profile, alignment, 0.0, L, BALLAST, +1, ds, d0=0.0)
    for sgn in (-1, 1) if rails else ():
        pb.add("rail_head", kit.sweep_profile, alignment, 0.0, L, RAIL, +1, min(ds, 5.0), d0=sgn * RAIL_HALF)
    if tie_spacing > 0:
        for s in np.arange(tie_spacing / 2, L, tie_spacing):
            pb.add("concrete_sleeper", lambda bm, s=s: kit.box_at(bm, alignment, float(s), 0.0, -0.2, (0.28, 2.59, 0.23)))


def maintenance_shed(pb, x0, x1, y0, y1, height=8.0, wall=0.3, role_wall="tunnel_concrete", role_roof="canopy_roof"):
    """Open-ended shed over the lead-frame rectangle [x0,x1] x [y0,y1] (tracks run through the end openings)."""
    xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    pb.add(role_roof, add_box, (x1 - x0 + 1.0, y1 - y0 + 1.0, 0.4), center=(xm, ym, height + 0.2))
    for y in (y0, y1):
        pb.add(role_wall, add_box, (x1 - x0, wall, height), center=(xm, y, height / 2))


def fuel_stand(pb, x, y, length=24.0, tank_radius=1.4, tank_length=9.0):
    """Fuelling stand: a concrete pad beside a track and two horizontal tanks behind it."""
    pb.add("platform_concrete", add_box, (length, 2.2, 0.35), center=(x, y, 0.0))
    for k in (-1, 1):
        pb.add("steel_dark", add_cylinder, tank_radius, tank_length, center=(x + k * (length / 4), y + 3.2, tank_radius + 0.4),
               segments=16, axis="x")


def wash_gantry(pb, x, y, width=6.0, height=5.4, depth=3.0):
    """Wash portal over the track at (x, y)."""
    for sgn in (-1, 1):
        pb.add("steel_dark", add_box, (depth, 0.4, height), center=(x, y + sgn * width / 2, height / 2))
    pb.add("steel_dark", add_box, (depth, width + 0.8, 0.5), center=(x, y, height))


def crew_building(pb, x, y, size=(12.0, 6.0, 3.2)):
    pb.add("brick", add_box, size, center=(x, y, size[2] / 2))
    pb.add("roof_metal", add_box, (size[0] + 0.6, size[1] + 0.6, 0.2), center=(x, y, size[2] + 0.1))


def yard_light(pb, x, y, height=14.0):
    pb.add("pole_black", add_cylinder, 0.12, height, center=(x, y, height / 2), segments=8)
    pb.add("lamp_white_off", add_box, (1.2, 0.5, 0.2), center=(x, y, height))


def perimeter_fence(pb, x0, x1, y0, y1, height=2.1, post_spacing=10.0):
    for x in np.arange(x0, x1 + 0.1, post_spacing):
        for y in (y0, y1):
            pb.add("fence_wire", add_box, (0.1, 0.1, height), center=(float(x), y, height / 2))
    for y in (y0, y1):
        pb.add("fence_wire", add_box, (x1 - x0, 0.03, 0.05), center=(0.5 * (x0 + x1), y, height))

