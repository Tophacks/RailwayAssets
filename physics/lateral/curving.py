# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Curving and ride indicators (quasi-static, kinematic): cant, cant deficiency, speed limits from cant.

Conventions (docs/PHYSICS.md section 1): cant ``c`` is the height of the outer rail above the inner rail [m] over
the rail-centre distance ``e`` = RAIL_CENTRE_DISTANCE (1.5 m); cant deficiency ``d`` is the extra cant that would be
needed to balance the lateral acceleration at speed v: ``d = e v^2 k / g - c`` (small-angle form, EN 13803 style).

NO regulatory or operator limit for cant or cant deficiency is encoded here: those values belong to the line owner
and are BLOCKED until a source is supplied. Functions take the limit as an argument; experiments sweep it as a
labelled scenario parameter.
"""
from __future__ import annotations

import math

from ..core.constants import G, RAIL_CENTRE_DISTANCE
from ..resistance.curve import curve_resistance

E = RAIL_CENTRE_DISTANCE


def balance_speed_exact(radius: float, cant: float) -> float:
    """Speed at which the exact track-plane lateral acceleration is zero: v^2 k cos(phi) = g sin(phi)."""
    if not math.isfinite(radius):
        return math.inf
    phi = math.asin(min(1.0, abs(cant) / E))
    return math.sqrt(G * radius * math.tan(phi))


def speed_for_deficiency(radius: float, cant: float, deficiency: float) -> float:
    """Speed at which the cant deficiency equals ``deficiency`` (small-angle form): v = sqrt(g R (c + d) / e)."""
    if not math.isfinite(radius):
        return math.inf
    return math.sqrt(max(0.0, G * radius * (abs(cant) + deficiency) / E))


def required_cant(speed: float, radius: float, deficiency: float = 0.0) -> float:
    """Cant needed at ``speed`` so that the cant deficiency equals ``deficiency`` (>= 0 is not enforced)."""
    if not math.isfinite(radius):
        return 0.0
    return E * speed * speed / (G * radius) - deficiency


def passenger_lateral_acceleration(speed: float, radius: float, cant: float) -> float:
    """Quasi-static lateral acceleration felt in the (rigid, untilted) car body in the track plane [m/s^2]."""
    if not math.isfinite(radius):
        return 0.0
    phi = math.asin(min(1.0, abs(cant) / E))
    return speed * speed / radius * math.cos(phi) - G * math.sin(phi)


def cant_speed_limits(alignment, deficiency: float, v_cap: float = math.inf, step: float = 5.0) -> list[tuple[float, float]]:
    """Piecewise-constant speed limit profile [(start chainage, m/s)] from the cant of ``alignment``.

    At each chainage the limit is ``speed_for_deficiency(R, cant, deficiency)`` capped at ``v_cap``. Within each
    ``step`` window the minimum of the two end values and the window midpoint is taken, so the profile is
    conservative where cant or curvature vary (transitions). The result can be passed to ``AlignmentBuilder``
    via ``speed_limit``.
    """
    out: list[tuple[float, float]] = []
    n = max(1, int(math.ceil(alignment.length / step)))
    for i in range(n):
        a, b = i * step, min(alignment.length, (i + 1) * step)
        lim = v_cap
        for s in (a, 0.5 * (a + b), b):
            k = abs(alignment.curvature(s))
            if k > 0:
                lim = min(lim, speed_for_deficiency(1.0 / k, alignment.cant(s), deficiency))
        if not out or abs(out[-1][1] - lim) > 1e-9:
            out.append((a, lim))
    return out


#: documented uncertainty of the empirical curve resistance formulae (literature: scatter of order +/-50 %)
CURVE_RESISTANCE_RELATIVE_UNCERTAINTY = 0.5


def curve_resistance_envelope(mass_kg: float, radius: float) -> dict:
    """Curve resistance [N] by model plus an uncertainty envelope.

    ``low``/``high`` = min/max of the two models scaled by (1 -/+ 0.5): the envelope is a statement of how little the
    empirical formulae constrain the answer, not a statistical confidence interval.
    """
    r = curve_resistance(mass_kg, radius, "rockl")
    a = curve_resistance(mass_kg, radius, "arema")
    u = CURVE_RESISTANCE_RELATIVE_UNCERTAINTY
    return {"rockl": r, "arema": a, "low": (1 - u) * min(r, a), "high": (1 + u) * max(r, a)}


def mid_chord_offset(radius: float, truck_centres: float) -> float:
    """Offset of the body midpoint from the track centre line on a circular arc [m].

    geometry.kinematics.vehicle_pose puts the pivots at chainage +/- tc/2 (arc length), so the half-angle is
    tc / 2R and the offset is R (1 - cos(tc / 2R)) (about tc^2 / 8R)."""
    return radius * (1.0 - math.cos(truck_centres / (2.0 * radius)))


def bogie_yaw_on_arc(radius: float, truck_centres: float) -> float:
    """Yaw of each bogie relative to the body chord on a circular arc [rad]: exactly tc / 2R for pivots a
    chainage tc apart (the chord is rotated by half the subtended angle from each end tangent)."""
    return truck_centres / (2.0 * radius)
