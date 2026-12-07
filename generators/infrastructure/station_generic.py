# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Spec-driven generic GTA station built from the kit.

The plan is a sequence north -> south of tracks ("T") and platforms ("P:side" / "P:island") read from
``specifications/stations/<id>.json`` (layout.arrangement). Dimensions come from the spec (Metrolinx standard
values or flagged placeholders). Only features the spec marks as sourced or assumed are built; nothing else is invented.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from generators.core.builder import PartBuilder
from generators.infrastructure import station_kit as kit
from generators.infrastructure import union_layout as ul
from generators.infrastructure.station_brampton import LOD_DETAIL, materials
from generators.infrastructure.station_layout import PlatformSpec, load_station_spec, val

MARGIN = 100.0
STRIP = 0.610


@dataclass
class Face:
    plat: PlatformSpec
    track: int            # index of the serving track
    kind: str             # side | island
    back_d: float         # lateral (from the serving track) of the platform back edge / island centre line, signed


def plan(spec):
    """Track centre y positions (+y north), platforms as (kind, y_north, y_south, north track idx, south track idx)."""
    arr = val(spec, "layout", "arrangement")
    sp = val(spec, "layout", "track_spacing")
    e = val(spec, "platform", "edge_offset_tangent")
    wS, wI = val(spec, "layout", "side_platform_width"), val(spec, "layout", "island_platform_width")
    ys, plats, ntr = [], [], -1
    y = 0.0
    for i, tok in enumerate(arr):
        if tok == "T":
            ntr += 1
            ys.append(y)
            nxt = arr[i + 1] if i + 1 < len(arr) else None
            y -= sp if nxt == "T" else (e if nxt else 0.0)
        else:
            kind = tok.split(":")[1]
            w = wS if kind == "side" else wI
            prev_t = ntr if (i > 0 and arr[i - 1] == "T") else None
            next_t = ntr + 1 if (i + 1 < len(arr) and arr[i + 1] == "T") else None
            if kind == "island":
                if prev_t is None or next_t is None:
                    raise ValueError("island platform needs a track on both sides")
                y_n = ys[prev_t] - e                       # island north edge
                span = w
                y -= 0.0
                plats.append(dict(kind=kind, north=prev_t, south=next_t, y_n=y_n, y_s=y_n - w))
                y = y_n - w - e
            else:
                # a side platform serves one track: the one before it if any (platform south of it), else the one after it
                if prev_t is None:     # platform north of its track (first element or after a platform)
                    y_n = y
                    plats.append(dict(kind=kind, north=None, south=next_t, y_n=y_n, y_s=y_n - w))
                    y = y_n - w - e
                else:                   # platform south of its track
                    y_n = ys[prev_t] - e
                    plats.append(dict(kind=kind, north=prev_t, south=None, y_n=y_n, y_s=y_n - w))
                    y = y_n - w - (e if next_t is not None else 0.0)
    return ys, plats


