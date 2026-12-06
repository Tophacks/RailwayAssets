# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Gravitational (gradient) force.

Gradient ``i`` is rise over horizontal run (dimensionless, +ve uphill in the direction of
increasing chainage). The along-track gravity component on a vehicle of mass m is
``F = -m g sin(atan(i))`` (negative = acts towards decreasing chainage).
"""
from __future__ import annotations

import math

from ..core.constants import G


def gradient_force(mass_kg: float, gradient: float) -> float:
    """Signed along-track gravity force [N] for chainage-positive axis."""
    return -mass_kg * G * math.sin(math.atan(gradient))
