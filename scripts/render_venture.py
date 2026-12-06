# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Render the Venture coach / cab-car review set (Cycles CPU, headless).

Usage:
    .venv/bin/python scripts/render_venture.py --kind coach|cab_car|consist [--shots a,b] [--samples 64]
            [--out renders/<kind>] [--scale 1.0]

Same lighting, colour management and track as scripts/render_charger.py. Every image is
rendered from the generator output; camera/light settings are written to render_manifest.json.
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
from generators.vehicles import charger, venture  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402

CAR = {
    "01_side_ortho":    dict(loc=(0, -40, 2.2), tgt=(0, 0, 2.2), ortho=27.0, res=(2700, 560)),
    "02_end_ortho":     dict(loc=(-40, 0, 2.2), tgt=(0, 0, 2.2), ortho=5.2, res=(1100, 1100)),
    "03_top_ortho":     dict(loc=(0, 0, 40), tgt=(0, 0, 0), ortho=27.0, res=(2700, 560), up=(0, 1, 0)),
    "04_three_quarter": dict(loc=(22.0, -13.0, 3.0), tgt=(5.0, 0, 2.0), lens=35, res=(1800, 1200)),
    "05_door_closeup":  dict(loc=(-8.6, -6.0, 2.2), tgt=(-11.2, 0, 2.0), lens=40, res=(1800, 1200)),
    "06_bogie_closeup": dict(loc=(-6.6, -4.8, 0.9), tgt=(-9.07, 0, 0.6), lens=40, res=(1800, 1200)),
}
CAB = {
    "07_front_ortho":   dict(loc=(40, 0, 2.2), tgt=(0, 0, 2.2), ortho=5.2, res=(1100, 1100)),
    "08_front_three_quarter": dict(loc=(24.5, -9.5, 2.5), tgt=(8.5, 0, 2.0), lens=40, res=(1800, 1200)),
    "cmp_076": dict(loc=(21.0, -4.6, 2.0), tgt=(6.0, 0.5, 2.0), lens=40, res=(1280, 960), env=True),
}
COACH_ENV = {"cmp_008": dict(loc=(-21.0, -15.0, 2.0), tgt=(-6.0, 0, 2.4), lens=35, res=(1280, 854), env=True)}
CONSIST = {
    "09_consist": dict(loc=(36.0, -26.0, 4.0), tgt=(4.0, 0, 2.0), lens=35, res=(1920, 1080), env=True),
    "10_consist_cab_end": dict(loc=(-40.0, -22.0, 3.2), tgt=(-62.0, 0, 2.2), lens=40, res=(1920, 1080), env=True),
}


def shots_for(kind):
    if kind == "coach":
        return {**CAR, **COACH_ENV}
    if kind == "cab_car":
        return {**CAR, **CAB}
    return CONSIST


def build_consist(env):
    """SCV-42 + 3 coaches + cab car, coupled at the coupler faces (positions from the specifications)."""
    root, _ = charger.build(lod=0, weathering=env)
    L_loco = 21.793
    L_car = 25.908
    x = -L_loco / 2 - L_car / 2
    for i in range(3):
        venture.build("coach", lod=0, name=f"VCOACH{i + 1}", x_offset=x, weathering=env)
        x -= L_car
    venture.build("cab_car", lod=0, name="VCAB", x_offset=x, flip=True, weathering=env)
    return x - L_car / 2


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="coach", choices=["coach", "cab_car", "consist"])
    ap.add_argument("--shots", default=None)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--out", default=None)
    ap.add_argument("--livery", default="via-rail-venture-2022-inspired")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args(argv)
    SH = shots_for(a.kind)
    out = Path(a.out or REPO / "renders" / {"coach": "venture-coach", "cab_car": "venture-cab-car", "consist": "consist"}[a.kind])
    out.mkdir(parents=True, exist_ok=True)
    mp = out / "render_manifest.json"
    manifest = json.loads(mp.read_text()) if mp.exists() else {}
    names = [s for s in (a.shots.split(",") if a.shots else SH) if s]
    groups = {False: [n for n in names if not SH[n].get("env")], True: [n for n in names if SH[n].get("env")]}
    for env, group in groups.items():
        if not group:
            continue
        sc = bl.reset_scene()
        t0 = time.time()
        if a.kind == "consist":
            x_end = build_consist(env)
            build_track(bpy.context.scene.collection, track_materials(), length=200, x0=x_end - 40, ground=True)
        else:
            venture.build(a.kind, livery_id=a.livery, weathering=env, lod=0)
            build_track(bpy.context.scene.collection, track_materials(), length=160 if env else 38,
                        x0=-80 if env else -19, ground=env)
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
            s = SH[n]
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
