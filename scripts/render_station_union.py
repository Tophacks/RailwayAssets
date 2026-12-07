# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Renders of the PRELIMINARY Union terminal schematic (layout test bed, not the as-built shed).

Usage: .venv/bin/python scripts/render_station_union.py [--samples 32] [--scale 0.6]
Writes renders/stations/gta.toronto-union/*.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure import station_union as su  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402
from render_station import add_ground  # noqa: E402

SHOTS = {
    "01_plan_ortho": dict(roof=False, loc=(0, -23, 250), tgt=(0, -23, 0), ortho=480.0, res=(2200, 900), up=(0, 1, 0)),
    "02_end_ortho": dict(roof=True, ground=False, loc=(-260, -23, 5.0), tgt=(0, -23, 5.0), ortho=70.0, res=(1800, 900)),
    "03_aerial_roof_hidden": dict(loc=(-120, -90, 38), tgt=(-30, -22, 3), lens=35, res=(1920, 1080), roof=False),
    "04_aerial_with_roof": dict(loc=(-120, -90, 38), tgt=(-30, -22, 3), lens=35, res=(1920, 1080), roof=True),
}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--scale", type=float, default=0.6)
    a = ap.parse_args(argv)
    out = REPO / "renders" / "stations" / "gta.toronto-union"
    out.mkdir(parents=True, exist_ok=True)
    sc = bl.reset_scene()
    su.build(0, track_mats=track_materials())
    add_ground()
    setup_world(sc, True)
    setup_render(sc, a.samples, a.scale)
    cam = camera(sc)
    for n, s in SHOTS.items():
        bpy.data.objects["station_shed"].hide_render = not s.get("roof", True)
        bpy.data.objects["render_ground"].hide_render = not s.get("ground", True)
        aim(cam, s)
        sc.render.resolution_x, sc.render.resolution_y = s["res"]
        sc.render.filepath = str(out / f"{n}.png")
        bpy.ops.render.render(write_still=True)
        print("[render]", n, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
