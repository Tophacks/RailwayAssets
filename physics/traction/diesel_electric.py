# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Diesel-electric propulsion (AC traction, single-axle inverter control).

Power chain (all SI):

    engine shaft power P_e
      = P_aux (engine-driven auxiliaries) + P_hep_from_engine + P_traction_elec
    P_traction_elec = F_t |v| / eta_trans          (traction)
    eta_trans = eta_alternator * eta_converter * eta_motor * eta_gear

Available wheel power at full throttle:
    P_wheel_max = (P_rated - P_aux - P_hep) * eta_trans

Tractive effort envelope (prototype curves unpublished, so the simplified envelope of the
mandate §19 is used):
    F_t = p * min(F_max, P_wheel_max / |v|)   then limited by adhesion on driven axles
where ``p`` in [0,1] is the *lagged* power command (first-order engine load acceptance,
time constant tau_engine). The power branch is evaluated with |v| floored at a small
speed so F is finite at standstill; below F_max*... the effort branch governs.

Fuel: Willans-line model  m_dot = m_dot_idle + bsfc * P_e  (ESTIMATED; QSK95 data
unpublished). Dynamic braking: F_db = d * min(F_db_max, P_db_max/|v|) * fade(v); recovered
electrical power P_db*eta_trans first supplies HEP + auxiliaries (reducing engine load), the
remainder is dissipated in resistor grids.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

V_FLOOR = 0.1  # m/s, guards P/v at standstill (F_max always governs there)


@dataclass
class DieselElectricParams:
    rated_power: float            # W (engine, AAR conditions)
    te_max: float                 # N
    eta_trans: float              # wheel/electrical-at-alternator-input
    aux_power: float              # W engine-driven auxiliaries
    hep_demand: float             # W head-end power drawn by the train
    tau_engine: float             # s
    bsfc: float                   # kg/J
    idle_fuel_rate: float         # kg/s
    db_force_max: float           # N
    db_power_max: float           # W (at wheel)
    db_fade_speed: float          # m/s below which DB effort fades linearly to zero
    max_speed: float              # m/s design speed (propulsion cuts out above)

    @property
    def wheel_power_max(self) -> float:
        return max(0.0, (self.rated_power - self.aux_power - self.hep_demand) * self.eta_trans)

    @classmethod
    def from_spec(cls, spec, hep_demand: float | None = None) -> "DieselElectricParams":
        g = spec.get
        return cls(
            rated_power=g("propulsion.engine_rated_power"),
            te_max=g("propulsion.tractive_effort_max"),
            eta_trans=g("propulsion.transmission_efficiency"),
            aux_power=g("propulsion.auxiliary_power"),
            hep_demand=g("propulsion.hep_demand_default") if hep_demand is None else hep_demand,
            tau_engine=g("propulsion.engine_response_time_constant"),
            bsfc=g("energy.bsfc_rated"),
            idle_fuel_rate=g("energy.idle_fuel_rate"),
            db_force_max=g("braking.dynamic_brake_force_max"),
            db_power_max=g("braking.dynamic_brake_power_max"),
            db_fade_speed=g("braking.dynamic_brake_fade_speed"),
            max_speed=g("propulsion.max_operating_speed"),
        )


@dataclass
class DieselElectricState:
    power_command: float = 0.0     # lagged traction command p in [0,1]
    db_command: float = 0.0        # lagged dynamic-brake command in [0,1]
    motor_temp: float = 0.0        # winding temperature [K] (only meaningful when a thermal model is attached)


@dataclass
class DieselElectric:
    params: DieselElectricParams
    state: DieselElectricState = field(default_factory=DieselElectricState)
    #: optional MotorThermal (physics/traction/thermal.py); None = no thermal derating (default, unchanged behaviour)
    thermal: object | None = None

    def attach_thermal(self, thermal) -> None:
        self.thermal = thermal
        self.state.motor_temp = thermal.T

    def update_thermal(self, force: float, v: float, dt: float) -> None:
        """Advance the winding temperature over dt for the unit force ``force`` (magnitude) at speed v."""
        if self.thermal is not None:
            self.thermal.T = self.state.motor_temp
            self.state.motor_temp = self.thermal.step(force, v, dt)

    def derate_factor(self) -> float:
        if self.thermal is None:
            return 1.0
        return self.thermal.derate(self.state.motor_temp)

    def update(self, throttle: float, db: float, dt: float) -> None:
        """Exact first-order response of engine/DB commands over dt."""
        a = math.exp(-dt / self.params.tau_engine) if self.params.tau_engine > 0 else 0.0
        st = self.state
        st.power_command = throttle + (st.power_command - throttle) * a
        st.db_command = db + (st.db_command - db) * math.exp(-dt / 2.0)  # DB excitation ~2 s (estimated)

    def tractive_effort_demand(self, v: float) -> float:
        """Traction demand magnitude [N] before adhesion limiting."""
        p = self.params
        pc = self.state.power_command
        if pc <= 0.0 or abs(v) >= p.max_speed:
            return 0.0
        return pc * min(p.te_max, p.wheel_power_max / max(abs(v), V_FLOOR)) * self.derate_factor()

    def dynamic_brake_demand(self, v: float) -> float:
        p = self.params
        d = self.state.db_command
        av = abs(v)
        if d <= 0.0 or av <= 0.0:
            return 0.0
        fade = min(1.0, av / p.db_fade_speed) if p.db_fade_speed > 0 else 1.0
        return d * min(p.db_force_max, p.db_power_max / max(av, V_FLOOR)) * fade

    def engine_power(self, traction_wheel_power: float, db_wheel_power: float) -> tuple[float, float, float]:
        """Return (engine shaft power, DB power used for HEP/aux, DB power to grids) [W]."""
        p = self.params
        recovered = db_wheel_power * p.eta_trans
        hotel = p.aux_power + p.hep_demand
        used = min(recovered, hotel)
        grids = recovered - used
        pe = hotel - used + traction_wheel_power / p.eta_trans
        return min(max(pe, 0.0), max(p.rated_power, pe)), used, grids

    def fuel_rate(self, engine_power: float) -> float:
        return self.params.idle_fuel_rate + self.params.bsfc * engine_power
