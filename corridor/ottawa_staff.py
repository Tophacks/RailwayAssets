# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Ottawa station staff: tasks generated from a simulator run, a demand profile and a minimum roster.

VIA Rail's real staffing, roles and procedures at Ottawa are BLOCKED. Every role and duration below is ASSUMED: a generic
way to turn the simulated station events into work so the station's staff needs can be compared between timetables.

* ``signaller``     - sets every route at the Ottawa throat (one ``proceed`` in the recorder log = one route set);
                      a continuous post while trains run, with a per-route workload of ``ROUTE_TASK_S``.
* ``platform_aid``  - stands outside the doors at a low-level face while the train's automatic steps are out (founder:
                      the Venture deploys its own steps; usually one aid per car stands outside): ``ALIGHT_S`` after an arrival and
                      ``BOARD_S`` before a departure. The durations are ASSUMED.
* ``dispatcher``    - on the platform for each departure, from ``DISPATCH_BEFORE_S`` before to ``DISPATCH_AFTER_S`` after.
* ``car_cleaner``   - turn servicing of a train that ends its trip at Ottawa: ``CLEAN_CREW`` people for ``CLEAN_S``.
"""
from __future__ import annotations

import math

STATUS = "ASSUMED roles and durations; VIA Rail's real Ottawa staffing and procedures are BLOCKED"

ROLES = {
    "signaller": "sets the routes at the station throat (from a control office)",
    "platform_aid": "stands outside a car's door at a low-level face while the Venture's automatic steps are out; usually one per car (founder)",
    "dispatcher": "checks doors and platform, gives the departure signal",
    "car_cleaner": "turn servicing (cleaning) of a train that ends its trip at Ottawa",
}
ROUTE_TASK_S = 60          # time to set and monitor one route
ALIGHT_S = 600             # platform aid after an arrival
BOARD_S = 900              # platform aid before a departure
DISPATCH_BEFORE_S = 300
DISPATCH_AFTER_S = 60
CLEAN_S = 1200
CLEAN_CREW = 2
SHIFT_S = 8 * 3600
BIN_S = 300                # demand-profile resolution


def _faces(cor):
    cp = cor.cps["OTT"]
    lvl = {}
    for p in cp.platforms:
        for t in p.serves:
            lvl.setdefault(t, []).append((p.id, p.level))
    return lvl


LOCOMOTIVE_SPECS = {"via-rail.siemens-scv42"}   # the SCV42 locomotive carries no passengers


def passenger_cars(doc: dict) -> int:
    """Passenger cars in the run's consist (every car except the locomotive); 5 for the standard Venture set."""
    cars = (doc.get("consist") or {}).get("cars") or []
    return sum(1 for c in cars if c.get("spec") not in LOCOMOTIVE_SPECS) or 1


def tasks(doc: dict, cor) -> list[dict]:
    """Staff tasks for one run document (as written by scripts/run_corridor_sim.py)."""
    faces = _faces(cor)
    ev = doc.get("events", [])
    out = []
    track_of = {}           # train -> Ottawa track (from spawn or arrive)

    def low(track):
        return [pid for pid, lv in faces.get(track, []) if lv != "standard"]

    n_cars = passenger_cars(doc)

    def aids(t0, t1, tr, track, what):
        lo = low(track)
        if not lo:
            return
        for k in range(n_cars):          # founder: usually one aid per car, standing outside its door
            out.append(dict(role="platform_aid", start=t0, end=t1, train=tr, where=f"{lo[0]} / T{track} car {k + 1}", what=what))

    for e in ev:
        if e.get("cp") != "OTT":
            continue
        tr, t = e["train"], e["t"]
        if e["type"] in ("spawn", "arrive"):
            track_of[tr] = e.get("track")
        if e["type"] == "arrive":
            aids(t, t + ALIGHT_S, tr, e.get("track"), "alighting")
        elif e["type"] == "depart":
            trk = track_of.get(tr)
            out.append(dict(role="dispatcher", start=t - DISPATCH_BEFORE_S, end=t + DISPATCH_AFTER_S, train=tr, where=f"T{trk}", what="departure"))
            aids(t - BOARD_S, t, tr, trk, "boarding")
        elif e["type"] == "despawn":
            arr = [x for x in ev if x.get("cp") == "OTT" and x["train"] == tr and x["type"] == "arrive"]
            t0 = arr[-1]["t"] if arr else t
            for k in range(CLEAN_CREW):
                out.append(dict(role="car_cleaner", start=t0, end=t0 + CLEAN_S, train=tr, where=f"T{track_of.get(tr)}", what=f"turn servicing ({k + 1}/{CLEAN_CREW})"))
    for t, kind, route, tr in (doc.get("ottawa") or {}).get("log", []):
        if kind == "proceed":
            out.append(dict(role="signaller", start=t, end=t + ROUTE_TASK_S, train=tr, where=route, what="set route"))
    for x in out:
        x["start"] = max(0.0, float(x["start"]))
        x["end"] = float(x["end"])
    out.sort(key=lambda x: (x["start"], x["role"]))
    return out


