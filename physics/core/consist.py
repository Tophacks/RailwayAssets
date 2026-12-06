# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Train consist assembly (vehicle ordering, orientation, loading, derived quantities).

Vehicle 0 is at the *A end* of the train = the end with the highest chainage.
Train position ``s`` is the chainage of vehicle 0's leading coupler face.
Vehicle i's centre is at ``s + centre_offset[i]`` (offsets are negative).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .constants import G
from .parameters import VehicleSpec
from ..resistance.davis import DavisCoefficients
from ..braking.pneumatic import BrakeVehicleParams
from ..couplers.models import CouplerModel
from ..traction.diesel_electric import DieselElectric, DieselElectricParams


@dataclass
class ConsistVehicle:
    spec: VehicleSpec
    label: str = ""
    #: True if the vehicle's own "front" (cab end) faces decreasing chainage
    reversed: bool = False
    #: passengers/freight mass [kg]
    payload: float = 0.0
    #: fuel level as fraction of capacity; None = use reference mass as documented
    fuel_fraction: float | None = None

    @property
    def mass(self) -> float:
        s = self.spec
        m = s.get("mass.reference") + self.payload
        if self.fuel_fraction is not None and s.has("energy.fuel_capacity_mass"):
            ref = s.get("mass.reference_fuel_fraction", 0.67)
            m += (self.fuel_fraction - ref) * s.get("energy.fuel_capacity_mass")
        return m

    @property
    def equivalent_mass(self) -> float:
        return self.mass + self.spec.get("mass.reference") * self.spec.get("mass.rotary_allowance")

    @property
    def length(self) -> float:
        return self.spec.get("geometry.length_over_couplers")

    @property
    def powered(self) -> bool:
        return self.spec.has("propulsion.engine_rated_power")

    @property
    def has_cab(self) -> bool:
        return bool(self.spec.raw.get("prototype", {}).get("has_cab", False))


@dataclass
class Consist:
    vehicles: list[ConsistVehicle]
    name: str = "consist"
    #: index of the vehicle whose cab controls the train (brake propagation origin)
    controlling_vehicle: int = 0
    #: head-end power demand override per locomotive [W]; None = spec default x (cars/5)
    hep_demand: float | None = None
    metadata: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- derived
    def __post_init__(self):
        if not self.vehicles:
            raise ValueError("empty consist")
        off = 0.0
        self.front_offset, self.centre_offset = [], []
        for v in self.vehicles:
            self.front_offset.append(off)
            self.centre_offset.append(off - v.length / 2)
            off -= v.length

    @property
    def n(self) -> int:
        return len(self.vehicles)

    @property
    def length(self) -> float:
        return sum(v.length for v in self.vehicles)

    @property
    def mass(self) -> float:
        return sum(v.mass for v in self.vehicles)

    @property
    def equivalent_mass(self) -> float:
        return sum(v.equivalent_mass for v in self.vehicles)

    def davis(self) -> list[DavisCoefficients]:
        out = []
        for v in self.vehicles:
            g = v.spec.get
            # mechanical A scales with actual mass (modified-Davis A ~ 0.6 W + 20 n)
            a = g("resistance.davis_a") + g("resistance.davis_a_per_kg") * (v.mass - g("mass.reference"))
            b = g("resistance.davis_b") * v.mass / g("mass.reference")
            out.append(DavisCoefficients(a, b, g("resistance.davis_c_lead"), g("resistance.davis_c_trailing")))
        return out

    def driven_normal_load(self, i: int) -> float:
        v = self.vehicles[i]
        frac = v.spec.get("adhesion.driven_axle_fraction", 0.0)
        return v.mass * G * frac

    def braked_normal_load(self, i: int) -> float:
        return self.vehicles[i].mass * G * self.vehicles[i].spec.get("adhesion.braked_axle_fraction", 1.0)

    def brake_params(self) -> list[BrakeVehicleParams]:
        out = []
        for v in self.vehicles:
            g = v.spec.get
            out.append(BrakeVehicleParams(
                emergency_force=g("braking.emergency_brake_rate") * v.mass,
                service_ratio=g("braking.service_brake_rate") / g("braking.emergency_brake_rate"),
                tau_apply=g("braking.application_time_constant"),
                tau_release=g("braking.release_time_constant"),
                holding_force=g("braking.holding_brake_rate", 0.0) * v.mass,
            ))
        return out

    def brake_distances(self) -> list[float]:
        c = self.centre_offset[self.controlling_vehicle]
        return [abs(o - c) for o in self.centre_offset]

    def couplers(self) -> list[CouplerModel]:
        out = []
        for a, b in zip(self.vehicles, self.vehicles[1:]):
            ga, gb = a.spec.get, b.spec.get
            # series combination of the two draft gears; slack adds
            ka, kb = ga("couplers.stiffness"), gb("couplers.stiffness")
            out.append(CouplerModel(
                stiffness=ka * kb / (ka + kb),
                damping=0.5 * (ga("couplers.damping") + gb("couplers.damping")),
                slack=0.5 * (ga("couplers.slack") + gb("couplers.slack")),
                travel=ga("couplers.draft_gear_travel") + gb("couplers.draft_gear_travel"),
                force_limit=min(ga("couplers.force_limit"), gb("couplers.force_limit")),
            ))
        return out

    def propulsion_units(self) -> list[tuple[int, DieselElectric]]:
        units = []
        trailing = sum(1 for v in self.vehicles if not v.powered)
        n_locos = max(1, sum(1 for v in self.vehicles if v.powered))
        for i, v in enumerate(self.vehicles):
            if v.powered:
                hep = self.hep_demand
                if hep is None:
                    hep = v.spec.get("propulsion.hep_demand_per_car") * trailing / n_locos
                units.append((i, DieselElectric(DieselElectricParams.from_spec(v.spec, hep_demand=hep))))
        return units

    # ---------------------------------------------------------------- io
    @classmethod
    def from_file(cls, path: str | Path, spec_root: str | Path | None = None) -> "Consist":
        path = Path(path)
        d = json.loads(path.read_text())
        return cls.from_dict(d, spec_root)

    @classmethod
    def from_dict(cls, d: dict, spec_root: str | Path | None = None) -> "Consist":
        from railwayassets.registry import load_vehicle_spec
        vehicles = []
        for e in d["vehicles"]:
            count = e.get("count", 1)
            spec = load_vehicle_spec(e["spec"], spec_root)
            for k in range(count):
                vehicles.append(ConsistVehicle(spec, e.get("label", spec.id) + (f"-{k+1}" if count > 1 else ""),
                                               e.get("reversed", False), e.get("payload", 0.0), e.get("fuel_fraction")))
        ctrl = d.get("controlling_vehicle", 0)
        if ctrl == "last":
            ctrl = len(vehicles) - 1
        return cls(vehicles, d.get("name", "consist"), int(ctrl), d.get("hep_demand"), d.get("metadata", {}))
