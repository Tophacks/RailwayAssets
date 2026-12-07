# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Track and turnout generators.

This package replaces nothing: the earlier module ``generators/infrastructure/track.py`` (ballasted straight/curved
track, used by the render scripts as ``generators.infrastructure.track.build_track``) is shadowed by this directory, so it
is loaded from its file and re-exported here, unchanged. Pure-Python layout (no Blender) is in ``layout``; the Blender
builders are in ``turnout_model``.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_legacy_path = Path(__file__).resolve().parents[1] / "track.py"
_spec = importlib.util.spec_from_file_location("generators.infrastructure._track_legacy", _legacy_path)
_legacy = importlib.util.module_from_spec(_spec)
try:                                   # needs bpy; layout-only users (tests without Blender) can ignore the failure
    _spec.loader.exec_module(_legacy)
    build_track, GAUGE, RAIL_SECTION, _frames = _legacy.build_track, _legacy.GAUGE, _legacy.RAIL_SECTION, _legacy._frames
except ModuleNotFoundError:            # pragma: no cover
    build_track = None
    GAUGE = 1.435
    RAIL_SECTION = None
