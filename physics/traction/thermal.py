# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Traction-motor thermal limit: lumped one-node winding temperature with temperature-dependent copper loss and derating.

Model (per traction motor; the locomotive's tractive force is shared equally between ``n_motors``)::

    C dT/dt = P_cu + P_fe - h(v) (T - T_amb)
    P_cu    = P_cont (F_m / F_cont_m)^2 (1 + alpha (T - T_ref))       copper loss ~ current^2 ~ force^2
    P_fe    = p_fe  (v / v_cool)^1.5                                   iron loss (small, speed dependent)
    h(v)    = h_min + (h_rated - h_min) min(1, v / v_cool)             self-ventilated cooling: more air at speed
    derate(T) = clip((T_trip - T) / (T_trip - T_start), 0, 1)          linear force reduction between T_start and T_trip

The dT/dt equation is linear in T for a constant force and speed, so the step is the exact exponential (no dependence on dt;
tested). ``F_cont`` is DEFINED as the force at which the steady temperature at full cooling equals ``T_start``: it is the
continuous rating. The Siemens SCV-42 continuous tractive effort is UNKNOWN in the specification, so ``continuous_fraction``
(F_cont / F_max) is a SCENARIO parameter that experiments sweep; every thermal constant below is ESTIMATED, none is
manufacturer data. With copper resistance feedback (alpha > 0) the model has a thermal runaway threshold P_cont alpha >= h
that the limit-case tests exercise.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class ThermalParams:
    n_motors: int = 4                   # traction_motor_count (independently_documented)
    f_max: float = 290000.0             # N, locomotive tractive effort max (manufacturer_verified)
    continuous_fraction: float = 0.5    # F_cont / F_max : SCENARIO (continuous rating UNKNOWN)
    t_amb: float = 313.15               # K (40 degC) cooling air, SCENARIO
    t_start: float = 433.15             # K (160 degC) derating starts (steady temperature at the continuous rating), ESTIMATED
    t_trip: float = 463.15              # K (190 degC) force derated to zero, ESTIMATED
    t_ref: float = 313.15               # K reference temperature of the copper resistance
    alpha: float = 0.0                  # 1/K copper resistance coefficient (0.0039 for copper); 0 disables the feedback
    tau_thermal: float = 1500.0         # s, C/h at full cooling (25 min), ESTIMATED
    cooling_ratio: float = 0.35         # h_min / h_rated: stalled motor keeps 35 % of the rated cooling, ESTIMATED
    v_cool: float = 15.0                # m/s above which cooling is at its rated value, ESTIMATED
    iron_loss_fraction: float = 0.1     # p_fe at v_cool as a fraction of the continuous copper loss, ESTIMATED

    @property
    def f_cont_motor(self) -> float:
        return self.continuous_fraction * self.f_max / self.n_motors

    def __post_init__(self):
        # choose the thermal capacity C = 1 J/K scale-free: only ratios matter; use p_cont as the unit of power.
        # h_rated * (T_start - T_amb) = p_cont (1 + alpha (T_start - T_ref)) + p_fe  with p_fe = iron_fraction * p_cont
        self.p_cont = 1.0e4                                   # W per motor at the continuous rating (scale of the heat flow)
        self.p_fe = self.iron_loss_fraction * self.p_cont
        self._h = (self.p_cont * (1.0 + self.alpha * (self.t_start - self.t_ref)) + self.p_fe) / (self.t_start - self.t_amb)
        self._c = self._h * self.tau_thermal                  # J/K  (C = h tau)


class MotorThermal:
    """State and update of one motor's winding temperature (identical motors share the unit's force)."""

    def __init__(self, params: ThermalParams, temperature: float | None = None):
        self.p = params
        self.T = params.t_amb if temperature is None else temperature

    # ---- pieces
    def cooling(self, v: float) -> float:
        p = self.p
        return p._h * (p.cooling_ratio + (1.0 - p.cooling_ratio) * min(1.0, abs(v) / p.v_cool))

    def iron_loss(self, v: float) -> float:
        p = self.p
        return p.p_fe * (abs(v) / p.v_cool) ** 1.5

    def copper_loss_ref(self, force_unit: float) -> float:
        """Copper loss at the reference temperature for the unit force (shared over the motors) [W per motor]."""
        p = self.p
        f = abs(force_unit) / p.n_motors
        return p.p_cont * (f / p.f_cont_motor) ** 2

    def derate(self, T: float | None = None) -> float:
        p = self.p
        T = self.T if T is None else T
        return min(1.0, max(0.0, (p.t_trip - T) / (p.t_trip - p.t_start)))

    def steady_temperature(self, force_unit: float, v: float) -> float | None:
        """Steady winding temperature for constant force and speed (None if the copper-loss feedback runs away)."""
        p = self.p
        p0 = self.copper_loss_ref(force_unit)
        h = self.cooling(v)
        b = h - p.alpha * p0
        if b <= 0.0:
            return None
        return (p0 * (1.0 - p.alpha * p.t_ref) + self.iron_loss(v) + h * p.t_amb) / b

    # ---- exact step for constant force and speed
    def step(self, force_unit: float, v: float, dt: float) -> float:
        p = self.p
        p0 = self.copper_loss_ref(force_unit)
        h = self.cooling(v)
        a = (p0 * (1.0 - p.alpha * p.t_ref) + self.iron_loss(v) + h * p.t_amb) / p._c
        b = (h - p.alpha * p0) / p._c
        if abs(b * dt) < 1e-12:
            self.T += (a - b * self.T) * dt
        else:
            teq = a / b
            self.T = teq + (self.T - teq) * math.exp(-b * dt)
        return self.T
