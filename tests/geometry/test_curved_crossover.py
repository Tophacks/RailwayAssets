# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Crossovers on curved parallel track (offset_alignment, offset_chainage, bent_diagonal, insert_crossover(s_pb=...))."""
import math

import pytest

from geometry.alignment import AlignmentBuilder
from geometry.network import TrackNetwork, bent_diagonal, offset_alignment, offset_chainage
from geometry.turnouts import TurnoutSpec, single_crossover

SPEC = "up.no8-136lb"


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def curved(radius, left=False):
    # straight - arc - straight (no clothoids: offset_alignment needs constant-curvature elements)
    return AlignmentBuilder("base").straight(100).arc(400, radius=radius, left=left).force_straight(100).build()


@pytest.mark.parametrize("d", [4.5, -9.52, 30.0])
def test_offset_alignment_is_parallel(d):
    a = curved(300.0, left=True)
    b = offset_alignment(a, d)
    for s in range(0, int(a.length) + 1, 25):
        p = a.at(float(s))
        q = b.at(offset_chainage(a, d, float(s)))
        assert math.hypot(q.x - (p.x - d * math.sin(p.heading)), q.y - (p.y + d * math.cos(p.heading))) < 1e-6
        assert abs(wrap(q.heading - p.heading)) < 1e-9


def test_bent_diagonal_on_straight_track_equals_the_straight_frame_diagonal():
    a = AlignmentBuilder("s", x0=5.0, y0=-3.0, heading0=0.4).straight(600).build()
    ts = TurnoutSpec.load(SPEC)
    c = single_crossover(ts, 4.5, 0.0, True)
    d = bent_diagonal(a, 120.0, c, ts, "d")
    ref = TrackNetwork._placed_diagonal(a, 120.0, c, ts, "r", True)
    assert abs(d.length - ref.length) < 1e-6
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        p, q = d.at(f * d.length), ref.at(f * ref.length)
        assert math.hypot(p.x - q.x, p.y - q.y) < 1e-4 and abs(wrap(p.heading - q.heading)) < 1e-6


@pytest.mark.parametrize("left_curve,spacing,left", [(True, 4.5, True), (False, 9.52, True), (False, 4.5, False)])
def test_bent_diagonal_lands_on_the_parallel_track(left_curve, spacing, left):
    a = curved(240.0, left_curve)
    off = spacing if left else -spacing
    b = offset_alignment(a, off)
    ts = TurnoutSpec.load(SPEC)
    c = single_crossover(ts, spacing, 0.0, left)
    s_ps = 150.0
    d = bent_diagonal(a, s_ps, c, ts, "d")
    def mapped(t):
        q = c.diagonals[0].at(t)
        bp = a.at(s_ps + q.x)
        return bp.x - q.y * math.sin(bp.heading), bp.y + q.y * math.cos(bp.heading)
    # the straight-frame diagonal starts a few mm off the P.S. (switch-rail geometry); the bent one must map it exactly
    x, y = mapped(0.0)                              # starts exactly on the mapped curve
    assert math.hypot(d.elements[0].x0 - x, d.elements[0].y0 - y) < 1e-9
    ee = c.diagonals[0].at(c.diagonals[0].length)
    pe = d.at(d.length)
    q = b.at(offset_chainage(a, off, s_ps + ee.x))
    lat = -(pe.x - q.x) * math.sin(q.heading) + (pe.y - q.y) * math.cos(q.heading)
    assert abs(lat - (ee.y - off)) < 2e-3, "far end must sit on the parallel track exactly as on straight track"
    assert abs(wrap(pe.heading - q.heading - ee.heading)) < 2e-3
    # no kinks between elements
    for e0, e1 in zip(d.elements[:-1], d.elements[1:]):
        x, y = e0.position(e0.length)
        assert math.hypot(x - e1.x0, y - e1.y0) < 1e-4 and abs(wrap(e0.heading(e0.length) - e1.h0)) < 1e-6


def test_insert_crossover_on_curve_routes_through():
    a = curved(240.0, False)
    b = offset_alignment(a, 4.5)
    net = TrackNetwork("t")
    net.add_edge("A", a, "A0", "A1")
    net.add_edge("B", b, "B0", "B1")
    ts = TurnoutSpec.load(SPEC)
    L = single_crossover(ts, 4.5, 0.0, True).length_ps_to_ps
    s_pb = offset_chainage(a, 4.5, 200.0 + L)
    net.insert_crossover("A", "B", 200.0, ts, 4.5, True, name="X", s_pb=s_pb)
    assert net.validate() == []
    rt = net.route_from([("A.a", 1), ("X.diag", 1), ("B.b", 1)], "r")
    prev = None
    for s in range(0, int(rt.length), 2):
        p = rt.at(float(s))
        if prev:
            assert math.hypot(p.x - prev.x, p.y - prev.y) < 2.05     # continuous (P.S. offset of the switch rail is ~2 cm)
        prev = p


def test_curved_track_without_s_pb_is_refused():
    a = curved(240.0, False)
    net = TrackNetwork("t")
    net.add_edge("A", a, "A0", "A1"); net.add_edge("B", offset_alignment(a, 4.5), "B0", "B1")
    with pytest.raises(ValueError):
        net.insert_crossover("A", "B", 200.0, SPEC, 4.5, True, name="X")
