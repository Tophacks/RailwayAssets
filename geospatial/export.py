# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Versioned geographic export ``railwayassets.geo-export/1.0.0`` (docs/GEOSPATIAL.md section 6).

exports/geospatial/1.0.0/
  manifest.json          contract, sources, blocked sources, segment index (sha256), joints, route totals, quality summary
  segments/<id>.json     per segment: frame, stations, junctions, quality, provenance, samples (s, lon, lat, x, y, heading, curvature, terrain z)
  corridor.geojson       centrelines, stations, junctions for GIS tools (no simulation use)
  layers/*.geojson       optional surroundings (see geospatial.layers); absent layers are listed in the manifest as blocked
Deterministic for a repository state and a terrain cache: no timestamps, sorted keys, fixed rounding.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import EXPORT_SCHEMA, crs
from . import pipeline as P
from .segments import REFERENCES, SEGMENTS
from .terrain import SOURCE as TERRAIN_SOURCE
from .terrain import Terrain

ROOT = P.ROOT
VERSION = "1.1.0"
OUT = ROOT / "exports" / "geospatial" / VERSION
UNION_X_KGS = 335000.0           # VIA timetable km Brockville -> Toronto (railnet/data/lines.json, docs/RAILNET.md RN-D1)


def _lines():
    d = json.loads((ROOT / "railnet/data/lines.json").read_text())
    st, xs = {}, {}
    for L in d["lines"]:
        for s in L["stations"]:
            st[s["name"]] = tuple(s["lonlat"])
            xs[(L["id"], s["name"])] = s["x"]
    st["Toronto Union"] = tuple(d["union"]["lonlat"])
    return d, st, xs


def _sourced_km(spec, xs) -> float | None:
    line = spec.get("line")
    if not line:
        return None
    a, b = spec["stations"][0], spec["stations"][-1]
    xa = UNION_X_KGS if a == "Toronto Union" and line == "brockville-toronto" else (0.0 if a == "Toronto Union" else xs.get((line, a)))
    xb = UNION_X_KGS if b == "Toronto Union" and line == "brockville-toronto" else (0.0 if b == "Toronto Union" else xs.get((line, b)))
    return None if xa is None or xb is None else round(abs(xb - xa) / 1000.0, 3)


def _vs_validated(rec, spec) -> dict | None:
    """Compare the reconstructed centreline with the existing validated alignment (kept unless evidence supports a change)."""
    ref = spec.get("reference_alignment")
    if not ref:
        return None
    from corridor import georef as g
    from corridor import smiths_falls_ottawa as sfo
    doc = json.loads((ROOT / ref).read_text())
    al = sfo.load_alignment(doc)
    plane = g.LocalPlane(*doc["source"]["origin_lonlat"])
    s = np.arange(0.0, al.length, 25.0)
    pts = [plane.inv(*al._xy_heading_curv(float(v))[:2]) for v in s]
    new = np.array([[r[3], r[4]] for r in rec["samples"]["rows"]])
    frame = crs.SegmentFrame.from_spec(rec["frame"])
    d = _pt_polyline_dist(np.array([frame.fwd(lo, la) for lo, la in pts]), new)
    return {"reference": ref, "length_m": round(al.length, 1), "length_diff_m": round(rec["length_m"] - al.length, 1),
            "length_ratio_new_over_reference": round(rec["length_m"] / al.length, 5),
            "max_distance_m": round(float(d.max()), 2), "p95_distance_m": round(float(np.percentile(d, 95)), 2),
            "finding": "GEO-D1: the reference alignment was built in corridor.georef.LocalPlane (equirectangular about the Smiths Falls point). "
                       "Its lengths are ~0.085 % short of the GRS80 geodesic. Its positions agree with the new centreline to the distance given "
                       "here (point to polyline), so the effect is a length scale, not a displacement. The reference was NOT modified; "
                       "see docs/GEOSPATIAL.md section 10 for the migration.",
            "note": "reference includes the network model's straight control-point windows (interior shift <= 1 m); distances are point to "
                    "polyline (perpendicular), not to the nearest sample"}


def _pt_polyline_dist(pts: np.ndarray, line: np.ndarray) -> np.ndarray:
    """Perpendicular distance from each point to a polyline (vectorised per segment)."""
    a, b = line[:-1], line[1:]
    ab = b - a
    L2 = np.maximum((ab ** 2).sum(1), 1e-12)
    out = np.empty(len(pts))
    for i, p in enumerate(pts):
        t = np.clip(((p - a) * ab).sum(1) / L2, 0.0, 1.0)
        c = a + ab * t[:, None]
        out[i] = np.sqrt(((c - p) ** 2).sum(1).min())
    return out


def build_all(terrain: bool = True, offline: bool = False) -> dict:
    lines, st, xs = _lines()
    tr = Terrain(offline=offline) if terrain else None
    recs, prev_end = [], None
    for spec in SEGMENTS:
        if spec["source"] == "nrwn":
            rec = P.build_nrwn(spec, tr)
            v = _vs_validated(rec, spec)
            if v:
                rec["quality"]["vs_validated_alignment"] = v
        else:
            rec = P.build_fallback(spec, st, prev_end, _sourced_km(spec, xs))
        last = rec["samples"]["rows"][-1]
        prev_end = (last[1], last[2])
        recs.append(rec)
    # route chainage and joints
    off, joints = 0.0, []
    for k, rec in enumerate(recs):
        rec["route_chainage_start_m"] = round(off, 1)
        rec["route_chainage_end_m"] = round(off + rec["length_m"], 1)
        off += rec["length_m"]
        if k:
            a = recs[k - 1]["samples"]["rows"][-1]
            b = rec["samples"]["rows"][0]
            joints.append({"from": recs[k - 1]["id"], "to": rec["id"], "gap_m": round(crs.geodesic_m((a[1], a[2]), (b[1], b[2])), 2),
                           "lon": b[1], "lat": b[2]})
    return {"segments": recs, "joints": joints, "route_length_m": round(off, 1),
            "terrain_tiles": tr.tiles_used if tr else 0}


def _dump(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


SOURCES = [
    {"id": "nrcan-nrwn-ontario-2.0", "title": "National Railway Network (NRWN) Ontario v2.0", "publisher": "Natural Resources Canada",
     "licence": "Open Government Licence - Canada", "attribution": "Contains information licensed under the Open Government Licence - Canada.",
     "used_for": "centrelines and station points, Ottawa - Brockville only (committed extracts under references/corridor/)",
     "accuracy": "declared geometric accuracy 10 m (GEOACCURA); all Z = 0", "status": "used (Ottawa - Brockville); blocked for the rest"},
    {"id": "railnet-lines", "title": "railnet/data/lines.json station coordinates and chainage", "publisher": "this repository, from the sources it cites",
     "licence": "see references/sources.json per entry", "used_for": "station positions and sourced chainage for the six non-NRWN segments",
     "accuracy": "encyclopedic coordinates, about 1-100 m; chainage from rounded VIA timetable km", "status": "used"},
    dict(TERRAIN_SOURCE, used_for="terrain elevation context along the NRWN centrelines", status="used (context only; not railhead)"),
]
BLOCKED = [
    {"source": "NRWN Ontario v2.0 for Brockville - Toronto and Toronto - Sarnia (ftp.maps.canada.ca, open.canada.ca)",
     "why": "agent proxy refuses these hosts (HTTP 403)", "impact": "six of eight segments are fallback station polylines",
     "unblock": "allow the NRCan hosts, download NRWN_ON_2_0_TRACK/STATION, run scripts/extract_nrwn_segment.py for both presets, then scripts/build_geospatial.py"},
    {"source": "OpenStreetMap via Overpass (overpass-api.de)", "why": "TLS connections are reset by the egress path although the proxy allows the host",
     "impact": "no bulk OSM railway, road, building or land-use extract", "unblock": "working Overpass access or a Geofabrik Ontario extract"},
    {"source": "OpenStreetMap API /map (api.openstreetmap.org)", "why": "reachable but capped at 50,000 nodes per request and unsuitable for bulk use (a 2 km "
     "urban tile returned 6.6 MB); not used for corridor-scale extraction", "impact": "only a small demonstration tile is possible (see layers)",
     "unblock": "planet / regional extract"},
    {"source": "Ontario GeoHub / Ontario Railway Network, municipal open-data portals", "why": "hosts not on the session allow-list; not attempted",
     "impact": "no provincial cross-check of NRWN, no municipal footprints, roads or crossings"},
    {"source": "NRCan HRDEM / CDEM (railhead-quality elevation, CGVD2013)", "why": "NRCan hosts blocked", "impact": "terrain context only, from AWS terrain tiles"},
    {"source": "Railway infrastructure documents and current timetables beyond those already in references/sources.json",
     "why": "no new public documents were retrievable in this session", "impact": "no new chainage or junction evidence"},
]


def _to_1_1(rec: dict) -> dict:
    """geo-export/1.1.0 contract: only reconstructed centrelines may be consumed as track geometry. A fallback segment keeps its
    station points but its chord polyline moves to ``schematic_connector`` (display-only, explicitly not track)."""
    rec = dict(rec)
    if rec["geometry_class"].startswith("nrwn"):
        rec["usable_as_track_geometry"] = True
        return rec
    sm = rec.pop("samples")
    rec["usable_as_track_geometry"] = False
    rec["samples"] = None
    rec["schematic_connector"] = {
        "usable_as_track_geometry": False,
        "purpose": "display-only straight link between sourced station points so the route reads as continuous; not a railway centreline, "
                   "no curvature, no elevation, no chainage authority",
        "step_m": sm["step_m"], "columns": ["connector_m", "lon", "lat"], "rows": [[r[0], r[1], r[2]] for r in sm["rows"]]}
    return rec


def write(out: Path | None = None, terrain: bool = True, offline: bool = False, version: str = VERSION) -> dict:
    out = out or ROOT / "exports" / "geospatial" / version
    res = build_all(terrain, offline)
    schema = EXPORT_SCHEMA if version == "1.0.0" else EXPORT_SCHEMA.rsplit("/", 1)[0] + "/" + version
    if version != "1.0.0":
        res["segments"] = [_to_1_1(r) for r in res["segments"]]
    (out / "segments").mkdir(parents=True, exist_ok=True)
    (out / "layers").mkdir(parents=True, exist_ok=True)
    idx = []
    for rec in res["segments"]:
        doc = {"schema": schema, "kind": "segment", **rec}
        b = _dump(doc)
        (out / "segments" / f"{rec['id']}.json").write_bytes(b)
        idx.append({"id": rec["id"], "name": rec["name"], "file": f"segments/{rec['id']}.json", "geometry_class": rec["geometry_class"],
                    "length_m": rec["length_m"], "route_chainage_start_m": rec["route_chainage_start_m"],
                    "route_chainage_end_m": rec["route_chainage_end_m"], "stations": [s["name"] for s in rec["stations"]],
                    "sha256": hashlib.sha256(b).hexdigest()})
    feats = []
    for rec in res["segments"]:
        feats.append({"type": "Feature", "properties": {"id": f"geo.seg.{rec['id']}", "name": rec["name"], "geometry_class": rec["geometry_class"],
                                                         "length_m": rec["length_m"]},
                      "geometry": {"type": "LineString", "coordinates": [[r[1], r[2]] for r in (rec["samples"] or rec["schematic_connector"])["rows"]]}})
        if rec.get("usable_as_track_geometry") is False:
            feats[-1]["properties"].update({"track_geometry": False, "kind": "schematic-connector"})
        for s in rec["stations"]:
            feats.append({"type": "Feature", "properties": {"id": f"geo.stn.{rec['id']}.{s['name']}", "name": s["name"], "status": s["status"],
                                                             "chainage_m": s["chainage_m"], "offset_m": s["offset_from_centreline_m"]},
                          "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]}})
        for j in rec["junctions"]:
            feats.append({"type": "Feature", "properties": {"kind": j["kind"], "branch_class": j["branch_class"], "chainage_m": j["chainage_m"]},
                          "geometry": {"type": "Point", "coordinates": [j["lon"], j["lat"]]}})
    gj = {"type": "FeatureCollection", "name": "railwayassets-geospatial-corridor",
          "attribution": "Contains information licensed under the Open Government Licence - Canada (NRCan NRWN Ontario v2.0).",
          "features": feats}
    gb = _dump(gj)
    (out / "corridor.geojson").write_bytes(gb)
    from .layers import layer_index
    nr = [r for r in res["segments"] if r["geometry_class"].startswith("nrwn")]
    fb = [r for r in res["segments"] if not r["geometry_class"].startswith("nrwn")]
    man = {
        "schema": schema, "kind": "manifest", "version": version, "base": "claude/integration-v0.3",
        "status": "NOT survey-grade. NRWN centrelines are mapped to a declared 10 m accuracy; six of eight segments are fallback "
                  "station polylines; elevation is terrain context only. Not empirically validated.",
        "contract": crs.contract(), "route": {"direction": "Ottawa -> Sarnia", "length_m": res["route_length_m"],
                                              "nrwn_length_m": round(sum(r["length_m"] for r in nr), 1),
                                              "fallback_length_m": round(sum(r["length_m"] for r in fb), 1)},
        "segments": idx, "joints": res["joints"], "geojson": {"file": "corridor.geojson", "sha256": hashlib.sha256(gb).hexdigest()},
        "layers": layer_index(out / "layers"), "sources": SOURCES, "blocked_sources": BLOCKED, "references": REFERENCES,
        "terrain_tiles_used": res["terrain_tiles"], "id_scheme": {"segment": "geo.seg.<id>", "station": "geo.stn.<segment>.<name>",
                                                                  "note": "ids are stable; segments keep their id when fallback geometry is replaced by NRWN geometry"},
    }
    if version != "1.0.0":
        from .migrate import migration
        man["migration"] = migration(SEGMENTS)
        man["consumer_rules"] = [
            "Segments with usable_as_track_geometry=false must not be drawn, measured or simulated as railway track; show them only as a "
            "labelled schematic connector.",
            "Station points on fallback segments are positions only (sourced coordinates), not track locations.",
            "Segment geometry never carries elevation, gradient or curvature unless the segment is nrwn-centreline-fitted, and then elevation is terrain context.",
            "Route chainage across a fallback segment is a display value, not an operating chainage; sourced chainage lives in quality.sourced_chainage_km.",
        ]
        man["changes_from_1.0.0"] = ["fallback samples -> schematic_connector (+ usable_as_track_geometry flag on every segment)",
                                     "migration block (GEO-D1 chainage map)", "consumer_rules", "corridor.geojson marks connectors track_geometry=false"]
    (out / "manifest.json").write_bytes(_dump(man))
    return man
