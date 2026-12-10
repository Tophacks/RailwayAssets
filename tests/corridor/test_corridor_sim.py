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
# Only tests that build station geometry need Blender. A module-level importorskip used to skip the whole file
# (integration 2026-12-09), so the corridor simulation never ran in plain Python or CI.
try:
    import bpy  # noqa: F401
    HAVE_BPY = True
except ImportError:
    HAVE_BPY = False
needs_bpy = pytest.mark.skipif(not HAVE_BPY, reason="needs Blender (bpy): station geometry")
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
    assert [c for c in cor.order if cor.cps[c].kind != "block"] == ["BRK", "L0", "SF", "L1", "L2", "FF", "OTT"]
    assert sum(cor.cps[c].kind == "block" for c in cor.order) >= 20
    assert len(cor.net.edges) > 40


def test_cp_order_and_spacing(cor):
    s0 = [cor.cps[k].s0 for k in cor.order]
    assert all(cor.cps[a].s0 + cor.cps[a].length < cor.cps[b].s0 for a, b in zip(cor.order[:-1], cor.order[1:]))
    off = cor.doc["source"]["smiths_falls_ottawa_offset_m"]                 # Brockville - Ottawa line; Smiths Falls ~44.9 km
    assert s0 == sorted(s0) and cor.cps["BRK"].s0 < 2500 and 44000 < cor.cps["SF"].s0 < 45500
    assert 49999 <= cor.cps["FF"].s0 - off <= 50100 and cor.cps["OTT"].s0 - off > 64000


def test_original_smiths_falls_line_still_builds():
    c = network.build(line="smiths-falls-ottawa")
    assert c.net.validate() == []
    assert [k for k in c.order if c.cps[k].kind != "block"] == ["SF", "L1", "L2", "FF", "OTT"]
    assert c.cps["SF"].s0 < 100 and 50000 <= c.cps["FF"].s0 <= 50100


def test_smiths_falls_is_a_through_station_with_a_passing_track(cor):
    sf = cor.cps["SF"]
    assert sf.kind == "station" and len(sf.lateral) == 2 and sf.ref is not None
    assert all((t, d) in sf.hold for t in (1, 2) for d in (1, -1))
    assert [p.serves for p in sf.platforms] == [[1], [2]]                     # P2 ASSUMED so stopping trains can cross
    pts = {}
    for eid, e in cor.net.edges.items():
        if eid.startswith("SF."):
            for node, s_ in ((e.start_node, 0.0), (e.end_node, e.alignment.length)):
                p = e.alignment.at(s_)
                pts.setdefault(node, []).append((p.x, p.y))
    assert max(math.hypot(a[0] - b[0], a[1] - b[1]) for v in pts.values() for a in v for b in v) < 0.03
    assert sf.platforms[0].u0 < sf.length / 2 < sf.platforms[0].u1                 # platform centred on the NRWN station point


@needs_bpy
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


@needs_bpy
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


def test_ottawa_layout_follows_founder_input(cor):
    """Founder (2026-12): platforms centred on the building, yard has 3 tracks, track 1 (elevated) nearest the building."""
    o = cor.cps["OTT"]
    assert len(o.lateral) == 8 and o.yard == [6, 7, 8]
    centre = o.s0 + (o.platforms[0].u0 + o.platforms[0].u1) / 2
    assert abs(centre - o.building_s) < 1.0
    assert o.lateral[0] == max(o.lateral) and o.lateral[o.approach - 1] == 0.0       # T1 on the building (left/north) side
    assert all(t not in p.serves for p in o.platforms for t in o.yard)
    bent = [e for eid, e in cor.net.edges.items() if eid.startswith("OTT.XW") and eid.endswith(".diag")]
    assert len(bent) == 7 and all(e.alignment.metadata.get("bent_on_curve") for e in bent)


def test_ottawa_nodes_join_within_switch_rail_offset(cor):
    pts = {}
    for eid, e in cor.net.edges.items():
        if eid.startswith("OTT."):
            for node, s in ((e.start_node, 0.0), (e.end_node, e.alignment.length)):
                p = e.alignment.at(s)
                pts.setdefault(node, []).append((p.x, p.y))
    worst = max(math.hypot(a[0] - b[0], a[1] - b[1]) for v in pts.values() for a in v for b in v)
    assert worst < 0.03        # 2.3 cm is the straight-frame switch-rail P.S. offset, same as on straight track


def test_dwell_model_level_vs_step_boarding(cor):
    e = engine.Engine(scenarios.Scenario("x", "x", [], horizon=1.0), cor=cor)
    assert e.doors_per_side() == 5                                     # 4 coaches + cab car, one door per side each (spec)
    fixed = e.dwell_for(engine.Call("OTT", 90.0), "OTT", 1)
    assert fixed == {"dwell_s": 90.0}                                  # no counts: the call's fixed dwell
    lvl = e.dwell_for(engine.Call("OTT", 30.0, alight=250), "OTT", 1)  # S1: standard-height platform
    stp = e.dwell_for(engine.Call("OTT", 30.0, alight=250), "OTT", 3)  # low-level island
    assert lvl["boarding"] == "level" and stp["boarding"] == "step"
    assert lvl["dwell_s"] < stp["dwell_s"]
    k = e.val("pax_s_level")
    assert lvl["dwell_s"] == pytest.approx(e.val("door_open_delay_s") + e.door_open_s + 250 * k / 5 + e.val("door_close_lead_s"), abs=0.1)
    assert e.dwell_for(engine.Call("OTT", 600.0, alight=10), "OTT", 3)["dwell_s"] == 600.0   # never below the scheduled minimum
    for name in ("pax_s_level", "pax_s_step"):
        assert engine.PARAMS[name]["status"] == "assumed"


