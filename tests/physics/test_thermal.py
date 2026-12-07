# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Closed-form and limit-case tests of the traction-motor thermal model (physics/traction/thermal.py)."""
import dataclasses
import math

import pytest

from railwayassets.geometry.alignment import Alignment
from railwayassets.physics import Environment, TrainL1
from railwayassets.physics.traction.thermal import MotorThermal, ThermalParams
from railwayassets.registry import load_consist


def test_continuous_rating_reaches_t_start_at_full_cooling():
    for alpha in (0.0, 0.0039):
        p = ThermalParams(alpha=alpha)
        m = MotorThermal(p)
        f_cont = p.continuous_fraction * p.f_max
        v = p.v_cool
        # iron loss at v_cool is part of the definition of the rated cooling conductance
        assert m.steady_temperature(f_cont, v) == pytest.approx(p.t_start, rel=1e-12)


def test_exponential_step_is_independent_of_dt_and_matches_closed_form():
    p = ThermalParams(alpha=0.0)
    f, v = 0.4 * p.f_max, 20.0
    a, b = MotorThermal(p), MotorThermal(p)
    for _ in range(600):
        a.step(f, v, 1.0)
    for _ in range(60):
        b.step(f, v, 10.0)
    assert a.T == pytest.approx(b.T, rel=1e-12)
    ref = MotorThermal(p)
    tss = ref.steady_temperature(f, v)
    expected = tss + (p.t_amb - tss) * math.exp(-600.0 * ref.cooling(v) / p._c)
    assert a.T == pytest.approx(expected, rel=1e-12)


def test_time_constant_is_c_over_h_at_full_cooling():
    p = ThermalParams(alpha=0.0, tau_thermal=1000.0)
    m = MotorThermal(p)
    f, v = 0.5 * p.f_max, p.v_cool
    tss = m.steady_temperature(f, v)
    t = 0.0
    while (m.T - p.t_amb) < (1 - math.exp(-1)) * (tss - p.t_amb):
        m.step(f, v, 1.0)
        t += 1.0
    assert t == pytest.approx(1000.0, abs=1.5)


def test_stalled_motor_runs_hotter_than_a_ventilated_one():
    p = ThermalParams()
    m = MotorThermal(p)
    f = 0.4 * p.f_max
    assert m.steady_temperature(f, 0.5) > m.steady_temperature(f, p.v_cool)


def test_derate_curve():
    p = ThermalParams()
    m = MotorThermal(p)
    assert m.derate(p.t_start - 5) == 1.0 and m.derate(p.t_start) == 1.0
    assert m.derate(p.t_trip) == 0.0 and m.derate(p.t_trip + 10) == 0.0
    mid = 0.5 * (p.t_start + p.t_trip)
    assert m.derate(mid) == pytest.approx(0.5)


def test_copper_resistance_feedback_runaway_limit():
    # with alpha > 0 the loss grows with temperature: beyond P0 alpha >= h there is no steady state
    p = ThermalParams(alpha=0.0039)
    m = MotorThermal(p)
    f_ok = 0.9 * p.continuous_fraction * p.f_max
    f_bad = 3.0 * p.f_max                                     # silly force: P0 alpha > h
    assert m.steady_temperature(f_ok, p.v_cool) is not None
    assert m.steady_temperature(f_bad, p.v_cool) is None
    t0 = m.T
    for _ in range(200):
        m.step(f_bad, p.v_cool, 5.0)
    assert m.T > t0 + 500.0                                    # unbounded growth (the derating then has to intervene)


def test_closed_loop_with_derating_settles_at_the_scalar_equilibrium():
    # demand beyond the continuous rating: force = d(T) * demand; equilibrium solves d(T) F_dem = F(T) with F(T) the force whose steady
    # temperature is T (alpha = 0: P ~ F^2), i.e. F = F_cont sqrt((T - T_amb) / (T_start - T_amb)) for full cooling and no iron loss
    p = ThermalParams(alpha=0.0, iron_loss_fraction=0.0)
    m = MotorThermal(p)
    f_dem, v = 0.9 * p.f_max, p.v_cool
    f_cont = p.continuous_fraction * p.f_max
    for _ in range(40000):
        m.step(m.derate() * f_dem, v, 1.0)
    T = m.T
    f_applied = m.derate(T) * f_dem
    assert f_applied == pytest.approx(f_cont * math.sqrt((T - p.t_amb) / (p.t_start - p.t_amb)), rel=1e-6)
    assert p.t_start < T < p.t_trip and f_applied < f_dem


def test_l1_default_has_no_thermal_effect_and_derating_reduces_traction():
    cons = load_consist("via-rail.venture-standard-6")
    track = Alignment.straight(100000.0, gradient=0.03)
    def run(**kw):
        tr = TrainL1(cons, track, Environment(), dt=0.5, integrator="rk4", **kw)
        tr.set_reverser(1); tr.set_throttle(1.0)
        tr.run(1500.0)
        return tr
    base = run()
    assert base.telemetry()["motor_temp_k"] is None and base.telemetry()["derate"] == 1.0
    hot = run(motor_thermal=ThermalParams(continuous_fraction=0.35, tau_thermal=300.0))
    tel = hot.telemetry()
    assert tel["derate"] < 1.0 and tel["motor_temp_k"] > ThermalParams().t_start
    assert hot.velocity < base.velocity                       # less tractive effort, lower balancing speed on the grade
    cold = run(motor_thermal=ThermalParams(continuous_fraction=1.0))
    assert cold.velocity == pytest.approx(base.velocity, rel=1e-6)   # rating above the maximum effort: never derates
