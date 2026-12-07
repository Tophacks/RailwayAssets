# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Review renders of the articulated doors variant (door leaves posed with the 0..1 open contract).

Usage: .venv/bin/python scripts/render_venture_doors.py [--samples 48]
Writes renders/venture-doors/<kind>_<side>_p<p>.png and render_manifest.json.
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
from generators.vehicles import venture  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402

SHOTS = {  # (kind, side sign, lod, p values, camera)
    "coach_L": ("coach", 1, 0, (0.0, 0.2, 1.0), dict(loc=(-8.2, 6.2, 2.4), tgt=(-11.2, 0, 2.2), lens=38, res=(1500, 1000))),
    "coach_R": ("coach", -1, 0, (1.0,), dict(loc=(-8.2, -6.2, 2.4), tgt=(-11.2, 0, 2.2), lens=38, res=(1500, 1000))),
    "cab_car_R": ("cab_car", -1, 0, (0.0, 1.0), dict(loc=(-8.2, -6.2, 2.4), tgt=(-11.2, 0, 2.2), lens=38, res=(1500, 1000))),
    "coach_L_lod2": ("coach", 1, 2, (1.0,), dict(loc=(-8.2, 6.2, 2.4), tgt=(-11.2, 0, 2.2), lens=38, res=(1500, 1000))),
}


def pose(spec, kind, p):
    dg = spec["doors"]
    v = lambda k: dg[k]["value"]
    for lf in venture.door_leaves(spec, kind):
        ob = bpy.data.objects[lf["id"]]
        if "rest" not in ob:
            ob["rest"] = tuple(ob.location)
        d = venture.door_open_offset(p, lf["sign"], v("slide_travel"), v("plug_out_travel"), v("plug_phase_fraction"))
        ob.location = tuple(r + dd for r, dd in zip(ob["rest"], d))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=48)
    a = ap.parse_args(argv)
    out = REPO / "renders" / "venture-doors"
    out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, (kind, s, lod, ps, cam_s) in SHOTS.items():
        sc = bl.reset_scene()
        venture.build(kind, lod=lod, separate_doors=True)
        spec = json.loads((REPO / "specifications/vehicles" / f"{venture.SPEC_IDS[kind]}.json").read_text())
        build_track(bpy.context.scene.collection, track_materials(), length=38, x0=-19, ground=False)
        setup_world(sc, False)
        setup_render(sc, a.samples, 1.0)
        cam = camera(sc)
        aim(cam, cam_s)
        sc.render.resolution_x, sc.render.resolution_y = cam_s["res"]
        for p in ps:
            pose(spec, kind, p)
            fn = f"{name}_p{p:.1f}.png"
            sc.render.filepath = str(out / fn)
            t = time.time()
            bpy.ops.render.render(write_still=True)
            manifest[fn] = dict(kind=kind, lod=lod, open_fraction=p, camera=dict(location=cam_s["loc"], target=cam_s["tgt"], lens_mm=cam_s["lens"]),
                                samples=a.samples, engine="Cycles CPU + OpenImageDenoise", render_seconds=round(time.time() - t, 1),
                                blender=bpy.app.version_string)
            print("[render]", fn, flush=True)
    (out / "render_manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
