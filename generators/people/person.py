# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Simple generic people for stations: low-poly, unbranded, with a walk cycle.

Variants: ``person.generic`` (no luggage), ``person.generic-suitcase``, ``person.generic-backpack``, ``person.staff``
(hi-vis vest with plain reflective bands; no logo or text). One body at 1.75 m; viewers scale the root node for other
heights and tint the materials ``person_top``, ``person_bottom``, ``person_skin``, ``person_hair`` per person.

Node contract (``railwayassets.person/1.0.0``): ``P_root`` (feet on the ground at its origin, facing +X in Blender, i.e.
glTF +X), children ``P_torso``, ``P_head``, ``P_leg_L``, ``P_leg_R`` (pivot at the hip), ``P_arm_L``, ``P_arm_R`` (pivot at
the shoulder), optional ``P_case`` / ``P_backpack``. Animation ``walk``: one gait cycle (two steps) of WALK_CYCLE_S seconds,
legs and arms swinging about the left-right axis; the root does not move, the viewer moves it.

All proportions are ASSUMED generic adult values (no anthropometric source used).
"""
from __future__ import annotations

import math

import bmesh
from mathutils import Matrix

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box, add_cylinder
from generators.materials.library import make_material

SCHEMA = "railwayassets.person/1.0.0"
# ASSUMED generic proportions for a 1.75 m adult [m]
BODY = dict(height=1.75, hip_z=0.90, hip_half=0.10, shoulder_z=1.44, shoulder_half=0.20, leg=0.86, arm=0.62,
            head_r=0.105, neck=0.07, torso_depth=0.22)
WALK_CYCLE_S = 1.1        # ASSUMED: two steps at ~1.2 m/s
WALK_SPEED = 1.2          # m/s the cycle is drawn for (viewer: phase rate = speed / (WALK_SPEED * WALK_CYCLE_S))
FPS = 24
VARIANTS = {
    "person.generic": dict(case=False, backpack=False, staff=False),
    "person.generic-suitcase": dict(case=True, backpack=False, staff=False),
    "person.generic-backpack": dict(case=False, backpack=True, staff=False),
    "person.staff": dict(case=False, backpack=False, staff=True),
}
FINISH = {
    "person_skin": dict(color=(0.55, 0.36, 0.24), roughness=0.6),
    "person_hair": dict(color=(0.03, 0.02, 0.015), roughness=0.7),
    "person_top": dict(color=(0.06, 0.12, 0.30), roughness=0.85),
    "person_bottom": dict(color=(0.03, 0.035, 0.05), roughness=0.85),
    "person_shoes": dict(color=(0.02, 0.02, 0.02), roughness=0.6),
    "case_shell": dict(color=(0.03, 0.05, 0.09), roughness=0.4),
    "case_metal": dict(color=(0.5, 0.5, 0.5), metallic=0.9, roughness=0.35),
    "backpack": dict(color=(0.12, 0.05, 0.04), roughness=0.8),
    "vest_hivis": dict(color=(0.75, 0.95, 0.02), roughness=0.6, emission=(0.25, 0.32, 0.0), emission_strength=0.6),
    "vest_reflective": dict(color=(0.75, 0.75, 0.75), metallic=0.6, roughness=0.25),
}


def materials():
    return {k: make_material(k, v) for k, v in FINISH.items()}


def _sphere(bm, r, center, segs=12, rings=8, scale=(1, 1, 1)):
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=segs, v_segments=rings, radius=r)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(center) @ Matrix.Diagonal((*scale, 1.0)), verts=tmp.verts)
    from generators.core.shapes import merge_into
    return merge_into(bm, tmp)


def _obj(pb, col, mats, parent, loc):
    ob = pb.to_object(col, mats)
    ob.location = loc
    ob.parent = parent
    return ob


def build(variant="person.generic", lod=0):
    """Build one person into the current scene; returns the root empty."""
    import bpy
    opt = VARIANTS[variant]
    B = BODY
    seg = (12, 8, 6)[lod]
    mats = materials()
    col = bpy.context.scene.collection
    root = bl.empty("P_root", col=col)
    hz, sz = B["hip_z"], B["shoulder_z"]
    # torso (hips to shoulders), pivot at hip centre
    T = PartBuilder("P_torso")
    T.add("person_top", add_box, (B["torso_depth"], 2 * B["shoulder_half"], sz - hz - 0.02), center=(0, 0, (sz - hz) / 2 + 0.02),
          bevel=0.05 if lod == 0 else 0.0)
    T.add("person_bottom", add_box, (B["torso_depth"] * 0.95, 2 * B["hip_half"] + 0.12, 0.16), center=(0, 0, 0.02), bevel=0.03 if lod == 0 else 0.0)
    T.add("person_skin", add_cylinder, 0.045, B["neck"] + 0.04, center=(0, 0, sz - hz + B["neck"] / 2), segments=seg)
    if opt["staff"]:
        T.add("vest_hivis", add_box, (B["torso_depth"] + 0.03, 2 * B["shoulder_half"] + 0.02, sz - hz - 0.12),
              center=(0, 0, (sz - hz) / 2 + 0.06))
        for z in (0.22, 0.34):
            T.add("vest_reflective", add_box, (B["torso_depth"] + 0.04, 2 * B["shoulder_half"] + 0.03, 0.035), center=(0, 0, z))
    if opt["backpack"]:
        T.add("backpack", add_box, (0.14, 0.30, 0.40), center=(-B["torso_depth"] / 2 - 0.07, 0, 0.30), bevel=0.03 if lod == 0 else 0.0)
    torso = _obj(T, col, mats, root, (0, 0, hz))
    # head on the neck
    H = PartBuilder("P_head")
    H.add("person_skin", _sphere, B["head_r"], (0, 0, 0), segs=seg + 2, rings=seg, scale=(1.0, 0.88, 1.12))
    H.add("person_hair", _sphere, B["head_r"] * 1.04, (-0.012, 0, 0.03), segs=seg + 2, rings=seg, scale=(1.0, 0.9, 0.95))
    head_z = sz + B["neck"] + B["head_r"] * 1.05
    _obj(H, col, mats, root, (0, 0, head_z))
    # legs (pivot at hip joints), tapered, with shoes
    for side, sgn in (("L", 1), ("R", -1)):
        L = PartBuilder(f"P_leg_{side}")
        L.add("person_bottom", add_cylinder, 0.075, B["leg"] - 0.06, center=(0, 0, -(B["leg"] - 0.06) / 2), segments=seg, radius2=0.055)
        L.add("person_shoes", add_box, (0.26, 0.10, 0.07), center=(0.05, 0, -B["leg"] + 0.035), bevel=0.02 if lod == 0 else 0.0)
        _obj(L, col, mats, root, (0, sgn * B["hip_half"], hz))
        A = PartBuilder(f"P_arm_{side}")
        A.add("person_top", add_cylinder, 0.05, B["arm"] - 0.08, center=(0, 0, -(B["arm"] - 0.08) / 2),
              segments=seg, radius2=0.04)
        A.add("person_skin", _sphere, 0.045, (0, 0, -B["arm"] + 0.04), segs=seg, rings=max(4, seg // 2))
        _obj(A, col, mats, root, (0, sgn * (B["shoulder_half"] + 0.05), sz - 0.03))
    if opt["case"]:   # roller suitcase pulled behind on the right
        C = PartBuilder("P_case")
        C.add("case_shell", add_box, (0.24, 0.40, 0.56), center=(0, 0, 0.33), bevel=0.04 if lod == 0 else 0.0)
        C.add("case_metal", add_box, (0.02, 0.02, 0.42), center=(0.10, 0.12, 0.82))
        C.add("case_metal", add_box, (0.02, 0.02, 0.42), center=(0.10, -0.12, 0.82))
        C.add("case_metal", add_box, (0.03, 0.26, 0.03), center=(0.10, 0, 1.03))
        for y in (0.15, -0.15):
            C.add("person_shoes", add_cylinder, 0.035, 0.03, center=(-0.08, y, 0.035), axis="y", segments=seg)
        case = _obj(C, col, mats, root, (-0.45, -0.32, 0.0))
        case.rotation_euler = (0.0, 0.35, 0.0)     # tilted on its wheels towards the hand
    root["schema"] = SCHEMA
    root["variant"] = variant
    root["status"] = "AWAITING VISUAL REVIEW"
    root["proportions"] = "assumed generic adult, 1.75 m"
    root["walk_cycle_s"] = WALK_CYCLE_S
    root["walk_speed"] = WALK_SPEED
    _ = torso
    return root


def animate_walk(root, cycle_s=WALK_CYCLE_S, fps=FPS, swing_leg=0.45, swing_arm=0.38):
    """Keyframe one gait cycle: legs and arms swing about the body's left-right axis (Blender Y)."""
    import bpy
    sc = bpy.context.scene
    sc.render.fps = fps
    n = int(round(cycle_s * fps))
    sc.frame_start, sc.frame_end = 0, n
    parts = {c.name: c for c in root.children}
    for k in range(0, n + 1, 2):
        ph = 2 * math.pi * k / n
        f = k
        for name, amp, sgn in (("P_leg_L", swing_leg, 1), ("P_leg_R", swing_leg, -1), ("P_arm_L", swing_arm, -1), ("P_arm_R", swing_arm, 1)):
            ob = parts[name]
            ob.rotation_euler = (0.0, sgn * amp * math.sin(ph), 0.0)
            ob.keyframe_insert("rotation_euler", index=1, frame=f)
    # one clip for all parts: an NLA track named "walk" on each animated object (exported with NLA_TRACKS mode)
    for ob in root.children:
        ad = ob.animation_data
        if ad is None or ad.action is None:
            continue
        tr = ad.nla_tracks.new()
        tr.name = "walk"
        tr.strips.new("walk", 0, ad.action)
        ad.action = None
    sc.frame_set(0)
    return n
