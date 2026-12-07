# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps item 4: export the standard ballasted track as a tileable straight segment (one node, ``track_standard``).

Usage: .venv/bin/python scripts/build_track_segment.py
Writes exports/glb/track/track.standard-ballasted.straight-50m.glb and assets/infrastructure/track.standard-ballasted/metadata.json.
The cross-section is published in specifications/track/standard_track_section.json (the builder's constants).
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from build_charger import export_glb, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.infrastructure.track import build_track  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402
from render_charger import track_materials  # noqa: E402


def main():
    spec = json.loads((REPO / "specifications/track/standard_track_section.json").read_text())
    tile = spec["tile"]["value"]
    bl.reset_scene()
    build_track(bpy.context.scene.collection, track_materials(), length=tile["length"], x0=0.0, ds=tile["length"] / 4,
                ground=False, name="track_standard")
    bpy.context.view_layer.update()
    st = mesh_stats(None)
    glb = REPO / "exports/glb/track/track.standard-ballasted.straight-50m.glb"
    export_glb(glb)
    meta = dict(id="track.standard-ballasted", status="GENERATED", spec="specifications/track/standard_track_section.json",
                frame=spec["frame"], length=tile["length"], ties=tile["ties"], node="track_standard",
                tiling="place copies end to end at x = k * length; ties stay at 0.61 m pitch across joints",
                glb=dict(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, triangles=st["triangles"],
                         content_digest=content_digest(glb.read_bytes())),
                validation="software validated (dimension tests against the section spec); not empirically validated",
                not_modelled=["fasteners and clips", "rail joints or welds", "subgrade and drainage", "curves (use build_track with an alignment)"])
    p = REPO / "assets/infrastructure/track.standard-ballasted/metadata.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(meta, indent=2) + "\n")
    print(meta["glb"])


if __name__ == "__main__":
    main()
