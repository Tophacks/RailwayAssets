# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Longitudinal coupler / draft-gear model.

Extension e [m] = actual gap - nominal gap (+ve = tension). A symmetric slack zone of
total width ``slack`` gives zero force; outside it the draft gear acts as a linear
spring-damper; beyond ``travel`` the gear goes solid (stiffness x ``solid_factor``).
Damping only acts while engaged and never reverses the sign of the spring force
(no "sticky" tension in compression).

Force is applied equal-and-opposite to adjacent vehicles by the caller, so internal
coupler forces conserve linear momentum exactly.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CouplerModel:
    stiffness: float          # N/m
    damping: float            # N s/m
    slack: float              # m, total free play
    travel: float = 0.1       # m, draft-gear travel beyond slack before going solid
    solid_factor: float = 10.0
    force_limit: float = 4.0e6  # N, reporting threshold (not a breakage model)

    def force(self, e: float, de: float) -> float:
        h = 0.5 * self.slack
        if -h <= e <= h:
            return 0.0
        d = e - h if e > h else e + h
        ad = abs(d)
        if ad <= self.travel:
            fs = self.stiffness * d
        else:
            sgn = 1.0 if d > 0 else -1.0
            fs = sgn * (self.stiffness * self.travel + self.stiffness * self.solid_factor * (ad - self.travel))
        f = fs + self.damping * de
        # damping cannot flip the sign of an engaged spring force
        if fs > 0 and f < 0 or fs < 0 and f > 0:
            return 0.0
        return f

    def potential_energy(self, e: float) -> float:
        h = 0.5 * self.slack
        ad = max(0.0, abs(e) - h)
        if ad <= self.travel:
            return 0.5 * self.stiffness * ad * ad
        k2 = self.stiffness * self.solid_factor
        x = ad - self.travel
        return 0.5 * self.stiffness * self.travel ** 2 + self.stiffness * self.travel * x + 0.5 * k2 * x * x
