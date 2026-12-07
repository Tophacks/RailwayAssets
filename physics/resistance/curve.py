# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Empirical curve resistance models.

Two documented models are provided (both *literature derived*, uncertainty ~ +/-50 %):

* ``rockl``: Röckl formula for standard gauge (DB practice, cited in Wende,
  *Fahrdynamik des Schienenverkehrs*, 2003):
  r = 650/(R-55) N/kN for R >= 300 m, r = 500/(R-30) N/kN for R < 300 m.
* ``none``: curve resistance switched off (used by experiments to isolate its effect).
* ``arema``: 0.8 lbf/short ton per degree of curvature (AREMA Manual Ch.16,
  degree of curve on a 100 ft chord). D = 2 asin(50 ft / R).
"""
from __future__ import annotations

import math

from ..core.constants import G
from ..core.units import LBF, SHORT_TON, FOOT


def curve_resistance(mass_kg: float, radius_m: float, model: str = "rockl") -> float:
    """Magnitude of curve resistance [N]. ``radius_m`` = inf (or 0 curvature) gives 0."""
    if radius_m is None or not math.isfinite(radius_m) or radius_m <= 0:
        return 0.0
    if model == "none":
        return 0.0
    if model == "rockl":
        if radius_m < 35.0:
            raise ValueError("Röckl formula invalid below ~35 m radius")
        r = 650.0 / (radius_m - 55.0) if radius_m >= 300.0 else 500.0 / (radius_m - 30.0)
        return r * 1e-3 * mass_kg * G
    if model == "arema":
        half_chord = 50 * FOOT
        if radius_m <= half_chord:
            raise ValueError("radius too small for chord definition")
        deg = math.degrees(2 * math.asin(half_chord / radius_m))
        return 0.8 * deg * (mass_kg / SHORT_TON) * LBF
    raise ValueError(f"unknown curve resistance model {model!r}")
