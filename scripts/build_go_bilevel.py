# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the GO Transit BiLevel coach: GLB per LOD + metadata with measured dimensions.

Usage: .venv/bin/python scripts/build_go_bilevel.py [--livery ID]

Outputs
  exports/glb/go-transit.bilevel-coach.lod{0,1,2}.glb
  assets/vehicles/go-transit.bilevel-coach/metadata.json   (validated against schemas/asset-metadata.schema.json)

Status is AWAITING VISUAL REVIEW unless assets/vehicles/go-transit.bilevel-coach/approval.json records a founder
approval whose content digests match the exports (same rule as the SCV-42 and Venture cars).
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
from generators.vehicles import bilevel  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

ASSET_ID = bilevel.SPEC_IDS["coach"]      # reassigned in main() from --kind
P = bilevel.PREFIX["coach"]
KIND = "coach"


def _v(spec, g, n):
    return spec[g][n]["value"]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--livery", default="go-transit-inspired")
    ap.add_argument("--kind", default="coach", choices=["coach", "cab_car"])
    a = ap.parse_args(argv)
    global ASSET_ID, P, KIND
    KIND = a.kind
    ASSET_ID, P = bilevel.SPEC_IDS[KIND], bilevel.PREFIX[KIND]
    spec = json.loads((REPO / "specifications/vehicles" / f"{ASSET_ID}.json").read_text())
    lods, checks = {}, []
    for lod in (0, 1, 2):
        bl.reset_scene()
        root, info = bilevel.build(KIND, livery_id=a.livery, lod=lod)
        bpy.context.view_layer.update()
        st = mesh_stats(root)
        glb = REPO / "exports" / "glb" / f"{ASSET_ID}.lod{lod}.glb"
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
            ba, bb = bpy.data.objects[f"{P}_bogie_A"], bpy.data.objects[f"{P}_bogie_B"]
            tc_model = ba.location.x - bb.location.x
            ax = sorted(o.location.x for o in bpy.data.objects if o.name.startswith(f"{P}_bogie_A_axle"))
            wb_model = ax[1] - ax[0]
            wr = [o.location.z for o in bpy.data.objects if o.name.startswith(f"{P}_bogie_A_axle")]
            tc, wb, wd = (_v(spec, "geometry", k) for k in ("truck_centres", "bogie_wheelbase", "wheel_diameter_new"))
            checks = [
                dict(name="length_over_couplers", spec=L, model=round(float(bmax[0] - bmin[0]), 4), tolerance=0.02,
                     passed=bool(abs((bmax[0] - bmin[0]) - L) <= 0.02)),
                dict(name="width_envelope", spec=W, model=round(float(bmax[1] - bmin[1]), 4), tolerance=0.10,
                     note="handrails and mirror boxes included; must not exceed spec width + 0.10 m",
                     passed=bool(bmax[1] - bmin[1] <= W + 0.10)),
                dict(name="body_width", spec=W, model=round(body_w, 4), tolerance=0.0, passed=bool(body_w <= W)),
                dict(name="height_above_rail", spec=H, model=round(float(bmax[2]), 4), tolerance=0.05,
                     passed=bool(bmax[2] <= H + 0.05)),
                dict(name="truck_centres", spec=tc, model=round(float(tc_model), 4), tolerance=0.001,
                     passed=bool(abs(tc_model - tc) < 0.001),
                     note="ESTIMATED from a photograph (no source gives it)"),
                dict(name="truck_wheelbase", spec=wb, model=round(float(wb_model), 4), tolerance=0.001,
                     passed=bool(abs(wb_model - wb) < 0.001)),
                dict(name="wheel_radius_axle_height", spec=round(wd / 2, 4), model=round(float(wr[0]), 4), tolerance=0.001,
                     passed=bool(abs(wr[0] - wd / 2) < 0.001), note="axle centre height above rail = wheel radius"),
            ]
        print(f"[build] lod{lod}: {st['triangles']} tris, {st['bytes'] / 1e6:.2f} MB", flush=True)
    L = _v(spec, "geometry", "length_over_couplers")
    zc = _v(spec, "couplers", "height_above_rail")
    tc = _v(spec, "geometry", "truck_centres")
    visual_status = "AWAITING VISUAL REVIEW"
    status_note = ("Generated and rendered; not founder approved. Geometry is photo-derived around secondary-source "
                   "dimensions, not manufacturer CAD.")
    appr_p = REPO / "assets" / "vehicles" / ASSET_ID / "approval.json"
    if appr_p.exists():
        appr = json.loads(appr_p.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == v["content_digest"] for k, v in lods.items()):
            visual_status = "FOUNDER APPROVED"
            status_note = f"Founder approved {appr['date']} (approval.json)."
        else:
            status_note = "Exports differ from the founder-approved version (approval.json); re-review required."
    components = [{"id": f"{P}_body", "kind": "carbody"}, {"id": f"{P}_details", "kind": "body_details"},
                  {"id": f"{P}_underframe", "kind": "underframe_gangways_couplers"},
                  {"id": f"{P}_interior", "kind": "interior_proxy", "lods": [0, 1]}]
    components += [{"id": f"{P}_bogie_{b}", "kind": "bogie_pivot", "rotation_axis": "Blender Z / glTF Y"} for b in "AB"]
    components += [{"id": f"{P}_bogie_{b}_axle{i}", "kind": "wheelset_pivot", "rotation_axis": "Blender Y / glTF -Z",
                    "rolling_radius": _v(spec, "geometry", "wheel_diameter_new") / 2} for b in "AB" for i in (1, 2)]
    sockets = [{"id": "coupler_front", "position": [L / 2, 0.0, zc]}, {"id": "coupler_rear", "position": [-L / 2, 0.0, zc]},
               {"id": "bogie_A_pivot", "position": [tc / 2, 0.0, 0.0]}, {"id": "bogie_B_pivot", "position": [-tc / 2, 0.0, 0.0]}]
    for k, (pa, pb_) in enumerate(bilevel.LAYOUT["doors"]):
        xd = round(0.5 * (bilevel.X(spec, pa) + bilevel.X(spec, pb_)), 4)
        sockets += [{"id": f"door{k + 1}_left", "position": [xd, 1.5, 0.46]}, {"id": f"door{k + 1}_right", "position": [xd, -1.5, 0.46]}]
    if KIND == "cab_car":
        sockets += [{"id": "cab_door_left", "position": [round(bilevel.X(spec, sum(bilevel.CAB["door_p"]) / 2), 4), 1.5, 1.12]},
                    {"id": "cab_door_right", "position": [round(bilevel.X(spec, sum(bilevel.CAB["door_p"]) / 2), 4), -1.5, 1.12]},
                    {"id": "driver_eye_estimated", "position": [round(bilevel.X(spec, 1.2), 4), 0.45, 3.35]}]
    limitations = ([
        "Cab front (windshield, lamps, nose profile, cab side door) is estimated from distant Commons photographs of cab cars 325 and 372; no drawings or close front views were used.",
        "Cab interior is a dark volume; wipers, lamps and horns are generic.",
        "Cab car truck spacing is assumed equal to the coach's (estimated, 19.5 m).",
    ] if KIND == "cab_car" else []) + [
        "Length, width, height, floor heights and truck wheelbase are Wikipedia values attributed there to a model-maker article; truck centres (19.5 m) are ESTIMATED from one photograph (range 18-21 m).",
        "Window, door, livery-band and lowered-belly positions are estimated from one oblique Commons photograph, perspective-corrected; no drawings were available.",
        "Series differences (washroom position, welded panels, crash-energy-management ends) are not distinguished; a Series III style riveted car is modelled.",
        "Wheel diameter (36 in) is assumed, not sourced. Trucks use the generic bogie generator.",
        "Interior is a dark proxy volume; roof HVAC units and underfloor equipment are generic.",
        "Livery colours are visual estimates, not paint codes; roundel logo, wordmark and car numbers are omitted.",
        "Mass sources disagree (GO-2: 49,450 kg vs about 61,000 kg).",
    ]
    meta = {
        "schema_version": "0.1.0", "asset_id": ASSET_ID, "name": f"Bombardier BiLevel {'cab car' if KIND == 'cab_car' else 'coach'} (GO Transit) - procedural, unbranded",
        "category": "passenger-cab-car" if KIND == "cab_car" else "passenger-coach", "prototype_manufacturer": "Hawker Siddeley / UTDC / Bombardier (Alstom)", "operator": "GO Transit (Metrolinx)",
        "model_version": "0.1.0", "status": visual_status, "status_note": status_note,
        "dimensions": {"length": round(lods["lod0"]["bbox_max"][0] - lods["lod0"]["bbox_min"][0], 4),
                       "width": round(lods["lod0"]["bbox_max"][1] - lods["lod0"]["bbox_min"][1], 4),
                       "height": lods["lod0"]["bbox_max"][2]},
        "track_gauge": _v(spec, "geometry", "track_gauge"),
        "coordinate_system": {"units": "m", "forward": "+X (Blender) = No. 1 end; glTF +X", "up": "+Z (Blender); glTF +Y",
                              "origin": "top of rail, vehicle centre (midway between truck centres)", "reference": "docs/COORDINATES.md"},
        "lods": [dict(level=int(k[3:]), **v) for k, v in lods.items()],
        "materials": sorted(set(bilevel.BODY_ROLES + bilevel.DETAIL_ROLES)),
        "liveries": ["go-transit-inspired", "generic-unbranded"],
        "components": components, "sockets": sockets,
        "physical_spec": f"specifications/vehicles/{ASSET_ID}.json",
        "generator": "generators/vehicles/bilevel.py", "build_script": "scripts/build_go_bilevel.py",
        "dimension_checks": checks,
        "sources": ["wikipedia-bombardier-bilevel", "transit-toronto-bilevel", "wikipedia-go-transit-fleet", "commons-go-bilevel-photos"],
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No trademarks, wordmarks or logos reproduced; operator colours only (livery file).",
        "validation": {"visual": visual_status, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": limitations,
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
    if errs or not all(c["passed"] for c in checks):
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
