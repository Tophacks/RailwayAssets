# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the Venture coach and cab car: GLB per LOD + metadata with measured dimensions.

Usage: .venv/bin/python scripts/build_venture.py [--kind coach|cab_car|all] [--livery ID]

Outputs per car
  exports/glb/<asset_id>.lod{0,1,2}.glb
  assets/vehicles/<asset_id>/metadata.json   (validated against schemas/asset-metadata.schema.json)

Status is AWAITING VISUAL REVIEW unless assets/vehicles/<asset_id>/approval.json records a founder
approval whose content digests match the exports (same rule as the SCV-42).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from build_charger import export_glb, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.vehicles import venture  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

NAMES = {"coach": "Siemens Venture coach (VIA Rail) - procedural, unbranded",
         "cab_car": "Siemens Venture cab car (VIA Rail) - procedural, unbranded"}
CATEGORY = {"coach": "passenger-coach", "cab_car": "passenger-cab-car"}


def _v(spec, g, n):
    return spec[g][n]["value"]


def build_one(kind, livery):
    asset_id = venture.SPEC_IDS[kind]
    P = venture.PREFIX[kind]
    spec = json.loads((REPO / "specifications/vehicles" / f"{asset_id}.json").read_text())
    lods, checks = {}, []
    for lod in (0, 1, 2):
        bl.reset_scene()
        root, info = venture.build(kind, livery_id=livery, lod=lod)
        bpy.context.view_layer.update()
        st = mesh_stats(root)
        glb = REPO / "exports" / "glb" / f"{asset_id}.lod{lod}.glb"
        sha = export_glb(glb)
        st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, sha256=sha,
                  content_digest=content_digest(glb.read_bytes()))
        lods[f"lod{lod}"] = st
        if lod == 0:
            bmin, bmax = np.array(st["bbox_min"]), np.array(st["bbox_max"])
            L, W, H = (_v(spec, "geometry", k) for k in ("length_over_couplers", "width", "height"))
            ob = bpy.data.objects[f"{P}_body"]
            co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
            body_w = float(co[:, 1].max() - co[:, 1].min())
            tc_model = bpy.data.objects[f"{P}_bogie_A"].location.x - bpy.data.objects[f"{P}_bogie_B"].location.x
            floor_body = float(co[:, 2].min())
            checks = [
                dict(name="length_over_couplers", spec=L, model=round(float(bmax[0] - bmin[0]), 4), tolerance=0.02,
                     passed=bool(abs((bmax[0] - bmin[0]) - L) <= 0.02)),
                dict(name="width_envelope", spec=W, model=round(float(bmax[1] - bmin[1]), 4), tolerance=0.10,
                     note="handrails, door steps and (cab car) mirror boxes included; must not exceed spec width + 0.10 m",
                     passed=bool(bmax[1] - bmin[1] <= W + 0.10)),
                dict(name="body_width", spec=W, model=round(body_w, 4), tolerance=0.0, passed=bool(body_w <= W)),
                dict(name="height_above_rail", spec=H, model=round(float(bmax[2]), 4), tolerance=0.05,
                     passed=bool(bmax[2] <= H + 0.05)),
                dict(name="truck_centres", spec=_v(spec, "geometry", "truck_centres"), model=round(float(tc_model), 4),
                     tolerance=0.001, passed=bool(abs(tc_model - _v(spec, "geometry", "truck_centres")) < 0.001)),
                dict(name="body_side_bottom_below_floor", spec=_v(spec, "geometry", "floor_height"), model=round(floor_body, 4),
                     tolerance=0.0, note="painted body side must start below the data-sheet floor height",
                     passed=bool(floor_body < _v(spec, "geometry", "floor_height"))),
            ]
        print(f"[build] {kind} lod{lod}: {st['triangles']} tris, {st['bytes'] / 1e6:.2f} MB", flush=True)
    L = _v(spec, "geometry", "length_over_couplers")
    zc = _v(spec, "couplers", "height_above_rail")
    tc = _v(spec, "geometry", "truck_centres")
    visual_status = "AWAITING VISUAL REVIEW"
    status_note = "Generated and rendered; not founder approved. Geometry is photo-derived around data-sheet dimensions, not manufacturer CAD."
    appr_p = REPO / "assets" / "vehicles" / asset_id / "approval.json"
    if appr_p.exists():
        appr = json.loads(appr_p.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == v["content_digest"] for k, v in lods.items()):
            visual_status = "FOUNDER APPROVED"
            status_note = f"Founder approved {appr['date']} (approval.json)."
        else:
            status_note = "Exports differ from the founder-approved version (approval.json); re-review required."
    components = [{"id": f"{P}_body", "kind": "carbody"}, {"id": f"{P}_details", "kind": "body_details"},
                  {"id": f"{P}_underframe", "kind": "underframe_couplers_gangways"},
                  {"id": f"{P}_interior", "kind": "interior_proxy", "lods": [0, 1]}]
    if kind == "cab_car":
        components.append({"id": f"{P}_cab_interior", "kind": "interior_proxy", "lods": [0, 1]})
    components += [{"id": f"{P}_bogie_{b}", "kind": "bogie_pivot", "rotation_axis": "Blender Z / glTF Y"} for b in "AB"]
    components += [{"id": f"{P}_bogie_{b}_axle{i}", "kind": "wheelset_pivot", "rotation_axis": "Blender Y / glTF -Z",
                    "rolling_radius": _v(spec, "geometry", "wheel_diameter_new") / 2} for b in "AB" for i in (1, 2)]
    d0, d1 = venture.door_x(spec)
    sockets = [{"id": "coupler_front", "position": [L / 2, 0.0, zc]}, {"id": "coupler_rear", "position": [-L / 2, 0.0, zc]},
               {"id": "bogie_A_pivot", "position": [tc / 2, 0.0, 0.0]}, {"id": "bogie_B_pivot", "position": [-tc / 2, 0.0, 0.0]},
               {"id": "door_left", "position": [round((d0 + d1) / 2, 4), 1.6, _v(spec, "geometry", "floor_height")]},
               {"id": "door_right", "position": [round((d0 + d1) / 2, 4), -1.6, _v(spec, "geometry", "floor_height")]}]
    if kind == "cab_car":
        sockets.append({"id": "driver_eye_estimated", "position": [round(8.6 + venture.cab_shift(spec), 4), 0.55, 3.45]})
    limitations = [
        "Window count, size and pitch, door position and livery boundaries are estimated from photographs (no drawings).",
        "One door per side at the No. 2 end is inferred from photographs of coupled cars; not confirmed by a drawing.",
        "Interior is a dark proxy volume with seat-back silhouettes only.",
        "Bogie type unconfirmed: generic air-spring passenger bogie with disc brakes; wheelbase and wheel diameter are estimates.",
        "Underframe equipment layout and skirts are generic approximations.",
        "Gangway diaphragm is a simplified bellows block.",
        "Livery colours are visual estimates, not operator paint codes; wordmarks, maple leaf and class lettering omitted.",
    ]
    if kind == "cab_car":
        limitations.insert(0, "Cab section reuses the founder-approved SCV-42 nose (secondary source: identical nose), "
                              "widened to this car's data-sheet width; its own fit is not separately verified.")
    meta = {
        "schema_version": "0.1.0", "asset_id": asset_id, "name": NAMES[kind], "category": CATEGORY[kind],
        "prototype_manufacturer": "Siemens Mobility", "operator": "VIA Rail Canada", "model_version": "0.1.0",
        "status": visual_status, "status_note": status_note,
        "dimensions": {"length": round(lods["lod0"]["bbox_max"][0] - lods["lod0"]["bbox_min"][0], 4),
                       "width": round(lods["lod0"]["bbox_max"][1] - lods["lod0"]["bbox_min"][1], 4),
                       "height": lods["lod0"]["bbox_max"][2]},
        "track_gauge": _v(spec, "geometry", "track_gauge"),
        "coordinate_system": {"units": "m", "forward": "+X (Blender) = No. 1 end" + (" (cab)" if kind == "cab_car" else "") + "; glTF +X",
                              "up": "+Z (Blender); glTF +Y", "origin": "top of rail, vehicle centre (midway between bogie centres)",
                              "reference": "docs/COORDINATES.md"},
        "lods": [dict(level=int(k[3:]), **v) for k, v in lods.items()],
        "materials": sorted(set(venture.BODY_ROLES + venture.DETAIL_ROLES)),
        "liveries": ["via-rail-venture-2022-inspired", "generic-unbranded"],
        "components": components, "sockets": sockets,
        "physical_spec": f"specifications/vehicles/{asset_id}.json",
        "generator": "generators/vehicles/venture.py", "build_script": "scripts/build_venture.py",
        "dimension_checks": checks,
        "sources": ["siemens-via-venture-datasheet-2024", "wikipedia-siemens-venture", "commons-scv42-category"],
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No trademarks, wordmarks or logos reproduced; operator colours only (livery file).",
        "validation": {"visual": visual_status, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": limitations,
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "blender": bpy.app.version_string,
    }
    out = REPO / "assets" / "vehicles" / asset_id / "metadata.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meta, indent=2))
    from railwayassets.registry import schema_validator
    errs = list(schema_validator("asset-metadata.schema.json").iter_errors(meta))
    for e in errs:
        print("[schema]", e.message)
    print(json.dumps(checks, indent=1))
    return not errs and all(c["passed"] for c in checks)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="all", choices=["coach", "cab_car", "all"])
    ap.add_argument("--livery", default="via-rail-venture-2022-inspired")
    a = ap.parse_args(argv)
    ok = all([build_one(k, a.livery) for k in (["coach", "cab_car"] if a.kind == "all" else [a.kind])])
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