def test_timetable_loader_runs_and_holds_departures(cor):
    from corridor import timetable
    sc = timetable.load(REPO / "tests/corridor/data/timetable_synthetic.json", name="tt", cps=list(cor.cps))
    assert "synthetic-test" in sc.description
    t1, t2 = sc.trains
    assert t1.depart_t == 60.0 and t2.depart_t == 0.0 and t2.facing == -1
    e = engine.Engine(sc, cor=network.build())
    r = e.run(rec_dt=5.0)
    assert r["completed"] and r["overlaps"] == 0
    arr = {(x["train"], x["cp"]): x for x in r["rows"] if x["kind"] == "arrival"}
    assert arr[("T1", "OTT")]["late_s"] is not None and arr[("T1", "OTT")]["boarding"] == "level"
    dep_ff = [x for x in r["rows"] if x["kind"] == "departure" and x["train"] == "T2" and x["cp"] == "FF"]
    assert dep_ff and dep_ff[0]["t"] >= 25 * 60.0                      # never leaves before the timetabled departure
    with pytest.raises(ValueError):
        timetable.load({"schema": timetable.SCHEMA, "status": "made-up", "trains": []})
    with pytest.raises(ValueError):
        timetable.load({"schema": timetable.SCHEMA, "status": "assumed", "trains": [
            {"id": "x", "direction": "up", "stops": [{"cp": "SF", "dep": "10:00"}, {"cp": "FF", "arr": "09:00"}]}]})


def test_committed_via_timetable_is_sourced_and_loads(cor):
    from corridor import timetable
    p = REPO / "corridor/data/timetables/via_2026-12-09.json"
    doc = json.loads(p.read_text())
    assert doc["status"] == "sourced" and doc["source"] == "via-rail-gtfs-2026-11"
    src = json.loads((REPO / "references/sources.json").read_text())["sources"]
    assert doc["source"] in src
    t41 = next(t for t in doc["trains"] if t["id"] == "41")
    assert t41["direction"] == "down" and t41["stops"][0] == {"cp": "OTT", "dep": "04:56:00"}
    assert doc["line"] == "brockville-ottawa" and t41["stops"][-1]["cp"] == "BRK"
    # only the Brockville boundary time can be estimated (trains that pass Brockville without stopping)
    for t in doc["trains"]:
        for s in t["stops"]:
            assert not s.get("estimated") or (s["cp"] == "BRK" and s["estimated_from"] in ("SF", "FF", "OTT"))
    sc = timetable.load(p, name="via", cps=list(cor.cps), turn_at=None)
    assert len(sc.trains) == len(doc["trains"]) and sc.clock_origin_s == 4 * 3600
    assert sc.params["section_kmh"]                                    # calibrated caps applied to timetable runs
    tt = timetable.load(p, name="via", cps=list(cor.cps))               # with Ottawa turns
    assert len(tt.trains) == len(doc["trains"]) - len(tt.turns)
    for t in tt.turns:
        assert t["turn_s"] >= 900                                       # ASSUMED minimum turn time
    t53 = next(p_ for p_ in tt.trains if p_.id == "50/53")
    turn = next(c for c in t53.calls if c.cp == "OTT")
    assert turn.arr_t is not None and turn.dep_t is not None and t53.calls[-1].cp == "BRK"


def test_section_speeds_fit_matches_schedule():
    doc = json.loads((REPO / "corridor/data/section_speeds.json").read_text())
    assert doc["status"] == "estimated"
    for key, f in doc["fit"].items():
        assert abs(f["simulated_s"] - f["scheduled_s"]) <= 5.0
        assert f["cap_kmh"] is None or f["cap_kmh"] < 160.0


def test_weekend_timetable_differs_from_weekday():
    load = lambda d: {t["id"] for t in json.loads((REPO / f"corridor/data/timetables/via_{d}.json").read_text())["trains"]}
    wed, sun = load("2026-12-09"), load("2026-12-13")
    assert "41" in wed and "41" not in sun                             # train 41 runs Monday-Saturday
    assert {"43", "647", "646"} <= sun - wed


def test_brockville_has_three_tracks_founder(cor):
    b = cor.cps["BRK"]
    assert len(b.lateral) == 3 and "FOUNDER" in b.status
    assert sorted({t for p in b.platforms for t in p.serves}) == [1, 2, 3]
    assert len([e for e in cor.net.edges if e.startswith("BRK.X") and e.endswith(".diag")]) == 2
