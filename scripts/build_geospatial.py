# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the versioned geographic export (exports/geospatial/<version>/, default 1.1.0) from the committed NRWN extracts.

usage: python scripts/build_geospatial.py [--offline] [--no-terrain] [--version 1.0.0|1.1.0]
Terrain tiles are fetched once into references/terrain/cache/ (git-ignored); --offline uses only that cache.
Reproducible: the same repository state and terrain cache give byte-identical output.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from geospatial import export  # noqa: E402

if __name__ == "__main__":
    ver = sys.argv[sys.argv.index("--version") + 1] if "--version" in sys.argv else export.VERSION
    man = export.write(terrain="--no-terrain" not in sys.argv, offline="--offline" in sys.argv, version=ver)
    for s in man["segments"]:
        print(f'{s["id"]:26s} {s["geometry_class"]:26s} {s["length_m"]/1000:8.2f} km  route {s["route_chainage_start_m"]/1000:8.2f}-{s["route_chainage_end_m"]/1000:8.2f}')
    print("route", man["route"], "joints", [(j["from"], j["to"], j["gap_m"]) for j in man["joints"]])
