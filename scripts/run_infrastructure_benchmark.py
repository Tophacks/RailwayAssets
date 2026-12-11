# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build every infrastructure variant, validate its geometry, and benchmark it on identical timetables, fleets and controller
settings. Writes experiments/results/infrastructure_variants.{json,md}. Simulated comparison only: not real-world performance."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from corridor import network as CN  # noqa: E402
from geometry import validate as V  # noqa: E402
from railnet import benchmark as K  # noqa: E402
from railnet import variants as VR  # noqa: E402

SCENARIOS = {"moderate (locals every 60 min each way)": 3600.0, "heavy (locals every 30 min each way)": 1800.0}


def main() -> None:
    out = dict(schema="railwayassets.infrastructure-benchmark/1.0.0", disclaimer=VR.load()["disclaimer"], scenarios=list(SCENARIOS), results=[])
    for v in VR.load()["variants"]:
        row = dict(id=v["id"], name=v["name"], notes=v.get("notes", ""))
        row["class"] = v["class"]
        if v.get("scope") == "corridor":
            cor = CN.build()
            for label, dbl in (("baseline corridor", None), (v["name"], "SF")):
                m = K.from_corridor(cor, label, double_from=dbl)
                for gap in (3600.0, 1800.0):
                    r = K.simulate(m, K.corridor_scenario(m, gap_s=gap, trips=6), horizon_s=16 * 3600)
                    out["results"].append(dict(row, **{"id": ("baseline-corridor" if dbl is None else v["id"]), "class": "existing" if dbl is None else v["class"]}, model=label,  line="Brockville - Ottawa", scenario=f"hourly" if gap == 3600 else "every 30 min", geometry="not rebuilt (benchmark structure only)", **r))
            continue
        rn = VR.build(v["id"])
        j, sp, tr = V.joint_audit(rn.net), V.parallel_spacing_audit(rn), V.traversal_audit(rn)
        geom = dict(edges=len(rn.net.edges), switches=len(rn.net.switches), joint_defects=len(j["defects"]), max_gap_m=round(j["max_gap_m"], 4),
                    spacing_error_m=sp["max_error_m"], unreachable=len(tr["unreachable"]))
        m = K.from_railnet(rn, v["name"], v["class"])
        for name, gap in SCENARIOS.items():
            r = K.simulate(m, K.railnet_scenario(m, local_gap_s=gap, local_hours=6))
            out["results"].append(dict(row, model=v["name"], line="Union - Sarnia", scenario=name, geometry=geom, **r))
    path = REPO / "experiments" / "results" / "infrastructure_variants.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    lines = ["# Infrastructure variants: capacity benchmark (phase 5.2)", "", "> " + out["disclaimer"], "",
             "Benchmark: deterministic token-block dispatching on the node/section structure of each built network (`railnet/benchmark.py`);",
             "run times from the fitted section caps; identical timetable, fleet and controller rules for every variant. **Simulated comparison,",
             "not real railway performance; every input is ESTIMATED/ASSUMED.**", "",
             "| variant | class | line | scenario | completed | mean delay (min) | max delay (min) | meet conflicts | gridlock | top hold cause | busiest section (util.) |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in out["results"]:
        top = next(iter(r["hold_s_by_cause"].items()), ("-", 0))
        bs = r["busiest_sections"][0]
        lines.append(f"| {r['id']} | {r['class']} | {r['line']} | {r['scenario']} | {r['completed']}/{r['trains']} | "
                     f"{'-' if r['mean_delay_s'] is None else round(r['mean_delay_s'] / 60, 1)} | {'-' if r['max_delay_s'] is None else round(r['max_delay_s'] / 60, 1)} | "
                     f"{r['meet_conflicts']} | {'YES' if r['deadlock'] else 'no'} | {top[0]} ({round(top[1] / 60)} min) | {bs['section']} ({bs['utilisation']}) |")
    lines += ["", "## Geometry validation of each built variant", "", "| variant | edges | switches | joint defects | max joint gap (m) | spacing error (m) | unreachable pairs |", "|---|---|---|---|---|---|---|"]
    seen = set()
    for r in out["results"]:
        g = r["geometry"]
        if isinstance(g, dict) and r["id"] not in seen:
            seen.add(r["id"])
            lines.append(f"| {r['id']} | {g['edges']} | {g['switches']} | {g['joint_defects']} | {g['max_gap_m']} | {g['spacing_error_m']:.1e} | {g['unreachable']} |")
    (REPO / "experiments" / "results" / "infrastructure_variants.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
