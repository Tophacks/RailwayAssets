# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic NRWN segment importer for corridor expansion (phase 1: alignment + quality report, no network yet).

Same method as ``corridor.smiths_falls_ottawa``: shortest path between two NRWN station points over main-line classes,
fitted piecewise-circular alignment, sidings listed by attach chainage.  Reproducible from the committed extract.

usage: .venv/bin/python -m corridor.nrwn_segment smiths-falls-brockville
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from . import georef as g

ROOT = Path(__file__).resolve().parents[1]
PATH_CLASSES = ("Main", "Connecting", "Crossover")
SIDING_CLASSES = ("Siding", "Crossover", "Connecting")
SEGMENTS = {
    "smiths-falls-brockville": {"extract": "references/corridor/nrwn_smiths_falls_brockville.geojson",
                                "from": "Smiths Falls", "to": "Brockville"},
    # prepared for railnet; the extracts do not exist yet (NRWN download blocked in the 2026-12-09 session)
    "brockville-toronto": {"extract": "references/corridor/nrwn_brockville_toronto.geojson", "from": "Brockville", "to": "Toronto"},
    "toronto-sarnia": {"extract": "references/corridor/nrwn_toronto_sarnia.geojson", "from": "Toronto", "to": "Sarnia"},
}


def build(name: str) -> dict:
    S = SEGMENTS[name]
    extract = ROOT / S["extract"]
    doc = json.loads(extract.read_text())
    segs = g.segments_from_geojson({"features": [f for f in doc["features"] if f["geometry"]["type"] == "LineString"]})
    st = {f["properties"]["station"]: f["geometry"]["coordinates"] for f in doc["features"] if "station" in f["properties"]}
    plane = g.LocalPlane(*st[S["from"]])
    gr = g.SegmentGraph(segs, plane, snap=3.0)
    a, da = gr.nearest_node(*st[S["from"]])
    b, db = gr.nearest_node(*st[S["to"]])
    L, path = gr.shortest(a, b, allow=lambda p: p["trackclass"] in PATH_CLASSES)
    poly, _ = gr.polyline(path)
    al, rep = g.fit_alignment(poly, name=name)
    scale = al.length / L
    cum, nodes = 0.0, [(a, 0.0)]
    for i, fwd in path:
        cum += gr.length(i)
        nodes.append((gr.ends[i][1] if fwd else gr.ends[i][0], cum * scale))
    path_ids = {i for i, _ in path}
    used = [gr.segs[i].props for i, _ in path]
    sidings = []
    for n, ch in nodes:
        for _m, i, ln, _f in gr.adj.get(n, []):
            p = gr.segs[i].props
            if i in path_ids or p["trackclass"] not in SIDING_CLASSES:
                continue
            sidings.append({"attach_chainage_m": round(ch, 1), "class": p["trackclass"], "operator": p["operatoena"],
                            "subdivision": p["subdi1name"], "length_m": round(ln, 1), "nrwn_nid": p.get("nid")})
    s = np.arange(0, al.length, 5.0)
    xy = np.array([al._xy_heading_curv(v)[:2] for v in s])
    stations = []
    for nm in (S["from"], S["to"]):
        x, y = plane.fwd(*st[nm])
        d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
        i = int(d.argmin())
        stations.append({"name": nm, "chainage_m": float(s[i]), "offset_from_centreline_m": round(float(d[i]), 1),
                         "lon": st[nm][0], "lat": st[nm][1], "status": "estimated",
                         "method": "NRWN station point snapped to nearest fitted-alignment chainage"})
    by_owner: dict = {}
    for i, _ in path:
        p = gr.segs[i].props
        k = f'{p["operatoena"]} / {p["subdi1name"]} / {p["trackclass"]}'
        by_owner[k] = round(by_owner.get(k, 0.0) + gr.length(i) * scale, 1)
    out = g.to_document(al, rep, {
        "dataset": "NRWN Ontario v2.0 (Natural Resources Canada)", "licence": "Open Government Licence - Canada",
        "extract": S["extract"], "origin_lonlat": st[S["from"]], "path_classes": list(PATH_CLASSES),
        "path_segments": len(path), "path_length_m": round(L, 1),
        "endpoint_snap_m": [round(float(da), 1), round(float(db), 1)],
        "data_limits": {"num_tracks_values": sorted({p["numtracks"] for p in used}),
                        "speed_values": sorted({p["speedpasse"] for p in used}),
                        "elevation": "Z coordinates are all 0 in this dataset: no gradient information"}}, stations)
    out["path_by_owner_m"] = by_owner
    out["sidings_per_nrwn"] = sidings
    out["status"] = {"geometry": "estimated", "tracks_sidings_turnouts": "NRWN classification only - NOT verified track layout",
                     "elevation": "blocked", "speed_restrictions": "blocked", "network": "not built (phase 1 is alignment only)"}
    return out


if __name__ == "__main__":
    nm = sys.argv[1]
    d = build(nm)
    p = ROOT / f"corridor/data/{nm.replace('-', '_')}.alignment.json"
    p.write_text(json.dumps(d, separators=(",", ":")))
    print(p, p.stat().st_size)
    print(json.dumps({k: d[k] for k in ("quality", "stations", "path_by_owner_m")}, indent=1)[:2500])
    print(len(d["sidings_per_nrwn"]), "sidings")
