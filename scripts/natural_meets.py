# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Where would opposing timetable trains cross if neither had to wait?

Each train of a timetable scenario is simulated ALONE on the network (no other trains, no turns), so it keeps
its scheduled stop times. Pairs of opposing trains are then intersected where both are moving.
The result says where the schedule "wants" the meets to happen; compare it with the passing places.

Two speed assumptions bound the answer:
  fitted - the section speed caps fitted to the schedule (corridor/data/section_speeds.json), so the padding is spread out
  fast   - no caps: the train runs at line speed and waits at its next stop for the scheduled departure

Usage: python scripts/natural_meets.py via-2026-12-09 [via-2026-12-12 ...]
Output is ESTIMATED (model speeds; real speed restrictions are BLOCKED).
"""
from __future__ import annotations

import copy
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from corridor import engine, export, network, scenarios  # noqa: E402

REC_DT = 6.0


def _scenario(name):
    return next(s for s in scenarios.timetable_scenarios() if s.name == name)


def _solo(args):
    name, i, mode = args
    sc = _scenario(name)
    plan = sc.trains[i]
    one = copy.copy(sc)
    one.trains, one.turns = [plan], []
    e = engine.Engine(one, cor=network.build(), params={"section_kmh": {}} if mode == "fast" else None)
    r = e.run(rec_dt=REC_DT)
    tr = export.pack_run(r, e.samples, REC_DT)["trains"][plan.id]
    return plan.id, r["completed"], np.array(tr["t"]), np.array(tr["ch"])


def passing_places(cor):
    return {cp.id: cp.s0 + cp.length / 2 for cp in cor.cps.values() if cp.kind != "block" and len(cp.lateral) > 1}


def crossings(paths):
    out = []
    ids = list(paths)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ta, ca = paths[a]
            tb, cb = paths[b]
            t0, t1 = max(ta[0], tb[0]), min(ta[-1], tb[-1])
            if t1 <= t0:
                continue
            tt = np.arange(t0, t1, REC_DT)
            xa, xb = np.interp(tt, ta, ca), np.interp(tt, tb, cb)
            for k in np.where(np.diff(np.sign(xa - xb)) != 0)[0]:
                if np.sign(xa[k + 1] - xa[k]) * np.sign(xb[k + 1] - xb[k]) < 0:      # opposing and both moving
                    out.append((a, b, float(tt[k]), float((xa[k] + xb[k]) / 2)))
    return out


def main(names):
    cor = network.build()
    pp = passing_places(cor)
    sf = cor.cps["SF"].s0 + cor.cps["SF"].length / 2
    for name in names:
        n = len(_scenario(name).trains)
        for mode in ("fitted", "fast"):
            with ProcessPoolExecutor() as ex:
                res = list(ex.map(_solo, [(name, i, mode) for i in range(n)]))
            assert all(ok for _, ok, _, _ in res), "a solo run did not complete"
            print(f"{name} [{mode}]")
            for a, b, _, x in crossings({tid: (t, c) for tid, _, t, c in res}):
                near = min(pp, key=lambda k: abs(pp[k] - x))
                print(f"  {a:>8} x {b:<8} {(x - sf) / 1000:6.1f} km from Smiths Falls; nearest passing place {near} "
                      f"({abs(pp[near] - x) / 1000:.1f} km)")


if __name__ == "__main__":
    main(sys.argv[1:] or ["via-2026-12-09"])
