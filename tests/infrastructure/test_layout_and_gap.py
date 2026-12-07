# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Platform placement on an alignment and the platform-edge gap, against closed forms."""
import math

import numpy as np
import pytest

from generators.infrastructure.platform_gap import (VEHICLES, gap_by_placement, gap_closed_form, load_vehicle)
from generators.infrastructure.station_layout import PlatformSpec, offset_point, offset_polyline, platform_edge
from geometry.alignment import AlignmentBuilder
from geometry.clearance import VehicleGeometry, curve_alignment, lateral_offset


def box_geom(L=20.0, w=1.5, z0=0.3, z1=3.0):
    xs, ys = (-L / 2, L / 2), (-w, w)
    v = np.array([[x, y, z] for x in xs for y in ys for z in (z0, z1)], float)
    return VehicleGeometry("box", v, v)


# ----------------------------------------------------------------------------- layout
def test_edge_on_straight_is_parallel_at_the_offset():
    al = AlignmentBuilder("s").straight(100.0).build()
    for side in (1, -1):
        e = platform_edge(al, PlatformSpec("p", side, 10, 50, 0.127, 1.632, 4.9, 0.61))
        assert np.allclose(e[:, 1], side * 1.632) and np.isclose(e[0, 0], 10) and np.isclose(e[-1, 0], 60)


@pytest.mark.parametrize("R", [150.0, 300.0, 1000.0])
@pytest.mark.parametrize("side", [1, -1])
def test_edge_on_a_left_arc_is_concentric(R, side):
    """Left-hand arc of radius R: a point at lateral offset d (+ left) is R - d from the arc centre."""
    al = AlignmentBuilder("arc", heading0=0.0).arc(200.0, R, left=True).build()
    cx, cy = 0.0, R   # centre of a left arc starting at the origin heading +x
    d = side * 1.632
    for s in (0.0, 50.0, 120.0, 200.0):
        x, y, _ = offset_point(al, s, d)
        assert math.hypot(x - cx, y - cy) == pytest.approx(R - d, abs=1e-9)


def test_edge_polyline_length_matches_arc_formula():
    R, d, L = 300.0, 1.632, 120.0
    al = AlignmentBuilder("arc").arc(200.0, R, left=True).build()
    pts = offset_polyline(al, 0.0, L, d, step=0.5)
    length = float(np.sum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1)))
    assert length == pytest.approx(L * (R - d) / R, rel=1e-4)


# ----------------------------------------------------------------------------- gap closed forms on a box vehicle
def test_gap_on_tangent_is_offset_minus_half_width():
    g = box_geom()
    r = gap_closed_form(g, 12.0, 1.0, 1.632)
    assert r.gap == pytest.approx(1.632 - 1.5)
    al = AlignmentBuilder("s").straight(300.0).build()
    for side in (1, -1):
        assert gap_by_placement(al, g, 12.0, 1.0, 1.632, 150.0, side) == pytest.approx(0.132, abs=1e-6)


@pytest.mark.parametrize("R", [150.0, 300.0, 600.0])
def test_gap_on_curve_matches_exact_pivot_circle_formula(R):
    L, w, tc, off = 20.0, 1.5, 12.0, 1.632
    g = box_geom(L, w)
    d = math.sqrt(R * R - (tc / 2) ** 2)                 # pivots on the circle, chord midpoint at distance d from the centre
    inside = (R - d) + w                                 # mid-side point on the inside of the curve (centre throw + half width)
    outside = math.hypot(L / 2, d + w) - R               # corner on the outside
    al = curve_alignment(R, arc_length=400.0, tangent=160.0, left=True)
    assert gap_by_placement(al, g, tc, 1.0, off, 360.0, +1) == pytest.approx(off - inside, abs=2e-3)
    assert gap_by_placement(al, g, tc, 1.0, off, 360.0, -1) == pytest.approx(off - outside, abs=2e-3)
    assert gap_closed_form(g, tc, 1.0, off, R, "inside").gap == pytest.approx(off - inside, abs=1e-6)
    assert gap_closed_form(g, tc, 1.0, off, R, "outside").gap == pytest.approx(off - outside, abs=1e-6)


