# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Limit-case and closed-form tests of the brake-pipe pressure model (physics/braking/brake_pipe.py)."""
import dataclasses
import math

import numpy as np
import pytest

from railwayassets.geometry.alignment import Alignment
from railwayassets.physics import Environment, TrainL2
from railwayassets.physics.braking.brake_pipe import BrakePipeParams, BrakePipeSystem
from railwayassets.physics.braking.pneumatic import BrakeVehicleParams
from railwayassets.registry import load_consist


def system(n=7, **kw):
    vp = [BrakeVehicleParams(1e5, 0.7, 2.0, 4.0, 0.0)] * n
    return BrakePipeSystem(vp, [25.0 * i for i in range(n)], 250.0, 0.5, spacing=[25.0] * (n - 1), **kw)


def run(b, t_end, dt=0.1, t0=0.0):
    t = t0
    for _ in range(int(round(t_end / dt))):
        b.update(t, dt)
        t += dt
    return t


def test_emergency_equalisation_closed_form():
    # AR and BC equalise at p0 Va/(Va+Vc); the cylinder fraction is then exactly 1 by definition
    b = system(1)
    b.command(0.0, 1.0)
    run(b, 40.0)
    p = b.params
    assert b.p_bc[0] == pytest.approx(p.p0 * p.v_ar / (p.v_ar + p.v_bc), rel=5e-3)
    assert b.p_ar[0] == pytest.approx(b.p_bc[0], rel=5e-3)
    assert b.cylinder[0] == pytest.approx(1.0, abs=5e-3)


@pytest.mark.parametrize("f", [0.25, 0.5, 0.7, 0.9])
def test_graduated_service_closed_form(f):
    # the valve laps at p_ar = p_bp + deadband and Vc p_bc = Va (p0 - p_ar): cylinder fraction = f for the head-end target
    b = system(4)
    b.command(0.0, f)
    run(b, 120.0)
    assert b.cylinder[0] == pytest.approx(f, abs=0.01)
    assert b.cylinder[-1] == pytest.approx(f, abs=0.01)
    p = b.params
    assert b.p_bc[0] == pytest.approx(p.v_ar / p.v_bc * (p.p0 - b.p_ar[0]), rel=5e-3)     # isothermal mass balance


def test_air_content_conserved_when_closed_and_equalises():
    p = dataclasses.replace(BrakePipeParams(), head_conductance=0.0, head_recharge=0.0, emergency_vent=0.0, valve_gain=0.0,
                            release_gain=0.0, feed_gain=0.0)
    b = system(12, params=p)
    b.p_bp = b.p_bp + 40e3 * np.sin(np.linspace(0, 3, 12))
    b.p_ar = b.p_bp.copy()                                  # keep triple valves lapped
    a0 = b.air_content()
    mean0 = float(b.p_bp.mean())
    run(b, 30.0, dt=0.05)
    assert b.air_content() == pytest.approx(a0, rel=1e-9)
    # friction damps the waves: nodes approach their common mean
    assert float(np.ptp(b.p_bp)) < 0.05 * 40e3
    assert float(b.p_bp.mean()) == pytest.approx(mean0, rel=1e-9)


def test_wave_speed_equals_design_value_in_the_low_damping_limit():
    # closed line, light damping: the half-amplitude front of a pressure step travels at c = dx / sqrt(L C) = 250 m/s (+/- 5 %).
    # (With the default damping ratio the front is attenuated and arrives later: see Experiment M1.)
    p = dataclasses.replace(BrakePipeParams(), zeta=0.02, head_conductance=0.0, head_recharge=0.0, emergency_vent=0.0,
                            valve_gain=0.0, release_gain=0.0, feed_gain=0.0)
    n = 41
    b = system(n, params=p)
    b.p_bp[:] = p.p0
    b.p_bp[0] += 100e3
    b.p_ar = b.p_bp.copy()
    t, arr = 0.0, {}
    for _ in range(4000):
        b.update(t, 0.005)
        t += 0.005
        for k in (5, 25):
            if k not in arr and b.p_bp[k] > p.p0 + 0.1 * 100e3:
                arr[k] = t
        if len(arr) == 2:
            break
    speed = 20 * 25.0 / (arr[25] - arr[5])
    assert speed == pytest.approx(250.0, rel=0.05)


def test_release_recharges_and_releases():
    b = system(5)
    b.command(0.0, 0.8)
    t = run(b, 60.0)
    assert b.cylinder[-1] > 0.75
    b.command(t, 0.0)
    run(b, 400.0, t0=t)
    assert max(b.cylinder) < 0.01
    assert float(b.p_bp.min()) == pytest.approx(b.params.p0, rel=0.01)
    assert float(b.p_ar.min()) > 0.95 * b.params.p0


def test_emergency_is_faster_than_service_and_front_before_rear():
    e, s = system(8), system(8)
    e.command(0.0, 1.0)
    s.command(0.0, 0.7)
    te = ts = None
    t = 0.0
    for _ in range(400):
        e.update(t, 0.02); s.update(t, 0.02); t += 0.02
        if te is None and e.cylinder[-1] > 0.5: te = t
        if ts is None and s.cylinder[-1] > 0.35: ts = t
    assert te is not None and ts is not None and te < ts
    assert e.cylinder[0] >= e.cylinder[-1]


def test_state_roundtrip():
    b = system(4)
    b.command(0.0, 0.6)
    run(b, 5.0)
    st = b.state()
    c = system(4)
    c.command(0.0, 0.6)
    c.restore(st)
    run(b, 5.0, t0=5.0)
    run(c, 5.0, t0=5.0)
    assert np.allclose(b.p_bp, c.p_bp) and np.allclose(b.p_bc, c.p_bc)


def test_l2_with_pipe_model_stops_and_is_close_to_simple_model():
    cons = load_consist("via-rail.venture-standard-6")
    d = {}
    for m in ("simple", "pipe"):
        tr = TrainL2(cons, Alignment.straight(100000.0), Environment(), v0=44.0, brake_model=m, dt=0.01)
        tr.emergency_brake(True)
        while not tr.stationary and tr.t < 200:
            tr.step()
        assert tr.stationary
        d[m] = tr.odometer
    # same ESTIMATED nominal behaviour by construction of the defaults, not an independent validation
    assert d["pipe"] == pytest.approx(d["simple"], rel=0.15)
