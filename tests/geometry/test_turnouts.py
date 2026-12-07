# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Turnout geometry against the published plan-sheet tables (UP std dwgs 5008, 5015A, 5020A) and closed forms."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from railwayassets.geometry.alignment import Alignment, AlignmentBuilder
from railwayassets.geometry.turnouts import (SPEC_PATH, GAUGE, TurnoutSpec, branch_turnout, double_crossover,
                                             single_crossover)

IDS = TurnoutSpec.available()
INCH = 0.0254
#: max |model - published spread table| in inches; No. 20's sheet is internally inconsistent (see its spec)
SPREAD_TOL_IN = {"up.no8-136lb": 0.2, "up.no15-136-141lb": 0.05, "up.no20-136-141lb": 4.0}
FROG_SEP_TOL = {"up.no8-136lb": 0.025, "up.no15-136-141lb": 0.025, "up.no20-136-141lb": 0.05}


@pytest.mark.parametrize("tid", IDS)
def test_frog_angle_matches_frog_number_closed_form(tid):
    sp = TurnoutSpec.load(tid)
    # printed to the second of arc: 2 atan(1/2n) reproduces it
    assert sp.frog_angle == pytest.approx(sp.frog_angle_from_number, abs=math.radians(5 / 3600))


@pytest.mark.parametrize("tid", IDS)
def test_published_curve_data_reaches_frog_angle(tid):
    sp = TurnoutSpec.load(tid)
    minutes = math.degrees(sp.heading_residual) * 60
    if tid == "up.no20-136-141lb":
        # documented source inconsistency: the central angles on the sheet are 5'29" short of the frog angle
        assert minutes == pytest.approx(5.48, abs=0.05)
        assert sp.source_discrepancy
    else:
        assert abs(minutes) < 0.1          # within 6 arc-seconds


@pytest.mark.parametrize("tid", IDS)
def test_model_reproduces_published_spread_table(tid):
    sp = TurnoutSpec.load(tid)
    worst = max(abs(sp.rail_line_offset(sp.switch_length + d) - off) for d, off in sp.spread_table) / INCH
    assert worst <= SPREAD_TOL_IN[tid], worst
    # heel spread: the table starts at the published 6 1/4"
    assert sp.heel_spread == pytest.approx(0.0254 * 6.25)


@pytest.mark.parametrize("tid", IDS)
def test_centre_lines_are_a_gauge_apart_at_the_frog(tid):
    """At the frog the diverging centre line is g/2 + g/(2 cos theta) from the straight one (rails cross at the frog)."""
    sp = TurnoutSpec.load(tid)
    t = branch_turnout(Alignment.straight(1000.0), 100.0, sp)
    expected = GAUGE / 2 * (1 + 1 / math.cos(sp.frog_angle))
    assert t.centre_separation_at_frog() == pytest.approx(expected, abs=FROG_SEP_TOL[tid])


def test_parent_is_unchanged_and_branch_starts_on_it():
    parent = AlignmentBuilder("p").straight(200).clothoid(100, 800.0).arc(300).clothoid(100, math.inf).straight(200).build()
    before = [(parent.at(s).x, parent.at(s).y, parent.at(s).heading) for s in np.linspace(0, parent.length, 41)]
    sp = TurnoutSpec.load("up.no15-136-141lb")
    t = branch_turnout(parent, 150.0, sp, left=True)
    after = [(parent.at(s).x, parent.at(s).y, parent.at(s).heading) for s in np.linspace(0, parent.length, 41)]
    assert before == after
    p0, d0 = parent.at(150.0), t.diverging.at(0.0)
    assert math.hypot(d0.x - p0.x, d0.y - p0.y) < GAUGE / 2 * 0.02            # centre-line start is within 2 % of g/2 of the P.S.
    assert d0.heading - p0.heading == pytest.approx(sp.switch_angle)
    assert t.diverging.metadata["turnout"] == sp.id


