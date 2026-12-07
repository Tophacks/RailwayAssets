# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Wheel-slip and wheel-slide dynamics of one wheelset (creep-force law + wheel rotation + simple slip/slide protection).

The longitudinal models (L1/L2) clip tractive and braking force at ``mu(v, condition) * N * utilisation``. This module is the
dynamic model behind that clip: what fraction of the available adhesion a controlled axle can really use, what an
unprotected axle does when the demand exceeds it, and how far a locked wheel slides.

Equations (single wheelset carrying an equivalent vehicle mass ``m``; rolling resistance and grade are lumped in ``f_res``)::

    J dw/dt = T_drive - r F(xi) ,        m dv/dt = F(xi) - f_res ,
    xi = (w r - v) / max(|w r|, |v|, v_floor)                       (creep, positive in traction)
    F(xi) = mu_max N * 2 xi_c xi / (xi^2 + xi_c^2)                    (rational creep law, peak mu_max at xi = xi_c)

Properties used as limit cases (tests/physics/test_creep.py): small creep slope 2 mu_max N / xi_c; peak at xi_c; a
steady torque below the peak settles at xi* = xi_c (1 - sqrt(1 - phi^2)) / phi with phi = F / (mu_max N); above the peak the
wheel runs away (traction) or locks (braking); a locked wheel decelerates at F(1)/m with F(1) = mu_max N 2 xi_c / (1 + xi_c^2).

The rational law is a simplification (Kiessling-type shape, no Kalker/Polach ellipse, no contact patch heating, no
speed-dependent drop in mu beyond the optional Curtius-Kniffler speed dependence of mu_max). Parameters ``xi_c`` and
the wheelset inertia ``J`` are ESTIMATED / scenario values: the specification marks wheelset inertia UNKNOWN.

Slip/slide protection (``WspController``): scales the torque command by u in [0, 1]; u is reduced at ``rate_down`` while the
creep magnitude exceeds ``xi_hi`` and restored at ``rate_up`` below ``xi_lo`` (a hysteretic ramp-limited controller, a
stand-in for real wheel-slide protection; its tuning is a scenario choice).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .models import RAIL_CONDITIONS, curtius_kniffler

V_FLOOR = 0.5   # m/s: creep denominator floor


def creep_force_coefficient(xi: float, mu_max: float, xi_c: float) -> float:
    """Traction coefficient mu(xi) = mu_max * 2 xi_c xi / (xi^2 + xi_c^2) (odd in xi)."""
    return mu_max * 2.0 * xi_c * xi / (xi * xi + xi_c * xi_c)


def steady_creep(phi: float, xi_c: float) -> float:
    """Stable (pre-peak) creep at force fraction phi = F/(mu_max N) in [0, 1]: xi_c (1 - sqrt(1 - phi^2)) / phi."""
    if phi == 0.0:
        return 0.0
    if abs(phi) > 1.0:
        raise ValueError("no steady creep above the adhesion peak")
    return xi_c * (1.0 - math.sqrt(1.0 - phi * phi)) / phi


@dataclass
class WspController:
    xi_hi: float = 0.03      # reduce torque while |creep| above this
    xi_lo: float = 0.012     # restore torque while |creep| below this
    rate_down: float = 20.0  # 1/s
    rate_up: float = 1.5     # 1/s
    v_off: float = 1.5       # m/s: below this speed (about 5 km/h) the protection is inactive, as on real equipment
    u: float = 1.0

    def update(self, xi: float, dt: float, v: float = math.inf) -> float:
        a = abs(xi)
        if v < self.v_off:
            self.u = 1.0
        elif a > self.xi_hi:
            self.u = max(0.0, self.u - self.rate_down * dt)
        elif a < self.xi_lo:
            self.u = min(1.0, self.u + self.rate_up * dt)
        return self.u


@dataclass
class WheelsetParams:
    inertia: float = 120.0       # J [kg m^2], wheelset + traction drive reflected inertia (SCENARIO; spec value UNKNOWN)
    radius: float = 0.5          # [m]
    normal_load: float = 1.0e5   # N on this wheelset [N]
    mass: float = 1.0e4          # equivalent vehicle mass carried by this axle [kg]
    xi_c: float = 0.02           # critical creep (ESTIMATED; typical 1-3 % on dry rail)
    condition: str = "dry"
    speed_dependent_mu: bool = True   # Curtius-Kniffler speed dependence of mu_max
    f_res: float = 0.0           # lumped resistance force on the equivalent mass [N]

    def mu_max(self, v: float) -> float:
        base = curtius_kniffler(v) if self.speed_dependent_mu else curtius_kniffler(0.0)
        return base * RAIL_CONDITIONS[self.condition][0]