def demand(task_list: list[dict], end_s: float) -> dict:
    """People needed per role in each BIN_S bin (max overlap of that role's tasks within the bin)."""
    n = max(1, math.ceil(end_s / BIN_S))
    prof = {r: [0] * n for r in ROLES}
    for r in ROLES:
        ts = [x for x in task_list if x["role"] == r]
        for b in range(n):
            a, z = b * BIN_S, (b + 1) * BIN_S
            pts = sorted({a} | {x["start"] for x in ts if a <= x["start"] < z})
            prof[r][b] = max((sum(1 for x in ts if x["start"] <= p < x["end"]) for p in pts), default=0)
    return {"bin_s": BIN_S, "profile": prof}


def roster(task_list: list[dict], end_s: float) -> dict:
    """Minimum roster: assign each task greedily to the first free person of its role (interval colouring = peak overlap)."""
    people = {}
    for r in ROLES:
        free = []                          # end time of each person's last task
        for x in sorted((x for x in task_list if x["role"] == r), key=lambda x: x["start"]):
            for i, f in enumerate(free):
                if f <= x["start"]:
                    free[i] = x["end"]
                    x["person"] = f"{r}-{i + 1}"
                    break
            else:
                free.append(x["end"])
                x["person"] = f"{r}-{len(free)}"
        busy = sum(x["end"] - x["start"] for x in task_list if x["role"] == r)
        span = [x for x in task_list if x["role"] == r]
        t0 = min((x["start"] for x in span), default=0.0)
        t1 = max((x["end"] for x in span), default=0.0)
        posts = len(free)
        if r == "signaller" and span:      # a continuous post while trains move, not only while setting routes
            posts = max(posts, 1)
            busy_post = t1 - t0
        else:
            busy_post = busy
        people[r] = {"posts": posts, "task_count": len(span), "task_hours": round(busy / 3600, 2),
                     "on_duty_from_s": t0, "on_duty_to_s": t1,
                     "shifts": posts * max(1, math.ceil((t1 - t0) / SHIFT_S)) if span else 0,
                     "utilisation": round(busy / max(1.0, busy_post if r == "signaller" else posts * (t1 - t0)), 3) if span else 0.0}
    return people


def analyse(doc: dict, cor) -> dict:
    tl = tasks(doc, cor)
    end_s = float(doc.get("end_time_s") or max((x["end"] for x in tl), default=0.0))
    ro = roster(tl, end_s)
    return {"status": STATUS, "roles": ROLES,
            "assumptions": {"route_task_s": ROUTE_TASK_S, "alight_s": ALIGHT_S, "board_s": BOARD_S,
                            "dispatch_before_s": DISPATCH_BEFORE_S, "dispatch_after_s": DISPATCH_AFTER_S,
                            "clean_s": CLEAN_S, "clean_crew": CLEAN_CREW, "shift_s": SHIFT_S},
            "tasks": tl, "demand": demand(tl, end_s), "roster": ro}
