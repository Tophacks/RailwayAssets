# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Reproducible alignment pipeline: cleaned centre-line segments -> ordered path -> fitted alignment -> chainage, curvature,
stations, junctions, ambiguity checks, terrain context -> one segment record (docs/GEOSPATIAL.md section 4).

Deterministic and offline for the NRWN segments (committed extracts); the only network use is the terrain-tile cache.
Reuses ``corridor.georef`` (segment graph, resampling, piecewise-circular fit) rather than re-implementing it.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from corridor import georef as g

from . import crs
from .terrain import Terrain

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_STEP_M = 25.0
FALLBACK_STEP_M = 100.0
SNAP_M = 3.0
DUP_DEG = 1e-7                      # ~1 cm: closer consecutive vertices are the same point
BRANCH_KIND = {"Main": "junction", "Connecting": "junction", "Siding": "siding-connection", "Crossover": "crossover",
               "Yard": "yard-connection", "Spur": "spur"}


# ------------------------------------------------------------------ cleaning
def clean_segments(feats: list[dict]) -> tuple[list[g.Segment], dict]:
    """Drop invalid and duplicate geometry. Never edits a coordinate; only removes (and counts) what cannot be used."""
    rep = {"features_in": 0, "invalid_coordinates": 0, "consecutive_duplicate_points": 0, "degenerate_segments": 0,
           "duplicate_segments": 0, "kept": 0}
    seen, out = set(), []
    for f in feats:
        if f["geometry"]["type"] != "LineString":
            continue
        rep["features_in"] += 1
        pts = []
        for c in f["geometry"]["coordinates"]:
            lon, lat = c[0], c[1]
            if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
                rep["invalid_coordinates"] += 1
                continue
            if pts and abs(lon - pts[-1][0]) < DUP_DEG and abs(lat - pts[-1][1]) < DUP_DEG:
                rep["consecutive_duplicate_points"] += 1
                continue
            pts.append((lon, lat))
        if len(pts) < 2:
            rep["degenerate_segments"] += 1
            continue
        key = tuple(pts) if pts[0] <= pts[-1] else tuple(pts[::-1])
        if key in seen:
            rep["duplicate_segments"] += 1
            continue
        seen.add(key)
        out.append(g.Segment(pts, dict(f.get("properties", {}))))
    rep["kept"] = len(out)
    return out, rep


# ------------------------------------------------------------------ helpers
def _load_features(extracts: list[str]) -> list[dict]:
    seen, feats = set(), []
    for rel in extracts:
        for f in json.loads((ROOT / rel).read_text())["features"]:
            k = f["properties"].get("nid") or ("station", f["properties"].get("station"))
            if k not in seen:
                seen.add(k)
                feats.append(f)
    return feats


def _components(gr: g.SegmentGraph) -> list[set[int]]:
    seen, comps = set(), []
    for n in range(len(gr._nodes)):
        if n in seen:
            continue
        comp, stack = set(), [n]
        while stack:
            u = stack.pop()
            if u in comp:
                continue
            comp.add(u)
            stack.extend(m for m, *_ in gr.adj.get(u, []))
        seen |= comp
        comps.append(comp)
    return comps


def _station_on(al, frame, name, lonlat, step=5.0):
    s = np.arange(0, al.length + step, step)
    xy = np.array([al._xy_heading_curv(min(v, al.length))[:2] for v in s])
    x, y = frame.fwd(*lonlat)
    d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
    i = int(d.argmin())
    return {"name": name, "chainage_m": round(float(min(s[i], al.length)), 1), "offset_from_centreline_m": round(float(d[i]), 1),
            "lon": lonlat[0], "lat": lonlat[1]}


def sample_alignment(al, frame, step=SAMPLE_STEP_M):
    s = list(np.arange(0.0, al.length, step)) + [al.length]
    rows = []
    for v in s:
        x, y, h, k = al._xy_heading_curv(float(v))
        lon, lat = frame.inv(x, y)
        rows.append([round(float(v), 2), round(lon, 7), round(lat, 7), round(x, 2), round(y, 2),
                     round(math.degrees(h) % 360.0, 3), round(float(k), 7)])
    return rows


def _terrain_columns(rows, terrain: Terrain | None):
    if terrain is None:
        return [None] * len(rows)
    return [None if z is None else round(z, 1) for z in terrain.profile([(r[1], r[2]) for r in rows])]


def terrain_summary(rows, z):
    zz = [v for v in z if v is not None]
    if len(zz) < 2:
        return None
    s = np.array([r[0] for r in rows])[[v is not None for v in z]]
    z_ = np.array(zz)
    # indicative slope over 1 km windows: NOT a track gradient (terrain, not railhead)
    sl = []
    for i in range(len(s)):
        j = int(np.searchsorted(s, s[i] + 1000.0))
        if j < len(s):
            sl.append(abs(z_[j] - z_[i]) / (s[j] - s[i]) * 100.0)
    return {"min_m": round(float(z_.min()), 1), "max_m": round(float(z_.max()), 1), "relief_m": round(float(z_.max() - z_.min()), 1),
            "max_abs_terrain_slope_1km_pct": round(max(sl), 2) if sl else None,
            "caveat": "terrain slope over 1 km, NOT a track gradient: bridges, cuttings, embankments and tunnels are not resolved"}


