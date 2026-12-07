# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps interface item 2: standalone side-platform GLBs and the N-track terminal layout (data + GLB).

Usage: .venv/bin/python scripts/build_transitops_stations.py [--tracks 6]
Writes
  exports/glb/stations/platform.generic-side.<variant>.glb          nodes: platform_body, platform_tactile_strip, platform_canopy
  assets/stations/platform.generic-side/<variant>.json              platform data (schema railwayassets.platform-asset/1.0.0)
  exports/glb/stations/terminal.generic-union-style.n<N>.glb        nodes: platform_<face>, tactile_<face>, canopy_<platform>
  assets/stations/terminal.generic-union-style/layout.n<N>.json     layout data (schema railwayassets.terminal-layout/1.0.0)
Track geometry is NOT in these GLBs (alignments are in the data; the track GLB is a separate export).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from build_charger import export_glb, mesh_stats  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.core.builder import PartBuilder  # noqa: E402
from generators.core.shapes import add_cylinder  # noqa: E402
from generators.infrastructure import station_kit as kit  # noqa: E402
from generators.infrastructure import terminal_layout as tl  # noqa: E402
from generators.infrastructure.station_brampton import materials  # noqa: E402
from generators.infrastructure.station_layout import PlatformSpec  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

VARIANTS = ("metrolinx-127", "level-610")
DS = 5.0


def _platform_parts(name_body, name_tactile, al, p: PlatformSpec, col, mats, ground_z):
    body = PartBuilder(name_body)
    prof = [(p.edge_offset, ground_z), (p.edge_offset, p.height), (p.edge_offset + p.width, p.height),
            (p.edge_offset + p.width, ground_z)]
    body.add("platform_concrete", kit.sweep_profile, al, p.s0, p.s1, prof, p.side, DS, d0=p.track_centre_offset)
    tac = PartBuilder(name_tactile)
    tac.add("tactile_yellow", kit.strip, al, p.s0, p.s1, p.edge_offset, p.edge_offset + p.edge_strip_width,
            p.height + 0.004, p.side, DS, d0=p.track_centre_offset)
    return [body.to_object(col, mats), tac.to_object(col, mats)]


def _export(path: Path) -> dict:
    bpy.context.view_layer.update()
    st = mesh_stats(None)
    export_glb(path)
    names = sorted(o.name for o in bpy.data.objects if o.type == "MESH")
    return dict(file=str(path.relative_to(REPO)), bytes=path.stat().st_size, triangles=st["triangles"],
                content_digest=content_digest(path.read_bytes()), nodes=names)


def build_platform(variant: str) -> dict:
    from geometry.alignment import AlignmentBuilder
    d = tl.platform_asset_data(variant)
    bl.reset_scene()
    col, mats = bpy.context.scene.collection, materials()
    al = AlignmentBuilder("p").straight(d["length"]).build()
    p = PlatformSpec("p", 1, 0.0, d["length"], d["height_above_rail"], d["edge_offset"], d["width"], d["edge_strip_width"])
    _platform_parts("platform_body", "platform_tactile_strip", al, p, col, mats, d["ground_z"])
    can = PartBuilder("platform_canopy")
    c = d["canopy"]
    z_roof = kit.canopy(can, al, p, c["s0"], c["s1"], c["underside_above_platform"], depth=c["depth"],
                        column_spacing=c["column_spacing"], back_clear=c["column_line_offset"] - d["edge_offset"])
    can.to_object(col, mats)
    d["canopy"]["roof_centre_z"] = round(z_roof, 6)
    d["canopy"]["roof_front_offset"] = round(c["column_line_offset"] - 0.4, 6)   # roof leading edge, lateral from the track centre
    glb = REPO / "exports/glb/stations" / f"{d['id']}.glb"
    d["glb"] = _export(glb)
    d["nodes"] = dict(platform_body="concrete deck, edge at +edge_offset, top at height_above_rail",
                      platform_tactile_strip="tactile strip, 4 mm above the deck",
                      platform_canopy="optional: hide or delete this node for an open platform")
    d["status"] = "GENERATED"
    d["validation"] = "software validated (dimension tests); not empirically validated"
    out = REPO / "assets/stations/platform.generic-side" / f"{variant}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(d, indent=2) + "\n")
    return d


