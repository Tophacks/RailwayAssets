# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Kinematic platform-edge gap between platforms and the founder-approved vehicles (no Blender).

gap = (platform edge offset from the track centreline) - (furthest lateral reach of any rigid vehicle part
that lies below the platform top). The vehicle outline comes from the approved ``exports/glb/*.lod0.glb``
through ``geometry.clearance`` (read only). KINEMATIC ONLY: no suspension travel, wheel/rail play, cant lean
or dynamic sway, and no platform construction tolerance. A negative gap means the standard offset would be
struck on that curve (a wider offset would be needed).

Two independent computations are provided: ``gap_closed_form`` (the exact pivot-on-circle expression in
``geometry.clearance.platform_extent``) and ``gap_by_placement`` (the vehicle outline placed on an
Alignment with ``place_body``/``place_bogie`` and measured with ``lateral_offset``). They must agree.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from geometry.clearance import (VehicleGeometry, lateral_offset, place_body, place_bogie, plan_hull,
                                platform_extent)

REPO = Path(__file__).resolve().parents[2]
GLB_DIR = REPO / "exports" / "glb"

VEHICLES = {  # id -> (glb stem, truck centres [m] from the vehicle specification)
    "SCV-42": ("via-rail.siemens-scv42", 12.44),
    "Venture coach": ("via-rail.siemens-venture-coach", 18.136),
    "Venture cab car": ("via-rail.siemens-venture-cab-car", 18.136),
}
Z_BOTTOM = 0.05  # same lower bound as geometry.clearance.platform_extent


@dataclass(frozen=True)
class GapResult:
    vehicle: str
    height: float
    radius: float          # math.inf on tangent track
    side: str              # "inside" / "outside" / "tangent"
    extent: float          # furthest lateral reach below the platform top
    offset: float
    gap: float             # offset - extent


def load_vehicle(name: str) -> tuple[VehicleGeometry, float]:
    stem, tc = VEHICLES[name]
    return VehicleGeometry.from_glb(GLB_DIR / f"{stem}.lod0.glb"), tc


def gap_closed_form(geom: VehicleGeometry, truck_centres: float, height: float, offset: float,
                    radius: float = math.inf, side: str = "inside") -> GapResult:
    ext = platform_extent(geom, truck_centres, height, radius, side, Z_BOTTOM)
    return GapResult(geom.name, height, radius, "tangent" if not math.isfinite(radius) else side, ext, offset, offset - ext)


def _parts_below(geom: VehicleGeometry, height: float):
    """Plan hulls (body, then bogies as (pivot x, hull)) of the rigid parts between Z_BOTTOM and ``height``."""
    v = geom.body_rigid
    v = v[(v[:, 2] >= Z_BOTTOM) & (v[:, 2] <= height)]
    body = plan_hull(v) if len(v) >= 3 else np.zeros((0, 2))
    bogies = []
    for x0, bv in geom.bogies.values():
        b = bv[(bv[:, 2] >= Z_BOTTOM) & (bv[:, 2] <= height)]
        if len(b) >= 3:
            bogies.append((x0, plan_hull(b)))
    return body, bogies


def gap_by_placement(alignment, geom: VehicleGeometry, truck_centres: float, height: float, offset: float,
                     s_centre: float, platform_side: int) -> float:
    """Gap between a platform edge at ``offset`` on ``platform_side`` (+1 left) and the placed vehicle.

    The body outline sits on the chord between its two pivots (``place_body``); each bogie outline is
    placed at its pivot with the track tangent heading (``place_bogie``). Distances are measured from the
    alignment with ``lateral_offset`` (Newton foot-point iteration), so no circle formula is used here.
    """
    body, bogies = _parts_below(geom, height)
    reach = -math.inf
    pts = []
    if len(body):
        pts.append((place_body(body, alignment, s_centre, truck_centres), s_centre))
    for x0, hull in bogies:
        pts.append((place_bogie(hull, alignment, s_centre + x0), s_centre + x0))
    for P, s_guess in pts:
        for p in P:
            d, _ = lateral_offset(alignment, p, s_guess)
            reach = max(reach, platform_side * d)
    return offset - reach


def standard_sweep(offset: float, heights, radii=(math.inf, 300.0, 150.0), names=tuple(VEHICLES)) -> list[GapResult]:
    out = []
    for n in names:
        g, tc = load_vehicle(n)
        for h in heights:
            for r in radii:
                for side in (("tangent",) if not math.isfinite(r) else ("inside", "outside")):
                    out.append(gap_closed_form(g, tc, h, offset, r, "inside" if side == "tangent" else side))
    return out
