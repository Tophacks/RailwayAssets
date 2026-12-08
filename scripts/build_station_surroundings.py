# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the station equipment GLBs and the generic surroundings GLB of every station with a walking network.

    .venv/bin/python scripts/build_station_surroundings.py [station ids...]
Outputs: exports/glb/equipment/<id>.glb + assets/equipment/<id>/metadata.json,
         exports/glb/surroundings/<station>.glb + passengers/data/surroundings.json (index)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402,F401

from build_charger import export_glb, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.infrastructure import station_equipment as eq  # noqa: E402
from generators.infrastructure import station_surroundings as su  # noqa: E402
from railwayassets.glb import content_digest, read_glb_bytes  # noqa: E402


def glb_info(path):
    b = path.read_bytes()
    js, _ = read_glb_bytes(b)
    return dict(file=str(path.relative_to(REPO)), bytes=len(b), content_digest=content_digest(b), nodes=len(js["nodes"]),
                meshes=len(js["meshes"]))


def equipment():
    for aid in eq.EQUIPMENT:
        bl.reset_scene()
        root = eq.build(aid)
        st = mesh_stats(root)
        glb = REPO / "exports" / "glb" / "equipment" / f"{aid}.glb"
        export_glb(glb)
        js, _ = read_glb_bytes(glb.read_bytes())
        kind = aid.split(".", 1)[1].replace("-", "_")
        meta = dict(schema_version="1", asset_id=aid, category="station-equipment", status="AWAITING VISUAL REVIEW",
                    status_note="Generic and unbranded; blank screens/panels with UVs for live text. Dimensions ASSUMED.",
                    dimensions=eq.DIMENSIONS.get(kind), nodes=sorted(n["name"] for n in js["nodes"]),
                    frame="origin on the ground under the device; screens and sign faces look along +X (glTF +X)",
                    triangles=st.get("triangles"), glb=glb_info(glb), build_script="scripts/build_station_surroundings.py",
                    review="renders/station-equipment/")
        out = REPO / "assets" / "equipment" / aid
        out.mkdir(parents=True, exist_ok=True)
        (out / "metadata.json").write_text(json.dumps(meta, indent=2))
        print(aid, meta["nodes"], flush=True)


def surroundings(ids):
    idx = json.loads((REPO / "passengers/data/stations/index.json").read_text())
    rows = []
    for s in idx["stations"]:
        if ids and s["id"] not in ids:
            continue
        nav = json.loads((REPO / s["file"]).read_text())
        bl.reset_scene()
        root, info = su.build(nav)
        glb = REPO / "exports" / "glb" / "surroundings" / f"{nav['id']}.glb"
        export_glb(glb)
        rows.append(dict(station=nav["id"], status="AWAITING VISUAL REVIEW", frame=nav["frame"]["kind"], glb=glb_info(glb), **info,
                         parking_note=su.SKIP_PARKING.get(nav["id"])))
        print(nav["id"], info, rows[-1]["glb"]["bytes"], flush=True)
    if not ids:
        (REPO / "passengers/data/surroundings.json").write_text(json.dumps(dict(
            schema="railwayassets.station-surroundings-index/1.0.0", layout=su.LAYOUT,
            not_real="Generic and ASSUMED surroundings and equipment; no site plan, map or photograph used.", stations=rows), indent=1))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if not args:
        equipment()
    surroundings(args)
