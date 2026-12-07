# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build a station: GLB per LOD + metadata with dimension checks measured on the built mesh.

Usage: .venv/bin/python scripts/build_station.py [--station gta.brampton] [--signage neutral|dark_blue]

Outputs
  exports/glb/stations/<id>.lod{0,1,2}.glb
  assets/stations/<id>/metadata.json   (validated against schemas/asset-metadata.schema.json)

Status is AWAITING VISUAL REVIEW unless assets/stations/<id>/approval.json records a founder approval whose
content digests match the exports (the same rule as the vehicles).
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
from generators.infrastructure import station_brampton as sb  # noqa: E402
from generators.infrastructure.station_layout import load_station_spec, val  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402


def measure_platform(spec):
    """Platform height, edge offset and tactile width measured on the built LOD0 mesh (north platform)."""
    sp = val(spec, "layout", "tracks", "centre_spacing")
    ob = bpy.data.objects["station_platforms"]
    co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    n = co[(co[:, 1] > sp / 2 + 0.5) & (co[:, 2] > 0.05) & (co[:, 2] < 0.5)]   # north platform deck + tactile
    deck_z = float(np.min(n[:, 2]))
    edge = float(n[:, 1].min() - sp / 2)
    tact = n[np.isclose(n[:, 2], deck_z + 0.004, atol=1e-4)]
    strip_w = float(tact[:, 1].max() - tact[:, 1].min())
    length = float(tact[:, 0].max() - tact[:, 0].min())
    return deck_z, edge, strip_w, length


def measure_raised_pad(spec):
    """Height and edge offset of the raised accessible boarding pad, measured on the built mesh (south platform)."""
    sp = val(spec, "layout", "tracks", "centre_spacing")
    ob = bpy.data.objects["station_platforms"]
    co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    south = co[co[:, 1] < -sp / 2 - 0.5]
    L = val(spec, "platform", "length")
    xc = val(spec, "platform", "raised_boarding_position") * L - L / 2          # pad centre, world x
    half = val(spec, "platform", "raised_boarding_length") / 2 + 0.01
    pad = south[(south[:, 2] > val(spec, "platform", "height_atr") + 0.2) & (south[:, 2] < 0.7) & (np.abs(south[:, 0] - xc) < half)]  # pad flat only (no ramps, stairs)
    lat = -pad[:, 1] - sp / 2                       # lateral offset from the track centreline
    edge = float(lat[lat > 1.5].min())              # the pad's track-side edge
    top = float(pad[np.isclose(lat, edge, atol=1e-4), 2].min())    # deck height there (tactile strip is 4 mm higher)
    return top, edge


