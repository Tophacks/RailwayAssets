# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import copy
import json
import sys
from pathlib import Path

import pytest

from railwayassets.physics.core.parameters import VehicleSpec
from railwayassets.physics.core.consist import Consist, ConsistVehicle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _p(v, unit="1", status="estimated"):
    return {"value": v, "unit": unit, "status": status, "sources": []}


def synthetic_spec(mass=50000.0, length=20.0, powered=False, davis=(0.0, 0.0, 0.0, 0.0), rotary=0.0,
                   brake=(0.9, 1.2), brake_tau=(1e-6, 1e-6), delay=0.0, prop_speed=1e9, te_max=200e3,
                   power=2e6, eta=1.0, aux=0.0, hep=0.0, tau_engine=1e-6, holding=1.0, id_="test.vehicle"):
    """A minimal, fully-controlled spec for analytical verification tests."""
    d = {
        "schema_version": "0.1.0", "id": id_, "name": id_, "category": "locomotive" if powered else "passenger-coach",
        "manufacturer": "test", "operator": "test",
        "prototype": {"designation": "T", "family": "T", "has_cab": powered, "sources": []},
        "geometry": {"length_over_couplers": _p(length, "m"), "width": _p(3.0, "m"), "height": _p(4.0, "m"),
                     "truck_centres": _p(length * 0.6, "m"), "wheel_diameter_new": _p(1.0, "m"), "track_gauge": _p(1.435, "m")},
        "mass": {"reference": _p(mass, "kg"), "rotary_allowance": _p(rotary)},
        "braking": {"service_brake_rate": _p(brake[0], "m/s^2"), "emergency_brake_rate": _p(brake[1], "m/s^2"),
                    "propagation_speed": _p(prop_speed, "m/s"), "initial_delay": _p(delay, "s"),
                    "application_time_constant": _p(brake_tau[0], "s"), "release_time_constant": _p(brake_tau[1], "s"),
                    "holding_brake_rate": _p(holding, "m/s^2")},
        "resistance": {"davis_a": _p(davis[0], "N"), "davis_a_per_kg": _p(0.0, "N/kg"), "davis_b": _p(davis[1], "N/(m/s)"),
                       "davis_c_lead": _p(davis[2], "N/(m/s)^2"), "davis_c_trailing": _p(davis[3], "N/(m/s)^2")},
        "adhesion": {"driven_axle_fraction": _p(1.0 if powered else 0.0), "braked_axle_fraction": _p(1.0)},
        "couplers": {"stiffness": _p(1.5e7, "N/m"), "damping": _p(3e4, "N*s/m"), "slack": _p(0.0, "m"),
                     "draft_gear_travel": _p(0.1, "m"), "force_limit": _p(3e6, "N")},
        "limitations": [],
    }
    if powered:
        d["propulsion"] = {"engine_rated_power": _p(power, "W"), "tractive_effort_max": _p(te_max, "N"),
                           "transmission_efficiency": _p(eta), "auxiliary_power": _p(aux, "W"),
                           "hep_demand_per_car": _p(hep, "W"), "hep_demand_default": _p(hep, "W"),
                           "engine_response_time_constant": _p(tau_engine, "s"), "max_operating_speed": _p(100.0, "m/s")}
        d["braking"].update({"dynamic_brake_force_max": _p(0.0, "N"), "dynamic_brake_power_max": _p(0.0, "W"),
                             "dynamic_brake_fade_speed": _p(1.0, "m/s")})
        d["energy"] = {"bsfc_rated": _p(5.6e-8, "kg/J"), "idle_fuel_rate": _p(0.0, "kg/s")}
    return VehicleSpec.from_dict(d)


def synthetic_consist(n_cars=0, **kw):
    loco = synthetic_spec(powered=True, **kw)
    cars = [ConsistVehicle(synthetic_spec(id_="test.car", **{k: v for k, v in kw.items() if k in ("mass", "davis", "rotary", "brake", "brake_tau", "delay", "prop_speed", "length", "holding")}), f"car{i}")
            for i in range(n_cars)]
    return Consist([ConsistVehicle(loco, "loco")] + cars, "synthetic", hep_demand=0.0)


@pytest.fixture
def root():
    return ROOT
