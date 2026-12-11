# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Cross-corridor regression tests for the connected Ottawa - Toronto Union - Sarnia network (railnet)."""
import json
from pathlib import Path

import pytest

from corridor import network as CN
from railnet import build as B
from railnet import operation as O
from signalling.aspects import Aspect

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rn():
    return B.build()


def length(rn, path):
    return sum(rn.net.edges[e].alignment.length for e, _ in path)


# ---------------------------------------------------------------- existing corridor preserved
def test_existing_corridor_edges_unchanged(rn):
    fresh = CN.build()
    for eid, e in fresh.net.edges.items():
        assert eid in rn.net.edges, eid
        a, b = e.alignment, rn.net.edges[eid].alignment
        assert (e.start_node, e.end_node) == (rn.net.edges[eid].start_node, rn.net.edges[eid].end_node)
        assert a.length == pytest.approx(b.length, abs=1e-9)
        assert a.at(a.length / 2).x == pytest.approx(b.at(b.length / 2).x, abs=1e-9)
    assert set(fresh.net.switches) <= set(rn.net.switches)
    # only the link touches an existing node
    new = [e for e in rn.net.edges.values() if e.id not in fresh.net.edges]
    touching = [e.id for e in new if {e.start_node, e.end_node} & fresh.net.nodes()]
    assert touching == ["LINK.brockville-sub"]


def test_link_is_the_existing_alignment_and_has_its_reported_speed(rn):
    link = rn.net.edges["LINK.brockville-sub"].alignment
    al = rn.corridor.al
    assert link.length == pytest.approx(rn.corridor.cps["BRK"].s0, abs=1e-6)
    for s in (0.0, link.length / 2, link.length):
        assert (link.at(s).x, link.at(s).y) == pytest.approx((al.at(s).x, al.at(s).y), abs=1e-6)
    assert link.speed_limits[0][1] == pytest.approx(24.1 / 3.6, abs=0.01)


def test_no_joint_gaps(rn):
    assert rn.quality["joint_gaps"] == []


# ---------------------------------------------------------------- connectivity and chainage
def test_ottawa_union_sarnia_connected_with_sourced_distances(rn):
    p, _ = O.plan_path(rn, ["ottawa", "union"])
    # VIA timetable: Toronto 446 km from Ottawa (2007). Existing corridor 110.6 km + link + 335 km schematic line.
    assert length(rn, p) / 1000 == pytest.approx(446.0, abs=1.5)
    p2, _ = O.plan_path(rn, ["union", "sarnia"])
    assert length(rn, p2) / 1000 == pytest.approx(290.0, abs=1.5)
    through, _ = O.plan_path(rn, ["ottawa", "union", "sarnia"])
    assert any(e.startswith("UNI.union.") for e, _ in through)


def test_bidirectional_paths(rn):
    for a, b in (("sarnia", "ottawa"), ("ottawa", "sarnia"), ("kingston", "london"), ("london", "kingston")):
        p, _ = O.plan_path(rn, [a, "union", b])
        assert len(p) > 10


def test_station_chainage_matches_sources(rn):
    d = rn.data
    kgs, sar = d["lines"]
    for s in kgs["stations"][1:]:
        assert rn.stations[s["id"]]["x"] == pytest.approx(s["x"], abs=1e-6)
    for s in sar["stations"]:
        assert rn.stations[s["id"]]["x"] == pytest.approx(335000 + s["x"], abs=1e-6)
    # Guelph Sub mileposts reproduce the 2007 VIA timetable km within its 1 km rounding
    for sid, tt in (("kitchener", 101), ("stratford", 143), ("st-marys", 161)):
        assert (rn.stations[sid]["x"] - 335000) / 1000 == pytest.approx(tt, abs=0.6)
    # Brockville window starts at the NRWN station point (where the existing corridor ends)
    assert rn.windows["KGS.brockville"].x0 == pytest.approx(0.0, abs=1e-6)
    assert rn.stations["brockville"]["x"] < 1000.0


def test_main_track_counts(rn):
    def mains(a, b):
        return len([s for s in rn.sections if s["a"] == a and s["b"] == b])
    assert mains("KGS.gananoque", "KGS.xo-62.5") == 2              # double track (sourced)
    assert mains("KGS.guildwood", "UNI.union") == 3                # triple track to Union (sourced)
    assert mains("UNI.union", "SAR.malton") == 2
    assert mains("SAR.guelph", "SAR.breslau") == 1                # single track (assumed)


