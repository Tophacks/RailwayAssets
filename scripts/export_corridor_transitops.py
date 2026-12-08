# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write the corridor data for TransitOps (docs/TRANSITOPS_INTERFACE.md section 8):
corridor/data/transitops/<CP>.routes.json (tracks, routes, switches, platform faces, station placement and fit),
block_signals.json and index.json. Derived from corridor.network.build(), the network behind corridor_demo/data/geometry.json.

Usage: .venv/bin/python scripts/export_corridor_transitops.py
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from corridor import transitops  # noqa: E402

if __name__ == "__main__":
    for k, v in transitops.export().items():
        print(k, v)
