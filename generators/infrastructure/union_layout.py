# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Terminal-station layout maths (no Blender) for Toronto Union and similar multi-track sheds.

Nothing here assumes platforms are alike: every face of every platform carries its own category (height,
edge offset), width and berth subdivision. Defaults come from ``specifications/stations/baselines.json``
and are overridable per station, corridor, track owner or face (``override_order`` in that file).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace

from .station_layout import REPO


def baselines() -> dict:
    return json.loads((REPO / "specifications" / "stations" / "baselines.json").read_text())


def category(name: str, overrides: dict | None = None) -> tuple[float, float]:
    """(height ATR, edge offset) in metres for a platform category, with optional {'height','edge_offset'} overrides."""
    c = baselines()["platform_categories"][name]
    h, e = c["height_atr"]["value"], c["edge_offset"]["value"]
    o = overrides or {}
    return o.get("height", h), o.get("edge_offset", e)


def platform_number(track: int, south_side: bool) -> int:
    """Union platform number rule (Wikipedia / Metrolinx): south of track n is 2n; north of track n is 2n-1,
    except the north side of track 1 which is platform 3. Says nothing about which platforms exist."""
    if track < 1:
        raise ValueError("tracks start at 1")
    if south_side:
        return 2 * track
    return 3 if track == 1 else 2 * track - 1


def berths(length: float, train_length: float, gap: float) -> list[tuple[float, float]]:
    """Positions (start, end) of as many trains of ``train_length`` as fit end-to-end on ``length`` with ``gap``
    between them (double berthing = 2). Centred on the platform; empty if even one does not fit."""
    n = int((length + gap) // (train_length + gap))
    if n < 1:
        return []
    used = n * train_length + (n - 1) * gap
    s = (length - used) / 2
    return [(s + i * (train_length + gap), s + i * (train_length + gap) + train_length) for i in range(n)]


@dataclass(frozen=True)
class Face:
    """One platform face (the side of a platform that serves one track)."""
    track: int
    south_side: bool
    number: int
    height: float
    edge_offset: float
    category: str


@dataclass
class IslandPlatform:
    """Platform between two adjacent tracks (``north_track`` above ``south_track`` in plan)."""
    north_track: int
    south_track: int
    north_face: Face
    south_face: Face
    width: float
    s0: float
    length: float
    subdivisions: list[tuple[float, float]] = field(default_factory=list)   # berth intervals along the platform

    @property
    def required_spacing(self) -> float:
        return self.width + self.north_face.edge_offset + self.south_face.edge_offset


def make_island(north_track: int, south_track: int, width: float, s0: float, length: float,
                north_cat="mixed_use", south_cat="mixed_use", north_over=None, south_over=None) -> IslandPlatform:
    hn, en = category(north_cat, north_over)
    hs, es = category(south_cat, south_over)
    nf = Face(north_track, True, platform_number(north_track, True), hn, en, north_cat)    # platform lies south of the north track
    sf = Face(south_track, False, platform_number(south_track, False), hs, es, south_cat)  # and north of the south track
    return IslandPlatform(north_track, south_track, nf, sf, width, s0, length)


def track_ys(spacings: list[float]) -> list[float]:
    """Plan y of tracks 1..n+1 from spacings between successive tracks (track 1 northernmost, +y north)."""
    ys = [0.0]
    for sp in spacings:
        ys.append(ys[-1] - sp)
    return ys


def spacing_shortfall(island: IslandPlatform, actual_spacing: float) -> float:
    """Metres by which ``actual_spacing`` is short of what the island's width and face offsets require (<= 0: fits)."""
    return island.required_spacing - actual_spacing


def dstandard_check(spacing: float, width: float, e_n: float, e_s: float) -> dict:
    """Consistency of the DS-04 island minima (width, centre spacing) with the face edge offsets."""
    implied_width = spacing - e_n - e_s
    return dict(implied_width=implied_width, shortfall_to_width=width - implied_width, required_spacing=width + e_n + e_s)
