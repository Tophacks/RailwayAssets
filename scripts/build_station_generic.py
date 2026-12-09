# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build spec-driven GTA stations (kit): GLB LOD0-2 + metadata with dimension checks measured on the built mesh.

Usage: .venv/bin/python scripts/build_station_generic.py [gta.bloor gta.weston ...]   (default: Kitchener-line and Lakeshore sets)
Outputs: exports/glb/stations/<id>.lod{0,1,2}.glb, assets/stations/<id>/metadata.json
Status stays AWAITING VISUAL REVIEW; a founder approval would live in assets/stations/<id>/approval.json (digest-bound).
"""
from __future__ import annotations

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
from generators.infrastructure import station_generic as sg  # noqa: E402
from generators.infrastructure.station_layout import load_station_spec, val  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

KITCHENER_LINE = ["gta.bloor", "gta.weston", "gta.etobicoke-north", "gta.malton", "gta.bramalea", "gta.mount-pleasant",
                  "gta.georgetown", "gta.guelph-central", "gta.kitchener"]
LAKESHORE = ["gta.guildwood", "gta.oakville", "gta.aldershot", "gta.oshawa", "gta.burlington", "gta.pickering",
             "gta.exhibition", "gta.mimico", "gta.long-branch", "gta.port-credit", "gta.clarkson", "gta.bronte", "gta.appleby",
             "gta.danforth", "gta.scarborough", "gta.eglinton", "gta.rouge-hill", "gta.ajax", "gta.whitby"]
BARRIE = ["gta.downsview-park", "gta.rutherford", "gta.maple", "gta.king-city", "gta.aurora", "gta.newmarket", "gta.east-gwillimbury", "gta.bradford"]
RICHMOND_HILL = ["gta.oriole", "gta.old-cummer", "gta.langstaff", "gta.richmond-hill", "gta.gormley"]
STOUFFVILLE = ["gta.agincourt", "gta.milliken", "gta.unionville", "gta.centennial", "gta.markham", "gta.mount-joy", "gta.stouffville", "gta.old-elm"]
MILTON = ["gta.kipling", "gta.dixie", "gta.cooksville", "gta.erindale", "gta.streetsville", "gta.meadowvale", "gta.lisgar", "gta.milton"]
MISSING = ["gta.kennedy", "gta.acton", "gta.courtice", "gta.bowmanville"]   # Acton/Courtice counts are assumed (no data); Courtice/Bowmanville are planned
ALL = KITCHENER_LINE + LAKESHORE + BARRIE + RICHMOND_HILL + STOUFFVILLE + MILTON + MISSING
WIKI = lambda sid: f"wikipedia-{sid.split('.')[1]}-go"


def measure_faces(spec, info):
    """Deck height at each platform face's edge, measured on the built LOD0 platform mesh (away from high-level sections)."""
    L = val(spec, "layout", "platform_length")
    ob = bpy.data.objects["station_platforms"]
    co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    hi = val(spec, "platform", "up_express_high_level_length") + 40.0 if "up_express_height_atr" in spec["platform"] else 0.0
    x0, x1 = -L / 2 + 1.0, L / 2 - 1.0 - hi
    out = []
    for f in info["faces"]:
        y_edge = info["ys"][f.track] + f.plat.side * f.plat.edge_offset
        sel = co[(np.abs(co[:, 1] - y_edge) < 1e-3) & (co[:, 2] > 0.05) & (co[:, 0] > x0) & (co[:, 0] < x1)]
        out.append((f.plat.id, float(sel[:, 2].min()) if len(sel) else float("nan"), float(f.plat.edge_offset)))
    return out


def build(sid):
    spec = load_station_spec(sid)
    lods, checks, info = {}, [], None
    for lod in (0, 1, 2):
        bl.reset_scene()
        objs, info = sg.build(sid, lod)
        bpy.context.view_layer.update()
        st = mesh_stats(None)
        glb = REPO / "exports" / "glb" / "stations" / f"{sid}.lod{lod}.glb"
        export_glb(glb)
        st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, content_digest=content_digest(glb.read_bytes()))
        lods[f"lod{lod}"] = st
        if lod == 0:
            h = val(spec, "platform", "height_atr")
            for pid, z, _ in measure_faces(spec, info):
                checks.append(dict(name=f"platform_height_atr[{pid}]", spec=h, model=round(z, 4), tolerance=0.001, passed=bool(abs(z - h) <= 0.001),
                                   source="metrolinx-level-boarding-part1-rev01"))
            cnt = val(spec, "layout", "platform_counts")
            built = {"side": sum(p["kind"] == "side" for p in info["platforms"]), "island": sum(p["kind"] == "island" for p in info["platforms"])}
            for k, v in cnt.items():
                checks.append(dict(name=f"{k}_platform_count", spec=v, model=built[k], tolerance=0, passed=built[k] == v, source=WIKI(sid)))
            ntr = val(spec, "layout", "track_count")
            checks.append(dict(name="track_count", spec=ntr, model=len(info["ys"]), tolerance=0, passed=len(info["ys"]) == ntr, source=WIKI(sid)))
    return spec, lods, checks, info


