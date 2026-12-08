# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Smiths Falls - Ottawa corridor alignment built from the committed NRWN extract (reproducible, no network)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import georef as g

ROOT = Path(__file__).resolve().parents[1]
EXTRACT = ROOT / "references/corridor/nrwn_smiths_falls_ottawa.geojson"
OUT = ROOT / "corridor/data/smiths_falls_ottawa.alignment.json"
PATH_CLASSES = ("Main", "Connecting", "Crossover", "Siding")
SIDING_CLASSES = ("Siding", "Crossover", "Connecting", "Spur")
# straight windows for control points (assumed generic layouts need straight track; the line is straight there anyway)
CP_WINDOWS = [(22400.0, 23000.0), (35800.0, 36400.0), (50000.0, 50920.0)]
STATIONS = {"Smiths Falls": "Smiths Falls", "Fallowfield": "Fallowfield", "Ottawa": "Ottawa"}


def build(extract: Path = EXTRACT) -> tuple[dict, g.LocalPlane]:
    doc = json.loads(Path(extract).read_text())
    segs = g.segments_from_geojson({"features": [f for f in doc["features"] if f["geometry"]["type"] == "LineString"]})
    st = {f["properties"]["station"]: f["geometry"]["coordinates"] for f in doc["features"] if "station" in f["properties"]}
    plane = g.LocalPlane(*st["Smiths Falls"])
    gr = g.SegmentGraph(segs, plane, snap=3.0)
    a, _ = gr.nearest_node(*st["Smiths Falls"])
    b, _ = gr.nearest_node(*st["Ottawa"])
    L, path = gr.shortest(a, b, allow=lambda p: p["trackclass"] in PATH_CLASSES)
    poly, ids = gr.polyline(path)
    al, rep = g.fit_alignment(poly, name="smiths-falls-ottawa", straight_windows=CP_WINDOWS)
    # chainage of each path node (cumulative graph length) mapped onto fitted alignment length
    scale = al.length / L
    cum, nodes = 0.0, [(a, 0.0)]
    for i, fwd in path:
        cum += gr.length(i)
        nodes.append((gr.ends[i][1] if fwd else gr.ends[i][0], cum * scale))
    path_ids = {i for i, _ in path}
    sidings = []
    for n, ch in nodes:
        for m, i, ln, f in gr.adj.get(n, []):
            p = gr.segs[i].props
            if i in path_ids or p["trackclass"] not in SIDING_CLASSES or p["operatoena"] != "VIA Rail" and p["trackclass"] == "Spur":
                continue
            sidings.append({"attach_chainage_m": round(ch, 1), "class": p["trackclass"], "operator": p["operatoena"],
                            "length_m": round(ln, 1), "nrwn_nid": p.get("nid")})
    stations = []
    s = np.arange(0, al.length, 5.0)
    xy = np.array([al._xy_heading_curv(v)[:2] for v in s])
    for key, nm in STATIONS.items():
        x, y = plane.fwd(*st[key])
        d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
        i = int(d.argmin())
        stations.append({"name": nm, "chainage_m": float(s[i]), "offset_from_centreline_m": round(float(d[i]), 1),
                         "lon": st[key][0], "lat": st[key][1], "status": "estimated",
                         "method": "NRWN station point snapped to nearest fitted-alignment chainage"})
    classes = sorted({(f["properties"]["trackclass"], f["properties"]["numtracks"], f["properties"]["speedpasse"])
                      for f in doc["features"] if "trackclass" in f["properties"]})
    out = g.to_document(al, rep, {
        "dataset": "NRWN Ontario v2.0 (Natural Resources Canada)", "licence": "Open Government Licence - Canada",
        "extract": str(EXTRACT.relative_to(ROOT)), "origin_lonlat": st["Smiths Falls"],
        "path_classes": list(PATH_CLASSES), "path_segments": len(path), "path_length_m": round(L, 1),
        "data_limits": {"num_tracks_values": sorted({c[1] for c in classes}), "speed_values": sorted({c[2] for c in classes}),
                        "elevation": "Z coordinates are all 0 in this dataset: no gradient information",
                        "speed_limits": "BLOCKED: SPEEDPASSE/SPEEDFREIT = -1 (unknown) on every segment"}}, stations)
    out["sidings_per_nrwn"] = sidings
    out["status"] = {"geometry": "estimated", "tracks_sidings_turnouts": "NRWN classification only - NOT verified track layout",
                     "elevation": "blocked", "speed_restrictions": "blocked"}
    return out, plane


def load_alignment(doc: dict | None = None):
    """Rebuild a geometry.Alignment from the saved document (no shapefile needed)."""
    from geometry.alignment import HorizontalElement
    from geometry.alignment import Alignment, _PiecewiseLinear
    import math
    doc = doc or json.loads(OUT.read_text())
    els = [HorizontalElement(*e) for e in doc["elements"]]
    L = els[-1].s0 + els[-1].length
    z = _PiecewiseLinear([0.0, L], [0.0, 0.0])
    return Alignment(els, z, z, [(0.0, math.inf)], 0.0, doc["name"], {"source": doc["schema"]})


if __name__ == "__main__":
    d, _ = build()
    OUT.write_text(json.dumps(d, separators=(",", ":")))
    print(OUT, OUT.stat().st_size, d["quality"], d["stations"], len(d["sidings_per_nrwn"]))
