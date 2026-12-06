# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json

import numpy as np
import pytest

from railwayassets.geometry import Alignment
from railwayassets.physics import TrainL1, TrainL2, Environment, Simulation
from railwayassets.physics.couplers import CouplerModel
from tests.conftest import synthetic_consist

TRACK = Alignment.straight(100000.0)


def test_coupler_slack_and_sign():
    c = CouplerModel(1e7, 1e4, slack=0.02, travel=0.05)
    assert c.force(0.005, 0.0) == 0.0
    assert c.force(0.02, 0.0) == pytest.approx(1e7 * 0.01)
    assert c.force(-0.02, 0.0) == pytest.approx(-1e7 * 0.01)
    # damping cannot make an engaged tension spring push
    assert c.force(0.011, -10.0) == 0.0
    # solid beyond travel
    assert c.force(0.01 + 0.06, 0.0) > 1e7 * 0.06


def test_momentum_conservation_internal_forces_only():
    c = synthetic_consist(n_cars=4, mass=5e4)
    tr = TrainL2(c, TRACK, s0=1000.0, v0=10.0, dt=0.002)
    n = c.n
    tr._y[n:2 * n] += np.array([0.5, -0.3, 0.2, 0.0, -0.4])  # perturb velocities
    tr.stationary = False
    p0 = float(np.dot(tr._meq, tr._y[n:2 * n]))
    tr.run(5.0)
    p1 = float(np.dot(tr._meq, tr._y[n:2 * n]))
    assert p1 == pytest.approx(p0, rel=1e-12)


def test_coupler_forces_equal_opposite_and_steady_traction_split():
    c = synthetic_consist(n_cars=4, mass=5e4)
    tr = TrainL2(c, TRACK, dt=0.002)
    tr.controls.external_force = 0.0
    tr.set_throttle(1.0)
    tr.run(30.0)
    F = tr.last.traction
    m = tr._meq
    # quasi-steady: coupler behind vehicle i carries the force needed to accelerate vehicles i+1..n
    expected = F * m[1:].sum() / m.sum()
    assert tr.coupler_forces()[0] == pytest.approx(expected, rel=0.02)
    assert tr.coupler_forces()[-1] == pytest.approx(F * m[-1] / m.sum(), rel=0.05)


def test_level1_level2_agreement():
    c = synthetic_consist(n_cars=4, mass=5e4, davis=(600.0, 8.0, 5.0, 1.0))
    l1 = TrainL1(c, TRACK, dt=0.05)
    l2 = TrainL2(c, TRACK, dt=0.002)
    for t in (l1, l2):
        t.set_throttle(1.0); t.run(120.0)
    assert l2.velocity == pytest.approx(l1.velocity, rel=5e-3)
    assert l2.position == pytest.approx(l1.position, rel=5e-3)


def test_level2_energy_closure():
    c = synthetic_consist(n_cars=3, mass=5e4, davis=(600.0, 8.0, 5.0, 1.0))
    tr = TrainL2(c, TRACK, dt=0.002)
    ke0 = tr.kinetic_energy()
    tr.set_throttle(1.0); tr.run(40.0)
    tr.set_throttle(0.0); tr.set_train_brake(1.0); tr.run(40.0)
    assert tr.energy_balance_error(ke0) / tr.energy()["traction"] < 5e-3


def test_level2_stops_and_holds_on_grade():
    track = Alignment.straight(100000.0, gradient=0.02)
    c = synthetic_consist(n_cars=3, mass=5e4)
    tr = TrainL2(c, track, s0=5000.0, v0=10.0, dt=0.002)
    tr.set_train_brake(1.0)
    tr.run(40.0)
    assert tr.stationary
    s = tr.position
    tr.run(20.0)
    assert tr.position == s


def test_deterministic_replay_and_state_restore(tmp_path):
    from railwayassets.registry import load_consist
    track = Alignment.straight(30000.0, gradient=0.004)

    def make():
        env = Environment("wet", adhesion_variability=0.1, seed=42)
        return Simulation(load_consist("via-rail.venture-standard-6"), track, env, fidelity=1, dt=0.1)

    a = make(); a.set_throttle(1.0); a.advance(120.0)
    b = make(); b.set_throttle(1.0); b.advance(60.0)
    st = json.loads(json.dumps(b.save_state()))   # must be JSON-serialisable
    c = make(); c.restore_state(st); c.advance(60.0)
    assert c.position() == a.position() and c.velocity() == a.velocity()
    # export
    a.export_telemetry(tmp_path / "t.csv"); a.export_telemetry(tmp_path / "t.json")
    assert (tmp_path / "t.csv").stat().st_size > 1000


def test_real_consist_behaviour_responds_to_mass_grade_adhesion():
    from railwayassets.registry import load_consist
    from railwayassets.physics.core.consist import Consist
    base = load_consist("via-rail.venture-standard-6")

    def v_after(consist, grade=0.0, cond="dry", T=90.0):
        sim = Simulation(consist, Alignment.straight(30000.0, gradient=grade), Environment(cond), dt=0.1)
        sim.set_throttle(1.0); sim.advance(T)
        return sim.velocity()

    heavy = Consist(base.vehicles[:1] + base.vehicles[1:5] * 2 + base.vehicles[5:], "heavier")
    v0 = v_after(base)
    assert v_after(heavy) < v0
    assert v_after(base, grade=0.01) < v0
    assert v_after(base, cond="ice", T=20.0) < v_after(base, T=20.0)