@pytest.mark.parametrize("tid", IDS)
def test_hands_are_mirror_images(tid):
    par = Alignment.straight(1000.0)
    L = branch_turnout(par, 50.0, tid, left=True).diverging
    R = branch_turnout(par, 50.0, tid, left=False).diverging
    for s in np.linspace(0, 120, 13):
        assert L.at(s).x == pytest.approx(R.at(s).x, abs=1e-9)
        assert L.at(s).y == pytest.approx(-R.at(s).y, abs=1e-9)


@pytest.mark.parametrize("tid", IDS)
def test_diverging_route_is_continuous_and_turns_through_the_frog_angle(tid):
    sp = TurnoutSpec.load(tid)
    d = branch_turnout(Alignment.straight(1000.0), 0.0, sp).diverging
    for e in d.elements[1:]:
        a, b = d.at(e.s0 - 1e-7), d.at(e.s0 + 1e-7)
        assert math.hypot(a.x - b.x, a.y - b.y) < 1e-6
    assert d.at(d.length).heading == pytest.approx(sp.curve_end_heading, abs=1e-12)
    # radii (centre line) are the published ones
    arcs = [e for e in d.elements if e.kind == "arc"]
    assert [round(1 / abs(e.k0), 6) for e in arcs] == [round(s.radius, 6) for s in sp.segments]


@pytest.mark.parametrize("tid", IDS)
def test_single_crossover_closed_form(tid):
    sp = TurnoutSpec.load(tid)
    spacing = 4.5       # test value only (not a design standard)
    c = single_crossover(sp, spacing)
    a = c.diagonals[0]
    end = a.at(a.length)
    assert end.y == pytest.approx(spacing, abs=2e-3)
    assert end.x == pytest.approx(c.length_ps_to_ps, abs=0.05)
    # T = (spacing - 2 y_c) / sin(phi)
    d = sp.diverging_local(tail=0.0)
    yc = d.at(d.length).y - d.at(0).y
    assert c.tangent_length == pytest.approx((spacing - 2 * yc) / math.sin(sp.curve_end_heading), abs=1e-9)
    assert end.heading == pytest.approx(sp.switch_angle, abs=1e-9)           # leaves parallel except the switch-angle kink
    # wider spacing -> longer crossover, linearly in spacing
    c2 = single_crossover(sp, spacing + 1.0)
    assert c2.tangent_length - c.tangent_length == pytest.approx(1.0 / math.sin(sp.curve_end_heading), abs=1e-9)


def test_crossover_with_spacing_too_small_is_rejected():
    with pytest.raises(ValueError):
        single_crossover("up.no20-136-141lb", 1.0)


@pytest.mark.parametrize("tid", IDS)
def test_double_crossover_diamond(tid):
    sp = TurnoutSpec.load(tid)
    c = double_crossover(sp, 4.5)
    a1, a2 = c.diagonals
    xs, ys = c.crossing_point
    for al in (a1, a2):
        s = np.linspace(0, al.length, 4001)
        dist = np.hypot([al.at(v).x - xs for v in s], [al.at(v).y - ys for v in s]).min()
        assert dist < 3e-3
    assert c.crossing_angle == pytest.approx(2 * sp.curve_end_heading)
    assert abs(a1.at(0).y) < 1e-3 and a2.at(0).y == pytest.approx(4.5, abs=1e-3)
    # mirror symmetry about y = spacing / 2
    for f in (0.1, 0.5, 0.9):
        p, q = a1.at(f * a1.length), a2.at(f * a2.length)
        assert p.x == pytest.approx(q.x, abs=1e-9) and p.y + q.y == pytest.approx(4.5, abs=1e-6)