# ------------------------------------------------------------------ NRWN segments
def build_nrwn(spec: dict, terrain: Terrain | None = None) -> dict:
    feats = _load_features(spec["extracts"])
    segs, clean = clean_segments(feats)
    st = {f["properties"]["station"]: f["geometry"]["coordinates"] for f in feats if "station" in f["properties"]}
    all_pts = [p for s in segs for p in s.coords]
    frame = crs.SegmentFrame.around(all_pts)
    for i, s in enumerate(segs):
        s.props["_idx"] = i
    gr = g.SegmentGraph(segs, frame, snap=SNAP_M)
    a, da = gr.nearest_node(*st[spec["from"]])
    b, db = gr.nearest_node(*st[spec["to"]])
    classes = tuple(spec["path_classes"])
    L, path = gr.shortest(a, b, allow=lambda p: p["trackclass"] in classes)
    poly, _ = gr.polyline(path)
    al, rep = g.fit_alignment(poly, name=spec["id"])
    scale = al.length / L
    on_path = {i for i, _ in path}

    # ordered path nodes with chainage on the fitted alignment (graph length scaled to fitted length)
    cum, nodes = 0.0, [(a, 0.0)]
    for i, fwd in path:
        cum += gr.length(i)
        nodes.append((gr.ends[i][1] if fwd else gr.ends[i][0], cum * scale))
    junctions, ver = [], {}
    for n, ch in nodes:
        for _m, i, ln, _f in gr.adj.get(n, []):
            if i in on_path:
                continue
            p = gr.segs[i].props
            lon, lat = frame.inv(*gr._nodes[n])
            junctions.append({"kind": BRANCH_KIND.get(p["trackclass"], "other"), "chainage_m": round(ch, 1), "lon": round(lon, 7),
                              "lat": round(lat, 7), "branch_class": p["trackclass"], "branch_length_m": round(ln, 1),
                              "operator": p.get("operatoena"), "subdivision": p.get("subdi1name"), "nrwn_nid": p.get("nid"),
                              "status": "nrwn-classification-only"})
    # ambiguity: disconnected pieces and an alternative edge-disjoint route of comparable length
    comps = _components(gr)
    comp_of = {n: k for k, c in enumerate(comps) for n in c}
    alt = None
    try:
        La, _pa = gr.shortest(a, b, allow=lambda p: p["trackclass"] in classes and p["_idx"] not in on_path)
        alt = round(La, 1)
    except ValueError:
        pass
    main_comp = comp_of[a]
    off_main = [i for i in range(len(segs)) if comp_of[gr.ends[i][0]] != main_comp]
    ambiguity = {"components": len(comps), "segments_outside_route_component": len(off_main),
                 "length_outside_route_component_m": round(sum(gr.length(i) for i in off_main), 1),
                 "alternate_route_length_m": alt,
                 "alternate_route_ratio": round(alt / L, 3) if alt else None,
                 "parallel_route_ambiguity": bool(alt and alt < 1.02 * L),
                 "route_endpoints_connected": comp_of[a] == comp_of[b]}

    stations = []
    for nm in spec["stations"]:
        r = _station_on(al, frame, nm, st[nm])
        r.update({"status": "estimated", "method": "NRWN station point snapped to the nearest fitted-centreline chainage"})
        stations.append(r)

    rows = sample_alignment(al, frame)
    z = _terrain_columns(rows, terrain)
    used = [gr.segs[i].props for i, _ in path]
    acc = sorted({p.get("geoaccura") for p in used})
    owners: dict = {}
    for i, _ in path:
        p = gr.segs[i].props
        k = f'{p["operatoena"]} / {p["subdi1name"]} / {p["trackclass"]}'
        owners[k] = round(owners.get(k, 0.0) + gr.length(i) * scale, 1)
    lons = [r[1] for r in rows]
    maxk = max(abs(frame.scale_factor(lo, r[2]) - 1.0) for lo, r in zip(lons[::40], rows[::40]))
    return {
        "id": spec["id"], "name": spec["name"], "geometry_class": "nrwn-centreline-fitted",
        "track_model": "single mapped centreline per route (NRWN); individual tracks are NOT surveyed",
        "length_m": round(al.length, 1), "frame": frame.spec(), "grid_scale_deviation_max": round(maxk, 7),
        "stations": stations, "junctions": junctions,
        "quality": {
            "source_declared_accuracy_m": [x for x in acc],
            "fit": {k: rep[k] for k in ("length_m", "source_polyline_length_m", "elements", "arc_elements", "min_radius_m", "max_dev_m",
                                        "p95_dev_m", "end_gap_m", "max_heading_jump_deg", "knot_m", "window_m", "method")},
            "fit_vs_source_accuracy": "fit deviation is compared with NRWN's declared horizontal accuracy (10 m); it does not imply survey-grade position",
            "endpoint_snap_m": [round(float(da), 1), round(float(db), 1)],
            "ambiguity": ambiguity, "cleaning": clean,
            "elevation": {"terrain": terrain_summary(rows, z) if terrain else None, "railhead": "blocked: no railhead survey; terrain is not railhead",
                          "structures": "bridges, tunnels, embankments and cuttings are not identified in the sources used (see layers)"},
            "curvature": "ESTIMATED from the smoothed centreline (fit window 120 m); curves tighter than the window are underestimated",
        },
        "provenance": {"dataset": "NRWN Ontario v2.0 (Natural Resources Canada)", "licence": "Open Government Licence - Canada",
                       "extracts": spec["extracts"], "path_classes": list(classes), "path_segments": len(path),
                       "path_length_m": round(L, 1), "path_by_owner_m": owners},
        "samples": {"fields": ["s_m", "lon", "lat", "x_m", "y_m", "heading_deg", "curvature_1pm"], "step_m": SAMPLE_STEP_M, "rows": rows,
                    "z_terrain_m": z},
    }


