# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Review renders of the BiLevel doors variant (panels posed with the v1.1.0 contract).

Usage: .venv/bin/python scripts/render_go_bilevel_doors.py [--samples 48]
Writes renders/go-bilevel-doors/<shot>_p<p>.png and render_manifest.json.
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
from generators.vehicles import bilevel  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402

SHOTS = {  # (lod, p values, camera)
    "side_L": (0, (0.0, 0.2, 1.0), dict(loc=(1.0, 14.0, 2.2), tgt=(1.0, 0, 1.9), lens=35, res=(1800, 900))),
    "door1_L_close": (0, (0.0, 1.0), dict(loc=(9.5, 5.0, 1.8), tgt=(6.6, 0, 1.6), lens=35, res=(1400, 1000))),
    "door2_R_close": (0, (1.0,), dict(loc=(-2.0, -5.0, 1.8), tgt=(-4.9, 0, 1.6), lens=35, res=(1400, 1000))),
    "side_L_lod2": (2, (1.0,), dict(loc=(1.0, 14.0, 2.2), tgt=(1.0, 0, 1.9), lens=35, res=(1800, 900))),
}


def pose(spec, p):
    dg = spec["doors"]
    v = lambda k: dg[k]["value"]
    for o in bilevel.door_openings(spec):
        for pn in o["panels"]:
            ob = bpy.data.objects[pn["id"]]
            if "rest" not in ob:
                ob["rest"] = tuple(ob.location)
            d = bilevel.panel_open_offset(p, o["sign"], pn["dir"], pn["x1"] - pn["x0"], v("plug_out_travel"), v("plug_phase_fraction"))
            ob.location = tuple(r + dd for r, dd in zip(ob["rest"], d))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=48)
    a = ap.parse_args(argv)
    out = REPO / "renders" / "go-bilevel-doors"
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads((REPO / "specifications/vehicles/go-transit.bilevel-coach.json").read_text())
    manifest = {}
    for name, (lod, ps, cam_s) in SHOTS.items():
        sc = bl.reset_scene()
        bilevel.build(lod=lod, separate_doors=True)
        build_track(bpy.context.scene.collection, track_materials(), length=38, x0=-19, ground=False)
        setup_world(sc, False)
        setup_render(sc, a.samples, 1.0)
        cam = camera(sc)
        aim(cam, cam_s)
        sc.render.resolution_x, sc.render.resolution_y = cam_s["res"]
        for p in ps:
            pose(spec, p)
            fn = f"{name}_p{p:.1f}.png"
            sc.render.filepath = str(out / fn)
            t = time.time()
            bpy.ops.render.render(write_still=True)
            manifest[fn] = dict(lod=lod, open_fraction=p, camera=dict(location=cam_s["loc"], target=cam_s["tgt"], lens_mm=cam_s["lens"]),
                                samples=a.samples, engine="Cycles CPU + OpenImageDenoise", render_seconds=round(time.time() - t, 1),
                                blender=bpy.app.version_string)
            print("[render]", fn, flush=True)
    (out / "render_manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
