# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Network, engine and export tests for the Smiths Falls - Ottawa corridor (software simulation only)."""
import json
import math
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "src")]
bpy = pytest.importorskip("bpy")
from corridor import engine, export, network, scenarios  # noqa: E402


@pytest.fixture(scope="module")
def cor():
    return network.build()


@pytest.fixture(scope="module")
def short_run():
    sc = next(s for s in scenarios.all_scenarios() if s.name == "ff-ott")
    e = engine.Engine(sc, cor=network.build())
    r = e.run(rec_dt=2.0)
    return e, r


def test_network_is_valid_and_connected(cor):
    assert cor.net.validate() == []
    assert set(cor.order) == {"SF", "L1", "L2", "FF", "OTT"}
    assert len(cor.net.edges) > 40


def test_cp_order_and_spacing(cor):
    s0 = [cor.cps[k].s0 for k in cor.order]
    assert s0 == sorted(s0) and cor.cps["SF"].s0 < 100
    assert 50000 <= cor.cps["FF"].s0 <= 50100 and cor.cps["OTT"].s0 > 64000


def test_ottawa_uses_500m_provisional_platforms(cor):
    g = export.geometry(cor)
    assert "rev2" in g["cps"]["OTT"]["station"]["asset"]


def test_short_run_completes_without_overlap(short_run):
    _, r = short_run
    assert r["completed"] is True
    assert r["overlaps"] == 0
    assert r["max_stop_error_m"] <= 3.0
    kinds = {x["kind"] for x in r["rows"]}
    assert "arrival" in kinds


def test_train_stops_at_ottawa(short_run):
    _, r = short_run
    arr = [x for x in r["rows"] if x["kind"] == "arrival" and x["cp"] == "OTT"]
    assert arr and arr[0]["t"] > 300


def test_export_schema_and_poses(short_run, cor):
    e, r = short_run
    g = export.geometry(cor)
    assert g["schema"].startswith("railwayassets.corridor-geometry/")
    assert g["edges"] and all(len(v["pts"]) % 2 == 0 for v in g["edges"].values())
    doc = export.pack_run(r, e.samples, 2.0)
    assert doc["schema"].startswith("railwayassets.corridor-run/")
    t = doc["trains"]["U1"]
    n = len(t["t"])
    assert n > 10 and len(t["cars"]) == n and len(t["cars"][0]) == 3 * len(doc["consist"]["cars"])
    assert all(math.isfinite(x) for x in t["cars"][n // 2])
    assert doc["metrics"]["overlaps"] == 0


def test_double_berthing_at_ottawa_when_all_tracks_are_occupied():
    """Five stabled sets fill every Ottawa track; the arrival must stand in the near half behind one of them, without overlap."""
    import math
    stab = [engine.TrainPlan(f"S{k}", [engine.Call("OTT", math.inf)], track0=k, facing=+1, despawn_at_end=False) for k in (1, 2, 3, 4, 5)]
    arr = engine.TrainPlan("U1", [engine.Call("FF"), engine.Call("OTT", 60.0)], depart_t=0.0)
    sc = engine.Scenario("t-double", "test", stab + [arr], horizon=2400.0)
    e = engine.Engine(sc, cor=network.build())
    r = e.run(rec_dt=2.0)
    assert r["overlaps"] == 0 and r["max_stop_error_m"] <= 3.0
    a = [x for x in r["rows"] if x["kind"] == "arrival" and x["train"] == "U1" and x["cp"] == "OTT"]
    assert a, "arrival must double-berth rather than wait forever"
    doc = export.pack_run(r, e.samples, 2.0)
    ch = lambda tid: doc["trains"][tid]["ch"][-1]
    stabled = [tid for tid in doc["trains"] if tid.startswith("S") and abs(ch(tid) - ch("U1")) < 400]
    assert stabled, "U1 must stand within one platform length of a stabled set"
    gap = min(abs(ch(tid) - ch("U1")) for tid in stabled)
    assert gap > 151.0, "sets must not overlap on the shared track"
