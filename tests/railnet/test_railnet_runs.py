# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Automatic train operation over the connected network: schedule fits, the Brockville link, committed regression runs."""
import json
from pathlib import Path

import pytest

from railnet import build as B
from railnet import operation as O

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "railnet/data/runs"
FIT = json.loads((REPO / "railnet/data/section_speeds.json").read_text())


@pytest.fixture(scope="module")
def rn():
    return B.build()


def test_link_and_existing_caps_reproduce_train_52_without_refit(rn):
    # Brockville (new window) -> link (15 mph, forum) -> existing corridor with its own fitted caps. VIA 52: 12:00 -> 12:35.
    r = O.run(rn, ["brockville", "smiths-falls"], record_dt=600)
    assert r["calls"][-1]["run_s"] == pytest.approx(2100, abs=60)
    assert r["refused_routes"] == {} and r["protection"] == []


def test_fitted_caps_match_their_schedules():
    assert FIT["status"] == "estimated" and "NOT a speed limit" in FIT["method"]
    for key, f in FIT["fit"].items():
        if f["cap_kmh"] is not None:
            assert f["simulated_s"] == pytest.approx(f["scheduled_s"], abs=15), key      # run time is not perfectly smooth in the cap (1 s driver steps)
            assert 20 < f["cap_kmh"] <= 160
        assert f["uncapped_simulated_s"] <= f["scheduled_s"] + 6, key


def test_fit_is_reproducible(rn):
    f = FIT["fit"]["union~guildwood"]
    r = O.run(rn, ["union", "guildwood"], record_dt=600)
    assert r["calls"][-1]["run_s"] == pytest.approx(f["simulated_s"], abs=2)


@pytest.mark.parametrize("rid", ["via52-toronto-ottawa", "via85-toronto-sarnia"])
def test_committed_runs_follow_schedule(rid):
    d = json.loads((RUNS / f"{rid}.json").read_text())
    res = d["result"]
    assert res["refused_routes"] == {} and res["protection"] == []
    new_lines = {s for line in B.build(signals=False).data["lines"] for s in [x["id"] for x in line["stations"]]} | {"union"}
    # new lines: caps fitted to this train, so it must follow its schedule; the existing corridor keeps its own caps (fitted to the
    # fastest scheduled train), so trains with more padding there arrive early by design (docs/RAILNET.md section 6)
    diffs = [abs(r["diff_s"]) for r in d["schedule_comparison"] if r["diff_s"] is not None and r["station"] in new_lines]
    assert diffs and max(diffs) <= 60, d["schedule_comparison"]
    for c in res["calls"][1:]:
        assert abs(c["stop_error_m"]) < 3.0


@pytest.mark.parametrize("rid", ["via52-reverse-ottawa-toronto", "via85-reverse-sarnia-toronto", "through-ottawa-sarnia"])
def test_committed_runs_complete_in_both_directions(rid):
    d = json.loads((RUNS / f"{rid}.json").read_text())
    res = d["result"]
    assert res["refused_routes"] == {} and res["protection"] == []
    assert all(c["arr"] is not None for c in res["calls"][1:])
    if rid == "through-ottawa-sarnia":
        assert [c["station"] for c in res["calls"]][4] == "union"
        assert res["path_length_m"] / 1000 == pytest.approx(446 + 290, abs=3)
