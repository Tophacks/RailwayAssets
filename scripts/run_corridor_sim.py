# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Run a corridor scenario and write the recorded run + geometry for the browser demo.

usage: .venv/bin/python scripts/run_corridor_sim.py [scenario ...]     (default: meet service-4)
Outputs: corridor_demo/data/geometry.json, corridor_demo/data/run-<scenario>.json, experiments/results/corridor_sim.md
No Blender needed except for geometry export (station plans use the pure-Python kit planners).
"""
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

import bpy  # noqa: E402,F401  (station planners import the Blender-based kit)
from corridor import engine, export, network, ottawa_signalling, ottawa_staff, scenarios  # noqa: E402


def main(names):
    cor = network.build()
    DATA = REPO / "corridor_demo" / "data"
    export.write(DATA / "geometry.json", export.geometry(cor))
    lines = ["# Corridor simulation results (software-simulated; not validated against real operations)", ""]
    index = {}
    for sc in scenarios.all_scenarios() + scenarios.timetable_scenarios():
        if names and sc.name not in names:
            continue
        t = time.time()
        e = engine.Engine(sc, cor=network.build())
        rec_ott = ottawa_signalling.OttawaRecorder(e.cor) if "OTT" in e.cor.cps else None
        if rec_ott:
            e.observers.append(rec_ott)
        rec = 6.0 if sc.horizon > 8 * 3600 else 2.0          # long (whole-day) runs: coarser samples
        r = e.run(rec_dt=rec)
        doc = export.pack_run(r, e.samples, rec)
        if rec_ott:
            doc["ottawa"] = rec_ott.result()
            st = ottawa_staff.analyse(doc, e.cor)
            doc["ottawa_staff"] = {k: st[k] for k in ("status", "roles", "assumptions", "tasks", "roster")}
        p = export.write(DATA / f"run-{sc.name}.json", doc)
        index[sc.name] = {"file": f"run-{sc.name}.json", "description": sc.description, "end_time_s": r["end_time_s"], "trains": r["trains"],
                           "clock_origin_s": sc.clock_origin_s,
                           "schedule": [{"train": x["train"], "cp": x["cp"], "sched": round(x["t"] - x["late_s"], 1), "sim": round(x["t"], 1),
                                         "late": x["late_s"], "est": x.get("time_estimated", False)} for x in r["rows"] if x["kind"] == "arrival" and x.get("late_s") is not None]}
        arr = [x for x in r["rows"] if x["kind"] == "arrival"]
        lines += [f"## {sc.name}", sc.description, "",
                  f"* completed: {r['completed']}; end {r['end_time_s']:.0f} s; edge overlaps (must be 0): {r['overlaps']}; max stop error {r['max_stop_error_m']} m; total departure delay {r['total_delay_s']} s; wall {time.time() - t:.0f} s",
                  "", "| train | arrival | CP | track | t [s] | stop err [m] |", "|---|---|---|---|---|---|"]
        lines += [f"| {x['train']} | arrive | {x['cp']} | {x['track']} | {x['t']:.0f} | {x['stop_error_m']:+.2f} |" for x in arr]
        lines.append("")
        print(f"[run] {sc.name}: {p.stat().st_size / 1e6:.2f} MB, overlaps={r['overlaps']}, completed={r['completed']}", flush=True)
    idx = DATA / "runs.json"
    old = json.loads(idx.read_text()) if idx.exists() else {}
    old.update(index)
    idx.write_text(json.dumps(old, indent=1))
    out = REPO / "experiments" / "results" / "corridor_sim.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    # keep the sections of scenarios not re-run this time
    import re
    new = "\n".join(lines) + "\n"
    if out.exists():
        old_secs = dict(re.findall(r"(?ms)^## (\S+)\n(.*?)(?=^## |\Z)", out.read_text()))
        new_secs = dict(re.findall(r"(?ms)^## (\S+)\n(.*?)(?=^## |\Z)", new))
        head = new.split("\n## ", 1)[0].rstrip("\n") + "\n\n"
        merged = {**old_secs, **new_secs}
        new = head + "".join(f"## {k}\n{v}" for k, v in merged.items())
    out.write_text(new)


if __name__ == "__main__":
    main(sys.argv[1:] or ["meet", "service-4"])
