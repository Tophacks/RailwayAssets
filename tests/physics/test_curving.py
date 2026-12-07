# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Closed-form and limit-case tests for curving/cant helpers and vehicle articulation on arcs."""
import math

import pytest

from railwayassets.geometry.alignment import AlignmentBuilder
from railwayassets.geometry.kinematics import vehicle_pose
from railwayassets.physics import lateral as lat
from railwayassets.physics.core.constants import G, RAIL_CENTRE_DISTANCE as E
from railwayassets.physics.lateral import curving as cv


def test_exact_balance_speed_gives_zero_lateral_acceleration():
    for R, c in ((600.0, 0.1), (190.0, 0.15), (2000.0, 0.05)):
        v = cv.balance_speed_exact(R, c)
        assert cv.passenger_lateral_acceleration(v, R, c) == pytest.approx(0.0, abs=1e-9)


def test_small_angle_and_exact_balance_speeds_agree():
    # the linear (cant/e) form and the exact form differ only at second order in cant/e
    R, c = 600.0, 0.1
    v_lin = math.sqrt(G * R * c / E)
    assert cv.balance_speed_exact(R, c) == pytest.approx(v_lin, rel=5e-3)
    assert lat.equilibrium_speed(1 / R, c) == pytest.approx(v_lin)


def test_speed_for_deficiency_roundtrip_and_zero_deficiency():
    R, c, d = 600.0, 0.1, 0.1
    v = cv.speed_for_deficiency(R, c, d)
    assert lat.cant_deficiency(v, 1 / R, c) == pytest.approx(d)
    assert cv.speed_for_deficiency(R, c, 0.0) == pytest.approx(lat.equilibrium_speed(1 / R, c))
    assert cv.required_cant(v, R, d) == pytest.approx(c)
    assert cv.speed_for_deficiency(math.inf, 0.0, d) == math.inf


def test_deficiency_gives_lateral_acceleration_g_d_over_e():
    # at cant deficiency d the (small-angle) unbalanced lateral acceleration is g d / e
    R, c, d = 800.0, 0.08, 0.075
    v = cv.speed_for_deficiency(R, c, d)
    assert cv.passenger_lateral_acceleration(v, R, c) == pytest.approx(G * d / E, rel=0.02)


def test_speed_limits_from_cant_on_built_alignment():
    R, L = 600.0, 120.0
    b = (AlignmentBuilder("c").straight(500).clothoid(L, to_radius=R).arc(800).clothoid(L, to_radius=math.inf).straight(500))
    s_arc0, s_arc1 = 500 + L, 500 + L + 800
    b.cant(500, 0.0).cant(s_arc0, 0.1).cant(s_arc1, 0.1).cant(s_arc1 + L, 0.0)
    al = b.build()
    lim = cv.cant_speed_limits(al, 0.1, v_cap=50.0, step=5.0)
    assert lim[0] == (0.0, 50.0)
    import bisect

    def at(s):
        return lim[bisect.bisect_right([a for a, _ in lim], s) - 1][1]

    v_arc = cv.speed_for_deficiency(R, 0.1, 0.1)
    assert all(at(s) == pytest.approx(v_arc) for s in (s_arc0 + 10, 0.5 * (s_arc0 + s_arc1), s_arc1 - 10))
    assert at(300.0) == 50.0 and at(500.0 + 30.0) <= 50.0
    # transitions are never faster than the circular curve would allow at full cant... and never above the cap
    assert all(v <= 50.0 + 1e-9 for _, v in lim)
    # exit tangent returns to the cap
    assert lim[-1][1] == 50.0


def test_curve_resistance_envelope_brackets_models():
    m = 4e5
    e = cv.curve_resistance_envelope(m, 600.0)
    assert e["low"] < min(e["rockl"], e["arema"]) <= max(e["rockl"], e["arema"]) < e["high"]
    assert e["low"] == pytest.approx(0.5 * min(e["rockl"], e["arema"]))


@pytest.mark.parametrize("R,tc", [(190.0, 12.44), (76.0, 12.44), (600.0, 18.136), (190.0, 18.136)])
def test_vehicle_pose_on_arc_matches_closed_form(R, tc):
    al = AlignmentBuilder("arc").straight(50).clothoid(60, to_radius=R).arc(1500).build()
    s = 50 + 60 + 400.0
    p = vehicle_pose(al, s, tc, 0.5)
    # bogie yaw relative to the chord is asin(tc / 2R) at each pivot (opposite signs)
    assert abs(p.bogie_yaw_relative[0]) == pytest.approx(cv.bogie_yaw_on_arc(R, tc), rel=1e-6)
    assert p.bogie_yaw_relative[0] == pytest.approx(-p.bogie_yaw_relative[1], rel=1e-6)
    # body mid-point sits inside the track centre line by the mid-chord offset
    cx, cy = R * -math.sin(0), 0
    ctr = al.at(s)
    # distance from the arc centre of the body centre = sqrt(R^2 - (tc/2)^2)
    nx, ny = -math.sin(ctr.heading), math.cos(ctr.heading)       # left normal, centre of a left curve
    ox, oy = ctr.x + R * nx, ctr.y + R * ny
    d = math.hypot(p.centre[0] - ox, p.centre[1] - oy)
    assert R - d == pytest.approx(cv.mid_chord_offset(R, tc), rel=1e-6)


def test_curve_scale_and_none_model_in_l1():
    from railwayassets.geometry.alignment import Alignment
    from railwayassets.physics import Environment, TrainL1
    from railwayassets.registry import load_consist
    c = load_consist("via-rail.venture-standard-6")
    al = AlignmentBuilder("o").straight(10).clothoid(40, to_radius=300.0).arc(5000).build()
    def run(**kw):
        tr = TrainL1(c, al, Environment(), s0=300.0, v0=20.0, dt=0.1, **kw)
        return tr.last.curve
    base = run()
    assert base > 0
    assert run(curve_scale=1.5) == pytest.approx(1.5 * base)
    assert run(curve_model="none") == 0.0
