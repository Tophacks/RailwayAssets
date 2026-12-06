# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Environmental conditions with explicitly seeded stochastic variation."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..core.constants import R_AIR
from ..adhesion.models import AdhesionModel, RAIL_CONDITIONS


@dataclass
class Environment:
    """Ambient state seen by the train.

    ``wind_speed`` [m/s] and ``wind_from_deg`` (meteorological, 0 = from north) combine with
    the track heading to give the longitudinal head-wind component. Only the longitudinal
    component is used (cross-wind drag increase is NOT modelled).
    """

    rail_condition: str = "dry"
    temperature_k: float = 288.15
    pressure_pa: float = 101325.0
    wind_speed: float = 0.0
    wind_from_deg: float = 0.0
    #: Std-dev of a multiplicative adhesion fluctuation (0 = deterministic)
    adhesion_variability: float = 0.0
    #: Correlation time of adhesion fluctuation [s] (Ornstein-Uhlenbeck)
    adhesion_tau: float = 5.0
    seed: int = 0
    _rng: np.random.Generator = field(init=False, repr=False)
    _x: float = field(init=False, default=0.0, repr=False)

    def __post_init__(self):
        if self.rail_condition not in RAIL_CONDITIONS:
            raise ValueError(f"unknown rail condition {self.rail_condition!r}")
        self._rng = np.random.default_rng(self.seed)

    @property
    def air_density(self) -> float:
        return self.pressure_pa / (R_AIR * self.temperature_k)

    def headwind(self, track_heading_rad: float, direction: int) -> float:
        """Head-wind component [m/s] (+ve opposes motion) for travel along heading*direction.

        Track heading is measured counter-clockwise from +x (east); wind_from_deg clockwise
        from north.
        """
        if self.wind_speed == 0.0:
            return 0.0
        # wind velocity vector (towards which it blows)
        to_rad = math.radians(self.wind_from_deg + 180.0)
        wx, wy = self.wind_speed * math.sin(to_rad), self.wind_speed * math.cos(to_rad)
        tx, ty = math.cos(track_heading_rad) * direction, math.sin(track_heading_rad) * direction
        return -(wx * tx + wy * ty)

    def adhesion_model(self, utilisation: float = 0.95) -> AdhesionModel:
        return AdhesionModel(self.rail_condition, utilisation, max(0.05, 1.0 + self._x))

    def advance(self, dt: float) -> None:
        """Advance the seeded OU adhesion fluctuation (exact discretisation)."""
        if self.adhesion_variability <= 0.0:
            return
        a = math.exp(-dt / self.adhesion_tau)
        self._x = a * self._x + self.adhesion_variability * math.sqrt(1 - a * a) * self._rng.standard_normal()

    def state(self) -> dict:
        return {"x": self._x, "rng": self._rng.bit_generator.state}

    def restore(self, st: dict) -> None:
        self._x = st["x"]
        self._rng.bit_generator.state = st["rng"]