# ---------------------------------------------------------------- Union shared by both corridors
def test_union_platform_tracks_reachable_from_both_lines_both_ways(rn):
    U = rn.stations["union"]
    tracks = sorted({t for p in U["platforms"] for t in p["serves"]})
    assert tracks == [1, 2, 3, 4, 5, 6]
    for t in tracks:
        e = rn.edge_on_track("UNI.union", t, U["x"])
        for src in ("guildwood", "malton"):
            O.plan_path(rn, [src, "union"], tracks={"union": t})
            p, _ = O.plan_path(rn, ["union", src], tracks={"union": t})
            assert p[0][0] == e


# ---------------------------------------------------------------- signalling and interlocking
def test_every_controlled_signal_has_routes_and_both_directions_signalled(rn):
    entries = {r.entry_signal for r in rn.il.routes.values()}
    ctl = [s for s in rn.signals.values() if s.controlled]
    assert ctl and all(s.id in entries for s in ctl)
    for sec in rn.sections:
        for b in sec["blocks"][1:-1]:
            assert f"{b}+" in rn.signals or f"{b}-" in rn.signals
        assert f"{sec['b']}.E+{sec['track']}" in rn.signals and f"{sec['a']}.E-{sec['track']}" in rn.signals


def test_opposing_routes_into_one_section_conflict(rn):
    a = "KGS.kingston.S+1>S.KGS.kingston~KGS.xo-98.5.T1.2+"
    opp = [r.id for r in rn.il.routes.values() if r.entry_signal == "KGS.xo-98.5.E-1"]
    assert opp
    # entering the same single section head-on from the other end must conflict once both reach it
    blk = "S.KGS.kingston~KGS.xo-98.5.T1.1"
    opposing_out = [r.id for r in rn.il.routes.values() if blk in r.edges and r.id != a]
    assert opposing_out and any(rn.il.conflicts(a, o) for o in opposing_out)


def test_aspects_and_movement_authority_follow_occupancy(rn):
    path, _ = O.plan_path(rn, ["union", "guildwood"])
    rids = O.routes_on_path(rn, path)
    res = O.set_routes(rn, rids)
    try:
        assert all(g for g, _ in res.values()), res
        free = O.movement_authority(rn, path, 0.0)
        assert free["signals"][0]["aspect"] == "CLEAR"
        # occupy a block in the middle: the signal protecting it shows STOP and the authority ends before it
        sigs = O.signals_on_path(rn, path)
        auto = [(s, sid) for s, sid in sigs if not rn.signals[sid].controlled]
        s_mid, sid_mid = auto[len(auto) // 2]
        blk = rn.signals[sid_mid].protects[0]
        ma = O.movement_authority(rn, path, 0.0, occupied={blk})
        assert ma["limited_by"] == sid_mid and ma["ma_end"] == pytest.approx(s_mid - 2.0)
        prev = [x for x in ma["signals"] if x["signal"] != sid_mid][-1]
        assert prev["aspect"] == Aspect.APPROACH.name
    finally:
        for rid in rids:
            rn.il.release(rid)


# ---------------------------------------------------------------- evidence
def test_evidence_labels(rn):
    d = rn.data
    for line in d["lines"]:
        for s in line["stations"]:
            assert s.get("sources") or s.get("lonlat_source"), s["id"]
    for p in d["lines"][1]["passing_places"]:
        assert p["status"] in ("hypothetical", "forum", "assumed", "sourced")
    blocked = " ".join(b["need"] for b in d["blocked"])
    assert "NRWN" in blocked and "GTFS" in " ".join(b["what"] for b in d["blocked"])
    src = json.loads((REPO / "references/sources.json").read_text())["sources"]
    used = {x for line in d["lines"] for s in line["stations"] for x in s.get("sources", [])}
    used |= set(d["union"]["sources"]) | {x for line in d["lines"] for x in line["chainage_basis"]["sources"]}
    missing = sorted(u for u in used if u not in src)
    assert missing == []


def test_export_is_current():
    from railnet import export as X
    committed = json.loads((REPO / "railnet/data/export/network.json").read_text())
    assert committed == json.loads(json.dumps(X.build_document(), separators=(",", ":")))
    assert committed["schema"] == "railwayassets.rail-network/1.1.0"
    kinds = {e["geometry_status"] for e in committed["edges"]}
    assert kinds == {"nrwn-fitted", "schematic-straight"}