class Wheelset:
    """One axle: integrates (v, w, s) with RK4 at step h (default 1 ms; the wheel mode is stiff at high speed)."""

    def __init__(self, p: WheelsetParams, v0: float, controller: WspController | None = None):
        self.p = p
        self.v, self.w, self.s = v0, v0 / p.radius, 0.0
        self.ctrl = controller
        self.u = 1.0

    def creep(self, v: float | None = None, w: float | None = None) -> float:
        v = self.v if v is None else v
        w = self.w if w is None else w
        wr = w * self.p.radius
        return (wr - v) / max(abs(wr), abs(v), V_FLOOR)

    def force(self, v: float, w: float) -> float:
        p = self.p
        xi = self.creep(v, w)
        return p.normal_load * creep_force_coefficient(xi, p.mu_max(v), p.xi_c)

    def _deriv(self, y, torque):
        v, w, s = y
        f = self.force(v, w)
        res = math.copysign(self.p.f_res, v) if v != 0 else 0.0
        return np.array([(f - res) / self.p.mass, (torque - self.p.radius * f) / self.p.inertia, v])

    def step(self, torque_cmd: float, h: float = 0.001) -> None:
        """Advance by h. ``torque_cmd`` > 0 drives, < 0 brakes (wheel torque N m); scaled by the controller output."""
        if self.ctrl is not None:
            self.u = self.ctrl.update(self.creep(), h, self.v)
        T = torque_cmd * self.u
        y = np.array([self.v, self.w, self.s])
        k1 = self._deriv(y, T)
        k2 = self._deriv(y + h / 2 * k1, T)
        k3 = self._deriv(y + h / 2 * k2, T)
        k4 = self._deriv(y + h * k3, T)
        y = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        self.v, self.w, self.s = float(y[0]), float(y[1]), float(y[2])
        if self.w < 0.0:                 # a brake cannot drive the wheel backwards: the wheel locks (w = 0)
            self.w = 0.0
        if self.v < 0.0:
            self.v = 0.0
            self.w = 0.0


def run_traction(p: WheelsetParams, v0: float, demand_fraction: float, duration: float, controller: WspController | None = None,
                 h: float = 0.001, ramp: float = 1.0) -> dict:
    """Hold a wheel-torque demand = demand_fraction * mu_max(v0) N r (ramped over ``ramp`` s) and record the response."""
    ws = Wheelset(p, v0, controller)
    T_ref = p.mu_max(v0) * p.normal_load * p.radius
    n = int(round(duration / h))
    rec = {"t": [], "xi": [], "F_over_peak": [], "v": [], "wheel_speed_excess": [], "u": []}
    f_sum = 0.0
    for k in range(n):
        t = k * h
        ws.step(demand_fraction * T_ref * min(1.0, t / ramp) if ramp > 0 else demand_fraction * T_ref, h)
        f_sum += ws.force(ws.v, ws.w) / (p.mu_max(ws.v) * p.normal_load)
        if k % 20 == 0:
            rec["t"].append(t); rec["xi"].append(ws.creep()); rec["v"].append(ws.v); rec["u"].append(ws.u)
            rec["F_over_peak"].append(ws.force(ws.v, ws.w) / (p.mu_max(ws.v) * p.normal_load))
            rec["wheel_speed_excess"].append(ws.w * p.radius - ws.v)
    rec["mean_F_over_mu_max_N"] = f_sum / n
    rec["max_abs_creep"] = float(np.max(np.abs(rec["xi"])))
    return rec


def run_braking(p: WheelsetParams, v0: float, demand_decel: float, controller: WspController | None = None,
                h: float = 0.001, t_max: float = 120.0, ramp: float = 0.5) -> dict:
    """Brake from v0 with a wheel brake torque demanding ``demand_decel`` [m/s^2] on the equivalent mass (ramped over ``ramp`` s).

    Returns stopping distance/time, the peak creep reached and the realised mean deceleration. An unprotected axle whose demand
    exceeds the adhesion peak locks (xi -> -1) and slides with F(1) << peak.
    """
    ws = Wheelset(p, v0, controller)
    T = -demand_decel * p.mass * p.radius          # brake torque equivalent to the demanded deceleration (force x r)
    n = int(round(t_max / h))
    min_xi, locked_t = 0.0, 0.0
    for k in range(n):
        t = k * h
        ws.step(T * min(1.0, t / ramp), h)
        min_xi = min(min_xi, ws.creep())
        if ws.w * p.radius < 0.05 * max(ws.v, 1e-9):
            locked_t += h
        if ws.v <= 0.02:
            break
    return {"stop_distance_m": ws.s, "stop_time_s": (k + 1) * h, "peak_creep": min_xi, "locked_time_s": locked_t,
            "mean_decel": v0 / ((k + 1) * h)}
