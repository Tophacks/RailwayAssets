# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write railnet/data/export/network.json (railwayassets.rail-network/1.0.0) for RailOps.

usage: python scripts/export_railnet.py
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from railnet import export as X  # noqa: E402

if __name__ == "__main__":
    d = X.write()
    print(X.OUT.relative_to(REPO), d["quality"])
