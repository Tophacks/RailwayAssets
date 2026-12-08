# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generated corridor scenarios. They are NOT a timetable (the real VIA timetable is BLOCKED); departure times, dwell and
turn-around times are scenario parameters that exist to exercise meets, platform allocation and fleet staging."""
from __future__ import annotations

from .engine import Call, Scenario, TrainPlan


def up(i, t, dwell_ff=120.0, turn=600.0, back=True):
    calls = [Call("SF"), Call("FF", dwell_ff), Call("OTT", turn)]
    if back:
        calls += [Call("FF", dwell_ff), Call("SF", turn)]
    return TrainPlan(f"U{i}", calls, depart_t=t, spawn_t=max(0.0, t - 60.0))


def down(i, t, dwell_ff=120.0, turn=600.0, back=True):
    calls = [Call("OTT"), Call("FF", dwell_ff), Call("SF", turn)]
    if back:
        calls += [Call("FF", dwell_ff), Call("OTT", turn)]
    return TrainPlan(f"D{i}", calls, depart_t=t, spawn_t=max(0.0, t - 60.0), track0=1, facing=-1)


def all_scenarios() -> list[Scenario]:
    H = 4 * 3600.0
    return [
        Scenario("ff-ott", "Short test run: one set Fallowfield to Ottawa (no reversal).",
                 [TrainPlan("U1", [Call("FF"), Call("OTT", 60.0)], depart_t=0.0)], horizon=2400.0),
        Scenario("single-train", "One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.", [up(1, 0.0)], horizon=H),
        Scenario("meet", "Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.",
                 [up(1, 0.0, back=False), down(1, 0.0, back=False)], horizon=H),
        Scenario("service-4", "Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.",
                 [up(1, 0.0, back=False), down(1, 0.0, back=False), up(2, 2400.0, back=False), down(2, 2700.0, back=False)], horizon=H),
        Scenario("ottawa-staging", "Ottawa yard tracks 6-8 and platform tracks 1-3 hold stabled sets; two arrivals must take the free platform tracks (fleet staging).",
                 [TrainPlan(f"S{k}", [Call("OTT", math.inf)], track0=k, facing=+1, despawn_at_end=False) for k in (1, 2, 3, 6, 7, 8)]
                 + [up(1, 0.0, back=False), up(2, 900.0, back=False)], horizon=H),
        Scenario("follow", "Three sets Smiths Falls to Ottawa five minutes apart: exercises the intermediate block signals (following moves).",
                 [up(k, 300.0 * (k - 1), back=False) for k in (1, 2, 3)], horizon=H),
        Scenario("boarding", "Two sets arrive at Ottawa with 250 passengers each (ASSUMED counts): one on the level-boarding platform (track 1), "
                 "one at a low-level island (track 3). Dwell comes from the passenger model, not a fixed time.",
                 [TrainPlan("U1", [Call("SF"), Call("FF", 30.0, board=40, alight=10), Call("OTT", 60.0, track=1, alight=250)], depart_t=0.0),
                  TrainPlan("U2", [Call("SF"), Call("FF", 30.0, board=40, alight=10), Call("OTT", 60.0, track=3, alight=250)], depart_t=600.0)],
                 horizon=H),
        Scenario("ottawa-double-berth", "All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.",
                 [TrainPlan(f"S{k}", [Call("OTT", math.inf)], track0=k, facing=+1, despawn_at_end=False) for k in (1, 2, 3, 4, 5)]
                 + [up(1, 0.0, back=True)], horizon=H),
    ]


import math  # noqa: E402  (used in scenario construction above)
from pathlib import Path  # noqa: E402

TIMETABLES = Path(__file__).resolve().parent / "data" / "timetables"


def timetable_scenarios() -> list[Scenario]:
    """One scenario per committed timetable file (VIA GTFS-derived, see scripts/gtfs_to_corridor_timetable.py)."""
    from . import timetable
    out = []
    for f in sorted(TIMETABLES.glob("*.json")):
        out.append(timetable.load(f, name=f.stem.replace("_", "-")))
    return out
