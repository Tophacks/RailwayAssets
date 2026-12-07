# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Print a markdown table of each yard's modelled capacity and a servicing demo (planning model, not a timetable).

Usage: python3 scripts/yard_service_report.py [n_units]   (units arrive every 10 min, default 10)"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO)]

from generators.infrastructure import yard_layout as yl  # noqa: E402
from generators.infrastructure import yard_spec as ys  # noqa: E402


def main(n=10):
    print("| Yard | Tracks (role: count) | Modelled stabling capacity | Sourced capacity | Demo: units serviced / stabled | Last unit done after |")
    print("|---|---|---|---|---|---|")
    for yid in ys.yard_ids():
        s = ys.load_yard_spec(yid)
        y = ys.yard_from_spec(s)
        cap = ys.capacity_report(s, y)
        r = yl.service_plan(y, ys.units(s, n), ys.dwell(s), ys.v(s, "service", "speed"), ys.v(s, "layout", "unit_gap"))
        roles = ", ".join(f"{role}: {c}" for role, c in ys.v(s, "layout", "groups") if c)
        last = max(r["finish"].values()) / 3600 if r["finish"] else 0.0
        print(f"| {yid} | {roles} | {cap['model']} | {cap['sourced'] if cap['sourced'] is not None else '-'} | {len(r['finish'])} of {n} ({len(r['unserved'])} unserved) | {last:.1f} h |")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 10)
