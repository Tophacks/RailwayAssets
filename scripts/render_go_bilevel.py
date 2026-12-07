# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Render the GO BiLevel coach review set (Cycles CPU, headless).

Usage:
    .venv/bin/python scripts/render_go_bilevel.py [--shots a,b,...] [--samples 64] [--out renders/go-bilevel-coach]
            [--livery go-transit-inspired] [--scale 1.0]

Same lighting, colour management and track as scripts/render_charger.py. Every image is rendered from the
generator output; camera/light settings are written to render_manifest.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure.track import build_track  # noqa: E402
from generators.materials.library import make_material  # noqa: E402
from generators.vehicles import bilevel  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402

SHOTS = {
    "01_end_ortho":     dict(loc=(40, 0, 2.6), tgt=(0, 0, 2.6), ortho=5.6, res=(1200, 1200)),
    "02_side_ortho":    dict(loc=(0, -40, 2.4), tgt=(0, 0, 2.4), ortho=28.0, res=(2400, 620)),
    "03_end_ortho_rear": dict(loc=(-40, 0, 2.6), tgt=(0, 0, 2.6), ortho=5.6, res=(1200, 1200)),
    "04_top_ortho":     dict(loc=(0, 0, 40), tgt=(0, 0, 0), ortho=28.0, res=(2400, 620), up=(0, 1, 0)),
    "05_three_quarter_a": dict(loc=(24.0, -11.0, 2.9), tgt=(5.0, 0, 2.4), lens=40, res=(1800, 1200)),
    "06_three_quarter_b": dict(loc=(-24.0, -11.0, 2.9), tgt=(-5.0, 0, 2.4), lens=40, res=(1800, 1200)),
    "07_bogie_closeup": dict(loc=(12.0, -5.0, 0.9), tgt=(9.75, 0, 0.7), lens=45, res=(1800, 1200)),
    "08_door_closeup":  dict(loc=(8.0, -5.5, 1.6), tgt=(6.0, 0, 1.7), lens=45, res=(1800, 1200)),
    "09_undercarriage_closeup": dict(loc=(3.5, -5.4, 0.25), tgt=(-1.0, 0, 0.9), lens=28, res=(1800, 1200)),
    "10_environment":   dict(loc=(21.0, -12.0, 2.0), tgt=(2.0, 0, 2.6), lens=35, res=(1920, 1080), env=True),
    # reference-matched viewpoint (approximate, for the comparison sheet): oblique from one end
    "cmp_a": dict(loc=(33.0, -9.0, 1.9), tgt=(4.0, 0, 2.4), lens=70, res=(1280, 768), env=True),
}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=",".join(SHOTS))
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--out", default=str(REPO / "renders" / "go-bilevel-coach"))
    ap.add_argument("--livery", default="go-transit-inspired")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    mp = out / "render_manifest.json"
    manifest = json.loads(mp.read_text()) if mp.exists() else {}
    names = [s for s in a.shots.split(",") if s]
    groups = {False: [n for n in names if not SHOTS[n].get("env")], True: [n for n in names if SHOTS[n].get("env")]}
    for env, group in groups.items():
        if not group:
            continue
        sc = bl.reset_scene()
        t0 = time.time()
        bilevel.build(livery_id=a.livery, weathering=env, lod=0)
        build_track(bpy.context.scene.collection, track_materials(), length=160 if env else 34,
                    x0=-90 if env else -17, ground=env)
        if not env:
            import bmesh
            gm = make_material("studio_floor", dict(color=(0.30, 0.30, 0.31), metallic=0.0, roughness=0.8))
            b = bmesh.new(); bmesh.ops.create_grid(b, x_segments=1, y_segments=1, size=80)
            bmesh.ops.translate(b, vec=(0, 0, -0.76), verts=b.verts)
            bl.bm_object("floor", b, mats=[gm], smooth=False)
        setup_world(sc, env)
        setup_render(sc, a.samples, a.scale)
        cam = camera(sc)
        build_s = time.time() - t0
        for n in group:
            s = SHOTS[n]
            aim(cam, s)
            sc.render.resolution_x, sc.render.resolution_y = s["res"]
            sc.render.filepath = str(out / f"{n}.png")
            t1 = time.time()
            bpy.ops.render.render(write_still=True)
            manifest[n] = dict(camera=dict(location=s["loc"], target=s["tgt"], ortho_scale=s.get("ortho"), lens_mm=s.get("lens", 50)),
                               resolution=s["res"], samples=a.samples, engine="Cycles CPU + OpenImageDenoise",
                               livery=a.livery, environment=env, weathering=env, build_seconds=round(build_s, 1),
                               render_seconds=round(time.time() - t1, 1), blender=bpy.app.version_string)
            print(f"[render] {n} {time.time() - t1:.1f}s", flush=True)
    mp.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
