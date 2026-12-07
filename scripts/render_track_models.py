# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Render review images of the turnout and signal models (Cycles CPU, headless).

Usage:
    .venv/bin/python scripts/render_track_models.py --kind turnout --id up.no15-136-141lb [--shots a,b] [--samples 64]
    .venv/bin/python scripts/render_track_models.py --kind signal  --id signal.generic-mast-3
Output: renders/track/<asset>/NN_name.png and render_manifest.json (camera, resolution, samples). Same sky/colour
management as scripts/render_charger.py.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402,I001

from generators.core import bl  # noqa: E402
from generators.infrastructure.track import turnout_model  # noqa: E402
from generators.infrastructure.signals import signal_model  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world  # noqa: E402
import build_track_models as btm  # noqa: E402


def turnout_shots(lo, with_train: bool):
    fx = lo.frog_point[0]
    sgn = 1.0 if lo.left else -1.0
    L = lo.x_end
    s = dict(
        plan_ortho=dict(loc=(L / 2 - 6, 2 * sgn, 60.0), tgt=(L / 2 - 6, 2 * sgn, 0), ortho=max(L + 14, 30), res=(2400, 1300), up=(0, 1, 0)),
        oblique=dict(loc=(-9.0, -6.0 * sgn, 7.0), tgt=(fx * 0.45, 2.0 * sgn, 0.0), lens=28, res=(1920, 1080), env=True),
        switch_closeup=dict(loc=(-3.0, -2.8 * sgn, 1.5), tgt=(5.0, 0.4 * sgn, -0.1), lens=40, res=(1800, 1200), env=True),
        frog_closeup=dict(loc=(fx - 6.0, -2.6 * sgn, 1.6), tgt=(fx, 0.3 * sgn, -0.1), lens=40, res=(1800, 1200), env=True),
        low_along=dict(loc=(-10.0, 0.0, 1.2), tgt=(fx, 0.8 * sgn, 0.0), lens=35, res=(1920, 1080), env=True),
    )
    if with_train:
        s["with_train"] = dict(loc=(fx + 14, -9.0 * sgn, 3.0), tgt=(fx - 18, 1.0 * sgn, 1.6), lens=30, res=(1920, 1080), env=True)
    return s


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="turnout", choices=["turnout", "signal"])
    ap.add_argument("--id", default="up.no15-136-141lb")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--aspect", default="clear", choices=["stop", "approach", "clear"])
    ap.add_argument("--train", action="store_true", help="add the approved Venture set to the straight route (turnout only)")
    a = ap.parse_args(argv)
    asset = btm.asset_id(a.kind, a.id)
    out = REPO / "renders" / "track" / (asset if a.kind == "turnout" else f"{asset}.{a.aspect}")
    out.mkdir(parents=True, exist_ok=True)
    mp = out / "render_manifest.json"
    manifest = json.loads(mp.read_text()) if mp.exists() else {}
    bl.reset_scene()
    sc = bpy.context.scene
    if a.kind == "turnout":
        ob, lo = turnout_model.build(a.id, True, 0)
        shots = turnout_shots(lo, a.train)
        if a.train:
            btm.add_train(lo)
    else:
        shots = signal_model.shots(a.id)
        signal_model.build(a.id, 0, aspect=a.aspect)
        from generators.infrastructure.track import build_track
        from render_charger import track_materials
        build_track(sc.collection, track_materials(), length=60.0, x0=-30.0, ground=False)
    setup_world(sc, True)
    setup_render(sc, a.samples, a.scale)
    # ground
    import bmesh
    from generators.materials.library import make_material
    gm = make_material("trk_ground", dict(color=(0.08, 0.11, 0.04), metallic=0.0, roughness=0.95))
    b = bmesh.new(); bmesh.ops.create_grid(b, x_segments=1, y_segments=1, size=120)
    bmesh.ops.translate(b, vec=(30, 0, -0.77), verts=b.verts)
    bl.bm_object("ground", b, mats=[gm], smooth=False)
    cam = camera(sc)
    names = [s for s in (a.shots.split(",") if a.shots else shots) if s]
    for n in names:
        s = shots[n]
        aim(cam, s)
        sc.render.resolution_x, sc.render.resolution_y = s["res"]
        sc.render.filepath = str(out / f"{n}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        manifest[n] = dict(camera=dict(location=s["loc"], target=s["tgt"], ortho_scale=s.get("ortho"), lens_mm=s.get("lens", 50)),
                           resolution=s["res"], samples=a.samples, engine="Cycles CPU + OpenImageDenoise",
                           render_seconds=round(time.time() - t0, 1), blender=bpy.app.version_string, asset=asset)
        print(f"[render] {n} {time.time() - t0:.1f}s", flush=True)
    mp.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
