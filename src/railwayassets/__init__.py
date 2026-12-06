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
