# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Fit a speed cap per stretch between stations so that the simulated stop-to-stop time equals the SHORTEST scheduled
time for that stretch in the committed VIA timetables (corridor/data/timetables/*.json).

usage: .venv/bin/python scripts/fit_section_speeds.py      -> corridor/data/section_speeds.json
ESTIMATED: the caps absorb schedule padding (recovery time) and every unmodelled restriction; they are not speed limits.
Only stops with timetabled times are used (Smiths Falls times flagged "estimated" are skipped).
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

import bpy  # noqa: E402,F401
from corridor import engine as E, network as N, timetable as T  # noqa: E402

OUT = REPO / "corridor/data/section_speeds.json"


def shortest_scheduled(files):
    best = {}
    for f in files:
        doc = json.loads(f.read_text())
        for tr in doc["trains"]:
            st = tr["stops"]
            for a, b in zip(st[:-1], st[1:]):
                if a.get("estimated") or b.get("estimated") or "dep" not in a or "arr" not in b:
                    continue
                order = ["BRK", "SF", "FF", "OTT"]
                ia, ib = order.index(a["cp"]), order.index(b["cp"])
                if abs(ia - ib) != 1:                      # only neighbouring stations: a train running through a stop spans two stretches
                    continue
                key = "-".join(sorted((a["cp"], b["cp"]), key=order.index))
                t = T.clock(b["arr"]) - T.clock(a["dep"])
                if key not in best or t < best[key]["s"]:
                    best[key] = {"s": t, "train": tr["id"], "from": a["cp"], "to": b["cp"], "date": doc["service_date"]}
    return best


def sim_time(cor, a, b, caps):
    sc = E.Scenario("fit", "fit", [E.TrainPlan("X", [E.Call(a), E.Call(b, 30.0)], depart_t=0.0, track0=1,
                                               facing=+1 if cor.order.index(b) > cor.order.index(a) else -1)], horizon=4 * 3600.0)
    e = E.Engine(sc, cor=cor, params={"section_kmh": caps})
    r = e.run(rec_dt=60.0)
    dep = next(x["t"] for x in r["rows"] if x["kind"] == "departure")
    arr = next(x["t"] for x in r["rows"] if x["kind"] == "arrival" and x["cp"] == b)
    return arr - dep


def main():
    files = sorted((REPO / "corridor/data/timetables").glob("*.json"))
    best = shortest_scheduled(files)
    caps, out = {}, {}
    for key, b in best.items():
        free = sim_time(N.build(), b["from"], b["to"], {})
        lo, hi = 20.0, E.PARAMS["line_speed_kmh"]["value"]
        if free >= b["s"]:
            v, t = None, free                                  # model already as slow as the schedule: no cap
        else:
            for _ in range(14):
                mid = (lo + hi) / 2
                t = sim_time(N.build(), b["from"], b["to"], {key: mid})
                lo, hi = (mid, hi) if t > b["s"] else (lo, mid)
            mid = round((lo + hi) / 2, 1)
            cands = [round(mid + 0.1 * k, 1) for k in range(-5, 6)]            # time is not perfectly monotonic: pick the closest
            v, t = min(((c, sim_time(N.build(), b["from"], b["to"], {key: c})) for c in cands), key=lambda x: abs(x[1] - b["s"]))
            caps[key] = v
        out[key] = {"cap_kmh": v, "scheduled_s": b["s"], "simulated_s": round(t, 1), "uncapped_simulated_s": round(free, 1),
                    "from_train": b["train"], "direction": f'{b["from"]}->{b["to"]}', "service_date": b["date"]}
        print(key, out[key], flush=True)
    doc = {"status": "estimated", "source": "via-rail-gtfs-2026-11",
           "method": "Cap per stretch fitted by bisection so a single simulated Venture set, stop to stop, matches the shortest "
                     "scheduled time for that stretch over the committed timetable days. Includes schedule padding and all "
                     "unmodelled restrictions; NOT a speed limit.",
           "timetables": [f.name for f in files], "section_kmh": caps, "fit": out}
    OUT.write_text(json.dumps(doc, indent=1) + "\n")
    print(OUT)


if __name__ == "__main__":
    main()
