# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Wheel-rail adhesion models.

The maximum transmissible longitudinal force on a group of wheelsets is::

    F_adh = mu(v, condition) * N_driven

where ``N_driven`` is the normal load on the *driven* (or braked) wheelsets only — never
total train weight.

``mu`` follows Curtius & Kniffler (1950) for dry rail::

    mu_dry(v) = 0.161 + 7.5 / (v_kmh + 44)

which gives 0.331 at standstill and ~0.21 at 160 km/h. Other rail conditions scale this
curve by factors chosen to land inside literature ranges (Olofsson & Lewis 2006;
Arias-Cuevas 2010; Fletcher et al. 2013). They are ESTIMATES spanning wide published
ranges, not verified relationships; see PHYSICS_SPECIFICATION.md §6.

Modern AC drives with single-axle control (Charger: "IGBT traction converters provide
single axle control") utilise a large fraction of the available adhesion;
``utilisation`` (default 0.95, estimated) represents residual losses from load
transfer and controller margins.
"""
from __future__ import annotations

from dataclasses import dataclass

#: condition -> (factor on Curtius-Kniffler dry curve, literature mu range at low speed)
RAIL_CONDITIONS: dict[str, tuple[float, tuple[float, float]]] = {
    "dry":          (1.00, (0.25, 0.40)),
    "wet":          (0.65, (0.15, 0.25)),
    "snow":         (0.50, (0.10, 0.20)),
    "ice":          (0.35, (0.05, 0.15)),
    "leaves":       (0.30, (0.02, 0.10)),   # crushed leaf film; extremely variable
    "contaminated": (0.45, (0.08, 0.20)),   # oil/grease/rust traces
    "sanded_wet":   (0.85, (0.20, 0.30)),
}


def curtius_kniffler(v_ms: float) -> float:
    v_kmh = abs(v_ms) * 3.6
    return 0.161 + 7.5 / (v_kmh + 44.0)


@dataclass
class AdhesionModel:
    condition: str = "dry"
    utilisation: float = 0.95
    #: multiplicative stochastic factor (1.0 = deterministic); set by Environment
    random_factor: float = 1.0

    def mu(self, v_ms: float) -> float:
        factor = RAIL_CONDITIONS[self.condition][0]
        return curtius_kniffler(v_ms) * factor * self.utilisation * self.random_factor

    def limit(self, normal_load_n: float, v_ms: float) -> float:
        """Maximum transmissible tangential force [N] on the given normal load."""
        return self.mu(v_ms) * normal_load_n
