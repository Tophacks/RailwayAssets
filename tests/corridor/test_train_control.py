# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Train control: lineside signal aspects, driver reaction, protection check, rail condition, meet priority (software only;
generic rules, not VIA or CN practice)."""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "src")]
# Only tests that build station geometry need Blender. A module-level importorskip used to skip the whole file
# (integration 2026-12-09), so the corridor simulation never ran in plain Python or CI.
try:
    import bpy  # noqa: F401
    HAVE_BPY = True
except ImportError:
    HAVE_BPY = False
needs_bpy = pytest.mark.skipif(not HAVE_BPY, reason="needs Blender (bpy): station geometry")
from corridor import engine, network, scenarios  # noqa: E402


def scenario(name):
    return next(s for s in scenarios.all_scenarios() if s.name == name)


def run(name, **params):
    e = engine.Engine(scenario(name), cor=network.build(), params=params)
    return e, e.run()


@pytest.fixture(scope="module")
def follow():
    return run("follow")


def test_new_parameters_are_labelled():
    for k in ("signal_mode", "signals_ahead", "approach_kmh", "protection", "protection_margin_kmh", "meet_priority",
              "meet_priority_margin_s", "rail_condition"):
        assert engine.PARAMS[k]["status"] == "assumed" and engine.PARAMS[k]["note"]
    assert engine.PARAMS["signal_mode"]["value"] == "lineside"


def test_following_trains_read_restrictive_aspects_and_stay_apart(follow):
    e, r = follow
    assert r["completed"] and r["overlaps"] == 0 and r["signal_mode"] == "lineside"
    lead, *rest = r["trains"]
    assert r["aspects_seen"][lead].get("CLEAR", 0) > 10                     # the first train has a clear road
    seen = {k for t in rest for k in r["aspects_seen"][t]}
    assert seen & {"APPROACH", "ADVANCE_APPROACH"}                          # followers catch up with it and get cautions
    assert any(ev["type"] == "signal" for ev in r["events"])


def test_driver_obeys_limits_so_protection_never_intervenes(follow):
    _, r = follow
    assert r["protection"] == []


def test_protection_intervenes_when_limits_are_tightened_below_the_driver():
    _, r = run("ff-ott", protection_margin_kmh=-15.0)
    assert r["protection"] and all(p["kind"] in ("overspeed", "passed a stop signal") for p in r["protection"])
    assert any(ev["type"] == "protection" for ev in r["events"])


def test_cab_mode_still_available():
    _, r = run("ff-ott", signal_mode="cab")
    assert r["completed"] and r["overlaps"] == 0 and r["signal_mode"] == "cab"
    assert not any(r["aspects_seen"].values())


def test_poor_rail_condition_runs_slower():
    _, dry = run("ff-ott")
    _, wet = run("ff-ott", rail_condition="leaves")
    assert dry["completed"] and wet["completed"] and wet["overlaps"] == 0
    assert wet["end_time_s"] > dry["end_time_s"]


def test_late_first_meet_priority_completes_without_conflict():
    _, r = run("meet", meet_priority="late_first")
    assert r["completed"] and r["overlaps"] == 0
