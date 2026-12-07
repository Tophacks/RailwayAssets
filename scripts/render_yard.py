# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Overview renders (plan + aerial) of the spec-driven yards.

Usage: .venv/bin/python scripts/render_yard.py [go.willowbrook-rmf ...] [--samples 16] [--scale 0.45]
Writes renders/stations/yards/<id>/01_plan_ortho.png and 02_aerial.png."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure import yard_builder as yb  # noqa: E402
from generators.infrastructure.yard_spec import yard_ids  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--scale", type=float, default=0.45)
    a = ap.parse_args(argv)
    for yid in a.ids or yard_ids():
        sc = bl.reset_scene()
        _, info = yb.build(yid, 0)
        setup_world(sc, True)
        setup_render(sc, a.samples, a.scale)
        cam = camera(sc)
        (x0, x1), (y0, y1) = info["x_range"], info["y_range"]
        xc, yc, L, W = 0.5 * (x0 + x1), 0.5 * (y0 + y1), x1 - x0, y1 - y0
        shots = {"01_plan_ortho": dict(loc=(xc, yc, 600), tgt=(xc, yc, 0), ortho=max(L * 1.05, W * 3.4 * 1.05), res=(2400, 800), up=(0, 1, 0)),
                 "02_aerial": dict(loc=(x0 - 0.12 * L, yc - 0.55 * L - W, 0.30 * L), tgt=(xc - 0.1 * L, yc, 0.0), lens=28, res=(1920, 1080))}
        out = REPO / "renders" / "stations" / "yards" / yid
        out.mkdir(parents=True, exist_ok=True)
        for n, s in shots.items():
            aim(cam, s)
            sc.render.resolution_x, sc.render.resolution_y = s["res"]
            sc.render.filepath = str(out / f"{n}.png")
            bpy.ops.render.render(write_still=True)
        print("[render]", yid, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
