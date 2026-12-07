# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Smoke and consistency checks of the curving experiment (fast); heavy experiments are run by experiments/run_experiments.py."""
import importlib.util
import math
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("run_experiments", REPO / "experiments" / "run_experiments.py")
rx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rx)


@pytest.fixture(scope="module")
def exp_e():
    return rx.experiment_e()


def test_articulation_rows_match_closed_forms(exp_e):
    for r in exp_e["results_articulation"]:
        assert r["bogie_yaw_deg"] == pytest.approx(r["bogie_yaw_closed_form_deg"], rel=2e-4)


def test_speed_from_cant_rows_are_monotone(exp_e):
    for r in exp_e["results_speed_from_cant"]:
        v = [r[f"v_at_def_{d}mm_kmh"] for d in rx.SCENARIO_DEFICIENCIES_MM]
        assert v == sorted(v) and v[0] > r["balance_speed_kmh"]


def test_curve_resistance_bounds_order_the_curve_run(exp_e):
    by = {r["case"]: r for r in exp_e["results_curve_run"]}
    lo, mid, hi, none = (by["Rockl x0.5 (low bound)"], by["Rockl (default)"], by["Rockl x1.5 (high bound)"], by["no curve resistance"])
    assert none["curve_resistance_energy_MJ"] == 0.0
    assert lo["curve_resistance_energy_MJ"] < mid["curve_resistance_energy_MJ"] < hi["curve_resistance_energy_MJ"]
    assert none["fuel_L"] < lo["fuel_L"] < mid["fuel_L"] < hi["fuel_L"]
    assert lo["curve_resistance_energy_MJ"] == pytest.approx(0.5 * mid["curve_resistance_energy_MJ"], rel=0.02)


def test_cant_limited_run_respects_the_scenario_deficiency(exp_e):
    # lateral acceleration at the limit is g d / e (d = 100 mm scenario) = 0.65 m/s^2; the follower stays below it
    for r in exp_e["results_curve_run"]:
        assert r["max_lateral_acc_m_s2"] < 0.66
