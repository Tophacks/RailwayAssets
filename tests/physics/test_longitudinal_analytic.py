# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Mathematical verification of the longitudinal models against closed-form solutions."""
import math

import numpy as np
import pytest

from railwayassets.geometry import Alignment
from railwayassets.physics import TrainL1, TrainL2, Environment
from railwayassets.physics.core.constants import G
from tests.conftest import synthetic_consist

TRACK = Alignment.straight(100000.0)


def test_constant_force_acceleration_matches_kinematics():
    c = synthetic_consist(mass=1e5)
    tr = TrainL1(c, TRACK, dt=0.1, integrator="rk4")
    tr.controls.external_force = 1e5  # 1 m/s^2
    tr.run(20.0)
    assert tr.velocity == pytest.approx(20.0, rel=1e-9)
    assert tr.position == pytest.approx(0.5 * 1.0 * 20.0 ** 2, rel=1e-9)
    assert tr.acceleration == pytest.approx(1.0, rel=1e-9)


def test_rotary_allowance_reduces_acceleration():
    c = synthetic_consist(mass=1e5, rotary=0.25)
    tr = TrainL1(c, TRACK, dt=0.1)
    tr.controls.external_force = 1.25e5
    tr.run(10.0)
    assert tr.velocity == pytest.approx(10.0, rel=1e-9)


def test_constant_deceleration_stopping_distance():
    # instantaneous full emergency brake at 1.2 m/s^2 from 30 m/s
    c = synthetic_consist(mass=1e5, brake=(0.9, 1.2))
    tr = TrainL1(c, TRACK, v0=30.0, dt=0.01, integrator="rk4", environment=Environment("dry"))
    tr.emergency_brake(True)
    tr.run(40.0)
    assert tr.velocity == 0.0 and tr.stationary
    assert tr.position == pytest.approx(30.0 ** 2 / (2 * 1.2), rel=2e-3)


def test_no_reversal_after_stop_on_level():
    c = synthetic_consist(mass=1e5)
    tr = TrainL1(c, TRACK, v0=5.0, dt=0.5)
    tr.set_train_brake(1.0)
    tr.run(30.0)
    s_stop = tr.position
    tr.run(30.0)
    assert tr.velocity == 0.0 and tr.position == s_stop


def test_gradient_acceleration_without_brakes():
    grade = 0.02
    track = Alignment.straight(100000.0, gradient=grade)
    c = synthetic_consist(mass=1e5, holding=0.0)
    tr = TrainL1(c, track, s0=50000.0, dt=0.1)
    tr.run(10.0)
    a = -G * math.sin(math.atan(grade))
    assert tr.velocity == pytest.approx(a * 10.0, rel=1e-9)
    assert tr.velocity < 0  # rolls back downhill


def test_holding_brake_on_incline_is_exact_and_release_rolls_away():
    track = Alignment.straight(100000.0, gradient=0.03)
    c = synthetic_consist(mass=1e5, holding=1.0)  # capacity 1 m/s^2 > g sin(1.7 deg)=0.294
    tr = TrainL1(c, track, s0=50000.0, dt=0.1)
    tr.set_parking_brake(True)
    tr.run(60.0)
    assert tr.velocity == 0.0 and tr.position == 50000.0
    tr.set_parking_brake(False)
    tr.run(5.0)
    assert tr.velocity < -1.0


def test_insufficient_holding_capacity_slides():
    track = Alignment.straight(100000.0, gradient=0.05)
    c = synthetic_consist(mass=1e5, holding=0.2)  # 0.2 < g sin(2.86 deg)=0.49
    tr = TrainL1(c, track, s0=50000.0, dt=0.1)
    tr.set_parking_brake(True)
    tr.run(5.0)
    a = -(G * math.sin(math.atan(0.05)) - 0.2)
    assert tr.velocity == pytest.approx(a * 5.0, rel=1e-6)


def test_traction_power_and_effort_limits():
    c = synthetic_consist(mass=1e5, te_max=200e3, power=2e6, eta=1.0)
    tr = TrainL1(c, TRACK, dt=0.05, environment=Environment("dry"))
    tr.set_throttle(1.0)
    tr.step()
    assert tr.last.traction == pytest.approx(200e3, rel=1e-6)  # effort limited at low speed
    tr.run(200.0)
    v = tr.velocity
    assert tr.last.traction * v == pytest.approx(2e6, rel=1e-6)  # power limited at speed