def test_lateral_offset_agrees_with_geometry_on_an_arc():
    al = curve_alignment(300.0, arc_length=400.0, tangent=160.0, left=True)
    x, y, _ = offset_point(al, 300.0, 2.0)
    d, s = lateral_offset(al, np.array([x, y]), 290.0)
    assert d == pytest.approx(2.0, abs=1e-9) and s == pytest.approx(300.0, abs=1e-6)


# ----------------------------------------------------------------------------- real vehicles (approved LOD0 GLBs)
@pytest.fixture(scope="module", params=list(VEHICLES))
def veh(request):
    pytest.importorskip("scipy")
    return request.param, *load_vehicle(request.param)


def test_127mm_tangent_gap_is_set_by_the_wheels(veh):
    """Below 127 mm only wheelset/bogie parts exist; the reach equals the half-width of those parts."""
    name, g, tc = veh
    r = gap_closed_form(g, tc, 0.127, 1.632)
    assert r.extent == pytest.approx(0.817, abs=0.002) and r.gap == pytest.approx(1.632 - r.extent)
    assert 0.80 < r.gap < 0.83


def test_tangent_reach_matches_the_published_clearance_table(veh):
    """experiments/results/clearance.md section 3 (tangent): 1.480 m (SCV-42) at 0.4-0.6 m, coach 1.220 m, cab car 1.360 m."""
    name, g, tc = veh
    expected = {"SCV-42": 1.480, "Venture coach": 1.220, "Venture cab car": 1.360}[name]
    assert gap_closed_form(g, tc, 0.5, 1.753).extent == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("R", [300.0, 150.0])
@pytest.mark.parametrize("where,side", [("inside", 1), ("outside", -1)])
def test_placement_agrees_with_closed_form_where_body_parts_set_the_reach(veh, R, where, side):
    name, g, tc = veh
    al = curve_alignment(R, arc_length=400.0, tangent=160.0, left=True)
    cf = gap_closed_form(g, tc, 0.7, 1.753, R, where).gap
    assert gap_by_placement(al, g, tc, 0.7, 1.753, 360.0, side) == pytest.approx(cf, abs=1e-3)


@pytest.mark.parametrize("R", [300.0, 150.0])
def test_closed_form_agrees_where_only_bogie_parts_are_below(veh, R):
    """At 127 mm only wheels are below the platform: placed on the rails they stay 0.817 m out. Since 2026-12-07
    the closed form also keeps bogies on the track (H-002 resolved), so the two methods agree."""
    name, g, tc = veh
    al = curve_alignment(R, arc_length=400.0, tangent=160.0, left=True)
    for where, side in (("inside", 1), ("outside", -1)):
        placed = gap_by_placement(al, g, tc, 0.127, 1.632, 360.0, side)
        # within 20 mm of the tangent value: on a curve the track bends under the ~2.5 m long bogie outline (up to ~11 mm at R150)
        assert placed == pytest.approx(1.632 - 0.817, abs=0.02)
        assert gap_closed_form(g, tc, 0.127, 1.632, R, where).gap == pytest.approx(placed, abs=1e-4)


def test_gap_closed_form_equals_offset_minus_clearance_table_row(veh):
    """Gap rows follow gap = offset - table value (R150 inside, 0.70 m: SCV-42 1.562, coach 1.766, cab car 1.766)."""
    name, g, tc = veh
    table = {"SCV-42": 1.562, "Venture coach": 1.766, "Venture cab car": 1.766}[name]
    assert gap_closed_form(g, tc, 0.7, 1.753, 150.0, "inside").gap == pytest.approx(1.753 - table, abs=0.001)
