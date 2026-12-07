# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic block signalling and turnout interlocking (a simplified rule set; see docs/TRACK_AND_SIGNALLING.md).

This is **not** a reproduction of any operating rulebook (no CROR/NORAC/GCOR text was used). Aspects, names and
cascading are a documented generic four-aspect scheme "inspired by" North American practice.
Imported as the top-level package ``signalling`` (like ``generators``); it builds on ``railwayassets.geometry.network``.
"""
from .aspects import ASPECT_RULES, Aspect, cascade
from .interlocking import Interlocking, Route, RouteResult
from .system import Occupancy, Signal, SignalSystem, occupied_edges

__all__ = ["ASPECT_RULES", "Aspect", "cascade", "Interlocking", "Route", "RouteResult", "Occupancy", "Signal",
           "SignalSystem", "occupied_edges"]
