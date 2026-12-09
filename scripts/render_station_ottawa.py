# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Render the generic Ottawa station for founder review (Cycles CPU + OIDN, AgX; setup as scripts/render_charger.py).

Usage: .venv/bin/python scripts/render_station_ottawa.py [--shots a,b] [--samples 48] [--scale 1.0]
Renders go to renders/ottawa-station/ with render_manifest.json.  Vehicles shown (Venture coach, SCV-42) are the existing
approved models, for scale only; they are not part of the station asset.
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
from generators.core.shapes import add_box  # noqa: E402
from generators.infrastructure.track import build_track  # noqa: E402
from generators.materials.library import FINISHES, make_material  # noqa: E402
from generators.stations import ottawa  # noqa: E402
from generators.vehicles import charger, venture  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402

SHOTS = {
    "01_plan":        dict(loc=(0, -35, 120), tgt=(0, -35, 0), ortho=175, res=(2000, 1500), up=(0, 1, 0), ground=True),
    "02_overview":    dict(loc=(-105, -125, 62), tgt=(0, -38, 0), lens=30, res=(2000, 1200), ground=True),
    "03_building":    dict(loc=(-62, -130, 14), tgt=(0, -73, 7), lens=28, res=(2000, 1200), ground=True),
    "04_platforms":   dict(loc=(52, -4.0, 2.2), tgt=(-10, 3.0, 2.0), lens=28, res=(2000, 1200), ground=True, vehicles=True),
    "05_spiral_ramp": dict(loc=(14, -42, 14), tgt=(-5.5, -31.4, -2.0), lens=30, res=(2000, 1200), ground=True),
    "06_cutaway":     dict(loc=(30, -50, 8), tgt=(-2, -8, -3.0), lens=26, res=(2000, 1200), ground=False),
    "07_canopy_core": dict(loc=(20, -3.0, 3.0), tgt=(0, 4.5, 2.0), lens=30, res=(2000, 1200), ground=True),
    # rev2 review shots (track-spanning roofs, 500 m platforms)
    "16_plan":         dict(loc=(0, -40, 300), tgt=(0, -40, 0), ortho=300, res=(2000, 1500), up=(0, 1, 0), ground=True),
    "11_roofs_aerial": dict(loc=(-330, -220, 170), tgt=(0, -10, 0), lens=35, res=(2000, 1200), ground=True),
    "12_under_roof":   dict(loc=(40, 4.3, 1.9), tgt=(-30, -1.0, 3.2), lens=24, res=(2000, 1200), ground=True, vehicles=True),
    "14_apron":        dict(loc=(45, -24.5, 2.3), tgt=(-20, -17.0, 4.0), lens=22, res=(2000, 1200), ground=True, vehicles=True, veh_track=1),
    "15_hall_ramp":    dict(loc=(8.0, -47.0, 3.4), tgt=(-4.0, -22.0, 1.5), lens=22, res=(2000, 1200), ground=True, vehicles=True, veh_track=1, hall_light=True),
    "13_roof_section": dict(loc=(262, -4.0, 4.0), tgt=(150, -4.0, 3.2), lens=18, res=(2000, 1200), ground=True, vehicles=True),
}


def ground(hole):
    gm = make_material("ottawa_ground", FINISHES["ground_grass"])
    x0, x1, y0, y1 = hole
    big = 2000.0
    bm = bmesh.new()
    z = -0.76 - 0.5
    for c, s in (((0, (y1 + big) / 2), (2 * big, big - y1)), ((0, (y0 - big) / 2), (2 * big, big + y0)),
                 (((x0 - big) / 2, (y0 + y1) / 2), (big + x0, y1 - y0)), (((x1 + big) / 2, (y0 + y1) / 2), (big - x1, y1 - y0))):
        add_box(bm, (s[0], s[1], 1.0), center=(c[0], c[1], z))
    bl.bm_object("ground", bm, mats=[gm], smooth=False)


SPEC = None   # --spec: render another revision (default: the approved v1 spec)


def build_scene(lod_station, with_ground, with_vehicles, veh_track=3):
    sc = bl.reset_scene()
    col, lay, objs = ottawa.build(lod_station, SPEC) if SPEC else ottawa.build(lod_station)
    tm = track_materials()
    tl = max(320.0, max(p["x1"] - p["x0"] for p in lay.platforms) + 60.0)
    for i, y in enumerate(lay.track_y):
        t = build_track(bpy.context.scene.collection, tm, length=tl, x0=-tl / 2, ground=False, name=f"track{i + 1}")
        t.location.y = y
    if with_ground:
        cx, cy = lay.ramp["centre"]
        r = lay.ramp["radius"] + lay.ramp["width"] / 2 + 0.8
        ground((cx - r, cx + r + 2.5, cy - r, cy + r))
    if with_vehicles:
        coach, _ = venture.build("coach", livery_id="generic-unbranded", lod=1)
        vy = lay.track_y[veh_track - 1]
        coach.location = (-8.0, vy, 0.0)
        loco, _ = charger.build(livery_id="generic-unbranded", lod=1)
        loco.location = (16.5, vy, 0.0)
    return sc, lay


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=",".join(SHOTS))
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--out", default=str(REPO / "renders" / "ottawa-station"))
    ap.add_argument("--spec", default=None)
    a = ap.parse_args(argv)
    global SPEC
    if a.spec:
        from generators.stations import ottawa_layout
        SPEC = ottawa_layout.load_spec(Path(a.spec))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    mp = out / "render_manifest.json"
    manifest = json.loads(mp.read_text()) if mp.exists() else {}
    for n in [s for s in a.shots.split(",") if s]:
        s = SHOTS[n]
        t0 = time.time()
        sc, lay = build_scene(0 if n not in ("01_plan", "02_overview") else 1, s["ground"], s.get("vehicles", False), s.get("veh_track", 3))
        setup_world(sc, True)
        if s.get("hall_light") and "glass_y" in lay.building:      # no interior lighting is modelled; a review light only
            b = lay.building
            bpy.ops.object.light_add(type="AREA", location=(0.0, b["glass_y"] - 20.0, b["floor_z"] + b["glass_height"] - 0.5))
            lt = bpy.context.object
            lt.data.shape, lt.data.size, lt.data.size_y, lt.data.energy = "RECTANGLE", 50.0, 35.0, 60000.0
        setup_render(sc, a.samples, a.scale)
        cam = camera(sc)
        aim(cam, s)
        sc.render.resolution_x, sc.render.resolution_y = s["res"]
        sc.render.filepath = str(out / f"{n}.png")
        bpy.ops.render.render(write_still=True)
        manifest[n] = dict(camera=dict(location=s["loc"], target=s["tgt"], ortho_scale=s.get("ortho"), lens_mm=s.get("lens", 50)),
                           resolution=s["res"], samples=a.samples, engine="Cycles CPU + OpenImageDenoise", ground=s["ground"],
                           vehicles_for_scale=s.get("vehicles", False), render_seconds=round(time.time() - t0, 1), blender=bpy.app.version_string)
        print(f"[render] {n} {time.time() - t0:.1f}s", flush=True)
    mp.write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
