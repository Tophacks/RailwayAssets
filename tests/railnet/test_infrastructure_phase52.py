# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Phase 5.2: yards as traversable track, infrastructure variants, and the capacity benchmark."""
import itertools
import math

import pytest

from geometry import validate as V
from railnet import benchmark as K
from railnet import build as B
from railnet import variants as VR
from railnet import yards as Y


@pytest.fixture(scope="module")
def rn_yards():
    rn = B.build()
    Y.attach_yards(rn)
    return rn


def _dead_end(rn, edge):
    return edge


def test_yard_tracks_are_reachable_from_union_and_back(rn_yards):
    rn = rn_yards
    start = (next(e for e in rn.net.edges if e.startswith("UNI.union.T6")), +1)
    assert rn.yards and sum(len(r["tracks"]) for r in rn.yards) >= 25
    for rec in rn.yards:
        for t in rec["tracks"]:
            dead = t["edges"][-1]
            path = rn.shortest_path(start, dead)                        # Union track 6 -> yard dead end, through the stub and ladder
            assert path and path[-1][0] == dead
            back = rn.shortest_path((dead, -1), start[0])                # and from the dead end back to Union
            assert back and back[-1][0] == start[0]


def test_yard_graph_geometry_is_continuous_and_clear(rn_yards):
    rn = rn_yards
    j = V.joint_audit(rn.net)
    assert j["defects"] == [] and j["max_gap_m"] < 0.05
    # every switch in the yard has its three ends at the node (net.validate) and no node problems anywhere
    assert rn.net.validate() == []
    # ladder track-centre spacing on each side is the yard spec value (sourced MX-RMF-STD-001 7.35 m)
    for rec in rn.yards:
        by_side = {"left": [], "right": []}
        for t in rec["tracks"]:
            by_side[t["side"]].append(t)
        for side, ts in by_side.items():
            ts.sort(key=lambda t: t["offset_m"])
            for a, b in zip(ts, ts[1:]):
                A, Bq = rn.net.edges[a["edges"][-1]].alignment, rn.net.edges[b["edges"][-1]].alignment
                pa, pb = A.at(A.length / 2), Bq.at(min(Bq.length, A.length / 2))
                d = abs(-(pb.x - pa.x) * math.sin(pa.heading) + (pb.y - pa.y) * math.cos(pa.heading))
                assert abs(d - 7.35) < 0.05, (a["id"], b["id"], d)


def test_yards_keep_clear_of_the_main_line_and_each_other(rn_yards):
    rn = rn_yards
    main = [rn.net.edges[e].alignment for e in rn.net.edges if e.startswith("BND.usrc-west-oakville")]
    pts_main = [(p.x, p.y) for al in main for p in al.sample(20.0)]
    groups = {}
    for rec in rn_yards.yards:
        groups[rec["yard"]] = [(p.x, p.y) for t in rec["tracks"] for al in (rn.net.edges[t["edges"][-1]].alignment,) for p in al.sample(20.0)]
    for pts in groups.values():
        assert min(math.hypot(x - mx, y - my) for x, y in pts for mx, my in pts_main) > 15.0
    (a, pa), (b, pb) = list(groups.items())[:2]
    assert min(math.hypot(x - u, y - v) for x, y in pa for u, v in pb) > 15.0


def test_stub_split_keeps_boundary_valid(rn_yards):
    b = next(b for b in rn_yards.boundaries if b["id"] == "usrc-west-oakville")
    assert b["edge"] in rn_yards.net.edges and rn_yards.net.edges[b["edge"]].end_node == b["node"]


def test_every_variant_builds_with_clean_geometry():
    for v in VR.load()["variants"]:
        if v.get("scope") == "corridor":
            continue
        rn = VR.build(v["id"])
        j = V.joint_audit(rn.net)
        assert j["defects"] == [], (v["id"], j["defects"][:3])
        assert V.traversal_audit(rn)["unreachable"] == [], v["id"]
        assert V.parallel_spacing_audit(rn)["defects"] == [], v["id"]


def test_variant_classes_are_declared_and_baseline_data_untouched():
    cls = {v["id"]: v["class"] for v in VR.load()["variants"]}
    assert set(cls.values()) == {"existing", "planned", "hypothetical"}
    assert cls["hyp-ottawa-smiths-falls-double"] == "hypothetical" and cls["planned-third-track-brampton-georgetown"] == "planned"
    import json
    before = B.DATA.read_text()
    VR.build("hyp-georgetown-kitchener-double")
    assert B.DATA.read_text() == before


def test_breslau_passing_track_is_2_6_km_and_sourced():
    rn = B.build()
    w = rn.windows["SAR.breslau"]
    assert abs(w.middle - 2600.0) < 1e-6 and "SOURCED" in w.status.upper()


def test_benchmark_is_deterministic_and_double_track_never_hurts():
    base, dbl = VR.build("baseline"), VR.build("hyp-georgetown-kitchener-double")
    mb, md = K.from_railnet(base, "b"), K.from_railnet(dbl, "d")
    sc = lambda m: K.railnet_scenario(m, local_gap_s=3600.0, local_hours=6)
    r1, r2 = K.simulate(mb, sc(mb)), K.simulate(mb, sc(mb))
    assert r1 == r2
    rd = K.simulate(md, sc(md))
    assert not r1["deadlock"] and not rd["deadlock"]
    assert rd["completed"] == r1["completed"] == r1["trains"]
    assert rd["mean_delay_s"] < r1["mean_delay_s"] and rd["meet_conflicts"] < r1["meet_conflicts"]


def test_single_track_exclusion_in_benchmark():
    """Two opposing trains on one single-track section with no loop between must never occupy it together."""
    nodes = [K.Node("A", 0, 2), K.Node("B", 10000, 1, stop=False), K.Node("C", 20000, 2)]
    segs = [K.Segment(0, 1, 10000, 1, 600.0), K.Segment(1, 2, 10000, 1, 600.0)]
    m = K.LineModel("t", nodes, segs)
    plans = [K.TrainPlan("E", "via", 0, 2, 0.0), K.TrainPlan("W", "via", 2, 0, 0.0)]
    r = K.simulate(m, plans, tick=5.0)
    assert r["completed"] == 2 and r["meet_conflicts"] >= 1
    assert max(x["utilisation"] for x in r["busiest_sections"]) <= 1.0 + 1e-9