def test_adhesion_limits_traction_on_ice():
    from railwayassets.physics.adhesion import AdhesionModel
    c = synthetic_consist(mass=1e5, te_max=400e3, power=4e6)
    env = Environment("ice")
    tr = TrainL1(c, TRACK, dt=0.05, environment=env)
    tr.set_throttle(1.0)
    tr.step()
    lim = AdhesionModel("ice", 0.95).limit(1e5 * G, tr.velocity)
    assert tr.last.traction == pytest.approx(lim, rel=1e-3)
    assert tr.last.wheel_slip


def test_reverse_movement():
    c = synthetic_consist(mass=1e5)
    tr = TrainL1(c, TRACK, s0=1000.0, dt=0.1)
    tr.set_reverser(-1)
    tr.set_throttle(0.5)
    tr.run(20.0)
    assert tr.velocity < 0 and tr.position < 1000.0


def test_davis_resistance_coasting_matches_ode_reference():
    from railwayassets.physics.numerical import solve_reference
    A, B, C = 2000.0, 50.0, 8.0
    c = synthetic_consist(mass=2e5, davis=(A, B, C, C))
    tr = TrainL1(c, TRACK, v0=40.0, dt=0.5, integrator="rk4")
    tr.run(100.0)
    ref = solve_reference(lambda t, y: np.array([y[1], -(A + B * y[1] + C * y[1] ** 2) / 2e5]), 0.0, np.array([0.0, 40.0]), 100.0)
    assert tr.velocity == pytest.approx(ref[1], rel=1e-8)
    assert tr.position == pytest.approx(ref[0], rel=1e-8)


@pytest.mark.parametrize("integrator,order", [("euler", 1), ("heun", 2), ("rk4", 4)])
def test_time_step_convergence_order(integrator, order):
    A, B, C = 2000.0, 50.0, 8.0
    c = synthetic_consist(mass=2e5, davis=(A, B, C, C))
    from railwayassets.physics.numerical import solve_reference
    ref = solve_reference(lambda t, y: np.array([y[1], -(A + B * y[1] + C * y[1] ** 2) / 2e5]), 0.0, np.array([0.0, 40.0]), 60.0)
    errs = []
    for dt in (2.0, 1.0):
        tr = TrainL1(c, TRACK, v0=40.0, dt=dt, integrator=integrator)
        tr.run(60.0)
        errs.append(abs(tr.position - ref[0]))
    observed = math.log2(errs[0] / errs[1])
    assert observed == pytest.approx(order, abs=0.35)


def test_energy_accounting_closure_l1():
    c = synthetic_consist(n_cars=3, mass=6e4, davis=(800.0, 10.0, 6.0, 1.0), rotary=0.1)
    track = (Alignment.straight(100000.0, gradient=0.005))
    tr = TrainL1(c, track, dt=0.1, integrator="rk4")
    ke0 = tr.kinetic_energy()
    tr.set_throttle(1.0); tr.run(150.0)
    tr.set_throttle(0.0); tr.set_train_brake(0.6); tr.run(150.0)
    e = tr.energy()
    scale = e["traction"]
    assert tr.energy_balance_error(ke0) / scale < 1e-6


def test_brake_propagation_delay_along_train():
    c = synthetic_consist(n_cars=5, mass=5e4, length=25.0, prop_speed=250.0, delay=0.5, brake_tau=(1.0, 3.0))
    tr = TrainL1(c, TRACK, v0=20.0, dt=0.01)
    tr.emergency_brake(True)
    tr.run(0.6)
    cyl = tr.brakes.cylinder
    assert cyl[0] > 0.0          # loco (controlling) already applying
    assert cyl[-1] == 0.0        # rear car (125 m away: 0.5 + 0.5 s) not yet
    tr.run(1.0)
    assert all(x > 0 for x in tr.brakes.cylinder)
    assert tr.brakes.cylinder[0] > tr.brakes.cylinder[-1]
