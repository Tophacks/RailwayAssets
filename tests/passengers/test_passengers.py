# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Station walking networks and passenger agents (passengers/)."""
import json
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from passengers import sim as S

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "passengers" / "data" / "stations"
INDEX = json.loads((DATA / "index.json").read_text())
IDS = [s["id"] for s in INDEX["stations"]]


def nav(i):
    return json.loads((DATA / f"{i}.nav.json").read_text())


def run(i, **kw):
    n = nav(i)
    sc = S.example_scenario(n, **kw)
    sim = S.Sim(n, sc)
    return n, sc, sim, sim.run()


def test_every_station_with_platform_data_is_covered():
    ids = set(IDS)
    assert len(ids) >= 66                     # 62 GTA stations + generic terminal + 3 corridor stations (integration 2026-12-09)
    for s in S.REPO.glob("specifications/stations/gta.*.json"):
        assert s.stem in ids or s.stem in INDEX["not_covered"]
    assert {"corridor.SF", "corridor.FF", "corridor.OTT", "terminal.generic-union-style"} <= ids


@pytest.mark.parametrize("sid", IDS)
def test_nav_network_is_connected_and_labelled(sid):
    n = nav(sid)
    assert n["schema"] == "railwayassets.station-nav/1.0.0"
    ids = {x["id"] for x in n["nodes"]}
    adj = defaultdict(set)
    for e in n["edges"]:
        assert e["a"] in ids and e["b"] in ids and e["length"] >= 0
        adj[e["a"]].add(e["b"]); adj[e["b"]].add(e["a"])
    seen, todo = {"entrance"}, ["entrance"]
    while todo:
        for m in adj[todo.pop()]:
            if m not in seen:
                seen.add(m); todo.append(m)
    assert seen == ids
    for p in n["platforms"]:
        assert n["access"][p["id"]], p["id"]
        assert p["y_hi"] > p["y_lo"] and p["x1"] > p["x0"]
        for f in p["faces"]:
            assert f["edge_y"] in (p["y_lo"], p["y_hi"]) or abs(f["edge_y"] - p["y_lo"]) < 1e-3 or abs(f["edge_y"] - p["y_hi"]) < 1e-3
    kinds = Counter(d["kind"] for d in n["devices"])
    assert kinds["departure_board"] == 1 and kinds["staff_post"] == 1
    assert kinds["pa_zone"] == len(n["platforms"]) + 1
    assert kinds["platform_display"] >= len(n["platforms"])
    assert all(d["status"] == "assumed" for d in n["devices"])     # nothing claims to be the real equipment
    assert "ASSUMED" in n["not_real"]


def test_rng_is_mulberry32():
    r = S.Rng(1)
    got = [r.next() for _ in range(3)]
    # reference values of mulberry32(1) (the published JS function)
    assert got == pytest.approx([0.6270739405881613, 0.002735721180215478, 0.5274470399599522], abs=0)


def test_deterministic_and_seeded():
    *_, r1 = run("gta.bramalea")
    *_, r2 = run("gta.bramalea")
    assert r1["events"] == r2["events"]
    *_, r3 = run("gta.bramalea", seed=8)
    assert r3["events"] != r1["events"]


@pytest.mark.parametrize("sid", ["gta.brampton", "gta.bloor", "corridor.FF", "corridor.OTT", "terminal.generic-union-style"])
def test_passengers_are_conserved_and_doors_respected(sid):
    n, sc, sim, r = run(sid)
    p = sim.p
    for tr, res in zip(sim.trains, r["trains"]):
        assert res["boarded"] + res["missed"] + res["no_accessible_route"] == tr["board"]
        assert res["alighted"] == tr["alight"]
        boards = [e for e in r["events"] if e["event"] == "board" and e["train"] == tr["id"]]
        for e in boards:
            assert tr["open_s"] <= e["t"] < tr["close_s"]
        per_door = defaultdict(list)
        for e in boards:
            per_door[e["door"]].append(e["t"])
        for ts in per_door.values():
            gaps = [b - a for a, b in zip(ts, ts[1:])]
            assert all(g >= p["pax_s_level"] - 1e-9 for g in gaps)


def test_board_is_read_only_after_the_announcement():
    n, sc, sim, r = run("gta.bloor")
    ann = {t["id"]: t["announce_s"] for t in sim.trains}
    for e in r["events"]:
        if e["event"] == "info" and e["source"] in ("board", "pa", "staff"):
            assert e["t"] >= ann[sim.agents[e["agent"]]["train"]]


def test_track_change_moves_passengers_to_the_new_track():
    n, sc, sim, r = run("corridor.OTT")
    ch = sc["track_changes"][0]
    faces = {f["id"]: f["track"] for p in n["platforms"] for f in p["faces"]}
    b = [e for e in r["events"] if e["event"] == "board" and e["train"] == ch["train"]]
    assert b and all(faces[e["face"]] == ch["track"] for e in b)
    assert any(e["event"] == "track_change" for e in r["events"])
    srcs = Counter(e["source"] for e in r["events"] if e["event"] == "info" and e["t"] >= ch["at_s"])
    assert srcs["pa"] > 0


def test_waiting_spots_are_on_the_platform_behind_the_edge():
    n, sc, sim, r = run("gta.bloor")
    wb = sim.p["wait_back_m"]
    for a in sim.agents:
        if a["kind"] != "board" or a["face"] is None:
            continue
        P = next(p for p in n["platforms"] if any(f["id"] == a["face"] for f in p["faces"]))
        f = next(f for f in P["faces"] if f["id"] == a["face"])
        x, y, z = sim.wait_spot(a, P["id"], f)
        assert P["x0"] <= x <= P["x1"] and P["y_lo"] <= y <= P["y_hi"]
        assert abs(y - f["edge_y"]) >= wb - 1e-9


def test_reduced_mobility_without_elevators_is_reported():
    # Malton: tunnel in the spec without elevators, so only the street-side platform has a step-free route
    n, sc, sim, r = run("gta.malton")
    stuck = [a for a in sim.agents if a["state"] == "no_accessible_route"]
    assert stuck and all(a["rm"] for a in stuck)
    for a in sim.agents:
        if a["rm"] and a["state"] == "boarded":
            assert a["plat"] == max(n["platforms"], key=lambda p: p["y_hi"])["id"]


def test_reduced_mobility_never_uses_stairs():
    n, sc, sim, r = run("gta.bramalea")
    stairs = 0
    orig = sim.go

    n2 = nav("gta.bramalea")
    sim2 = S.Sim(n2, S.example_scenario(n2))
    kinds = []

    def spy(a, dst, state):
        ok = orig.__func__(sim2, a, dst, state)
        if a["rm"]:
            kinds.extend(L[7] for L in a["legs"])
        return ok
    sim2.go = spy
    sim2.run()
    assert kinds and "stairs" not in kinds and "elevator" in kinds


def test_params_are_labelled_and_match_the_corridor_engine():
    from corridor.engine import PARAMS as E
    for k, v in S.PARAMS.items():
        assert v["status"] in ("assumed", "estimated", "numerical") and v["note"]
    for k in ("pax_s_level", "pax_s_step", "door_open_delay_s", "door_close_lead_s"):
        assert S.PARAMS[k]["value"] == E[k]["value"]


def test_door_positions_from_positioning_file():
    pos = json.loads((REPO / "viewer/data/go-transit.mp40-bilevel-10.positioning.json").read_text())
    xs = S.train_doors(pos, 0.0)
    assert len(xs) == 20 and max(xs) < 0 and min(xs) > -pos["length"]