def build(station_id, lod=0, track_mats=None):
    import bpy
    from geometry.alignment import AlignmentBuilder
    spec = load_station_spec(station_id)
    D = LOD_DETAIL[lod]
    L = val(spec, "layout", "platform_length")
    h = val(spec, "platform", "height_atr")
    e = val(spec, "platform", "edge_offset_tangent")
    feats = spec.get("features", {})
    ys, pl = plan(spec)
    col = bpy.context.scene.collection
    mats = materials()
    al = [AlignmentBuilder(f"t{i}", x0=-(L / 2 + MARGIN), y0=y).straight(L + 2 * MARGIN).build() for i, y in enumerate(ys)]
    plat = PartBuilder("station_platforms"); plat.role_index("platform_concrete"); plat.role_index("tactile_yellow")
    furn = PartBuilder("station_furniture"); furn.role_index("paint_white"); furn.role_index("pole_black")
    acc = PartBuilder("station_access"); acc.role_index("brick")
    tun = PartBuilder("station_tunnels"); tun.role_index("tunnel_concrete")
    faces = []
    for k, p in enumerate(pl):
        if p["kind"] == "island":
            isl = ul.make_island(p["north"] + 1, p["south"] + 1, p["y_n"] - p["y_s"], MARGIN, L, "mixed_use", "mixed_use")
            sp = ys[p["north"]] - ys[p["south"]]
            span = kit.island_platform(plat, al[p["north"]], al[p["south"]], isl, sp, ds=D["ds"])
            for t, side in ((p["north"], -1), (p["south"], +1)):
                faces.append(Face(PlatformSpec(f"P{k}{'n' if side < 0 else 's'}", side, MARGIN, L, h, e, span / 2, STRIP), t, "island", side * (e + span / 2)))
        else:
            t = p["south"] if p["north"] is None else p["north"]
            side = +1 if p["north"] is None else -1
            w = p["y_n"] - p["y_s"]
            ps = PlatformSpec(f"P{k}", side, MARGIN, L, h, e, w, STRIP)
            kit.platform(plat, al[t], ps, ds=D["ds"])
            faces.append(Face(ps, t, "side", side * (e + w)))
    # UP Express high-level sections at the +x end of every platform face (founder-directed provisional values)
    if feats.get("up_express_high_level_sections"):
        Lh = val(spec, "platform", "up_express_high_level_length")
        for f in faces:
            kit.raised_boarding_platform(plat, al[f.track], f.plat, MARGIN + L - Lh - 18.0, MARGIN + L - 18.0,
                                         val(spec, "platform", "up_express_height_atr"), val(spec, "platform", "up_express_edge_offset"),
                                         depth=max(0.5, f.plat.width - (val(spec, "platform", "up_express_edge_offset") - e) - 0.2),
                                         ramp_slope=1 / 12, detail=D["rails"])
    # furniture
    sh_sp = val(spec, "furniture", "shelter_spacing")
    pole_sp = val(spec, "furniture", "light_pole_spacing")
    canopy = bool(feats.get("canopies_instead_of_shelters"))
    for f in faces:
        A = al[f.track]
        if canopy:
            kit.canopy(furn, A, f.plat, MARGIN + 0.3 * L, MARGIN + 0.7 * L, val(spec, "furniture", "canopy_underside_atr"), detail=D["detail"])
        else:
            for s in np.arange(MARGIN + sh_sp / 2, MARGIN + L, sh_sp):
                kit.curved_shelter(furn, A, f.plat, float(s), (3.0, 1.8, 2.5), rise=0.35, detail=D["detail"])
        if D["poles"]:
            for s in np.arange(MARGIN + pole_sp / 2, MARGIN + L, pole_sp):
                kit.light_pole(furn, A, float(s), f.plat.side * (e + 2.44 + 0.6), h, 7.0, 1.0, toward=-f.plat.side, detail=D["detail"])
        if D["fences"] and f.kind == "side":
            kit.fence(furn, A, MARGIN, MARGIN + L, f.plat.side * (e + f.plat.width - 0.05), 1.1, 2.0, 2, "paint_white", ds=D["ds"])
    # pedestrian tunnel under all tracks with an elevator tower per platform (sourced features), sizes as Brampton placeholders
    if feats.get("pedestrian_tunnel") and pl:
        s_t = MARGIN + 0.5 * L
        d_top = max(p["y_n"] for p in pl) - ys[0]
        d_bot = min(p["y_s"] for p in pl) - ys[0]
        if lod <= 1:
            kit.tunnel(tun, al[0], s_t, d_top - 1.0, d_bot + 1.0, 3.2 + 0.4, 2.7, -3.2)
        for p in pl:
            t = p["south"] if p["north"] is None else p["north"]
            A = al[t]
            dn = (p["y_n"] - p["y_s"]) / 2 + 0.0
            d_mid = (0.5 * (p["y_n"] + p["y_s"])) - ys[t]
            kit.entrance_building(acc, A, s_t, d_mid, h, (3.2, 3.2, 3.6), roof="flat")
            if feats.get("elevators"):
                kit.elevator_tower(acc, A, s_t + 4.2, d_mid, h, (2.2, 2.4))
    ground = PartBuilder("station_ground"); ground.role_index("ground_grass")
    y_top, y_bot = max([ys[0]] + [p["y_n"] for p in pl]), min([ys[-1]] + [p["y_s"] for p in pl])
    ground.add("ground_grass", lambda bm: __import__("generators.core.shapes", fromlist=["add_box"]).add_box(
        bm, (L + 2 * MARGIN * 0.8, (y_top - y_bot) + 60.0, 0.02), center=(0.0, 0.5 * (y_top + y_bot), kit.GROUND_Z - 0.01)))
    out = {}
    for pb in (plat, furn, acc, tun, ground):
        if len(pb.bm.faces):
            out[pb.name] = pb.to_object(col, mats, smooth_angle=None)
    if track_mats is not None:
        from generators.infrastructure.track import build_track
        for i, A in enumerate(al):
            build_track(col, track_mats, length=A.length, alignment=A, ds=5.0, ground=False, name=f"track_{i}")
    return out, dict(spec=spec, ys=ys, platforms=pl, faces=faces, tracks=al)
