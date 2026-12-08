# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Timetable file -> corridor Scenario.

The corridor engine does not own timetables (TransitOps does, see docs/CORRIDOR_INTEGRATION.md). This loader only turns a
timetable that someone supplies into train plans, so a real one can be run as soon as it exists. No timetable ships with
the repository: the VIA timetable for Smiths Falls - Ottawa is BLOCKED (not obtained from a citable source).

Format (``corridor-timetable/0.1``)::

    {"schema": "corridor-timetable/0.1",
     "status": "sourced | estimated | assumed | synthetic-test",  "source": "<sources.json id or note>",
     "time_origin": "04:00",                     # scenario t = 0 (HH:MM or HH:MM:SS, same day)
     "trains": [{"id": "41", "direction": "down",            # up = towards Ottawa, down = towards Smiths Falls
                 "stops": [{"cp": "OTT", "dep": "04:56"},
                           {"cp": "FF", "arr": "05:08", "dep": "05:10", "board": 20},
                           {"cp": "SF", "arr": "05:40"}],
                 "tracks": {"OTT": 1}}]}

Each stop becomes a ``Call``: the train does not leave before ``dep``; ``arr`` is used for punctuality only
(``late_s`` on arrival rows). Optional ``board`` / ``alight`` feed the dwell model. A stop without ``dep`` dwells for
``min_dwell_s`` (default 30 s) or the passenger model, whichever is longer.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .engine import Call, Scenario, TrainPlan

SCHEMA = "corridor-timetable/0.1"
STATUSES = ("sourced", "estimated", "assumed", "synthetic-test")


def clock(v: str) -> float:
    parts = [int(x) for x in v.split(":")]
    if len(parts) == 2:
        parts.append(0)
    h, m, sec = parts
    if not (0 <= h < 48 and 0 <= m < 60 and 0 <= sec < 60):
        raise ValueError(f"bad time {v!r}")
    return h * 3600.0 + m * 60.0 + sec


SECTION_SPEEDS = Path(__file__).resolve().parent / "data" / "section_speeds.json"


def load(doc: dict | str | Path, name: str = "timetable", min_dwell_s: float = 30.0, turn_s: float = 60.0,
         cps: list | None = None, calibrated: bool = True, turn_at: str | None = "OTT", min_turn_s: float = 900.0) -> Scenario:
    """``calibrated``: apply the section speed caps fitted to VIA's schedule (scripts/fit_section_speeds.py), if present.
    ``turn_at``: terminal where an arriving set is reused for a later departure (ASSUMED pairing, see ``pair_turns``)."""
    if not isinstance(doc, dict):
        doc = json.loads(Path(doc).read_text())
    if doc.get("schema") != SCHEMA:
        raise ValueError(f"schema must be {SCHEMA}")
    if doc.get("status") not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}; say where the times come from")
    t0 = clock(doc.get("time_origin", "00:00"))
    plans, last = [], 0.0
    for tr in doc["trains"]:
        stops = tr["stops"]
        if len(stops) < 2:
            raise ValueError(f"train {tr['id']}: needs at least two stops")
        d = tr.get("direction")
        if d not in ("up", "down"):
            raise ValueError(f"train {tr['id']}: direction must be up or down")
        tracks = tr.get("tracks", {})
        calls, prev = [], -math.inf
        for i, st in enumerate(stops):
            if cps is not None and st["cp"] not in cps:
                raise ValueError(f"train {tr['id']}: unknown control point {st['cp']}")
            arr = clock(st["arr"]) - t0 if "arr" in st else None
            dep = clock(st["dep"]) - t0 if "dep" in st else None
            for t in (arr, dep):
                if t is not None:
                    if t < prev:
                        raise ValueError(f"train {tr['id']}: times go backwards at {st['cp']}")
                    prev = t
            if i == 0 and dep is None:
                raise ValueError(f"train {tr['id']}: first stop needs dep")
            dwell = turn_s if i == len(stops) - 1 else (min_dwell_s if dep is None or arr is None else max(0.0, dep - arr))
            calls.append(Call(st["cp"], dwell, track=tracks.get(st["cp"]), board=st.get("board"), alight=st.get("alight"),
                              arr_t=arr, dep_t=dep if i else None, time_estimated=bool(st.get("estimated"))))
            last = max(last, prev)
        dep0 = clock(stops[0]["dep"]) - t0
        if dep0 < 0:
            raise ValueError(f"train {tr['id']}: departs before time_origin")
        plans.append(TrainPlan(str(tr["id"]), calls, depart_t=dep0, spawn_t=max(0.0, dep0 - 60.0),
                               track0=tracks.get(stops[0]["cp"], 1), facing=+1 if d == "up" else -1))
    desc = doc.get("description") or f"Timetable ({doc['status']}; source: {doc.get('source', 'none given')})"
    turns = []
    if turn_at:
        plans, turns = pair_turns(plans, turn_at, min_turn_s)
    params = {}
    if calibrated and SECTION_SPEEDS.exists():
        params["section_kmh"] = json.loads(SECTION_SPEEDS.read_text())["section_kmh"]
    sc = Scenario(name, desc, plans, horizon=last + 3600.0, clock_origin_s=t0, params=params)
    sc.turns = turns
    return sc


def pair_turns(plans: list, cp: str, min_turn_s: float):
    """Reuse sets at a terminal. ASSUMED rule (VIA's real set rotations are not published in GTFS): each departure takes
    the set that arrived EARLIEST among those that arrived at least ``min_turn_s`` before it (first in, first out).
    Departures with no such set start from a staged set; arrivals not reused leave the model after their dwell."""
    arrivals = sorted([p for p in plans if p.calls[-1].cp == cp], key=lambda p: p.calls[-1].arr_t if p.calls[-1].arr_t is not None else math.inf)
    departures = sorted([p for p in plans if p.calls[0].cp == cp], key=lambda p: p.depart_t)
    used, merged, turns = set(), {}, []
    for d in departures:
        for a in arrivals:
            at = a.calls[-1].arr_t
            if id(a) in used or at is None or at + min_turn_s > d.depart_t:
                continue
            used.add(id(a))
            last = a.calls[-1]
            turn = Call(cp, min_turn_s, track=last.track or (d.track0 if d.track0 != 1 else None), board=last.board, alight=last.alight,
                        arr_t=last.arr_t, dep_t=d.depart_t, time_estimated=last.time_estimated)
            merged[id(a)] = TrainPlan(f"{a.id}/{d.id}", a.calls[:-1] + [turn] + d.calls[1:], depart_t=a.depart_t,
                                      spawn_t=a.spawn_t, track0=a.track0, facing=a.facing)
            merged[id(d)] = None
            turns.append({"arrival": a.id, "departure": d.id, "turn_s": d.depart_t - at})
            break
    out = [merged.get(id(p), p) for p in plans]
    return [p for p in out if p is not None], turns
