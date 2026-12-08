# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Brockville - Smiths Falls - Ottawa alignment (expansion phase 2) from the two committed NRWN extracts.

Same method as ``corridor.smiths_falls_ottawa``. The coordinate origin stays at the Smiths Falls NRWN station point, so
world coordinates (Ottawa terminal, stations, recorded runs) are unchanged; chainage now starts at Brockville.
Straight windows are kept where the network needs parallel tracks: the existing loops / Fallowfield (shifted by the
Smiths Falls chainage), a loop at the NRWN siding ~10.4-10.9 km south of Smiths Falls (ASSUMED), and the Brockville
model boundary.

usage: .venv/bin/python -m corridor.brockville_ottawa
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import georef as g
from . import smiths_falls_ottawa as sfo

ROOT = Path(__file__).resolve().parents[1]
EXTRACTS = [ROOT / "references/corridor/nrwn_smiths_falls_ottawa.geojson", ROOT / "references/corridor/nrwn_smiths_falls_brockville.geojson"]
OUT = ROOT / "corridor/data/brockville_ottawa.alignment.json"
PATH_CLASSES = sfo.PATH_CLASSES
STATIONS = ("Brockville", "Smiths Falls", "Fallowfield", "Ottawa")
# windows relative to the Smiths Falls station chainage (negative = towards Brockville)
L0_REL = (-10950.0, -10350.0)          # NRWN siding (555 m) attached at ~10.9 km on the Brockville Subdivision
BRK_WINDOW = (1960.0, 2400.0)          # absolute: model boundary on the first straight ~2 km north of Brockville (tight curves before it)


def _merged():
    seen, feats = set(), []
    for p in EXTRACTS:
        for f in json.loads(p.read_text())["features"]:
            k = f["properties"].get("nid") or ("station", f["properties"].get("station"))
            if k not in seen:
                seen.add(k)
                feats.append(f)
    return feats


def _station_chainages(al, plane, st):
    s = np.arange(0, al.length, 5.0)
    xy = np.array([al._xy_heading_curv(v)[:2] for v in s])
    out = []
    for nm in STATIONS:
        x, y = plane.fwd(*st[nm])
        d = np.hypot(xy[:, 0] - x, xy[:, 1] - y)
        i = int(d.argmin())
        out.append({"name": nm, "chainage_m": float(s[i]), "offset_from_centreline_m": round(float(d[i]), 1),
                    "lon": st[nm][0], "lat": st[nm][1], "status": "estimated",
                    "method": "NRWN station point snapped to nearest fitted-alignment chainage"})
    return out


def _offset_to_old(al) -> float:
    """Chainage on ``al`` of the old Smiths Falls - Ottawa alignment's chainage 0 (matched at old chainage 30 km)."""
    ref = sfo.load_alignment()
    p = ref.at(30000.0)
    best = (1e18, 0.0)
    for lo, hi, step in ((40000.0, 120000.0, 50.0), (-60.0, 60.0, 0.25)):
        c = best[1]
        grid = np.arange(lo, min(hi, al.length), step) if step > 1 else np.arange(c + lo, c + hi, step)
        for s in grid:
            q = al.at(float(s))
            d = (q.x - p.x) ** 2 + (q.y - p.y) ** 2
            if d < best[0]:
                best = (d, float(s))
    return best[1] - 30000.0


def build() -> dict:
    feats = _merged()
    segs = g.segments_from_geojson({"features": [f for f in feats if f["geometry"]["type"] == "LineString"]})
    st = {f["properties"]["station"]: f["geometry"]["coordinates"] for f in feats if "station" in f["properties"]}
    plane = g.LocalPlane(*st["Smiths Falls"])
    gr = g.SegmentGraph(segs, plane, snap=3.0)
    a, _ = gr.nearest_node(*st["Brockville"])
    b, _ = gr.nearest_node(*st["Ottawa"])
    L, path = gr.shortest(a, b, allow=lambda p: p["trackclass"] in PATH_CLASSES)
    poly, _ = gr.polyline(path)
    al0, _ = g.fit_alignment(poly, name="brockville-ottawa")
    sf = _offset_to_old(al0)               # exact chainage of the old alignment's origin, so old windows keep their place
    old = json.loads(sfo.OUT.read_text())["quality"]["straight_windows"]
    wins = [BRK_WINDOW, (sf + L0_REL[0], sf + L0_REL[1])] + [(sf + w["s0"], sf + w["s0"] + w["length"]) for w in old]
    al, rep = g.fit_alignment(poly, name="brockville-ottawa", straight_windows=wins)
    stations = _station_chainages(al, plane, st)
    off = _offset_to_old(al)
    out = g.to_document(al, rep, {
        "dataset": "NRWN Ontario v2.0 (Natural Resources Canada)", "licence": "Open Government Licence - Canada",
        "extract": [str(p.relative_to(ROOT)) for p in EXTRACTS], "origin_lonlat": st["Smiths Falls"],
        "path_classes": list(PATH_CLASSES), "path_segments": len(path), "path_length_m": round(L, 1),
        "window_names": ["BRK", "L0", "L1", "L2", "FF"], "smiths_falls_ottawa_offset_m": round(off, 2),
        "data_limits": {"elevation": "Z coordinates are all 0 in this dataset: no gradient information",
                        "speed_limits": "BLOCKED: SPEEDPASSE/SPEEDFREIT = -1 (unknown) on every segment"}}, stations)
    out["status"] = {"geometry": "estimated", "tracks_sidings_turnouts": "NRWN classification only - NOT verified track layout",
                     "elevation": "blocked", "speed_restrictions": "blocked",
                     "smiths_falls": "NRWN graph has a through route (no reversal needed); how VIA trains actually run there is not verified"}
    return out


if __name__ == "__main__":
    d = build()
    OUT.write_text(json.dumps(d, separators=(",", ":")))
    print(OUT, OUT.stat().st_size, json.dumps(d["quality"]), [(s["name"], s["chainage_m"], s["offset_from_centreline_m"]) for s in d["stations"]])
