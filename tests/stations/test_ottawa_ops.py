# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Operations sandbox for the generic Ottawa station (generic ladder, ESTIMATED assumptions, generated arrivals)."""
import pytest

from generators.stations import ottawa_ops as O
from generators.stations import ottawa_layout as L


@pytest.fixture(scope="module")
def reports():
    return {r["scenario"]: r for r in (O.simulate(s) for s in O.scenarios())}


@pytest.fixture(scope="module")
def net():
    return O.build_network()


def test_network_is_consistent_and_ladder_is_west_of_platforms(net):
    n, il, routes, lay = net
    assert n.validate() == []
    assert set(routes) == {1, 2, 3, 4, 5}
    xs = [n.edges[e].alignment.at(n.edges[e].alignment.length).x for e in n.edges if "diag" in e]
    assert max(xs) < -80.0 - 40.0                       # every crossover ends well before the platforms start (x = -80)
    for k, r in routes.items():
        assert r["net_route"].length == pytest.approx(O.TRACK_LEN, abs=3.0)
        assert r["net_route"].at(r["net_route"].length).y == pytest.approx(lay.track_y[k - 1], abs=0.05)   # ends on its own track


def test_interlocking_sees_shared_lead_as_conflict(net):
    _, il, _, _ = net
    assert il.conflicts("R2", "R3")                      # both use the first lead section
    res = il.request("R2")
    assert res.granted and not il.request("R3").granted
    il.release("R2")


def test_baseline_all_trains_served_without_waiting(reports):
    r = reports["baseline"]
    assert r["completed"] == r["trains"] == 5 and not r["stuck_at_horizon"] and r["max_wait_s"] == 0.0
    assert len({x["track"] for x in r["rows"]}) >= 3     # arrivals spread across tracks
    for x in r["rows"]:
        assert x["departed_s"] - x["stopped_s"] >= x["dwell_s"]


def test_physics_stops_land_inside_the_berth_margin(reports):
    margin = L.val(L.load_spec(), "operations", "stop_margin_from_platform_end")
    for r in reports.values():
        for x in r["rows"]:
            assert abs(x["stop_error_m"]) < min(3.0, margin)   # within 3 m of the berth mark (controller error reported, not hidden)


def test_parked_sets_remove_platform_faces(reports):
    r = reports["parked-back-to-back"]
    assert r["completed"] == r["trains"]
    assert {x["track"] for x in r["rows"]}.isdisjoint({3, 5})    # back-to-back stabled sets block T3; set at the east end leaves no room on T5


def test_waiting_outside_when_platforms_full(reports):
    r = reports["platforms-full-wait"]
    assert r["completed"] == 6 and r["max_wait_s"] > 600
    first_five = sorted(r["rows"], key=lambda x: x["granted_s"])[:5]
    assert len({x["track"] for x in first_five}) == 5
    sixth = max(r["rows"], key=lambda x: x["wait_s"])
    assert sixth["granted_s"] >= min(x["departed_s"] for x in first_five)   # only released after a platform track clears


def test_stabled_set_ahead_blocks_departure(reports):
    r = reports["stabled-ahead-blocks"]
    assert r["stuck_at_horizon"] and r["completed"] == 0 and r["still_waiting"] == ["G2"]
    assert any("blocked by a train ahead" in l for l in r["log"])


def test_deterministic():
    sc = O.scenarios()[2]
    assert O.simulate(sc)["rows"] == O.simulate(sc)["rows"]
