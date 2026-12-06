# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Unit conversion utilities.

All physics code operates in SI internally (m, s, kg, N, J, W, m/s, rad, Pa, K).
These helpers convert railway conventions at the boundary only.
"""
from __future__ import annotations

KMH = 1000.0 / 3600.0           # 1 km/h in m/s
MPH = 0.44704                   # 1 mph in m/s (exact)
FOOT = 0.3048                   # m (exact)
INCH = 0.0254                   # m (exact)
MILE = 1609.344                 # m (exact)
LBF = 4.4482216152605           # N (exact by definition of lbm and g_n)
LB = 0.45359237                 # kg (exact)
SHORT_TON = 2000 * LB           # kg
TONNE = 1000.0                  # kg
HP_MECHANICAL = 745.69987158227022  # W (imperial/mechanical horsepower, 550 ft lbf/s)
HP_METRIC = 735.49875           # W
US_GALLON = 3.785411784e-3      # m^3 (exact)
LITRE = 1e-3                    # m^3
KWH = 3.6e6                     # J
PSI = 6894.757293168            # Pa


def kmh_to_ms(v: float) -> float: return v * KMH
def ms_to_kmh(v: float) -> float: return v / KMH
def mph_to_ms(v: float) -> float: return v * MPH
def ms_to_mph(v: float) -> float: return v / MPH
def hp_to_w(p: float) -> float: return p * HP_MECHANICAL
def w_to_hp(p: float) -> float: return p / HP_MECHANICAL
def tonnes_to_kg(m: float) -> float: return m * TONNE
def kg_to_tonnes(m: float) -> float: return m / TONNE
def lbf_to_n(f: float) -> float: return f * LBF
def n_to_lbf(f: float) -> float: return f / LBF
def kn(f: float) -> float: return f * 1e3
def celsius_to_kelvin(t: float) -> float: return t + 273.15
def kelvin_to_celsius(t: float) -> float: return t - 273.15

#: Davis-equation coefficient conversion: 1 lbf/mph -> N/(m/s), 1 lbf/mph^2 -> N/(m/s)^2
LBF_PER_MPH = LBF / MPH
LBF_PER_MPH2 = LBF / MPH ** 2

#: Recognised SI unit strings for specification parameters (see schemas/parameter.schema.json).
SI_UNITS = {
    "m", "m^2", "m^3", "s", "kg", "kg*m^2", "N", "N/(m/s)", "N/(m/s)^2", "N/m", "N*s/m",
    "J", "W", "m/s", "m/s^2", "m/s^3", "N/kg", "rad", "rad/s", "Pa", "K", "1", "kg/J", "kg/s", "J/kg",
    "kg/m^3", "count",
}
