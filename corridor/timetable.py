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


def load(doc: dict | str | Path, name: str = "timetable", min_dwell_s: float = 30.0, turn_s: float = 60.0,
         cps: list | None = None) -> Scenario:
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
                              arr_t=arr, dep_t=dep if i else None))
            last = max(last, prev)
        dep0 = clock(stops[0]["dep"]) - t0
        if dep0 < 0:
            raise ValueError(f"train {tr['id']}: departs before time_origin")
        plans.append(TrainPlan(str(tr["id"]), calls, depart_t=dep0, spawn_t=max(0.0, dep0 - 60.0),
                               track0=tracks.get(stops[0]["cp"], 1), facing=+1 if d == "up" else -1))
    desc = doc.get("description") or f"Timetable ({doc['status']}; source: {doc.get('source', 'none given')})"
    return Scenario(name, desc, plans, horizon=last + 3600.0, clock_origin_s=t0)
