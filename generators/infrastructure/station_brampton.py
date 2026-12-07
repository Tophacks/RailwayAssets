# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Brampton GO / VIA baseline station assembled from the station kit.

Every dimension is read from ``specifications/stations/gta.brampton.json`` (value + status + source).
Layout: two straight tracks, a side platform on each outer side, a tunnel entrance and an elevator tower at
the east tunnel, shelters, fences, light poles and blank signs. Frame: the alignment runs along +X, the
north track is track 1 (y = +spacing/2), the south track is track 2 (y = -spacing/2); x = 0 is the middle of
the platforms. Top of rail is z = 0.
"""
from __future__ import annotations

import math

import numpy as np

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.infrastructure import station_kit as kit
from generators.infrastructure.station_layout import PlatformSpec, load_station_spec, val

MARGIN = 100.0  # alignment extends this far beyond each platform end


def make_alignment(spec, y_centre: float):
    from geometry.alignment import AlignmentBuilder
    L = val(spec, "platform", "length")
    return AlignmentBuilder("brampton-track", x0=-(L / 2 + MARGIN), y0=y_centre).straight(L + 2 * MARGIN).build()


def platforms(spec):
    L = val(spec, "platform", "length")
    mk = lambda i, side: PlatformSpec(i, side, MARGIN, L, val(spec, "platform", "height_atr"), val(spec, "platform", "edge_offset_tangent"),
                                      val(spec, "platform", "width"), val(spec, "platform", "edge_strip_width"))
    return mk("north", +1), mk("south", -1)


def materials():
    from generators.materials.library import FINISHES, make_material
    extra = {
        "platform_concrete": dict(color=(0.43, 0.42, 0.40), metallic=0.0, roughness=0.9),
        "tactile_yellow": FINISHES["platform_yellow"],
        "boarding_blue": FINISHES["paint_neutral_blue"],
        "brick": dict(color=(0.26, 0.085, 0.06), metallic=0.0, roughness=0.85),
        "roof_shingle": dict(color=(0.05, 0.047, 0.05), metallic=0.0, roughness=0.8),
        "roof_metal": dict(color=(0.10, 0.20, 0.17), metallic=0.6, roughness=0.5),
        "canopy_roof": dict(color=(0.55, 0.56, 0.57), metallic=0.4, roughness=0.5),
        "tunnel_concrete": dict(color=(0.30, 0.30, 0.29), metallic=0.0, roughness=0.9),
        "pole_black": FINISHES["steel_painted_black"],
        "paint_white": FINISHES["paint_neutral_white"],
        "paint_line_white": dict(color=(0.8, 0.8, 0.78), metallic=0.0, roughness=0.6),
        "sign_blank_neutral": dict(color=(0.45, 0.47, 0.48), metallic=0.0, roughness=0.5),
        "sign_blank_dark_blue": FINISHES["paint_neutral_blue"],
        "fence_wire": FINISHES["steel_galvanised"],
        "glass": FINISHES["glass_tinted"], "steel_dark": FINISHES["steel_dark"], "asphalt": FINISHES["asphalt"],
        "ground_grass": FINISHES["ground_grass"], "lamp_white_off": FINISHES["lamp_white_off"],
    }
    return {k: make_material("stn_" + k, v) for k, v in extra.items()}


LOD_DETAIL = {0: dict(ds=5.0, detail=True, rails=True, poles=True, fences=True, signs=True),
              1: dict(ds=10.0, detail=False, rails=False, poles=True, fences=True, signs=False),
              2: dict(ds=40.0, detail=False, rails=False, poles=False, fences=False, signs=False)}


def build(lod=0, signage="neutral", station_id="gta.brampton", parking=True):
    """Build the station into the current scene; returns {object name: object} and the alignments."""
    spec = load_station_spec(station_id)
    D = LOD_DETAIL[lod]
    sp = val(spec, "layout", "tracks", "centre_spacing")
    A1, A2 = make_alignment(spec, +sp / 2), make_alignment(spec, -sp / 2)   # north, south tracks
    N, S = platforms(spec)
    L = N.length
    mats = materials()
    col = bpy_collection()
    frac = lambda f: N.s0 + f * L
    pos = spec["layout"]["positions_along_platform"]
    s_w, s_e, s_b = (frac(pos[k]["value"]) for k in ("west_tunnel", "east_tunnel", "entrance_building"))
    boarding = tuple(frac(f) for f in pos["via_boarding_area"]["value"])
    h = N.height
    shelter_sz = val(spec, "canopy_and_shelter", "shelter_size")
    ent = val(spec, "access", "entrance_building_footprint")
    stair_w = val(spec, "access", "stair_width")
    riser, tread = val(spec, "access", "stair_riser"), val(spec, "access", "stair_tread")
    lift = val(spec, "access", "elevator_shaft_footprint")
    pole_h = val(spec, "furniture", "light_pole_height")
    fence_h = val(spec, "furniture", "fence_height")
    wire_h = val(spec, "furniture", "track_side_fence_height")
    clear = val(spec, "platform", "min_clear_edge_to_structure")
    back_d = lambda P, extra=0.0: P.side * (P.edge_offset + P.width + extra)   # lateral of platform back edge (relative to its track)

    plat = PartBuilder("station_platforms")
    plat.role_index("platform_concrete"); plat.role_index("tactile_yellow")
    kit.platform(plat, A1, N, ds=D["ds"])
    kit.platform(plat, A2, S, ds=D["ds"], boarding_blue=boarding)
    # raised accessible boarding platform and ramps on the south platform (founder-directed provisional values)
    mini_len = val(spec, "platform", "raised_boarding_length")
    mini_s0 = frac(val(spec, "platform", "raised_boarding_position")) - mini_len / 2
    mini = kit.raised_boarding_platform(plat, A2, S, mini_s0, mini_s0 + mini_len, val(spec, "platform", "raised_boarding_height_atr"),
                                        val(spec, "platform", "raised_boarding_edge_offset"), val(spec, "platform", "raised_boarding_depth"),
                                        val(spec, "platform", "raised_boarding_ramp_slope"), detail=D["rails"])
    # open stairs down to grade at both platform ends (map shows stairs at the east end)
    n_st = int(math.ceil((h - kit.GROUND_Z) / riser))
    for A, P in ((A1, N), (A2, S)):
        for s_end, yaw_s in ((N.s1, 0.0), (N.s0, math.pi)):
            kit.stair_flight(plat, A, s_end if yaw_s == 0.0 else s_end, P.side * (P.edge_offset + P.width / 2), h, n_st, riser, tread,
                             min(stair_w, 2.4), yaw=yaw_s, handrails=D["rails"], fit_to_ground=True)

    furn = PartBuilder("station_furniture")
    furn.role_index("paint_white"); furn.role_index("pole_black")
    # shelters: south platform every ~38 m around the boarding area, north platform two
    for P, A, S_list in ((S, A2, [boarding[0] + 4 + 14 * i for i in range(5)]), (N, A1, [s_b - 25, s_b + 25])):
        for s in S_list:
            if P is S and mini_s0 - mini["ramp_length"] - 3.0 < s < mini_s0 + mini_len + mini["ramp_length"] + 3.0:
                continue          # keep shelters off the raised boarding pad and its ramps
            kit.curved_shelter(furn, A, P, s, tuple(shelter_sz), back_clear=clear, rise=val(spec, "canopy_and_shelter", "shelter_roof_rise"),
                               detail=D["detail"])
    # light poles every 25 m behind the shelters line; signs
    if D["poles"]:
        for P, A in ((N, A1), (S, A2)):
            for s in np.arange(N.s0 + 12.5, N.s1, 25.0):
                kit.light_pole(furn, A, s, P.side * (P.edge_offset + clear + 0.6), h, pole_h, 1.0, toward=-P.side, detail=D["detail"])
    if D["signs"]:
        for P, A in ((N, A1), (S, A2)):
            for f in (0.12, 0.38, 0.62, 0.88):
                kit.blank_sign(furn, A, frac(f), P.side * (P.edge_offset + 0.9 + P.edge_strip_width), h, colour=signage)
    # fences: platform back edge railing (white), wire fence between the tracks
    if D["fences"]:
        for P, A in ((N, A1), (S, A2)):
            kit.fence(furn, A, N.s0, N.s1, P.side * (P.edge_offset + P.width - 0.05), fence_h, 2.0, 2, "paint_white", ds=D["ds"])
        kit.fence(furn, A1, N.s0, N.s1, -sp / 2, wire_h, 3.0, 3, "fence_wire", ds=D["ds"], post=0.08)

    acc = PartBuilder("station_access")
    acc.role_index("brick")
    # entrance buildings (tunnel mouths): hipped brick on the north platform at both tunnels, flat roof on the south
    for s_t in (s_w, s_e):
        kit.entrance_building(acc, A1, s_t, N.side * (N.edge_offset + N.width - ent[1] / 2), h, tuple(ent), roof="hipped")
        kit.entrance_building(acc, A2, s_t, S.side * (S.edge_offset + S.width - ent[1] / 2), h, tuple(ent), roof="flat")
    # elevator towers at the east tunnel, one per platform, beside the entrance
    for P, A in ((N, A1), (S, A2)):
        kit.elevator_tower(acc, A, s_e + ent[0] / 2 + lift[0] / 2 + 0.6, P.side * (P.edge_offset + P.width - lift[1] / 2), h, tuple(lift))

    tun = PartBuilder("station_tunnels")
    tun.role_index("tunnel_concrete")
    if lod <= 1:
        d_n = N.side * (N.edge_offset + N.width - ent[1] / 2)
        d_s = S.side * (S.edge_offset + S.width - ent[1] / 2)
        tf = -val(spec, "access", "tunnel_floor_depth_below_rail")
        for s_t in (s_w, s_e):
            kit.tunnel(tun, A1, s_t, d_n, d_s - sp, val(spec, "access", "stair_width") + 0.4, val(spec, "access", "tunnel_clear_height"), tf)

    park = PartBuilder("station_ground")
    park.role_index("ground_grass")
    # grass beyond platforms; asphalt lot behind the north platform (generic placeholder dimensions)
    for P, A in ((N, A1), (S, A2)):
        d0 = P.side * (P.edge_offset + P.width)
        park.add("ground_grass", kit.strip, A, N.s0 - MARGIN * 0.8, N.s1 + MARGIN * 0.8, 0.0, 60.0, kit.GROUND_Z, P.side, 40.0, d0=d0)
    if parking and lod <= 1:
        kit.parking_edge(park, A1, N.s0 + 30, N.s1 - 30, N.side * (N.edge_offset + N.width + 0.05), depth=18.0, side=+1, ds=20.0)

    out = {}
    for pb in (plat, furn, acc, tun, park):
        if len(pb.bm.faces):
            out[pb.name] = pb.to_object(col, mats, smooth_angle=None)
    return out, dict(spec=spec, north=A1, south=A2, platforms=(N, S), positions=dict(west_tunnel=s_w, east_tunnel=s_e, building=s_b, boarding=boarding))


def bpy_collection():
    import bpy
    return bpy.context.scene.collection


def to_world_x(spec, s: float) -> float:
    """x (m) of chainage ``s`` along the straight tracks (platform middle at x = 0)."""
    return s - (val(spec, "platform", "length") / 2 + MARGIN)
