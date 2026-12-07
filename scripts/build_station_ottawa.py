# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the generic Ottawa (Tremblay Road) station: GLB per LOD + schema-validated metadata.

Usage: .venv/bin/python scripts/build_station_ottawa.py

Outputs
  exports/glb/via-rail.ottawa-station-generic.lod{0,1,2}.glb
  assets/stations/via-rail.ottawa-station-generic/metadata.json
Status is FOUNDER APPROVED only while approval.json digests match the exports.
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
from generators.stations import ottawa  # noqa: E402
from generators.stations import ottawa_layout as L  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

ASSET_ID = ottawa.SPEC_ID   # overridden by --spec (spec['id'])


def world_verts(ob):
    return np.array([ob.matrix_world @ v.co for v in ob.data.vertices])


def checks_from_model(objs, lay, spec):
    V = lambda g, n: L.val(spec, g, n)
    out = []

    def add(name, spec_v, model, tol, note=None, ok=None):
        d = dict(name=name, spec=round(float(spec_v), 4), model=round(float(model), 4), tolerance=tol,
                 passed=bool(abs(model - spec_v) <= tol) if ok is None else bool(ok))
        if note:
            d["note"] = note
        out.append(d)

    pv = world_verts(objs["platforms"])
    add("platform_length", V("platforms", "modelled_length"), pv[:, 0].max() - pv[:, 0].min(), 0.001,
        "modelled length (ESTIMATED generic), not the real platform length")
    s1 = lay.platforms[0]
    strip = 0.012                                       # tactile band sits 12 mm proud of the deck
    m = (pv[:, 1] >= s1["y0"] - 1e-6) & (pv[:, 1] <= s1["y1"] + 1e-6)
    add("standard_level_top_height", V("platforms", "standard_level_top_height"), pv[m, 2].max() - strip, 0.001, "ESTIMATED value; model max z less the 12 mm tactile band")
    i1 = lay.platforms[1]
    m = (pv[:, 1] >= i1["y0"] - 1e-6) & (pv[:, 1] <= i1["y1"] + 1e-6)
    add("low_level_top_height", V("platforms", "low_level_top_height"), pv[m, 2].max() - strip, 0.001,
        "ESTIMATED value; model max z less the 12 mm tactile band")
    ty = np.array(lay.track_y)
    d = np.min(np.abs(pv[:, 1:2] - ty[None, :]), axis=1).min()
    add("platform_edge_offset_from_track_centre", V("platforms", "edge_offset_from_track_centre"), d, 0.001,
        "closest platform vertex to any track centreline")
    cv = world_verts(objs["canopy"])
    soff = cv[cv[:, 2] > 2.0, 2].min()               # underside of the canopy beams (columns excluded)
    add("canopy_clear_height_above_top_of_rail", 4.268, soff, 0, "underside of canopy must clear Venture height 4.268 m (sourced) by >= 0.3 m",
        ok=soff >= 4.268 + 0.3)
    wv = world_verts(objs["walkway"])
    add("walkway_clear_height", V("walkway", "walkway_clear_height"), lay.walkway["roof_bottom"] - lay.walkway["floor_top"], 0.001)
    rv = world_verts(objs["ramp"])
    add("ramp_bottom_meets_walkway_floor", lay.walkway["floor_top"], rv[:, 2].min() + 0.25 + 0.0, 0.2,
        "lowest ramp deck surface vs walkway floor top (segment thickness 0.25 m)")
    return out


def build_lod(lod, spec):
    bl.reset_scene()
    col, lay, objs = ottawa.build(lod, spec)
    bpy.context.view_layer.update()
    root = list(objs.values())
    st = mesh_stats(root)
    glb = REPO / "exports" / "glb" / f"{ASSET_ID}.lod{lod}.glb"
    sha = export_glb(glb)
    st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, sha256=sha, content_digest=content_digest(glb.read_bytes()))
    chk = checks_from_model(objs, lay, spec) if lod == 0 else None
    print(f"[build] lod{lod}: {st['triangles']} tris, {st['bytes'] / 1e6:.2f} MB", flush=True)
    return st, chk, lay


