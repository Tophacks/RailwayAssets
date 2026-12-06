# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""RailwayAssets: railway asset generation, track geometry and train physics.

Sub-packages:
    railwayassets.physics   -- standalone deterministic train physics (no Blender dependency)
    railwayassets.geometry  -- track alignment geometry consumed by physics and generators
    railwayassets.registry  -- asset/specification discovery
"""
from pathlib import Path

__version__ = "0.1.0.dev0"

#: Repository root when running from a source checkout (specifications, schemas live here).
REPO_ROOT = Path(__file__).resolve().parents[2]
