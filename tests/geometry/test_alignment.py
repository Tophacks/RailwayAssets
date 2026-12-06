# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import math

import numpy as np
import pytest

from railwayassets.geometry import Alignment, AlignmentBuilder, vehicle_pose


def test_straight_and_arc_closed_forms():
    a = AlignmentBuilder().straight(100).clothoid(1e-9 + 50, to_radius=500).arc(500 * math.pi / 2).build()
    assert a.at(50).x == pytest.approx(50) and a.at(50).y == pytest.approx(0)
    # full circle of radius R returns to start
    b = AlignmentBuilder().arc(2 * math.pi * 300, radius=300, left=True).build()
    p = b.at(b.length)
    assert p.x == pytest.approx(0, abs=1e-7) and p.y == pytest.approx(0, abs=1e-7)
    assert b.at(math.pi * 300).y == pytest.approx(600, abs=1e-7)


def test_clothoid_continuity_and_fresnel_reference():
    from scipy.special import fresnel
    L, R = 120.0, 400.0
    a = AlignmentBuilder().clothoid(L, to_radius=R).build()
    # clothoid parameter A^2 = R L ; x = A sqrt(pi) C(t), t = s/(A sqrt(pi))
    A = math.sqrt(R * L)
    t = L / (A * math.sqrt(math.pi))
    S, C = fresnel(t)
    p = a.at(L)
    assert p.x == pytest.approx(A * math.sqrt(math.pi) * C, abs=1e-9)
    assert p.y == pytest.approx(A * math.sqrt(math.pi) * S, abs=1e-9)
    assert p.curvature == pytest.approx(1 / R)


def test_element_joins_are_c1_continuous():
    a = (AlignmentBuilder().straight(100).clothoid(80, to_radius=600).arc(300).clothoid(80, to_radius=math.inf)
         .straight(100).build())
    for e in a.elements[1:]:
        before, after = a.at(e.s0 - 1e-7), a.at(e.s0 + 1e-7)
        assert math.hypot(after.x - before.x, after.y - before.y) < 1e-6
        assert after.heading == pytest.approx(before.heading, abs=1e-8)


def test_distance_independent_of_sampling_density():
    a = (AlignmentBuilder().straight(100).clothoid(80, to_radius=300).arc(400).clothoid(80, to_radius=math.inf)
         .straight(100).build())
    lengths = []
    for step in (20.0, 5.0, 1.0, 0.25):
        pts = a.sample(step)
        xy = np.array([(p.x, p.y) for p in pts])
        lengths.append(np.sum(np.hypot(*np.diff(xy, axis=0).T)))
    # polyline length converges to analytic chainage from below
    assert lengths[-1] == pytest.approx(a.length, rel=1e-6)
    assert all(l2 >= l1 - 1e-9 for l1, l2 in zip(lengths, lengths[1:]))


def test_vertical_curve_elevation_exact():
    a = (AlignmentBuilder().straight(1000).grade(0, 0.0).vertical_curve(500, 0.0, 0.02, 200).build())
    # before curve flat, after curve: z = (s - 500) * 0.02 + (area under ramp) -> parabola
    assert a.elevation(399) == pytest.approx(0.0)
    assert a.elevation(600) == pytest.approx(0.5 * 200 * 0.02)
    assert a.elevation(800) == pytest.approx(2.0 + 200 * 0.02)
    assert a.grade(500) == pytest.approx(0.01)


def test_bogie_articulation_on_curve():
    R, tc = 300.0, 12.44
    a = AlignmentBuilder().arc(1000, radius=R).build()
    p = vehicle_pose(a, 500.0, tc, 0.5585, odometer=10.0)
    # each bogie yaws by half the subtended angle relative to the chord
    half = tc / (2 * R)
    assert p.bogie_yaw_relative[0] == pytest.approx(+half, rel=1e-6)
    assert p.bogie_yaw_relative[1] == pytest.approx(-half, rel=1e-6)
    assert p.wheel_angle == pytest.approx(10.0 / 0.5585)


def test_superelevation_and_speed_limits():
    a = (AlignmentBuilder().straight(100).cant(0, 0.0).cant(100, 0.15).speed_limit(0, 40.0).speed_limit(80, 25.0)
         .build())
    assert a.at(50).cant == pytest.approx(0.075)
    assert a.at(100).cant_angle == pytest.approx(math.asin(0.1))
    assert a.speed_limit(79) == 40.0 and a.speed_limit(81) == 25.0
