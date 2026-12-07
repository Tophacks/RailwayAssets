# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Quasi-static curving quantities (Level-3 research models are NOT implemented).

These are kinematic indicators only. They are not validated derailment predictions.
"""
from __future__ import annotations

import math

from ..core.constants import G, RAIL_CENTRE_DISTANCE


def lateral_acceleration(v: float, curvature: float) -> float:
    """Centripetal acceleration in the horizontal plane [m/s^2] (signed with curvature)."""
    return v * v * curvature


def unbalanced_lateral_acceleration(v: float, curvature: float, cant: float) -> float:
    """Track-plane lateral acceleration not compensated by cant [m/s^2].

    a_u = v^2 k cos(phi) - g sin(phi), phi = asin(cant / 1.5 m). Signed so that +ve points
    to the outside of the curve when curvature and cant share sign.
    """
    phi = math.asin(max(-1.0, min(1.0, cant / RAIL_CENTRE_DISTANCE)))
    return v * v * curvature * math.cos(phi) - G * math.sin(phi)


def cant_deficiency(v: float, curvature: float, cant: float) -> float:
    """Cant deficiency [m] equivalent: e*v^2*k/g - cant."""
    return RAIL_CENTRE_DISTANCE * v * v * abs(curvature) / G - abs(cant)


def equilibrium_speed(curvature: float, cant: float) -> float:
    if curvature == 0:
        return math.inf
    return math.sqrt(G * abs(cant) / (RAIL_CENTRE_DISTANCE * abs(curvature)))

from .curving import (balance_speed_exact, speed_for_deficiency, required_cant, passenger_lateral_acceleration,  # noqa: E402
                      cant_speed_limits, curve_resistance_envelope, mid_chord_offset, bogie_yaw_on_arc)
