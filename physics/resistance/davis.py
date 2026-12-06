# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Davis-type running resistance.

Formulation used throughout RailwayAssets (documented in PHYSICS_SPECIFICATION.md §4)::

    R_vehicle(v, v_air) = A + B*|v| + C_pos * v_air^2        [N]

with ``v`` the vehicle speed over the rail [m/s] and ``v_air`` the longitudinal air
speed relative to the vehicle (v plus head-wind component). ``A`` [N] and ``B``
[N/(m/s)] are *mechanical* terms (rolling, bearing, flange); ``C_pos`` [N/(m/s)^2] is the
*aerodynamic* term and depends on the vehicle's position in the train:
``c_lead`` when it is the first vehicle in the direction of travel, ``c_trailing`` otherwise.
Aerodynamic drag is therefore represented exactly once (no separate drag term is added),
avoiding double counting.

Derivation helpers below convert the published imperial formulations; they are
*literature derived* and uncalibrated for Siemens Charger/Venture equipment.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core.units import LBF, LBF_PER_MPH, LBF_PER_MPH2, SHORT_TON, FOOT


@dataclass(frozen=True)
class DavisCoefficients:
    a: float          # N
    b: float          # N/(m/s)
    c_lead: float     # N/(m/s)^2
    c_trailing: float  # N/(m/s)^2

    def resistance(self, v: float, leading: bool, v_air: float | None = None) -> float:
        """Magnitude of running resistance [N] (always >= 0)."""
        va = abs(v) if v_air is None else abs(v_air)
        c = self.c_lead if leading else self.c_trailing
        return self.a + self.b * abs(v) + c * va * va

    def mechanical(self, v: float) -> float:
        return self.a + self.b * abs(v)

    def aerodynamic(self, v_air: float, leading: bool) -> float:
        c = self.c_lead if leading else self.c_trailing
        return c * v_air * abs(v_air)  # signed with v_air


def modified_davis_mechanical(mass_kg: float, axles: int) -> tuple[float, float]:
    """AREMA *modified Davis* (Hay, 1982) mechanical terms, converted to SI.

    R [lbf/short ton] = 0.6 + 20/w + 0.01 V + K V^2/(w n),   w = short tons per axle, V mph.
    Total mechanical part: A = 0.6 W + 20 n [lbf]; B = 0.01 W [lbf/mph] with W = w n.

    Returns (A [N], B [N/(m/s)]).
    """
    w_tons = mass_kg / SHORT_TON
    a_lbf = 0.6 * w_tons + 20.0 * axles
    b_lbf_per_mph = 0.01 * w_tons
    return a_lbf * LBF, b_lbf_per_mph * LBF_PER_MPH


def davis_aero_c(frontal_area_m2: float, leading: bool, kind: str = "locomotive") -> float:
    """Original Davis (1926) aerodynamic coefficient, converted to N/(m/s)^2.

    C [lbf/mph^2] = k * A_ft2 with k = 0.0024 (leading locomotive/cab),
    0.0005 (trailing locomotive), 0.00034 (trailing passenger car).
    """
    a_ft2 = frontal_area_m2 / FOOT ** 2
    if leading:
        k = 0.0024
    else:
        k = 0.0005 if kind == "locomotive" else 0.00034
    return k * a_ft2 * LBF_PER_MPH2