def build(station_id, signage):
    spec = load_station_spec(station_id)
    lods, checks = {}, []
    for lod in (0, 1, 2):
        bl.reset_scene()
        objs, info = sb.build(lod, signage=signage, station_id=station_id)
        bpy.context.view_layer.update()
        st = mesh_stats(None)
        glb = REPO / "exports" / "glb" / "stations" / f"{station_id}.lod{lod}.glb"
        sha = export_glb(glb)
        st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, sha256=sha,
                  content_digest=content_digest(glb.read_bytes()))
        lods[f"lod{lod}"] = st
        print(f"[build] lod{lod}: {st['triangles']} tris, {st['bytes'] / 1e6:.2f} MB", flush=True)
        if lod == 0:
            z, e, w, L = measure_platform(spec)
            ch = lambda name, sp_, m, tol, **k: dict(name=name, spec=sp_, model=round(m, 4), tolerance=tol, passed=bool(abs(m - sp_) <= tol), **k)
            checks = [
                ch("platform_height_atr", val(spec, "platform", "height_atr"), z, 0.001, source="metrolinx-level-boarding-part1-rev01"),
                ch("platform_edge_offset", val(spec, "platform", "edge_offset_tangent"), e, 0.001, source="metrolinx-level-boarding-part1-rev01"),
                ch("tactile_strip_width", val(spec, "platform", "edge_strip_width"), w, 0.001, source="metrolinx-ds04-v2-2025"),
                ch("raised_boarding_height_atr", val(spec, "platform", "raised_boarding_height_atr"), measure_raised_pad(spec)[0], 0.001,
                   note="founder-directed provisional value; unverified"),
                ch("raised_boarding_edge_offset", val(spec, "platform", "raised_boarding_edge_offset"), measure_raised_pad(spec)[1], 0.001,
                   note="founder-directed provisional value; unverified"),
                ch("platform_length", val(spec, "platform", "length"), L, 0.01, note="DS-04 planning length; as-built unknown"),
            ]
    return spec, lods, checks, info


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", default="gta.brampton")
    ap.add_argument("--signage", default="neutral", choices=["neutral", "dark_blue"])
    a = ap.parse_args(argv)
    spec, lods, checks, info = build(a.station, a.signage)
    sid = a.station
    status, note = "AWAITING VISUAL REVIEW", "Generated and rendered; not founder approved. Layout from one station map and photographs; platform values from Metrolinx standards."
    ap_p = REPO / "assets" / "stations" / sid / "approval.json"
    if ap_p.exists():
        appr = json.loads(ap_p.read_text())
        if all(appr["approved_content_digest"].get(k[3:]) == v["content_digest"] for k, v in lods.items()):
            status, note = "FOUNDER APPROVED", f"Founder approved {appr['date']} (approval.json)."
        else:
            note = "Exports differ from the founder-approved version (approval.json); re-review required."
    bb0, bb1 = np.array(lods["lod0"]["bbox_min"]), np.array(lods["lod0"]["bbox_max"])
    pos = info["positions"]
    x = lambda s: round(sb.to_world_x(spec, s), 3)
    sp = val(spec, "layout", "tracks", "centre_spacing")
    h = val(spec, "platform", "height_atr")
    sockets = [{"id": "track1_north_centreline", "position": [0.0, sp / 2, 0.0], "note": "origin on the line; straight along +X"},
               {"id": "track2_south_centreline", "position": [0.0, -sp / 2, 0.0]},
               {"id": "platform_north_edge_mid", "position": [0.0, sp / 2 + val(spec, "platform", "edge_offset_tangent"), h]},
               {"id": "platform_south_edge_mid", "position": [0.0, -sp / 2 - val(spec, "platform", "edge_offset_tangent"), h]},
               {"id": "west_tunnel", "position": [x(pos["west_tunnel"]), 0.0, -3.2]},
               {"id": "east_tunnel", "position": [x(pos["east_tunnel"]), 0.0, -3.2]},
               {"id": "via_boarding_area_start", "position": [x(pos["boarding"][0]), -sp / 2 - val(spec, "platform", "edge_offset_tangent"), h]},
               {"id": "via_boarding_area_end", "position": [x(pos["boarding"][1]), -sp / 2 - val(spec, "platform", "edge_offset_tangent"), h]}]
    limitations = [
        "As-built Brampton platform length, width, height and edge offset are not known: the Metrolinx standard values are used (see specifications/stations/gta.brampton.json).",
        "Track spacing (4.5 m) is an assumed placeholder; the platform-gap result does not depend on it.",
        "Positions of tunnels, entrance buildings and the VIA boarding area are read from a schematic map photograph and are indicative only.",
        "Building, shelter, stair, elevator, pole and fence sizes are estimated from photographs without a scale reference (about +-30%).",
        "The raised boarding pad is built with placeholder length/depth/ramp slope and founder-directed 533 mm / 1988 mm values (unverified); the heritage station building, the bus terminal, signals and overhead wires are not modelled.",
        "Straight track only; the kit follows curves but Brampton is modelled straight.",
        "Photographs are from 2022-2025; construction near the station was photographed in July 2026 and the current layout may differ.",
        "Signs are blank panels; no GO, VIA or Metrolinx logos or lettering.",
    ]
    meta = {
        "schema_version": "0.1.0", "asset_id": sid, "name": spec["name"], "category": "station",
        "prototype_manufacturer": "n/a (infrastructure)", "operator": "GO Transit; VIA Rail Canada", "model_version": "0.1.0",
        "status": status, "status_note": note,
        "dimensions": {"length": round(float(bb1[0] - bb0[0]), 4), "width": round(float(bb1[1] - bb0[1]), 4), "height": round(float(bb1[2]), 4)},
        "track_gauge": 1.435,
        "coordinate_system": {"units": "m", "forward": "+X (Blender, along the tracks); glTF +X", "up": "+Z (Blender); glTF +Y",
                              "origin": "top of rail, on the line midway between the two tracks' platform middles (x = 0 at the middle of the platforms, y = 0 midway between the tracks)",
                              "reference": "docs/COORDINATES.md; docs/STATIONS.md"},
        "lods": [dict(level=int(k[3:]), **v) for k, v in lods.items()],
        "materials": sorted(lods["lod0"]["materials"]),
        "liveries": ["generic-unbranded"], "signage_option": a.signage,
        "components": [{"id": o, "kind": k} for o, k in (("station_platforms", "platforms_and_stairs"), ("station_furniture", "shelters_fences_poles_signs"),
                                                        ("station_access", "entrance_buildings_elevators"), ("station_tunnels", "tunnels_lod0_1"),
                                                        ("station_ground", "ground_and_parking"))],
        "sockets": sockets,
        "physical_spec": f"specifications/stations/{sid}.json",
        "generator": "generators/infrastructure/station_brampton.py (kit: station_kit.py, station_layout.py)", "build_script": "scripts/build_station.py",
        "dimension_checks": checks,
        "sources": ["metrolinx-level-boarding-part1-rev01", "metrolinx-gts-3004-sheet2", "metrolinx-ds04-v2-2025",
                    "wikipedia-brampton-go-station", "via-station-brampton", "commons-brampton-station-map"],
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No trademarks, wordmarks or logos reproduced; blank signage only.",
        "validation": {"visual": status, "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": limitations,
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "blender": bpy.app.version_string,
    }
    out = REPO / "assets" / "stations" / sid / "metadata.json"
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