def build_terminal(n: int) -> dict:
    data = tl.terminal_layout(n)
    bl.reset_scene()
    col, mats = bpy.context.scene.collection, materials()
    als = {t["number"]: tl.track_alignment(t) for t in data["tracks"]}
    plat = {p["id"]: p for p in data["platforms"]}
    canopy_info = {}
    for f in data["faces"]:
        P = plat[f["platform"]]
        if P["kind"] == "island":
            i, j = P["between_tracks"]
            fa, fb = [g for g in data["faces"] if g["platform"] == P["id"]]
            span = abs(data["tracks"][i - 1]["y"] - data["tracks"][j - 1]["y"]) - fa["edge_offset"] - fb["edge_offset"]
            width = span / 2
        else:
            width = P["width"]
        ps = PlatformSpec(f["id"], tl.SIDE[f["side"]], f["s0"], f["s1"] - f["s0"], f["height_above_rail"],
                          f["edge_offset"], width, f["edge_strip_width"])
        _platform_parts(f"platform_{f['id']}", f"tactile_{f['id']}", als[f["track"]], ps, col, mats, kit.GROUND_Z)
    if json.loads((REPO / data["spec"]).read_text())["canopy"]["value"]:
        side = json.loads((REPO / "specifications/stations/platform.generic-side.json").read_text())["parameters"]
        under = side["canopy_underside_above_platform"]["value"]
        for P in data["platforms"]:
            fs = [g for g in data["faces"] if g["platform"] == P["id"]]
            pb = PartBuilder(f"canopy_{P['id']}")
            f0 = fs[0]
            al = als[f0["track"]]
            if P["kind"] == "island":
                # one placeholder flat roof on the island centre line, columns on the centre line
                a, b = [data["tracks"][t - 1]["y"] for t in P["between_tracks"]]
                d_c = 0.5 * (a + b) - data["tracks"][f0["track"] - 1]["y"]
                depth = abs(a - b) - fs[0]["edge_offset"] - fs[1]["edge_offset"] - 1.0
                h = max(g["height_above_rail"] for g in fs)
                z = h + under + 0.09
                sm = 0.5 * (f0["s0"] + f0["s1"])
                pb.add("canopy_roof", lambda bm, sm=sm, d_c=d_c, z=z, depth=depth, L=f0["s1"] - f0["s0"]:
                       kit.box_at(bm, al, sm, d_c, z, (L, depth, 0.18)))
                for s in kit._frames(al, f0["s0"] + 0.2, f0["s1"] - 0.2, side["canopy_column_spacing"]["value"]):
                    pb.add("steel_dark", lambda bm, s=s, d_c=d_c, h=h: add_cylinder(
                        bm, 0.11, under, center=kit.loc(al, s, d_c, h + under / 2), segments=8))
                canopy_info[P["id"]] = dict(kind="island_centre", underside_above_rail=round(h + under, 6),
                                            depth=round(depth, 6), column_line_y=round(0.5 * (a + b), 6))
            else:
                ps = PlatformSpec(f0["id"], tl.SIDE[f0["side"]], f0["s0"], f0["s1"] - f0["s0"], f0["height_above_rail"],
                                  f0["edge_offset"], P["width"], f0["edge_strip_width"])
                kit.canopy(pb, al, ps, f0["s0"], f0["s1"], under, depth=side["canopy_depth"]["value"],
                           column_spacing=side["canopy_column_spacing"]["value"],
                           back_clear=side["canopy_column_clearance_from_edge"]["value"])
                canopy_info[P["id"]] = dict(kind="side", underside_above_rail=round(f0["height_above_rail"] + under, 6),
                                            depth=side["canopy_depth"]["value"],
                                            column_line_offset_from_edge=side["canopy_column_clearance_from_edge"]["value"])
            pb.to_object(col, mats)
        for P in data["platforms"]:
            P["canopy"] = dict(node=f"canopy_{P['id']}", status="assumed (placeholder flat canopy, not a train shed)",
                               **canopy_info[P["id"]])
    glb = REPO / "exports/glb/stations" / f"terminal.generic-union-style.n{n}.glb"
    data["glb"] = _export(glb)
    data["validation"] = "software validated (layout and dimension tests); not empirically validated"
    out = REPO / "assets/stations/terminal.generic-union-style" / f"layout.n{n}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1) + "\n")
    return data


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", type=int, nargs="*", default=[6])
    a = ap.parse_args(argv)
    for v in VARIANTS:
        d = build_platform(v)
        print(d["id"], d["glb"]["triangles"], d["glb"]["nodes"])
    for n in a.tracks:
        d = build_terminal(n)
        print(d["id"], d["glb"]["triangles"], len(d["glb"]["nodes"]), "nodes")


if __name__ == "__main__":
    main(sys.argv[1:])
