# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the PRELIMINARY Union terminal schematic (LOD0 GLB + summary json). Not an approved asset.

Usage: .venv/bin/python scripts/build_station_union.py
Writes exports/glb/stations/gta.toronto-union.schematic.lod0.glb and assets/stations/gta.toronto-union/schematic.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from build_charger import export_glb, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.infrastructure import station_union as su  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402


def main():
    bl.reset_scene()
    objs, info = su.build(0)
    bpy.context.view_layer.update()
    st = mesh_stats(None)
    glb = REPO / "exports" / "glb" / "stations" / "gta.toronto-union.schematic.lod0.glb"
    export_glb(glb)
    st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, content_digest=content_digest(glb.read_bytes()))
    islands = [dict(platform_faces=[i.north_face.number, i.south_face.number], tracks=[i.north_track, i.south_track],
                    face_heights_m=[i.north_face.height, i.south_face.height],
                    face_edge_offsets_m=[i.north_face.edge_offset, i.south_face.edge_offset],
                    face_categories=[i.north_face.category, i.south_face.category],
                    width_m=i.width, required_track_spacing_m=round(i.required_spacing, 3),
                    berths_m=[(round(a, 1), round(b, 1)) for a, b in i.subdivisions]) for i in info["islands"]]
    out = dict(id="gta.toronto-union.schematic", status="GENERATED", note="PRELIMINARY layout test bed; assumed dimensions; not the as-built Union shed and not an approved asset.",
               mesh=st, islands=islands, track_y_m={str(k): round(v, 3) for k, v in info["y"].items()})
    p = REPO / "assets" / "stations" / "gta.toronto-union"
    p.mkdir(parents=True, exist_ok=True)
    (p / "schematic.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2)[:1500])


if __name__ == "__main__":
    main()
