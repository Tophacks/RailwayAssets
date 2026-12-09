# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build spec-driven GO / VIA yards: GLB LOD0-2 + metadata with checks of the built alignments against the spec.

Usage: .venv/bin/python scripts/build_yard.py [go.willowbrook-rmf ...]   (default: every yard spec)
Outputs: exports/glb/stations/yards/<id>.lod{0,1,2}.glb, assets/stations/yards/<id>/metadata.json
Status stays AWAITING VISUAL REVIEW. The yard track plan is assumed; see specifications/stations/yards/<id>.json."""
from __future__ import annotations

import datetime as dt
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from build_charger import export_glb, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.infrastructure import yard_builder as yb  # noqa: E402
from generators.infrastructure import yard_layout as yl  # noqa: E402
from generators.infrastructure.yard_spec import capacity_report, v, yard_from_spec, yard_ids  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402


def checks_for(spec, info):
    y = info["yard"]
    out = []
    want = sum(c for _, c in v(spec, "layout", "groups"))
    out.append(dict(name="track_count", spec=want, model=len(info["aligns"]), tolerance=0, passed=len(info["aligns"]) == want, source="spec (assumed)"))
    alpha = yl.frog_angle(y.frog_number)
    for t in y.tracks:
        A = info["aligns"][t.id]
        g = yl.branch_geometry(y.frog_number, y.lead_radius, t.offset)
        h = abs(A.at(g["arc"] - 1e-6).heading)
        end = A.at(A.length)
        out.append(dict(name=f"frog_angle[{t.id}]", spec=round(alpha, 6), model=round(h, 6), tolerance=1e-4, passed=abs(h - alpha) < 1e-4, source="2*atan(1/(2N)), N from spec (assumed)"))
        out.append(dict(name=f"track_offset[{t.id}]", spec=round(t.side * t.offset, 4), model=round(end.y, 4), tolerance=1e-3, passed=abs(end.y - t.side * t.offset) < 1e-3, source="track spacing 7.35 m (metrolinx-rmf-std-001)"))
        out.append(dict(name=f"track_length[{t.id}]", spec=round(t.length, 3), model=round(end.x - t.x_parallel, 3), tolerance=1e-2, passed=abs(end.x - t.x_parallel - t.length) < 1e-2, source="spec (assumed)"))
    cap = capacity_report(spec, y)
    if cap["sourced"] is not None:
        out.append(dict(name="stabling_capacity_ge_sourced", spec=cap["sourced"], model=cap["model"], tolerance=0, passed=bool(cap["ok"]), source="; ".join(spec["facts"]["storage_capacity"]["sources"])))
    return out


def build(yid):
    lods, info, checks, spec = {}, None, [], None
    for lod in (0, 1, 2):
        bl.reset_scene()
        objs, info = yb.build(yid, lod)
        bpy.context.view_layer.update()
        spec = info["spec"]
        st = mesh_stats(None)
        glb = REPO / "exports" / "glb" / "stations" / "yards" / f"{yid}.lod{lod}.glb"
        glb.parent.mkdir(parents=True, exist_ok=True)
        export_glb(glb)
        st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, content_digest=content_digest(glb.read_bytes()))
        lods[f"lod{lod}"] = st
        if lod == 0:
            checks = checks_for(spec, info)
    return spec, lods, checks, info


def srcs_of(spec):
    s = set()

    def walk(d):
        if isinstance(d, dict):
            s.update(d.get("sources", []) if isinstance(d.get("sources"), list) else [])
            for x in d.values():
                walk(x)
        elif isinstance(d, list):
            for x in d:
                walk(x)
    walk(spec)
    return sorted(s)


def metadata(yid, spec, lods, checks):
    bb0, bb1 = np.array(lods["lod0"]["bbox_min"]), np.array(lods["lod0"]["bbox_max"])
    status = "AWAITING VISUAL REVIEW"
    ap = REPO / "assets" / "stations" / "yards" / yid / "approval.json"
    note = "Generated from the yard spec: sourced facts about what the facility has and does; the track plan is an assumed generic ladder; not founder approved."
    if ap.exists():
        appr = json.loads(ap.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == x["content_digest"] for k, x in lods.items()):
            status, note = "FOUNDER APPROVED", f"Founder approved {appr['date']} (approval.json)."
        else:
            note = "Exports differ from the founder-approved version (approval.json); re-review required."
    return {
        "schema_version": "0.1.0", "asset_id": yid, "name": spec["name"], "category": "yard",
        "prototype_manufacturer": "n/a (infrastructure)", "operator": "; ".join(spec["operators"]), "model_version": "0.1.0",
        "status": status, "status_note": note,
        "dimensions": {"length": round(float(bb1[0] - bb0[0]), 3), "width": round(float(bb1[1] - bb0[1]), 3), "height": round(float(bb1[2]), 3)},
        "track_gauge": 1.435,
        "coordinate_system": {"units": "m", "forward": "+X (Blender, the yard lead); glTF +X", "up": "+Z (Blender); glTF +Y",
                              "origin": "x = 0 at the start of the lead ladder; y = 0 on the lead; top of rail z = 0", "reference": "docs/YARDS.md"},
        "lods": [dict(level=int(k[3:]), **x) for k, x in lods.items()], "materials": sorted(lods["lod0"]["materials"]),
        "liveries": ["generic-unbranded"], "signage_option": "neutral",
        "components": [{"id": o, "kind": k} for o, k in (("yard_tracks", "lead_and_branch_tracks"), ("yard_facilities", "sheds_wash_fuel_fence_lights"), ("yard_ground", "ground"))],
        "sockets": [{"id": "origin", "position": [0.0, 0.0, 0.0], "note": "see coordinate_system"}],
        "physical_spec": f"specifications/stations/yards/{yid}.json", "generator": "generators/infrastructure/yard_builder.py (yard_kit.py, yard_layout.py)",
        "build_script": "scripts/build_yard.py", "dimension_checks": checks, "sources": srcs_of(spec),
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No trademarks, wordmarks or logos reproduced; blank signage only.",
        "validation": {"visual": status, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": ["Track counts, spacing (apart from the sourced 7.35 m service-road value), frog number, radii and lengths are assumptions; the real yard differs.",
                              "Turnouts are drawn as S-curves with a curvature step (planning geometry), not turnout components with frogs and switches.",
                              "Facilities are generic sheds, a wash portal and a fuel stand; no real building outlines.",
                              "No photograph or map was used; do not treat the geometry as a depiction.", "Signs are blank; no operator logos or lettering.",
                              "Not modelled: " + "; ".join(spec["not_modelled"])],
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(), "blender": bpy.app.version_string}


def main(argv):
    from railwayassets.registry import schema_validator
    bad = 0
    for yid in argv or yard_ids():
        spec, lods, checks, info = build(yid)
        meta = metadata(yid, spec, lods, checks)
        out = REPO / "assets" / "stations" / "yards" / yid / "metadata.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(meta, indent=2))
        errs = [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
        ok = not errs and all(c["passed"] for c in checks)
        bad += not ok
        print(f"[build] {yid}: {[lods[k]['triangles'] for k in lods]} tris, checks {'PASS' if ok else 'FAIL'} {errs or [c for c in checks if not c['passed']]}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