def main():
    global ASSET_ID
    spec = L.load_spec(Path(sys.argv[sys.argv.index('--spec') + 1])) if '--spec' in sys.argv else L.load_spec()
    ASSET_ID = spec['id']
    lods, checks, lay = {}, None, None
    for lod in (0, 1, 2):
        st, chk, lay0 = build_lod(lod, spec)
        lods[f"lod{lod}"] = st
        if chk:
            checks, lay = chk, lay0
    b0, b1 = np.array(lods["lod0"]["bbox_min"]), np.array(lods["lod0"]["bbox_max"])
    sockets = [dict(id=f"track_{i + 1}_centre", position=[0.0, round(y, 4), 0.0]) for i, y in enumerate(lay.track_y)]
    sockets += [dict(id="ramp_axis", position=[round(lay.ramp["centre"][0], 4), round(lay.ramp["centre"][1], 4), 0.0]),
                dict(id="building_centre", position=[0.0, round(lay.building["centre"][1], 4), 0.0])]
    components = [{"id": f"OTT_{g}", "kind": k} for g, k in (
        ("platforms", "platforms"), ("walkway", "underground_walkway"), ("ramp", "spiral_ramp"), ("access", "stair_heads_and_elevators"),
        ("canopy", "platform_canopies"), ("furniture", "benches_and_lamps"), ("building", "main_building_massing"))]
    limitations = list(spec["limitations"]) + [
        "Track is not part of this asset; place generators/infrastructure/track.py at the tracks' y positions (sockets track_N_centre).",
        "Platform-to-track assignment is illustrative; the real station's arrangement is BLOCKED.",
        "Ground is not modelled in the GLB; the walkway and ramp well are shown exposed (cutaway).",
    ]
    visual, note = "AWAITING VISUAL REVIEW", "Generated and rendered; not founder approved. Generic parametric model: topology sourced from one article, all dimensions ESTIMATED."
    ap = REPO / "assets" / "stations" / ASSET_ID / "approval.json"
    if ap.exists():
        appr = json.loads(ap.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == v["content_digest"] for k, v in lods.items()):
            visual, note = "FOUNDER APPROVED", f"Founder approved {appr['date']} (approval.json); dimensions remain ESTIMATED."
        else:
            note = "Exports differ from the founder-approved version (approval.json); re-review required."
    meta = {
        "schema_version": "0.1.0", "asset_id": ASSET_ID, "name": spec["name"], "category": "station",
        "prototype_manufacturer": "n/a (generic parametric kit; prototype architect John B. Parkin & Associates per Wikipedia)",
        "operator": "VIA Rail Canada", "model_version": "0.1.0",
        "status": visual, "status_note": note,
        "dimensions": {"length": round(float(b1[0] - b0[0]), 4), "width": round(float(b1[1] - b0[1]), 4), "height": round(float(b1[2]), 4)},
        "track_gauge": 1.435,
        "coordinate_system": {"units": "m", "forward": "+X = along the tracks (Blender); glTF +X", "up": "+Z (Blender); glTF +Y",
                              "origin": "x = middle of the platforms; y = centreline of track 3; z = top of rail; main building on the -Y side",
                              "reference": "docs/COORDINATES.md"},
        "lods": [dict(level=int(k[3:]), **v) for k, v in lods.items()],
        "materials": sorted(ottawa.ROLE_FINISH),
        "liveries": ["generic-unbranded"],
        "components": components, "sockets": sockets,
        "physical_spec": f"specifications/stations/{ASSET_ID}.json",
        "generator": "generators/stations/ottawa.py", "layout": "generators/stations/ottawa_layout.py",
        "build_script": "scripts/build_station_ottawa.py" + (f" --spec specifications/stations/{ASSET_ID}.json" if ASSET_ID != ottawa.SPEC_ID else ""),
        "dimension_checks": checks,
        "sources": sorted(set(["wikipedia-ottawa-station", "commons-ottawa-station-category", "siemens-via-venture-datasheet-2024"]) | set(spec["prototype"]["sources"])),
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No signage, wordmarks, logos or trademarks; unbranded by construction.",
        "validation": {"visual": visual, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": limitations,
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "blender": bpy.app.version_string,
    }
    out = REPO / "assets" / "stations" / ASSET_ID / "metadata.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meta, indent=2) + "\n")
    from railwayassets.registry import schema_validator
    errs = list(schema_validator("asset-metadata.schema.json").iter_errors(meta))
    for e in errs:
        print("[schema]", e.message)
    print(json.dumps(checks, indent=1))
    if errs or not all(c["passed"] for c in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
