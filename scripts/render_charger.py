# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Render the SCV-42 review set (Cycles CPU, headless).

Usage:
    .venv/bin/python scripts/render_charger.py [--shots a,b,...] [--samples 64] [--out renders/charger]
            [--livery via-rail-venture-2022-inspired] [--scale 1.0]

Every image is rendered by this script from the generator output; nothing is painted over.
The camera/light setup per shot is written next to the images (render_manifest.json).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure.track import build_track  # noqa: E402
from generators.materials.library import FINISHES, make_material  # noqa: E402
from generators.vehicles import charger  # noqa: E402

#: name -> (camera location, target, ortho scale or None, lens mm, resolution)
SHOTS = {
    "01_front_ortho":   dict(loc=(40, 0, 2.25), tgt=(0, 0, 2.25), ortho=5.4, res=(1200, 1200)),
    "02_side_ortho":    dict(loc=(0, -40, 2.25), tgt=(0, 0, 2.25), ortho=23.4, res=(2400, 640)),
    "03_rear_ortho":    dict(loc=(-40, 0, 2.25), tgt=(0, 0, 2.25), ortho=5.4, res=(1200, 1200)),
    "04_top_ortho":     dict(loc=(0, 0, 40), tgt=(0, 0, 0), ortho=23.4, res=(2400, 640), up=(0, 1, 0)),
    "05_front_three_quarter": dict(loc=(21.5, -10.5, 2.6), tgt=(6.5, 0, 2.0), lens=40, res=(1800, 1200)),
    "06_rear_three_quarter":  dict(loc=(-21.0, -10.0, 3.2), tgt=(-6.5, 0, 2.0), lens=40, res=(1800, 1200)),
    "07_bogie_closeup":       dict(loc=(8.6, -5.2, 0.9), tgt=(6.2, 0, 0.6), lens=45, res=(1800, 1200)),
    "08_cab_nose_closeup":    dict(loc=(14.8, -3.6, 3.3), tgt=(9.6, 0, 2.6), lens=50, res=(1800, 1200)),
    "09_undercarriage_closeup": dict(loc=(3.5, -5.4, 0.25), tgt=(-1.0, 0, 0.75), lens=28, res=(1800, 1200)),
    "10_environment":         dict(loc=(19.0, -11.5, 2.0), tgt=(4.0, 0, 2.2), lens=35, res=(1920, 1080), env=True),
    # reference-matched viewpoints (approximate, for the comparison sheets)
    "cmp_036": dict(loc=(11.8, -10.5, 1.9), tgt=(3.4, 0.6, 2.45), lens=24, res=(1280, 854), env=True),
    "cmp_052": dict(loc=(16.8, 1.45, 1.55), tgt=(8.0, 0.0, 2.1), lens=30, res=(960, 641), env=True),
    "cmp_050": dict(loc=(5.6, 6.6, 2.3), tgt=(7.6, 0, 2.5), lens=38, res=(1280, 854), env=True),
}


def setup_world(sc, env: bool):
    w = bpy.data.worlds.new("sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(200)
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.22 if env else 0.18
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 4.0
    sun.data.angle = math.radians(1.0)
    # sun direction consistent with sky (elevation 38 deg, from front-left of the camera side)
    el, az = math.radians(38), math.radians(200)
    d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if not env:
        # soft fill from the camera side for the studio orthographic set
        fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA"))
        sc.collection.objects.link(fill)
        fill.data.energy = 9000; fill.data.size = 20
        fill.location = (8, -25, 12)
        fill.rotation_euler = (Vector((0, 0, 2)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    return sun


def setup_render(sc, samples: int, scale: float):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 6
    sc.render.resolution_percentage = int(100 * scale)
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = -0.5


def track_materials():
    names = {"rail_head": "rail_head", "rail_steel": "rail_steel", "concrete_sleeper": "concrete_sleeper",
             "steel_dark": "steel_dark", "ballast": "ballast", "ground_grass": "ground_grass"}
    return {k: make_material("trk_" + k, FINISHES[v]) for k, v in names.items()}


def camera(sc):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_end = 2000
    return cam


def aim(cam, shot):
    cam.location = shot["loc"]
    d = Vector(shot["tgt"]) - Vector(shot["loc"])
    q = d.to_track_quat("-Z", "Y")
    cam.rotation_euler = q.to_euler()
    if shot.get("up") == (0, 1, 0):
        cam.rotation_euler = (0, 0, 0)
    cam.data.type = "ORTHO" if shot.get("ortho") else "PERSP"
    if shot.get("ortho"):
        cam.data.ortho_scale = shot["ortho"]
    cam.data.lens = shot.get("lens", 50)
    cam.data.sensor_width = 36


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=",".join(SHOTS))
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--out", default=str(REPO / "renders" / "charger"))
    ap.add_argument("--livery", default="via-rail-venture-2022-inspired")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "render_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    names = [s for s in a.shots.split(",") if s]
    groups = {False: [n for n in names if not SHOTS[n].get("env")], True: [n for n in names if SHOTS[n].get("env")]}
    for env, group in groups.items():
        if not group:
            continue
        sc = bl.reset_scene()
        t0 = time.time()
        root, info = charger.build(livery_id=a.livery, weathering=env, lod=0)
        tm = track_materials()
        build_track(bpy.context.scene.collection, tm, length=160 if env else 34, x0=-90 if env else -17, ground=env)
        if not env:
            gm = make_material("studio_floor", dict(color=(0.30, 0.30, 0.31), metallic=0.0, roughness=0.8))
            import bmesh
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
    manifest_path.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
