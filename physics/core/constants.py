# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Physical constants (SI). Values are conventional/standard, not railway-specific."""

#: Standard gravitational acceleration [m/s^2] (CGPM 1901 conventional value).
G = 9.80665
#: Air density at 15 degC, 101.325 kPa (ISA sea level) [kg/m^3].
RHO_AIR_ISA = 1.225
#: Specific gas constant of dry air [J/(kg K)].
R_AIR = 287.058
#: Reference density for Davis C coefficients: ISA sea level computed with R_AIR (= 1.22498 kg/m^3).
RHO_REF = 101325.0 / (R_AIR * 288.15)
#: Standard track gauge [m].
STANDARD_GAUGE = 1.435
#: Approximate lateral distance between rail-head centre lines for standard gauge [m].
#: Used to convert cant (superelevation height) into a cant angle. Literature value 1.500 m
#: (UIC/EN 13803 convention); AREMA practice uses ~1.51 m (59.5 in). Uncertainty +/- 0.01 m.
RAIL_CENTRE_DISTANCE = 1.500
#: Lower heating value of North American No. 2 diesel [J/kg] (literature: 42.6-43.1 MJ/kg).
DIESEL_LHV = 42.8e6
#: Density of No. 2 diesel at 15 degC [kg/m^3] (literature range 820-850).
DIESEL_DENSITY = 835.0
