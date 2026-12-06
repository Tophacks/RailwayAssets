# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Simplified automatic air brake with propagation delay.

A brake command (service fraction or emergency) issued at time t0 from a controlling cab
reaches vehicle i at ``t0 + t_delay0 + d_i / c_prop`` where d_i is the distance of the
vehicle centre from the controlling cab. Each vehicle's brake-cylinder state c_i in [0,1]
(fraction of emergency brake force) then follows a first-order response with time
constants tau_apply / tau_release (exact exponential update).

This is a documented SIMPLIFIED model (mandate §22): no brake-pipe pressure PDE,
no graduated release limits, no auxiliary reservoir depletion.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field


@dataclass
class BrakeVehicleParams:
    emergency_force: float     # N, at full cylinder (before adhesion limit)
    service_ratio: float       # full-service force / emergency force
    tau_apply: float           # s
    tau_release: float         # s
    holding_force: float       # N, parking/holding brake capacity


@dataclass
class PneumaticBrakeSystem:
    vehicles: list[BrakeVehicleParams]
    distances: list[float]           # m from controlling cab, per vehicle
    propagation_speed: float         # m/s
    initial_delay: float             # s
    cylinder: list[float] = field(default_factory=list)
    _cmd_t: list[float] = field(default_factory=lambda: [-1e9])
    _cmd_v: list[float] = field(default_factory=lambda: [0.0])

    def __post_init__(self):
        if not self.cylinder:
            self.cylinder = [0.0] * len(self.vehicles)

    def command(self, t: float, target: float) -> None:
        """Set train-line command at time t. ``target`` = fraction of EMERGENCY force (0..1)."""
        target = max(0.0, min(1.0, target))
        if target != self._cmd_v[-1]:
            self._cmd_t.append(t)
            self._cmd_v.append(target)
        # prune history older than the longest delay
        horizon = t - (self.initial_delay + max(self.distances, default=0.0) / self.propagation_speed) - 1.0
        while len(self._cmd_t) > 2 and self._cmd_t[1] < horizon:
            self._cmd_t.pop(0); self._cmd_v.pop(0)

    def _target_at(self, t: float) -> float:
        i = bisect.bisect_right(self._cmd_t, t) - 1
        return self._cmd_v[max(i, 0)]

    def delay(self, i: int) -> float:
        return self.initial_delay + self.distances[i] / self.propagation_speed

    def update(self, t: float, dt: float) -> None:
        """Advance cylinders from t to t+dt exactly: the delayed command is piecewise constant, so the
        first-order response is integrated segment by segment between command arrivals inside the step
        (no step-size dependence of when a brake application starts; see Experiment H)."""
        for i, vp in enumerate(self.vehicles):
            a, b = t - self.delay(i), t + dt - self.delay(i)        # command-time window seen by vehicle i
            k = bisect.bisect_right(self._cmd_t, a)
            edges = [a] + [x for x in self._cmd_t[k:] if x < b] + [b]
            c = self.cylinder[i]
            for x0, x1 in zip(edges, edges[1:]):
                tgt = self._target_at(x0)
                tau = vp.tau_apply if tgt > c else vp.tau_release
                c = tgt + (c - tgt) * math.exp(-(x1 - x0) / tau)
            self.cylinder[i] = c

    def forces(self) -> list[float]:
        """Friction brake force magnitude per vehicle [N] (before adhesion limit)."""
        return [c * vp.emergency_force for c, vp in zip(self.cylinder, self.vehicles)]

    def state(self) -> dict:
        return {"cylinder": list(self.cylinder), "cmd_t": list(self._cmd_t), "cmd_v": list(self._cmd_v)}

    def restore(self, st: dict) -> None:
        self.cylinder = list(st["cylinder"]); self._cmd_t = list(st["cmd_t"]); self._cmd_v = list(st["cmd_v"])