# ------------------------------------------------------------------ fallback segments
def build_fallback(spec: dict, stations_ll: dict[str, tuple[float, float]], start: tuple[float, float] | None,
                   sourced_km: float | None) -> dict:
    """Straight chords through sourced station coordinates, optionally starting at the previous segment's last point.

    Deliberately NOT presented as a railway alignment: curvature and elevation are null and the class says so.
    """
    names = list(spec["stations"])
    pts = [stations_ll[n] for n in names]
    if start is not None:
        pts = [start] + pts[1:]
    frame = crs.SegmentFrame.around(pts)
    xy = [frame.fwd(*p) for p in pts]
    cum = [0.0]
    for p, q in zip(xy, xy[1:]):
        cum.append(cum[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    L = cum[-1]
    rows, s = [], list(np.arange(0.0, L, FALLBACK_STEP_M)) + [L]
    for v in s:
        k = max(1, min(len(cum) - 1, int(np.searchsorted(cum, v, side="left"))))
        u = (v - cum[k - 1]) / (cum[k] - cum[k - 1])
        x = xy[k - 1][0] + u * (xy[k][0] - xy[k - 1][0])
        y = xy[k - 1][1] + u * (xy[k][1] - xy[k - 1][1])
        lon, lat = frame.inv(x, y)
        h = math.degrees(math.atan2(xy[k][1] - xy[k - 1][1], xy[k][0] - xy[k - 1][0])) % 360.0
        rows.append([round(float(v), 2), round(lon, 7), round(lat, 7), round(x, 2), round(y, 2), round(h, 3), None])
    stations = []
    for nm, c in zip(names, cum):
        lon, lat = stations_ll[nm]
        stations.append({"name": nm, "chainage_m": round(c, 1), "offset_from_centreline_m": 0.0 if nm != names[0] or start is None else
                         round(math.hypot(*[a - b for a, b in zip(frame.fwd(*stations_ll[nm]), xy[0])]), 1),
                         "lon": lon, "lat": lat, "status": "sourced-coordinate",
                         "method": "station coordinate from railnet/data/lines.json (see its lonlat_source); position only, not a track location"})
    ratio = round(sourced_km * 1000.0 / L, 4) if sourced_km else None
    return {
        "id": spec["id"], "name": spec["name"], "geometry_class": "fallback-station-polyline",
        "track_model": "NONE: straight chords between station coordinates; this is not a mapped railway",
        "length_m": round(L, 1), "frame": frame.spec(),
        "grid_scale_deviation_max": round(max(abs(frame.scale_factor(r[1], r[2]) - 1.0) for r in rows[::10]), 7),
        "stations": stations, "junctions": [],
        "quality": {
            "source_declared_accuracy_m": None, "fit": None,
            "sourced_chainage_km": sourced_km, "sourced_over_geometry_ratio": ratio,
            "ambiguity": {"note": "no network was reconstructed"},
            "elevation": {"terrain": None, "railhead": "blocked",
                          "structures": "not applicable"},
            "curvature": "BLOCKED: no mapped centreline; curvature null",
            "blocked_source": f"NRWN Ontario v2.0 extract for preset '{spec['preset']}' (NRCan hosts unreachable from the build session)",
            "missing": spec.get("missing", []),
        },
        "provenance": {"dataset": "railnet/data/lines.json station coordinates", "licence": "see lines.json lonlat_source per station",
                       "note": "stations only; the polyline between them is a placeholder"},
        "samples": {"fields": ["s_m", "lon", "lat", "x_m", "y_m", "heading_deg", "curvature_1pm"], "step_m": FALLBACK_STEP_M, "rows": rows,
                    "z_terrain_m": [None] * len(rows)},
    }