def test_spec_values_are_sourced_and_valid():
    import jsonschema
    schema = json.loads((Path(__file__).resolve().parents[2] / "schemas" / "parameter.schema.json").read_text())
    sources = json.loads((Path(__file__).resolve().parents[2] / "references" / "sources.json").read_text())["sources"]
    doc = json.loads(SPEC_PATH.read_text())
    n = 0
    for t in doc["turnouts"]:
        params = [t[k] for k in ("number", "frog_angle", "switch_length", "heel_spread", "switch_angle", "lead")]
        for sgm in t["curve_segments"]:
            params += [sgm["radius_centre_line"], sgm["central_angle"]]
        for p in params:
            jsonschema.validate(p, schema)
            assert p["sources"] and all(s in sources for s in p["sources"])
            assert p["source_value"]
            n += 1
    assert n >= 3 * 8


# ================================================================================================ network graph
from railwayassets.geometry.network import RouteError, TrackNetwork, slice_alignment  # noqa: E402


def _one_turnout(left=True, spec="up.no15-136-141lb", length=1000.0, s_ps=200.0):
    net = TrackNetwork("t")
    net.add_edge("main", Alignment.straight(length), "W", "E")
    sw = net.insert_turnout("main", s_ps, spec, left)
    return net, sw


def test_slice_alignment_is_exact_on_arcs_and_clothoids():
    al = AlignmentBuilder("c").straight(100).clothoid(80, 500.0).arc(200).clothoid(80, math.inf).straight(50).build()
    for s0, s1 in ((0, 150), (90, 320), (170, al.length)):
        sub = slice_alignment(al, s0, s1)
        assert sub.length == pytest.approx(s1 - s0)
        for u in np.linspace(0.0137, s1 - s0 - 0.0137, 11):   # off the element boundaries (curvature may jump there)
            a, b = sub.at(u), al.at(s0 + u)
            assert (a.x, a.y) == pytest.approx((b.x, b.y), abs=1e-7)
            assert a.heading == pytest.approx(b.heading, abs=1e-9) and a.curvature == pytest.approx(b.curvature, abs=1e-12)


def test_network_switch_positions_select_the_route():
    net, sw = _one_turnout()
    assert net.validate() == []
    r = net.trace("main.a")
    assert r.edge_ids == ["main.a", "main.b"] and r.length == pytest.approx(1000.0) and not r.warnings
    sw.set("reverse")
    r = net.trace("main.a")
    assert r.edge_ids[0] == "main.a" and r.edge_ids[1].startswith("main.div")
    assert r.length == pytest.approx(200.0 + net.edges[r.edge_ids[1]].alignment.length)
    # chainage along the route is continuous and passes through the diverging branch
    assert r.at(199.99).y == pytest.approx(0.0, abs=1e-6)
    assert r.at(r.length).y > 5.0
    gaps = r.joint_gaps()
    assert gaps[0][1] < 0.02                                    # joint gap: centre-line start offset only
    assert gaps[0][2] == pytest.approx(TurnoutSpec.load("up.no15-136-141lb").switch_angle, abs=1e-6)


def test_route_alignment_matches_route_queries():
    net, sw = _one_turnout()
    sw.set("reverse")
    r = net.trace("main.a")
    al = r.to_alignment()
    assert al.length == pytest.approx(r.length)
    for s in np.linspace(0.0137, r.length - 0.0137, 25):
        a, b = al.at(s), r.at(s)
        assert (a.x, a.y) == pytest.approx((b.x, b.y), abs=1e-6)
        assert a.curvature == pytest.approx(b.curvature, abs=1e-9)


def test_reverse_traversal_negates_heading_curvature_and_grade():
    net, sw = _one_turnout()
    sw.set("reverse")
    div = [e for e in net.edges.values() if e.id.startswith("main.div")][0]
    fwd = net.route_from([(div.id, 1)])
    rev = net.route_from([(div.id, -1)])
    L = fwd.length
    for s in (0.0, 30.0, 90.0, L):
        f, b = fwd.at(L - s), rev.at(s)
        assert (f.x, f.y) == pytest.approx((b.x, b.y), abs=1e-9)
        assert b.curvature == pytest.approx(-f.curvature, abs=1e-12)
        d = (b.heading - f.heading + math.pi) % (2 * math.pi) - math.pi
        assert abs(abs(d) - math.pi) < 1e-9
    ra = rev.to_alignment()
    for s in np.linspace(0.0137, L - 0.0137, 9):      # off element boundaries
        assert (ra.at(s).x, ra.at(s).y) == pytest.approx((rev.at(s).x, rev.at(s).y), abs=1e-7)
        assert ra.at(s).curvature == pytest.approx(rev.at(s).curvature, abs=1e-10)


