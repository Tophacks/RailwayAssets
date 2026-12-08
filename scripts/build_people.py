# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the simple people GLBs (generators/people/person.py).

    .venv/bin/python scripts/build_people.py
Outputs: exports/glb/people/<variant>.glb (LOD0, with the walk animation), assets/people/<variant>/metadata.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from build_charger import COPYRIGHT, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.people import person as P  # noqa: E402
from railwayassets.glb import content_digest, read_glb_bytes  # noqa: E402


def export_animated(path: Path, anim_name: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.name = anim_name
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=True,
                              export_materials="EXPORT", export_extras=True, export_cameras=False, export_lights=False,
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_copyright=COPYRIGHT)


def main():
    for vid in P.VARIANTS:
        bl.reset_scene()
        root = P.build(vid)
        frames = P.animate_walk(root)
        st = mesh_stats(root)
        glb = REPO / "exports" / "glb" / "people" / f"{vid}.glb"
        export_animated(glb, "walk")
        js, _ = read_glb_bytes(glb.read_bytes())
        nodes = sorted(n["name"] for n in js["nodes"])
        anims = [a["name"] for a in js.get("animations", [])]
        meta = dict(schema_version="1", asset_id=vid, name=f"Simple person ({vid.split('.')[-1]})", category="person",
                    status="AWAITING VISUAL REVIEW",
                    status_note="Generic, unbranded, low-poly figure; proportions ASSUMED (no anthropometric source). Not a likeness of anyone.",
                    contract=P.SCHEMA, nodes=nodes, animations=anims, walk_cycle_s=P.WALK_CYCLE_S, walk_speed=P.WALK_SPEED,
                    frames=frames, fps=P.FPS, tintable_materials=["person_top", "person_bottom", "person_skin", "person_hair"],
                    height_m=P.BODY["height"], proportions=P.BODY, glb=dict(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size,
                    content_digest=content_digest(glb.read_bytes()), **{k: v for k, v in st.items() if k != "file"}),
                    build_script="scripts/build_people.py", review="renders/people/")
        out = REPO / "assets" / "people" / vid
        out.mkdir(parents=True, exist_ok=True)
        (out / "metadata.json").write_text(json.dumps(meta, indent=2))
        print(vid, nodes, anims, glb.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
