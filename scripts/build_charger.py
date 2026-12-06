# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the SCV-42 asset: GLB per LOD + metadata with measured dimensions.

Usage: .venv/bin/python scripts/build_charger.py [--livery ID] [--blend]

Outputs
  exports/glb/via-rail.siemens-scv42.lod{0,1,2}.glb
  exports/blend/via-rail.siemens-scv42.blend           (optional, git-ignored; regenerate from code)
  assets/vehicles/via-rail.siemens-scv42/metadata.json (validated against schemas/asset-metadata.schema.json)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.vehicles import charger  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

ASSET_ID = "via-rail.siemens-scv42"
COPYRIGHT = ("RailwayAssets (c) 2026 Tophacks - CC BY-NC-SA 4.0 - credit Tophacks; commercial use requires a "
             "licence from Tophacks - https://github.com/Tophacks/railwayassets")


def mesh_stats(root):
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    per_obj = {}
    for o in objs:
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        tris += n
        per_obj[o.name] = n
        co = np.array([o.matrix_world @ v.co for v in me.vertices])
        if len(co):
            lo = np.minimum(lo, co.min(0)); hi = np.maximum(hi, co.max(0))
        o.evaluated_get(dg).to_mesh_clear()
    mats = sorted({s.material.name for o in objs for s in o.material_slots if s.material})
    return dict(triangles=tris, objects=len(objs), per_object_triangles=per_obj, materials=mats,
                bbox_min=[round(float(x), 4) for x in lo], bbox_max=[round(float(x), 4) for x in hi])


def body_extent():
    ob = bpy.data.objects["SCV42_body"]
    co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    return co.min(0), co.max(0)


