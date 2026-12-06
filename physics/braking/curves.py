# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Speed-target braking curves for consuming operational simulators.

``braking_distance`` integrates the deceleration of a *given* deceleration law including a
fixed reaction/build-up delay. ``braking_curve`` returns the permitted speed vs distance to
a target point. These are planning curves, NOT certified signalling curves.
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np


def braking_distance(v0: float, decel: Callable[[float], float], delay: float = 0.0,
                     v_target: float = 0.0, dv: float = 0.01) -> float:
    """Distance to slow from v0 to v_target [m] given decel(v) > 0 [m/s^2] after ``delay`` s."""
    d = v0 * delay
    v = v0
    while v > v_target + 1e-12:
        v2 = max(v_target, v - dv)
        vm = 0.5 * (v + v2)
        d += vm * (v - v2) / decel(vm)
        v = v2
    return d


def braking_curve(decel: Callable[[float], float], v_max: float, delay: float = 0.0,
                  n: int = 200) -> tuple[np.ndarray, np.ndarray]:
    """(distance_to_target[m], permitted_speed[m/s]) arrays for a stop at the target."""
    vs = np.linspace(0.0, v_max, n)
    ds = np.array([braking_distance(v, decel, delay) for v in vs])
    return ds, vs


def constant_decel_stopping_distance(v0: float, a: float, delay: float = 0.0) -> float:
    """Analytical: v0*delay + v0^2/(2a)."""
    return v0 * delay + v0 * v0 / (2.0 * a)


def time_to_stop(v0: float, a: float) -> float:
    return v0 / a if a > 0 else math.inf
