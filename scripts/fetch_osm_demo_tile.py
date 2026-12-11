# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Fetch ONE small OpenStreetMap tile (OSM API /map, 50,000-node cap) and write the surroundings layers for it.

This is a demonstration of the layer converter on real data, not corridor coverage: bulk OSM extraction belongs on a regional extract.
usage: python scripts/fetch_osm_demo_tile.py [west south east north]     default: Smiths Falls station, ~0.9 km square
Data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from geospatial import export, layers  # noqa: E402

BBOX = (-76.0235, 44.9017, -76.0115, 44.9097)

if __name__ == "__main__":
    bb = tuple(float(v) for v in sys.argv[1:5]) if len(sys.argv) >= 5 else BBOX
    url = "https://api.openstreetmap.org/api/0.6/map?bbox=" + ",".join(str(v) for v in bb)
    xml = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "railwayassets-geospatial/0.1"}), timeout=120).read()
    out = export.OUT / "layers"
    out.mkdir(parents=True, exist_ok=True)
    cov = {"bbox_lonlat": list(bb), "kind": "demonstration tile", "retrieved": "2026-12-11", "source": url.split("?")[0]}
    for name, doc in layers.osm_xml_to_layers(xml).items():
        if name not in layers.LAYERS or not doc["features"]:
            print(name, len(doc["features"]), "(not written)" if name in layers.LAYERS else "(reference only)")
            continue
        doc["coverage"] = cov
        (out / f"{name}.geojson").write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n")
        print(name, len(doc["features"]))
    rail = layers.osm_xml_to_layers(xml)["rail"]
    ref = Path(__file__).resolve().parents[1] / "references" / "osm"
    ref.mkdir(parents=True, exist_ok=True)
    rail["coverage"] = cov
    (ref / "smiths_falls_tile_rail.geojson").write_text(json.dumps(rail, sort_keys=True, separators=(",", ":")) + "\n")
    print("osm rail ways in tile (reference for scripts/verify_geospatial.py):", len(rail["features"]))