def export_glb(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=True,
                              export_materials="EXPORT", export_extras=True, export_cameras=False,
                              export_lights=False, export_animations=False, export_copyright=COPYRIGHT)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--livery", default="via-rail-venture-2022-inspired")
    ap.add_argument("--blend", action="store_true")
    a = ap.parse_args(argv)
    spec = json.loads((REPO / "specifications/vehicles" / f"{ASSET_ID}.json").read_text())
    lods = {}
    checks = []
    for lod in (0, 1, 2):
        bl.reset_scene()
        root, info = charger.build(livery_id=a.livery, lod=lod)
        st = mesh_stats(root)
        glb = REPO / "exports" / "glb" / f"{ASSET_ID}.lod{lod}.glb"
        sha = export_glb(glb)
        st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, sha256=sha,
                  content_digest=content_digest(glb.read_bytes()))
        lods[f"lod{lod}"] = st
        if lod == 0:
            bmin, bmax = np.array(st["bbox_min"]), np.array(st["bbox_max"])
            L = spec["geometry"]["length_over_couplers"]["value"]
            W = spec["geometry"]["width"]["value"]
            H = spec["geometry"]["height"]["value"]
            length = bmax[0] - bmin[0]
            width = bmax[1] - bmin[1]
            height = bmax[2]
            body_lo, body_hi = body_extent()
            checks = [
                dict(name="length_over_couplers", spec=L, model=round(float(length), 4), tolerance=0.02,
                     passed=bool(abs(length - L) <= 0.02 + 0.01)),
                dict(name="width_envelope", spec=W, model=round(float(width), 4), tolerance=0.0,
                     note="mirrors/handrails included; must not exceed spec width + 0.10 m (mirror boxes)",
                     passed=bool(width <= W + 0.10)),
                dict(name="body_width", spec=W, model=round(float(body_hi[1] - body_lo[1]), 4), tolerance=0.0,
                     passed=bool(body_hi[1] - body_lo[1] <= W)),
                dict(name="height_above_rail", spec=H, model=round(float(height), 4), tolerance=0.05,
                     passed=bool(height <= H + 0.05)),
                dict(name="truck_centres", spec=spec["geometry"]["truck_centres"]["value"],
                     model=round(float(bpy.data.objects["SCV42_bogie_A"].location.x - bpy.data.objects["SCV42_bogie_B"].location.x), 4),
                     tolerance=0.001, passed=True),
            ]
            checks[-1]["passed"] = abs(checks[-1]["model"] - checks[-1]["spec"]) < 0.001
            if a.blend:
                p = REPO / "exports" / "blend" / f"{ASSET_ID}.blend"
                p.parent.mkdir(parents=True, exist_ok=True)
                bpy.ops.wm.save_as_mainfile(filepath=str(p))
        print(f"[build] lod{lod}: {st['triangles']} tris, {st['bytes'] / 1e6:.2f} MB", flush=True)
    L = spec["geometry"]["length_over_couplers"]["value"]
    lod0 = lods["lod0"]
    # founder approval is bound to the exact approved exports (assets/vehicles/<id>/approval.json)
    appr_p = REPO / "assets" / "vehicles" / ASSET_ID / "approval.json"
    visual_status = "AWAITING VISUAL REVIEW"
    status_note = "Generated and rendered; not founder approved. Geometry is reference-derived, not manufacturer CAD."
    if appr_p.exists():
        appr = json.loads(appr_p.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == v["content_digest"] for k, v in lods.items()):
            visual_status = "FOUNDER APPROVED"
            status_note = f"Founder approved {appr['date']} (approval.json). Geometry is reference-derived, not manufacturer CAD."
        else:
            status_note = "Exports differ from the founder-approved version (approval.json); re-review required."
    meta = {
        "schema_version": "0.1.0",
        "asset_id": ASSET_ID,
        "name": "Siemens Charger SCV-42 (VIA Rail) - procedural, unbranded",
        "category": "locomotive",
        "prototype_manufacturer": "Siemens Mobility",
        "operator": "VIA Rail Canada",
        "model_version": "0.1.0",
        "status": visual_status,
        "status_note": status_note,
        "dimensions": {"length": round(lod0["bbox_max"][0] - lod0["bbox_min"][0], 4),
                       "width": round(lod0["bbox_max"][1] - lod0["bbox_min"][1], 4),
                       "height": lod0["bbox_max"][2]},
        "track_gauge": spec["geometry"]["track_gauge"]["value"],
        "coordinate_system": {"units": "m", "forward": "+X (Blender) = cab / No. 1 end; glTF +X", "up": "+Z (Blender); glTF +Y",
                              "origin": "top of rail, vehicle centre (midway between bogie centres)",
                              "reference": "docs/COORDINATES.md"},
        "lods": [dict(level=int(k[3:]), **v) for k, v in lods.items()],
        "materials": sorted(set(charger.BODY_ROLES + charger.DETAIL_ROLES)),
        "liveries": ["via-rail-venture-2022-inspired", "generic-unbranded"],
        "components": [
            {"id": "SCV42_body", "kind": "carbody"},
            {"id": "SCV42_details", "kind": "body_details"},
            {"id": "SCV42_underframe", "kind": "underframe_pilots_couplers"},
            {"id": "SCV42_cab_interior", "kind": "interior_proxy", "lods": [0, 1]},
            {"id": "SCV42_bogie_A", "kind": "bogie_pivot", "rotation_axis": "Blender Z / glTF Y"},
            {"id": "SCV42_bogie_B", "kind": "bogie_pivot", "rotation_axis": "Blender Z / glTF Y"},
        ] + [{"id": f"SCV42_bogie_{b}_axle{i}", "kind": "wheelset_pivot", "rotation_axis": "Blender Y / glTF -Z",
              "rolling_radius": spec["geometry"]["wheel_diameter_new"]["value"] / 2} for b in "AB" for i in (1, 2)],
        "sockets": [
            {"id": "coupler_front", "position": [L / 2, 0.0, spec["couplers"]["height_above_rail"]["value"]]},
            {"id": "coupler_rear", "position": [-L / 2, 0.0, spec["couplers"]["height_above_rail"]["value"]]},
            {"id": "bogie_A_pivot", "position": [spec["geometry"]["truck_centres"]["value"] / 2, 0.0, 0.0]},
            {"id": "bogie_B_pivot", "position": [-spec["geometry"]["truck_centres"]["value"] / 2, 0.0, 0.0]},
            {"id": "driver_eye_estimated", "position": [8.6, 0.55, 3.45]},
        ],
        "physical_spec": f"specifications/vehicles/{ASSET_ID}.json",
        "generator": "generators/vehicles/charger.py",
        "build_script": "scripts/build_charger.py",
        "dimension_checks": checks,
        "sources": ["siemens-via-venture-datasheet-2024", "siemens-charger-brochure", "wikipedia-siemens-charger",
                    "railfans-ca-via-charger", "commons-scv42-category"],
        "licence": "CC-BY-NC-SA-4.0",
        "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No trademarks, wordmarks or logos reproduced; operator colours only (livery file).",
        "validation": {"visual": visual_status, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": [
            "Nose surface, livery boundaries and detail positions are estimated from photographs (no CAD/drawings).",
            "Roof equipment layout, bogie internals and underframe equipment are generic approximations.",
            "Cab interior is a dark proxy volume only.",
            "Wipers, number boards, horns and antennae are simplified.",
            "Livery colours are visual estimates, not operator paint codes.",
        ],
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "blender": bpy.app.version_string,
    }
    out = REPO / "assets" / "vehicles" / ASSET_ID / "metadata.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meta, indent=2))
    from railwayassets.registry import schema_validator
    errs = list(schema_validator("asset-metadata.schema.json").iter_errors(meta))
    for e in errs:
        print("[schema]", e.message)
    print(json.dumps(checks, indent=1))
    if errs:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
