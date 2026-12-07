# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Closed-form and limit-case tests of the wheelset slip/slide model (physics/adhesion/creep.py)."""
import math

import pytest

from railwayassets.physics.adhesion.creep import (Wheelset, WheelsetParams, WspController, creep_force_coefficient, run_braking,
                                                  run_traction, steady_creep)

XC = 0.02


def test_creep_law_shape():
    mu = 0.3
    assert creep_force_coefficient(XC, mu, XC) == pytest.approx(mu)                  # peak at xi_c
    assert creep_force_coefficient(-0.01, mu, XC) == pytest.approx(-creep_force_coefficient(0.01, mu, XC))
    h = 1e-7
    assert creep_force_coefficient(h, mu, XC) / h == pytest.approx(2 * mu / XC, rel=1e-6)   # initial slope
    xs = [0.002 * k for k in range(1, 500)]
    vals = [creep_force_coefficient(x, mu, XC) for x in xs]
    assert max(vals) == pytest.approx(mu, rel=1e-3) and vals[-1] < 0.1 * mu          # falls well past the peak
    assert creep_force_coefficient(1.0, mu, XC) == pytest.approx(mu * 2 * XC / (1 + XC ** 2))


def test_steady_creep_inverts_the_law():
    for phi in (0.1, 0.5, 0.9, 1.0):
        xi = steady_creep(phi, XC)
        assert creep_force_coefficient(xi, 1.0, XC) == pytest.approx(phi)
    with pytest.raises(ValueError):
        steady_creep(1.1, XC)


def test_traction_below_peak_settles_at_closed_form_creep():
    # huge mass -> constant speed; constant mu -> a pure first-order wheel mode towards xi*
    p = WheelsetParams(mass=1e9, speed_dependent_mu=False, xi_c=XC)
    phi = 0.6
    rec = run_traction(p, 20.0, phi, 3.0, ramp=0.0)
    assert rec["xi"][-1] == pytest.approx(steady_creep(phi, XC), rel=2e-3)
    assert rec["max_abs_creep"] <= steady_creep(phi, XC) * 1.001                    # monotone approach, no overshoot


def test_traction_above_peak_runs_away_without_protection_and_is_held_with_it():
    p = WheelsetParams(mass=1e4, condition="dry")
    free = run_traction(p, 10.0, 1.2, 10.0)
    assert free["max_abs_creep"] > 0.5 and free["mean_F_over_mu_max_N"] < 0.4
    held = run_traction(p, 10.0, 1.2, 10.0, WspController())
    assert held["max_abs_creep"] < 0.1
    assert held["mean_F_over_mu_max_N"] > 0.85                                     # the protected axle uses most of the peak


def test_below_peak_demand_is_untouched_by_protection():
    p = WheelsetParams(mass=1e4, condition="wet")
    a = run_traction(p, 10.0, 0.6, 5.0)
    b = run_traction(p, 10.0, 0.6, 5.0, WspController())
    assert a["mean_F_over_mu_max_N"] == pytest.approx(b["mean_F_over_mu_max_N"], rel=1e-9)


def test_locked_wheel_decelerates_at_sliding_force():
    # constant mu, wheel locked by a huge brake torque: decel = mu_max (N/m) 2 xi_c / (1 + xi_c^2); stopping distance v^2 / (2 a)
    p = WheelsetParams(mass=1e4, speed_dependent_mu=False, condition="dry")
    v0 = 20.0
    res = run_braking(p, v0, demand_decel=20.0, t_max=200.0, ramp=0.05)
    a_slide = p.mu_max(0.0) * (p.normal_load / p.mass) * 2 * XC / (1 + XC ** 2)
    assert res["stop_distance_m"] == pytest.approx(v0 ** 2 / (2 * a_slide), rel=0.03)
    assert res["locked_time_s"] > 0.9 * res["stop_time_s"]


def test_braking_below_peak_matches_constant_deceleration():
    p = WheelsetParams(mass=1e4, speed_dependent_mu=False, condition="dry")
    v0, a = 25.0, 0.8
    res = run_braking(p, v0, a, WspController(), ramp=0.05)
    # the wheel's rotational inertia also has to be decelerated by the brake torque: a_eff = a m / (m + J / r^2)
    a_eff = a * p.mass / (p.mass + p.inertia / p.radius ** 2)
    assert res["stop_distance_m"] == pytest.approx(v0 ** 2 / (2 * a_eff), rel=0.01)
    assert res["locked_time_s"] < 0.05           # only the final instants, as the wheel stops with the vehicle


def test_protection_shortens_the_stop_on_low_adhesion():
    p = WheelsetParams(mass=1e4, condition="leaves")
    free = run_braking(p, 27.8, 1.5)
    held = run_braking(p, 27.8, 1.5, WspController())
    assert held["stop_distance_m"] < 0.35 * free["stop_distance_m"]


def test_wheelset_state_energy_sanity():
    # torque-free rolling at creep 0 keeps speed constant
    p = WheelsetParams(mass=1e4, f_res=0.0)
    ws = Wheelset(p, 15.0)
    for _ in range(1000):
        ws.step(0.0)
    assert ws.v == pytest.approx(15.0, abs=1e-9) and ws.w * p.radius == pytest.approx(15.0, abs=1e-9)
