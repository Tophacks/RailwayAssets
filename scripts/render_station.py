# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Render the station review set (Cycles CPU, headless), including the approved Venture trainset at the platform.

Usage: .venv/bin/python scripts/render_station.py [--station gta.brampton] [--shots a,b] [--samples 64] [--scale 1.0]

Same lighting, colour management and track as scripts/render_venture.py. Camera/light settings are written to
renders/stations/<id>/render_manifest.json. The trainset is the approved SCV-42 + 4 coaches + cab car built by
scripts/render_venture.py, moved onto the south track; its standing position is illustrative.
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
import bmesh  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure import station_brampton as sb  # noqa: E402
from generators.infrastructure.station_layout import load_station_spec, val  # noqa: E402
from generators.infrastructure.track import build_track  # noqa: E402
from generators.materials.library import FINISHES, make_material  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402
from render_venture import build_consist  # noqa: E402


def shots(spec):
    sp = val(spec, "layout", "tracks", "centre_spacing")
    pos = spec["layout"]["positions_along_platform"]
    L = val(spec, "platform", "length")
    X = lambda f: -L / 2 + f * L
    xw, xe, xb = X(pos["west_tunnel"]["value"]), X(pos["east_tunnel"]["value"]), X(pos["entrance_building"]["value"])
    bx = X(sum(pos["via_boarding_area"]["value"]) / 2)
    ys = -sp / 2      # south track centre
    S = {
        "01_plan_ortho":   dict(loc=(0, 0, 200), tgt=(0, 0, 0), ortho=330.0, res=(3300, 700), up=(0, 1, 0)),
        "02_end_ortho":    dict(loc=(-230, 0, 3.5), tgt=(0, 0, 3.5), ortho=24.0, res=(1400, 800)),
        "03_east_view":    dict(loc=(xb - 40, ys - 2.65, 1.85), tgt=(xb + 22, sp / 2 + 1.5, 2.3), lens=30, res=(1280, 854), env=True, cmp="brampton-2025-09-29"),
        "04_entrance_east": dict(loc=(xe - 9, -5.4, 1.8), tgt=(xe + 1.0, 7.0, 2.0), lens=35, res=(1800, 1200), env=True),
        "05_south_shelters": dict(loc=(bx + 30, 6.0, 1.8), tgt=(bx - 6, -6.5, 1.4), lens=30, res=(1800, 1200), env=True),
        "06_platform_end_stairs": dict(loc=(L / 2 + 14, -13.0, 3.2), tgt=(L / 2, -6.2, 0.3), lens=35, res=(1800, 1200), env=True),
        "07_aerial":       dict(loc=(xe - 55, -48.0, 22.0), tgt=(xe - 5, 0, 1.0), lens=35, res=(1920, 1080), env=True),
        "08_train_at_platform": dict(loc=(bx - 80, 17.0, 9.0), tgt=(bx - 5, -3.0, 2.0), lens=28, res=(1920, 1080), env=True, train=bx),
        "09_train_edge_closeup": dict(loc=(bx + 6.0, ys - 3.4, 0.62), tgt=(bx - 2.0, ys, 0.45), lens=24, res=(1800, 1200), env=True, train=bx),
        "10_train_end_three_quarter": dict(loc=(bx + 52, -20.0, 3.2), tgt=(bx + 18, -3.0, 2.0), lens=35, res=(1920, 1080), env=True, train=bx),
        # raised accessible boarding pad (south platform) and curved shelter roofs (founder-directed refinements, 2026-12-07)
        "11_raised_boarding": dict(loc=(X(val(spec, "platform", "raised_boarding_position")) - 20, ys + 1.4, 1.5),
                                   tgt=(X(val(spec, "platform", "raised_boarding_position")) + 2, ys - 4.0, 0.3), lens=26, res=(1800, 1200), env=True),
        "12_curved_shelter": dict(loc=(X(0.30) + 20, -9.5, 1.9), tgt=(X(0.30) + 3, -5.6, 1.6), lens=35, res=(1800, 1200), env=True),
    }
    return S


def add_ground(sz=700.0):
    gm = make_material("render_ground", FINISHES["ground_grass"])
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1.0)       # thick earth block: hides the tunnels when seen edge-on
    bmesh.ops.scale(b, vec=(2 * sz, 2 * sz, 20.0), verts=b.verts)
    bmesh.ops.translate(b, vec=(0, 0, -0.762 - 10.0), verts=b.verts)
    bl.bm_object("render_ground", b, mats=[gm], smooth=False)


def build_scene(spec, env, train_x):
    objs, info = sb.build(0)
    tm = track_materials()
    for A in (info["north"], info["south"]):
        build_track(bpy.context.scene.collection, tm, length=A.length, alignment=A, ds=5.0, ground=False, name="track")
    add_ground()
    if train_x is not None:
        before = set(bpy.data.objects)
        x_end = build_consist(env)
        new = [o for o in bpy.data.objects if o not in before and o.parent is None]
        x_centre = (10.9 + x_end) / 2
        sp = val(spec, "layout", "tracks", "centre_spacing")
        for o in new:
            o.location.x += train_x - x_centre
            o.location.y += -sp / 2
        bpy.context.view_layer.update()
    return info


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", default="gta.brampton")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args(argv)
    spec = load_station_spec(a.station)
    SH = shots(spec)
    out = REPO / "renders" / "stations" / a.station
    out.mkdir(parents=True, exist_ok=True)
    mp = out / "render_manifest.json"
    manifest = json.loads(mp.read_text()) if mp.exists() else {}
    names = [s for s in (a.shots.split(",") if a.shots else SH) if s]
    groups = {}
    for n in names:
        groups.setdefault((bool(SH[n].get("env")), SH[n].get("train")), []).append(n)
    for (env, train), group in groups.items():
        sc = bl.reset_scene()
        t0 = time.time()
        build_scene(spec, env, train)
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
                               environment=env, trainset_at_platform=train is not None, signage="neutral",
                               build_seconds=round(build_s, 1), render_seconds=round(time.time() - t1, 1), blender=bpy.app.version_string)
            print(f"[render] {n} {time.time() - t1:.1f}s", flush=True)
    mp.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
