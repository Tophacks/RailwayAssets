# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write assets/stations/via-rail.ottawa-station-generic/functional.json (pure Python; the GLBs are untouched)."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]
from generators.stations import ottawa_function as F  # noqa: E402

rep = F.report()
out = REPO / "assets" / "stations" / rep["asset_id"] / "functional.json"
out.write_text(json.dumps(rep, indent=1) + "\n")
print("wrote", out.relative_to(REPO))
for pid, r in rep["routes_from_entrance"].items():
    a = r["accessible"]
    print(f"{pid}: fastest {r['any']['time']} s ({r['any']['length']} m, stairs={r['any']['stairs']}); accessible {a['time'] if a else None} s")
for b in rep["boarding"]:
    print(b)
print(rep["berths"][0])
