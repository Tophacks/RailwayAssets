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
