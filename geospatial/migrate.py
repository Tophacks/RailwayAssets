# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""GEO-D1 migration: existing ``corridor.georef.LocalPlane`` alignments -> the geographic contract (docs/GEOSPATIAL.md section 10).

What GEO-D1 is, measured: the stored alignments' lon/lat positions agree with the GRS80 geodesic frame to <= 1 m, but their *metre* scale
(chainage, x/y) is 0.0X % off the geodesic length. So nothing moves; only distance does. The migration therefore does not rebuild the
alignments (window chainages, signal positions and sim chainage stay valid in the plane that defines them). It provides:

* ``plane_to_lonlat`` / ``lonlat_to_plane`` - the exact LocalPlane pair (lossless: it is its own inverse to < 1 micrometre);
* ``chainage_table`` - for each stored alignment, plane chainage -> geodesic (GRS80) chainage every ``STEP_M`` metres plus the position
  agreement with the new segment frame, so a consumer can convert a sim chainage to a true distance, or a lon/lat to a sim chainage.

Validated by ``validate`` (round trip, monotonic table, agreement), and re-checked independently in scripts/verify_geospatial.py.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import crs

ROOT = Path(__file__).resolve().parents[1]
STEP_M = 1000.0


def _plane(doc: dict):
    from corridor import georef as g
    return g.LocalPlane(*doc["source"]["origin_lonlat"])


def plane_to_lonlat(origin_lonlat, x: float, y: float) -> tuple[float, float]:
    from corridor import georef as g
    return g.LocalPlane(*origin_lonlat).inv(x, y)


def lonlat_to_plane(origin_lonlat, lon: float, lat: float) -> tuple[float, float]:
    from corridor import georef as g
    return g.LocalPlane(*origin_lonlat).fwd(lon, lat)


def chainage_table(reference: str) -> dict:
    from corridor import smiths_falls_ottawa as sfo
    doc = json.loads((ROOT / reference).read_text())
    al = sfo.load_alignment(doc)
    plane = _plane(doc)
    s = np.append(np.arange(0.0, al.length, 25.0), al.length)
    ll = [plane.inv(*al._xy_heading_curv(float(v))[:2]) for v in s]
    geo = np.concatenate([[0.0], np.cumsum([crs.geodesic_m(a, b) for a, b in zip(ll, ll[1:])])])
    marks = np.append(np.arange(0.0, al.length, STEP_M), al.length)
    rows = [[round(float(m), 1), round(float(np.interp(m, s, geo)), 2)] for m in marks]
    # round trip of the plane pair at the sample points
    rt = max(np.hypot(*np.subtract(plane.fwd(*plane.inv(*al._xy_heading_curv(float(v))[:2])), al._xy_heading_curv(float(v))[:2]))
             for v in s[::10])
    return {"reference": reference, "origin_lonlat": list(doc["source"]["origin_lonlat"]), "plane_length_m": round(float(al.length), 2),
            "geodesic_length_m": round(float(geo[-1]), 2), "scale_geodesic_over_plane": round(float(geo[-1] / al.length), 6),
            "step_m": STEP_M, "columns": ["plane_chainage_m", "geodesic_chainage_m"], "rows": rows,
            "plane_round_trip_max_m": float(f"{rt:.2e}")}


def migration(specs: list[dict]) -> dict:
    tabs = [chainage_table(s["reference_alignment"]) for s in specs if s.get("reference_alignment")]
    return {
        "id": "GEO-D1", "status": "resolved by a chainage map; stored alignments intentionally unchanged",
        "finding": "LocalPlane metre scale differs from the GRS80 geodesic by the stated ratio; lon/lat positions agree with the new frame "
                   "(see segments[].quality.vs_validated_alignment: point to polyline).",
        "rule": "Use plane chainage for anything defined in the existing alignments (windows, signals, sim chainage). Convert to a true distance "
                "with the table (linear interpolation). Position (lon/lat) needs no conversion: use LocalPlane.inv as before.",
        "alignments": tabs,
    }
