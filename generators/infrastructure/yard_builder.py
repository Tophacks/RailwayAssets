# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Spec-driven rail yard (Blender): a lead, S-curve branches to role-tagged tracks and generic facilities.

Frame: the lead runs along +X from x = 0 (y = 0, top of rail z = 0); tracks branch to +Y (north, left) and -Y.
Only what the spec states or assumes is built; facility shapes are generic (sheds, a wash portal, a fuel stand)."""
from __future__ import annotations

import math

from generators.core.builder import PartBuilder
from generators.core.shapes import add_box, add_cylinder
from generators.infrastructure import yard_kit as yk
from generators.infrastructure import yard_layout as yl
from generators.infrastructure.yard_spec import load_yard_spec, v, yard_from_spec

LOD = {0: dict(ds=5.0, ties=3.5, lights=80.0, rails=True), 1: dict(ds=20.0, ties=0.0, lights=160.0, rails=True), 2: dict(ds=60.0, ties=0.0, lights=0.0, rails=False)}


def materials():
    from generators.infrastructure.station_brampton import materials as base
    from generators.materials.library import FINISHES, make_material
    m = dict(base())
    for k in ("ballast", "rail_head", "concrete_sleeper"):
        m[k] = make_material("yrd_" + k, FINISHES[k])
    return m


def branch_alignment(yard: yl.Yard, t: yl.YardTrack, name: str):
    from geometry.alignment import AlignmentBuilder
    g = yl.branch_geometry(yard.frog_number, yard.lead_radius, t.offset)
    left = t.side > 0
    b = AlignmentBuilder(name, x0=t.x_turnout, y0=0.0, heading0=0.0)
    b.arc(g["arc"], yard.lead_radius, left=left)
    if g["straight"] > 1e-6:
        b.force_straight(g["straight"])
    b.arc(g["arc"], yard.lead_radius, left=not left)
    b.force_straight(t.length)
    return b.build()


def _y(t: yl.YardTrack) -> float:
    return t.side * t.offset


def build(yid: str, lod: int = 0, track_mats=None):
    """Build the yard into the current scene; returns ({name: object}, info)."""
    import bpy
    from geometry.alignment import AlignmentBuilder
    spec = load_yard_spec(yid)
    yard = yard_from_spec(spec)
    D = LOD[lod]
    col = bpy.context.scene.collection
    mats = materials()
    feats = spec.get("features", {})
    unit, gap = v(spec, "layout", "unit_length"), v(spec, "layout", "unit_gap")
    bay = v(spec, "layout", "maintenance_bay_length")
    fence_off = v(spec, "layout", "fence_offset")
    r_tt = feats["turntable"]["diameter"]["value"] / 2 if "turntable" in feats else 0.0
    x_lead0 = -(2 * r_tt + 12.0) if r_tt else 0.0
    trk, fac, ground = PartBuilder("yard_tracks"), PartBuilder("yard_facilities"), PartBuilder("yard_ground")
    for r in ("ballast", "rail_head", "concrete_sleeper"):
        trk.role_index(r)
    for r in ("tunnel_concrete", "canopy_roof", "platform_concrete", "steel_dark", "brick", "roof_metal", "pole_black", "lamp_white_off", "fence_wire"):
        fac.role_index(r)
    ground.role_index("ground_grass")

    lead_end = yard.lead_length + 25.0
    lead = AlignmentBuilder("lead", x0=x_lead0, y0=0.0).straight(lead_end - x_lead0).build()
    yk.yard_track(trk, lead, D["ties"], D["ds"], D["rails"])
    aligns = {}
    for t in yard.tracks:
        A = branch_alignment(yard, t, t.id)
        aligns[t.id] = A
        yk.yard_track(trk, A, D["ties"], D["ds"], D["rails"])

    sheds = []
    for t in yard.tracks:
        y = _y(t)
        if t.role in ("maintenance", "inspection"):
            L = unit + 2 * gap
            if v(spec, "layout", "unit_length") and spec["layout"]["unit_length"]["status"] == "sourced":
                L = max(L, bay)
            if t.role == "inspection":
                L *= 0.5
            x0 = t.x_parallel + 20.0
            yk.maintenance_shed(fac, x0, x0 + L, y - 3.2, y + 3.2, height=8.0 if t.role == "maintenance" else 6.0)
            sheds.append((t.id, x0, x0 + L))
        elif t.role == "wash":
            yk.wash_gantry(fac, t.x_parallel + 60.0, y)
        elif t.role == "fuelling":
            yk.fuel_stand(fac, t.x_parallel + 60.0, y + t.side * 4.2)
    if r_tt and lod <= 1:
        fac.add("steel_dark", add_cylinder, r_tt, 0.3, center=(x_lead0 + 6.0 + r_tt - 0.0, 0.0, -0.45), segments=32)
        fac.add("steel_dark", add_box, (2 * r_tt * 0.96, 3.0, 0.4), center=(x_lead0 + 6.0 + r_tt, 0.0, -0.1))
    yk.crew_building(fac, 25.0, 4.0 + 18.0)
    ys = [_y(t) for t in yard.tracks] or [0.0]
    y_top, y_bot = max(ys), min(ys)
    xs0, xs1 = x_lead0 - 15.0, yard.x_end + 15.0
    if lod <= 1:
        yk.perimeter_fence(fac, xs0, xs1, y_bot - fence_off, y_top + fence_off, post_spacing=20.0 if lod == 0 else 50.0)
        if D["lights"]:
            for x in range(int(yard.x_first_turnout), int(yard.x_end), int(D["lights"])):
                yk.yard_light(fac, float(x), 0.0)
    ground.add("ground_grass", add_box, (xs1 - xs0 + 40.0, (y_top - y_bot) + 2 * fence_off + 40.0, 0.02),
               center=(0.5 * (xs0 + xs1), 0.5 * (y_top + y_bot), -0.76))
    out = {}
    for pb in (trk, fac, ground):
        if len(pb.bm.faces):
            out[pb.name] = pb.to_object(col, mats, smooth_angle=None)
    return out, dict(spec=spec, yard=yard, aligns=aligns, lead=lead, sheds=sheds, x_lead0=x_lead0, x_range=(xs0, xs1), y_range=(y_bot - fence_off, y_top + fence_off))
