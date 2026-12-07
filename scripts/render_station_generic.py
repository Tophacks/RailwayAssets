# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Overview renders (plan + aerial) of the spec-driven GTA stations.

Usage: .venv/bin/python scripts/render_station_generic.py [gta.bloor ...] [--samples 32] [--scale 0.6]
Writes renders/stations/<id>/01_plan_ortho.png and 02_aerial.png.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from build_station_generic import ALL  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.infrastructure import station_generic as sg  # noqa: E402
from generators.infrastructure.station_layout import val  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402
from render_station import add_ground  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--scale", type=float, default=0.6)
    a = ap.parse_args(argv)
    for sid in a.ids or ALL:
        sc = bl.reset_scene()
        objs, info = sg.build(sid, 0, track_mats=track_materials())
        add_ground()
        setup_world(sc, True)
        setup_render(sc, a.samples, a.scale)
        cam = camera(sc)
        L = val(info["spec"], "layout", "platform_length")
        ys = info["ys"] + [p["y_s"] for p in info["platforms"]] + [p["y_n"] for p in info["platforms"]]
        yc, yw = 0.5 * (max(ys) + min(ys)), max(ys) - min(ys)
        shots = {"01_plan_ortho": dict(loc=(0, yc, 250), tgt=(0, yc, 0), ortho=L * 1.15, res=(2200, 700), up=(0, 1, 0)),
                 "02_aerial": dict(loc=(-L * 0.55, yc - 70 - yw, 30), tgt=(-L * 0.1, yc, 1.0), lens=35, res=(1920, 1080))}
        out = REPO / "renders" / "stations" / sid
        out.mkdir(parents=True, exist_ok=True)
        for n, s in shots.items():
            aim(cam, s)
            sc.render.resolution_x, sc.render.resolution_y = s["res"]
            sc.render.filepath = str(out / f"{n}.png")
            bpy.ops.render.render(write_still=True)
        print("[render]", sid, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
