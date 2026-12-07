# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Functional model of the generic Ottawa station: circulation graph, boarding geometry, berths."""
import json
import math
from pathlib import Path

import pytest

from generators.stations import ottawa_function as F
from generators.stations import ottawa_layout as L

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rep():
    return F.report()


def test_graph_is_connected_and_edges_are_consistent(rep):
    g = rep["graph"]
    for e in g["edges"]:
        assert e["a"] in g["nodes"] and e["b"] in g["nodes"] and e["length"] > 0 and e["time"] > 0
    for pid in ("S1", "I1", "I2", "I3"):
        assert F.shortest(g, "entrance", f"stair_{pid}") is not None


def test_ramp_edge_length_and_gradient_from_layout(rep):
    lay = L.layout()
    ramp = [e for e in rep["graph"]["edges"] if e["kind"] == "ramp"][0]
    assert ramp["length"] == pytest.approx(lay.ramp["path_length"], abs=1e-3)
    assert (lay.ramp["z_top"] - lay.ramp["z_bottom"]) / ramp["length"] == pytest.approx(lay.ramp["gradient"], rel=1e-3)


def test_step_free_routes_use_ramp_and_elevators_only(rep):
    for pid, r in rep["routes_from_entrance"].items():
        if r["accessible"]:
            assert not r["accessible"]["stairs"] and r["accessible"]["accessible"]
            assert r["accessible"]["time"] >= r["any"]["time"] - 1e-9
    # elevators exist only on islands serving tracks 3/4 (sourced); the side platform has no step-free route in this model
    assert rep["routes_from_entrance"]["S1"]["accessible"] is None
    assert all(rep["routes_from_entrance"][p]["accessible"] for p in ("I1", "I2", "I3"))


def test_dijkstra_matches_hand_sum_on_a_known_route(rep):
    g = rep["graph"]
    r = F.shortest(g, "entrance", "stair_S1")
    ed = {(e["a"], e["b"]): e for e in g["edges"]}
    assert r["path"] == ["entrance", "ramp_top", "walkway_start", "walk_S1", "stair_S1"]
    assert r["time"] == pytest.approx(sum(ed[(a, b)]["time"] for a, b in zip(r["path"], r["path"][1:])), abs=0.1)


def test_boarding_step_and_gap_match_sourced_vehicle_values(rep):
    fh, w = 1.296, 3.201                                   # Venture coach floor height and width (sourced)
    spec = L.load_spec()
    edge = L.val(spec, "platforms", "edge_offset_from_track_centre")
    for b in rep["boarding"]:
        assert b["step_up"] == pytest.approx(fh - b["top"], abs=1e-3)
        assert b["gap_tangent"] == pytest.approx(edge - w / 2, abs=1e-3)
        assert b["gap_to_body_R300_inside"] >= 0.05 - 1e-9       # same clearance margin as the layout test
    std = [b for b in rep["boarding"] if b["level"] == "standard"][0]
    low = [b for b in rep["boarding"] if b["level"] == "low"][0]
    assert std["step_up"] < low["step_up"]


def test_berths_fit_and_are_inside_platforms(rep):
    for b in rep["berths"]:
        assert b["fits"] and b["spare"] >= 0
        assert b["tail_x_arriving_plus_x"] >= -b["platform_length"] / 2 and b["head_stop_x_arriving_plus_x"] <= b["platform_length"] / 2
        assert b["consist_length"] == pytest.approx(21.793 + 5 * 25.908, abs=0.05)   # spec rounds 151.333 to 151.3
    assert {(b["platform"], b["track"]) for b in rep["berths"]} == {("S1", 1), ("I1", 2), ("I1", 3), ("I2", 3), ("I2", 4), ("I3", 4), ("I3", 5)}


def test_functional_json_is_current_and_status_not_validated():
    p = REPO / "assets" / "stations" / L.load_spec()["id"] / "functional.json"
    if not p.exists():
        pytest.skip("run scripts/build_station_function.py")
    saved = json.loads(p.read_text())
    assert saved["status"] == "GENERATED"
    assert saved["routes_from_entrance"]["I1"]["any"]["time"] == pytest.approx(F.report()["routes_from_entrance"]["I1"]["any"]["time"])
