# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Run the generic Ottawa station operations scenarios -> experiments/results/station_ottawa_ops.{json,md}. Pure Python."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]
from generators.stations import ottawa_ops as O  # noqa: E402

OUT = REPO / "experiments" / "results"
OUT.mkdir(parents=True, exist_ok=True)
reps = [O.simulate(s) for s in O.scenarios()]
(OUT / "station_ottawa_ops.json").write_text(json.dumps(reps, indent=1) + "\n")
L = ["# Generic Ottawa station: operations sandbox", "",
     "Status: **GENERATED**. Generic crossover ladder, ESTIMATED speeds and gaps, generated arrivals. No operating documents, real layout or timetable were",
     "available (BLOCKED); results compare scenarios and do not describe real operations. Braking uses the longitudinal model (claude/physics-advanced) with a simple",
     "stop-at-berth controller; routes use the turnout network and interlocking (claude/turnouts-signalling).", "",
     "| scenario | trains | completed | stuck at horizon | mean wait [s] | max wait [s] |", "|---|---|---|---|---|---|"]
for r in reps:
    L.append(f"| {r['scenario']} | {r['trains']} | {r['completed']} | {r['stuck_at_horizon']} | {r['mean_wait_s']} | {r['max_wait_s']} |")
for r in reps:
    L += ["", f"## {r['scenario']}", "", r["description"], "", "```"] + r["log"] + ["```"]
    if r["rows"]:
        L += ["", "| train | track | wait [s] | stop error [m] | berth head x [m] |", "|---|---|---|---|---|"]
        L += [f"| {x['train']} | T{x['track']} | {x['wait_s']:.0f} | {x['stop_error_m']:+.2f} | {x['berth_head_x']} |" for x in r["rows"]]
(OUT / "station_ottawa_ops.md").write_text("\n".join(L) + "\n")
for r in reps:
    print(O.summarize(r))