def metadata(sid, spec, lods, checks):
    bb0, bb1 = np.array(lods["lod0"]["bbox_min"]), np.array(lods["lod0"]["bbox_max"])
    status = "AWAITING VISUAL REVIEW"
    ap = REPO / "assets" / "stations" / sid / "approval.json"
    note = "Generated from the kit using platform/track counts and stated features only; not founder approved."
    if ap.exists():
        appr = json.loads(ap.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == v["content_digest"] for k, v in lods.items()):
            status, note = "FOUNDER APPROVED", f"Founder approved {appr['date']} (approval.json)."
        else:
            note = "Exports differ from the founder-approved version (approval.json); re-review required."
    limitations = ["Only platform and track COUNTS and a few features come from sources; the plan order, spacings, lengths and widths are assumptions (specs say which).",
                   "Platform height 127 mm and edge offset 1,632 mm are Metrolinx standard values, not verified as built here.",
                   "Station buildings, stairs, bridges, parking, signals and wires are not modelled unless the spec lists them.",
                   "No photograph or map of this station was used; do not treat the geometry as a depiction.",
                   "Straight track only. Signs are blank; no operator logos or lettering."] + ["Not modelled: " + "; ".join(spec["not_modelled"])]
    srcs = ["metrolinx-level-boarding-part1-rev01", "metrolinx-gts-3004-sheet2", "metrolinx-ds04-v2-2025", WIKI(sid)]
    return {
        "schema_version": "0.1.0", "asset_id": sid, "name": spec["name"], "category": "station",
        "prototype_manufacturer": "n/a (infrastructure)", "operator": "; ".join(spec["operators"]), "model_version": "0.1.0",
        "status": status, "status_note": note,
        "dimensions": {"length": round(float(bb1[0] - bb0[0]), 4), "width": round(float(bb1[1] - bb0[1]), 4), "height": round(float(bb1[2]), 4)},
        "track_gauge": 1.435,
        "coordinate_system": {"units": "m", "forward": "+X (Blender, along the tracks); glTF +X", "up": "+Z (Blender); glTF +Y",
                              "origin": "x = 0 at the middle of the platforms; y = 0 at the northernmost element's north edge/centre; top of rail z = 0",
                              "reference": "docs/COORDINATES.md; docs/STATIONS.md"},
        "lods": [dict(level=int(k[3:]), **v) for k, v in lods.items()],
        "materials": sorted(lods["lod0"]["materials"]), "liveries": ["generic-unbranded"], "signage_option": "neutral",
        "components": [{"id": o, "kind": k} for o, k in (("station_platforms", "platforms"), ("station_furniture", "shelters_canopies_poles_fences"),
                                                        ("station_access", "entrances_elevators"), ("station_tunnels", "tunnels_lod0_1"), ("station_ground", "ground"))],
        "sockets": [{"id": "origin", "position": [0.0, 0.0, 0.0], "note": "see coordinate_system"}],
        "physical_spec": f"specifications/stations/{sid}.json",
        "generator": "generators/infrastructure/station_generic.py (kit: station_kit.py)", "build_script": "scripts/build_station_generic.py",
        "dimension_checks": checks, "sources": srcs,
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No trademarks, wordmarks or logos reproduced; blank signage only.",
        "validation": {"visual": status, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": limitations,
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(), "blender": bpy.app.version_string}


def main(argv):
    ids = argv or ALL
    from railwayassets.registry import schema_validator
    bad = 0
    for sid in ids:
        spec, lods, checks, info = build(sid)
        meta = metadata(sid, spec, lods, checks)
        out = REPO / "assets" / "stations" / sid / "metadata.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(meta, indent=2))
        errs = [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
        ok = not errs and all(c["passed"] for c in checks)
        bad += not ok
        print(f"[build] {sid}: {[lods[k]['triangles'] for k in lods]} tris, checks {'PASS' if ok else 'FAIL'} {errs or [c for c in checks if not c['passed']]}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
