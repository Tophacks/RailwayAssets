# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import math

import pytest

from railwayassets.physics.core import units as u
from railwayassets.physics.resistance import DavisCoefficients, modified_davis_mechanical, davis_aero_c, gradient_force, curve_resistance
from railwayassets.physics.adhesion import curtius_kniffler, AdhesionModel
from railwayassets.physics import lateral
from railwayassets.physics.core.constants import G


def test_unit_conversions_roundtrip():
    assert u.kmh_to_ms(201) == pytest.approx(55.8333, rel=1e-4)
    assert u.ms_to_kmh(u.kmh_to_ms(123.4)) == pytest.approx(123.4)
    assert u.hp_to_w(4200) == pytest.approx(3.13194e6, rel=1e-5)
    assert u.mph_to_ms(125) == pytest.approx(55.88, rel=1e-4)
    assert u.lbf_to_n(65000) == pytest.approx(289134, rel=1e-4)  # data sheet rounds to 290 kN
    assert u.celsius_to_kelvin(15) == pytest.approx(288.15)


def test_davis_equation_terms():
    d = DavisCoefficients(1000.0, 10.0, 5.0, 1.0)
    v = 40.0
    assert d.resistance(v, leading=True) == pytest.approx(1000 + 400 + 5 * 1600)
    assert d.resistance(-v, leading=False) == pytest.approx(1000 + 400 + 1600)
    assert d.resistance(v, leading=True, v_air=50.0) == pytest.approx(1000 + 400 + 5 * 2500)


def test_modified_davis_conversion():
    # 100 short-ton car, 4 axles: A = 0.6*100 + 80 = 140 lbf; B = 1 lbf/mph
    a, b = modified_davis_mechanical(100 * u.SHORT_TON, 4)
    assert a == pytest.approx(140 * u.LBF)
    assert b == pytest.approx(1.0 * u.LBF / u.MPH)
    # Davis lead coefficient: 0.0024 * 100 ft^2 = 0.24 lbf/mph^2
    assert davis_aero_c(100 * u.FOOT ** 2, True) == pytest.approx(0.24 * u.LBF_PER_MPH2)


def test_gradient_force_sign_and_magnitude():
    m = 1e5
    assert gradient_force(m, 0.02) == pytest.approx(-m * G * math.sin(math.atan(0.02)))
    assert gradient_force(m, -0.02) == pytest.approx(-gradient_force(m, 0.02))
    assert gradient_force(m, 0.0) == 0.0


def test_curve_resistance_models():
    m = 1e5
    # Röckl at 500 m: 650/445 N/kN
    assert curve_resistance(m, 500, "rockl") == pytest.approx(650 / 445 * 1e-3 * m * G)
    assert curve_resistance(m, 200, "rockl") == pytest.approx(500 / 170 * 1e-3 * m * G)
    assert curve_resistance(m, math.inf) == 0.0
    # AREMA: 0.8 lbf/ton/degree, R = 5729.65 ft ~ 1 degree
    r = 5729.65 * u.FOOT
    assert curve_resistance(u.SHORT_TON, r, "arema") == pytest.approx(0.8 * u.LBF, rel=1e-3)


def test_adhesion_curve_and_conditions():
    assert curtius_kniffler(0.0) == pytest.approx(0.161 + 7.5 / 44)
    assert curtius_kniffler(u.kmh_to_ms(100)) < curtius_kniffler(0.0)
    dry, wet, ice = (AdhesionModel(c, 1.0).mu(0) for c in ("dry", "wet", "ice"))
    assert dry > wet > ice
    assert AdhesionModel("dry", 1.0).limit(1e6, 0.0) == pytest.approx(curtius_kniffler(0) * 1e6)


def test_lateral_acceleration():
    v, r = 30.0, 600.0
    assert lateral.lateral_acceleration(v, 1 / r) == pytest.approx(1.5)
    # at equilibrium speed the unbalanced acceleration vanishes
    cant = 0.1
    veq = lateral.equilibrium_speed(1 / r, cant)
    assert abs(lateral.unbalanced_lateral_acceleration(veq, 1 / r, cant)) < 0.01  # small-angle residual
    assert lateral.unbalanced_lateral_acceleration(2 * veq, 1 / r, cant) > 0.3
