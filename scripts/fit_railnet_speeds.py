# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Fit ESTIMATED section speed caps for the new lines so a single simulated Venture set, stop to stop, matches the
reference schedules in railnet/data/lines.json (VIA train 52, 2026; VIA train 85, 2007). Same method as the corridor's
caps (corridor/data/section_speeds.json): bisection on one cap per stretch. The caps absorb schedule padding, unknown
curves, grades and restrictions; they are NOT speed limits. Ottawa - Brockville keeps the corridor's own caps.

usage: python scripts/fit_railnet_speeds.py
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from railnet import build as B, operation as O  # noqa: E402


def hm(s):
    h, m = s.split(":")
    return int(h) * 3600 + int(m) * 60


def legs(rn, train):
    calls = train["calls"]
    out = []
    for (a, arr_a, dep_a), (b, arr_b, dep_b) in zip(calls, calls[1:]):
        if a not in rn.stations or b not in rn.stations:
            continue                     # Ottawa - Brockville: the corridor's caps
        t_dep = hm(dep_a)
        t_arr = hm(arr_b) if arr_b else hm(dep_b) - 60          # 2007 timetable: departure only; 1 min dwell ASSUMED
        out.append(dict(a=a, b=b, scheduled_s=t_arr - t_dep, from_train=train["id"],
                        dwell_assumed=arr_b is None))
    return out


def main():
    rn = B.build()
    ranges = []
    report = {}
    for train in rn.data["reference_trains"]:
        for lg in legs(rn, train):
            xa, xb = rn.stations[lg["a"]]["x"], rn.stations[lg["b"]]["x"]
            key = f"{lg['a']}~{lg['b']}"
            rng = dict(key=key, x0=min(xa, xb), x1=max(xa, xb))

            def t_run(cap):
                r = O.run(rn, [lg["a"], lg["b"]], caps=[dict(rng, cap_kmh=cap)] if cap else [], record_dt=600)
                return r["calls"][-1]["run_s"]
            t_free = t_run(None)
            T = lg["scheduled_s"]
            if t_free >= T:
                cap, t_fit, note = None, t_free, "schedule is not slower than the uncapped model: no cap"
            else:
                lo, hi = 20.0, 160.0
                for _ in range(12):
                    mid = 0.5 * (lo + hi)
                    tm = t_run(mid)
                    if abs(tm - T) <= 3.0:
                        lo = hi = mid
                        break
                    if tm > T:
                        lo = mid
                    else:
                        hi = mid
                cap = round(0.5 * (lo + hi), 1)
                t_fit, note = t_run(cap), ""
            ranges.append(dict(rng, cap_kmh=cap))
            report[key] = dict(cap_kmh=cap, scheduled_s=T, simulated_s=t_fit, uncapped_simulated_s=t_free,
                               from_train=lg["from_train"], dwell_assumed=lg["dwell_assumed"], note=note)
            print(key, report[key], flush=True)
    doc = {
        "status": "estimated",
        "sources": ["via-express-bulletin-2026", "via-timetable-2007-toronto-sarnia"],
        "method": "Cap per stretch between reference-train stops, fitted by bisection so one simulated Venture set (railnet.operation.run, "
                  "corridor driver parameters) matches the scheduled stop-to-stop time. Includes schedule padding and every "
                  "unmodelled restriction (curves, grades, slow orders); NOT a speed limit. Toronto - Sarnia uses a 2007 timetable.",
        "axis": "railnet absolute axis chainage x (m); Ottawa - Brockville uses corridor/data/section_speeds.json unchanged",
        "ranges": ranges,
        "fit": report,
    }
    (REPO / "railnet/data/section_speeds.json").write_text(json.dumps(doc, indent=1) + "\n")


if __name__ == "__main__":
    main()