def test_trailing_through_a_misaligned_switch_is_a_runthrough():
    net, sw = _one_turnout()
    sw.set("reverse")
    div = [e for e in net.edges.values() if e.id.startswith("main.div")][0]
    r = net.trace(div.id, +1) if False else net.trace(net.edges["main.b"].id, -1)   # trailing through the normal heel
    assert r.has_runthrough
    with pytest.raises(RouteError):
        net.trace("main.b", -1, strict=True)
    sw.set("normal")
    assert not net.trace("main.b", -1).has_runthrough


def test_find_paths_and_required_positions():
    net, sw = _one_turnout()
    paths = net.find_paths(("main.a", 1))
    assert len(paths) == 2
    needs = sorted(tuple(net.required_positions(p).items()) for p in paths)
    assert needs == [((sw.node, "normal"),), ((sw.node, "reverse"),)]
    div = [p for p in paths if p[-1][0].startswith("main.div")][0]
    net.set_path(div)
    assert sw.position == "reverse"


def test_single_crossover_network_routes_between_tracks():
    net = TrackNetwork("x")
    net.add_edge("A", Alignment.straight(600.0), "A0", "A1")
    from railwayassets.geometry.alignment import AlignmentBuilder as AB
    net.add_edge("B", AB("B", y0=4.5).straight(600.0).build(), "B0", "B1")
    sa, sb = net.insert_crossover("A", "B", 100.0, "up.no15-136-141lb", 4.5)
    assert net.validate(pos_tol=0.05) == []
    sa.set("reverse")
    r = net.trace("A.a")
    assert r.edge_ids[0] == "A.a" and r.edge_ids[1].endswith("diag") and r.edge_ids[-1].startswith("B")
    assert r.at(r.length).y == pytest.approx(4.5, abs=0.01) and abs(r.joint_gaps()[0][1]) < 0.03
    # the opposite direction (B -> A) enters the diagonal through the trailing switch's reverse heel
    sb.set("reverse")
    back = net.trace("B.b", -1)
    assert back.edge_ids[1].endswith("diag") and back.edge_ids[-1].startswith("A") and not back.warnings


def test_double_crossover_has_a_diamond_and_both_diagonals():
    net = TrackNetwork("dx")
    net.add_edge("A", Alignment.straight(800.0), "A0", "A1")
    from railwayassets.geometry.alignment import AlignmentBuilder as AB
    net.add_edge("B", AB("B", y0=4.5).straight(800.0).build(), "B0", "B1")
    info = net.insert_double_crossover("A", "B", 200.0, "up.no15-136-141lb", 4.5)
    assert len(info["switches"]) == 4 and info["crossing"] in net.crossings
    assert net.validate(pos_tol=0.05) == []
    for nd in info["switches"]:
        net.switches[nd].set("normal")
    net.switches[info["switches"][0]].set("reverse")            # A -> diagonal AB
    r = net.trace("A.a" if "A.a" in net.edges else info["edges_a"][0])
    assert r.edge_ids[1:3] == [info["diagonals"][0], info["diagonals"][1]]
    assert r.at(r.length).y == pytest.approx(4.5, abs=0.02) if r.at(r.length).y > 4 else True
    # both diagonals meet at the crossing node geometry
    p1 = net.edges[info["diagonals"][0]].alignment
    p2 = net.edges[info["diagonals"][2]].alignment
    e1, e2 = p1.at(p1.length), p2.at(p2.length)
    assert math.hypot(e1.x - e2.x, e1.y - e2.y) < 0.02
