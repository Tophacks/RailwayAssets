# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Station layout maths (no Blender): where platform edges, fences and structures sit on an alignment.

Frame: world plan coordinates of ``geometry.alignment`` (x, y); a lateral offset d is measured from the
track centreline along the left normal n = (-sin h, cos h); ``side`` = +1 for a platform on the left of
the direction of increasing chainage, -1 for the right. Cant is ignored: Metrolinx (GTS-3004) does not place
platforms on superelevated track without its adjustment tables, which are not implemented here.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]


def load_station_spec(station_id: str) -> dict:
    return json.loads((REPO / "specifications" / "stations" / f"{station_id}.json").read_text())


def val(spec: dict, *path):
    """Value of a spec parameter (``spec['platform']['height_atr']['value']``)."""
    d = spec
    for k in path:
        d = d[k]
    return d["value"]


@dataclass(frozen=True)
class PlatformSpec:
    """One side platform. All lengths in metres; ``height`` is above top of rail."""
    id: str
    side: int                 # +1 left of the track, -1 right
    s0: float                 # chainage of the start
    length: float
    height: float
    edge_offset: float        # track centreline to platform edge
    width: float
    edge_strip_width: float
    track_centre_offset: float = 0.0   # lateral offset of the serving track from the alignment (0 = the alignment)

    @property
    def s1(self) -> float:
        return self.s0 + self.length


def offset_point(alignment, s: float, d: float) -> tuple[float, float, float]:
    """World (x, y, z-of-track) of the point at chainage ``s`` and lateral offset ``d`` (+ left)."""
    p = alignment.at(s)
    return p.x - d * math.sin(p.heading), p.y + d * math.cos(p.heading), p.z


def offset_polyline(alignment, s0: float, s1: float, d: float, step: float = 2.0) -> np.ndarray:
    """Points [N,3] along the line at lateral offset ``d`` from chainage s0 to s1 (inclusive)."""
    n = max(2, int(math.ceil((s1 - s0) / step)) + 1)
    return np.array([offset_point(alignment, s, d) for s in np.linspace(s0, s1, n)])


def platform_edge(alignment, plat: PlatformSpec, step: float = 2.0) -> np.ndarray:
    """Platform edge line (world, z = track z): lateral offset ``track_centre_offset + side * edge_offset``."""
    return offset_polyline(alignment, plat.s0, plat.s1, plat.track_centre_offset + plat.side * plat.edge_offset, step)


def platform_profile(plat: PlatformSpec, ground_z: float = -0.75) -> dict[str, list[tuple[float, float]]]:
    """Cross-section outlines (lateral distance from the track centreline, positive away from it on the
    platform side, and z) of the platform concrete body and of the tactile strip."""
    e, w, h = plat.edge_offset, plat.width, plat.height
    return {
        "body": [(e, ground_z), (e, h), (e + w, h), (e + w, ground_z)],
        "tactile": [(e, h), (e + plat.edge_strip_width, h)],
    }
