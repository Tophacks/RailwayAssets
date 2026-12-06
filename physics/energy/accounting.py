# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Energy accounting summaries.

Distinguishes (mandate §28): mechanical energy at the wheels, engine shaft energy, fuel
chemical energy (fuel mass x LHV) and hotel (HEP + auxiliary) energy. Efficiencies used are
those of the propulsion model; fuel figures inherit the ESTIMATED Willans-line parameters.
"""
from __future__ import annotations

from ..core.constants import DIESEL_LHV, DIESEL_DENSITY


def energy_report(train, passengers: int | None = None) -> dict:
    e = train.energy()
    km = max(train.odometer, 1e-9) / 1000.0
    fuel_j = e["fuel_mass"] * DIESEL_LHV
    tonne_km = train.consist.mass / 1000.0 * km
    out = {
        "distance_km": km,
        "wheel_traction_energy_MJ": e["traction"] / 1e6,
        "engine_shaft_energy_MJ": e["engine"] / 1e6,
        "hotel_energy_MJ": e["hotel"] / 1e6,
        "fuel_mass_kg": e["fuel_mass"],
        "fuel_volume_L": e["fuel_mass"] / DIESEL_DENSITY * 1000.0,
        "fuel_chemical_energy_MJ": fuel_j / 1e6,
        "dynamic_brake_energy_MJ": e["dynamic_brake"] / 1e6,
        "db_energy_reused_for_hotel_MJ": e["db_to_hotel"] / 1e6,
        "db_energy_to_grids_MJ": e["db_to_grids"] / 1e6,
        "friction_brake_energy_MJ": e["friction_brake"] / 1e6,
        "resistance_energy_MJ": (e["mechanical_resistance"] + e["aero_resistance"] + e["curve_resistance"]) / 1e6,
        "fuel_L_per_vehicle_km": e["fuel_mass"] / DIESEL_DENSITY * 1000.0 / (km * train.consist.n),
        "fuel_MJ_per_tonne_km": fuel_j / 1e6 / tonne_km if tonne_km > 0 else None,
        "tank_to_wheel_efficiency": e["traction"] / fuel_j if fuel_j > 0 else None,
    }
    if passengers:
        out["fuel_MJ_per_passenger_km"] = fuel_j / 1e6 / (passengers * km)
    return out
