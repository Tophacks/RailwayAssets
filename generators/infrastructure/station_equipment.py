# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic passenger-information equipment and street furniture for stations.

Equipment (``equipment.*``): departure board, platform display, PA speaker, staff post (information desk), wayfinding
sign. Street furniture used by ``station_surroundings``: tree, bench, bin, bike rack, parking light, bollard.

Every model is generic and unbranded: screens and sign panels are blank (dark or white) and carry UVs so a viewer can draw
live text on them (nodes ``EQ_screen*`` / ``EQ_panel``). No operator's design, logo or typeface is reproduced. All
dimensions are ASSUMED (no product drawing or standard used) and listed in ``DIMENSIONS``.

Frame: origin on the ground (z = 0) under the device; screens and sign faces look along +X.
"""
from __future__ import annotations

import math

import bmesh
from mathutils import Matrix

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box, add_cylinder, add_lathe, merge_into
from generators.materials.library import FINISHES, make_material

DIMENSIONS = {   # ASSUMED [m]
    "departure_board": dict(screen=(2.4, 1.35), screen_bottom=1.9, post_h=3.45, depth=0.16),
    "platform_display": dict(screen=(1.2, 0.36), centre_z=2.7, post_h=3.0),
    "pa_speaker": dict(pole_h=3.6, horn_len=0.42, horn_r=0.17, tilt_deg=15.0),
    "staff_post": dict(counter=(0.7, 1.8, 1.05), back_wall_h=2.2),
    "wayfinding_sign": dict(panel=(1.5, 0.42), centre_z=2.5),
    "tree": dict(trunk_h=2.4, trunk_r=0.14, crown_r=2.0),
    "bench": dict(length=1.8, seat_z=0.45),
    "bike_rack": dict(hoops=4, spacing=0.8, hoop_h=0.8, hoop_w=0.7),
    "parking_light": dict(pole_h=8.0, arm=1.2),
}
EQUIPMENT = ["equipment.departure-board", "equipment.platform-display", "equipment.pa-speaker", "equipment.staff-post",
             "equipment.wayfinding-sign"]
FINISH = {
    "eq_housing": FINISHES["paint_dark_grey"], "eq_post": FINISHES["steel_galvanised"], "eq_concrete": FINISHES["concrete"],
    "eq_screen": dict(color=(0.01, 0.012, 0.016), roughness=0.15, emission=(0.02, 0.03, 0.05), emission_strength=0.5),
    "eq_panel": dict(color=(0.80, 0.80, 0.78), roughness=0.4),
    "eq_horn": dict(color=(0.75, 0.75, 0.74), roughness=0.45),
    "eq_wood": dict(color=(0.30, 0.18, 0.09), roughness=0.75),
    "eq_counter": dict(color=(0.55, 0.53, 0.50), roughness=0.5),
    "tree_bark": dict(color=(0.10, 0.07, 0.05), roughness=0.9),
    "tree_leaves": dict(color=(0.07, 0.17, 0.05), roughness=0.85),
    "tree_leaves_2": dict(color=(0.10, 0.20, 0.06), roughness=0.85),
    "lamp_glass": dict(color=(0.9, 0.9, 0.85), roughness=0.2, emission=(1.0, 0.95, 0.85), emission_strength=0.0),
}


def materials():
    return {k: make_material(k, v) for k, v in FINISH.items()}


def quad(name, w, h, center, col, mat, facing=+1):
    """A UV-mapped rectangle in the YZ plane facing +X (facing=+1) or -X; UV (0,0) bottom-left as seen from the front."""
    cx, cy, cz = center
    if facing > 0:
        vs = [(cx, cy + w / 2, cz - h / 2), (cx, cy - w / 2, cz - h / 2), (cx, cy - w / 2, cz + h / 2), (cx, cy + w / 2, cz + h / 2)]
    else:
        vs = [(cx, cy - w / 2, cz - h / 2), (cx, cy + w / 2, cz - h / 2), (cx, cy + w / 2, cz + h / 2), (cx, cy - w / 2, cz + h / 2)]
    ob = bl.mesh_object(name, vs, [(0, 1, 2, 3)], col=col, smooth=False, mats=[mat])
    uv = ob.data.uv_layers.new(name="UVMap")
    for li, (u, v) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[li].uv = (u, v)
    return ob


def _crown(bm, r, center, subdiv=1):
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=r)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(center) @ Matrix.Diagonal((1.0, 1.0, 0.85, 1.0)), verts=tmp.verts)
    return merge_into(bm, tmp)


def build(asset_id, col=None, mats=None, prefix=""):
    """Build one item into the scene; returns its root empty (named EQ_root or <prefix>…)."""
    import bpy
    col = col or bpy.context.scene.collection
    mats = mats or materials()
    root = bl.empty(prefix + "EQ_root", col=col)
    kind = asset_id.split(".", 1)[1]

    def part(name, fill):
        pb = PartBuilder(prefix + name)
        fill(pb)
        ob = pb.to_object(col, mats)
        ob.parent = root
        return ob

    def screen(name, w, h, c, facing=1, mat="eq_screen"):
        ob = quad(prefix + name, w, h, c, col, mats[mat], facing)
        ob.parent = root
        return ob

    if kind == "departure-board":
        D = DIMENSIONS["departure_board"]
        w, h = D["screen"]
        zc = D["screen_bottom"] + h / 2

        def fill(pb):
            pb.add("eq_housing", add_box, (D["depth"], w + 0.14, h + 0.14), center=(0, 0, zc), bevel=0.02)
            for y in (-(w / 2 - 0.25), w / 2 - 0.25):
                pb.add("eq_post", add_box, (0.12, 0.12, D["post_h"]), center=(-0.02, y, D["post_h"] / 2))
            pb.add("eq_housing", add_box, (0.4, w + 0.3, 0.06), center=(0, 0, zc + h / 2 + 0.12))      # rain hood
            pb.add("eq_concrete", add_box, (0.5, w, 0.12), center=(0, 0, 0.06))
        part("EQ_housing", fill)
        screen("EQ_screen", w, h, (D["depth"] / 2 + 0.003, 0, zc), 1)
        screen("EQ_screen_back", w, h, (-D["depth"] / 2 - 0.003, 0, zc), -1)
    elif kind == "platform-display":
        D = DIMENSIONS["platform_display"]
        w, h = D["screen"]

        def fill(pb):
            pb.add("eq_post", add_cylinder, 0.06, D["post_h"], center=(0, 0, D["post_h"] / 2), segments=12)
            pb.add("eq_housing", add_box, (0.12, w + 0.08, h + 0.08), center=(0, 0, D["centre_z"]), bevel=0.015)
        part("EQ_housing", fill)
        screen("EQ_screen_front", w, h, (0.063, 0, D["centre_z"]), 1)
        screen("EQ_screen_back", w, h, (-0.063, 0, D["centre_z"]), -1)
    elif kind == "pa-speaker":
        D = DIMENSIONS["pa_speaker"]

        def fill(pb):
            pb.add("eq_post", add_cylinder, 0.055, D["pole_h"], center=(0, 0, D["pole_h"] / 2), segments=12)
            pb.add("eq_post", add_box, (0.35, 0.05, 0.05), center=(0.17, 0, D["pole_h"] - 0.2))
            t = math.radians(D["tilt_deg"])
            rot = Matrix.Rotation(-math.pi / 2 + t, 4, "Y")
            prof = [(0.06, 0.0), (0.07, 0.12), (0.10, 0.25), (D["horn_r"], D["horn_len"])]
            tmp = bmesh.new()
            add_lathe(tmp, prof, center=(0, 0, 0), axis="z", segments=16, close=False)
            bmesh.ops.transform(tmp, matrix=Matrix.Translation((0.3, 0, D["pole_h"] - 0.32)) @ rot, verts=tmp.verts)
            pb.add_bm("eq_horn", tmp)
            pb.add("eq_housing", add_box, (0.14, 0.14, 0.16), center=(0.28, 0, D["pole_h"] - 0.3))
        part("EQ_speaker", fill)
    elif kind == "staff-post":
        D = DIMENSIONS["staff_post"]
        d, w, h = D["counter"]

        def fill(pb):
            pb.add("eq_counter", add_box, (d, w, h), center=(0, 0, h / 2), bevel=0.02)
            pb.add("eq_wood", add_box, (d + 0.1, w + 0.1, 0.05), center=(0.03, 0, h + 0.025))
            pb.add("eq_housing", add_box, (0.08, w + 0.6, D["back_wall_h"]), center=(-0.9, 0, D["back_wall_h"] / 2))
            pb.add("eq_post", add_cylinder, 0.2, 0.05, center=(-0.5, 0.3, 0.72), segments=12)   # stool seat
            pb.add("eq_post", add_cylinder, 0.03, 0.7, center=(-0.5, 0.3, 0.35), segments=8)
        part("EQ_desk", fill)
        screen("EQ_panel", w + 0.4, 0.45, (-0.855, 0, D["back_wall_h"] - 0.35), 1, mat="eq_panel")
    elif kind == "wayfinding-sign":
        D = DIMENSIONS["wayfinding_sign"]
        w, h = D["panel"]

        def fill(pb):
            pb.add("eq_post", add_cylinder, 0.05, D["centre_z"] + h / 2, center=(-0.06, 0, (D["centre_z"] + h / 2) / 2), segments=10)
            pb.add("eq_housing", add_box, (0.06, w + 0.04, h + 0.04), center=(0, 0, D["centre_z"]))
        part("EQ_housing", fill)
        screen("EQ_panel", w, h, (0.033, 0, D["centre_z"]), 1, mat="eq_panel")
        screen("EQ_panel_back", w, h, (-0.033, 0, D["centre_z"]), -1, mat="eq_panel")
    else:
        raise ValueError(asset_id)
    root["status"] = "AWAITING VISUAL REVIEW"
    root["dimensions"] = "assumed"
    return root


# --------------------------------------------------------------------------- street furniture (meshes, reused by linking)

def furniture_meshes(col, mats):
    """One object per furniture kind (hidden templates); ``place`` links their mesh data so a GLB stores each once."""
    import bpy
    out = {}

    def make(name, fill):
        pb = PartBuilder("tmpl_" + name)
        fill(pb)
        ob = pb.to_object(col, mats)
        out[name] = ob.data
        bpy.data.objects.remove(ob)

    T = DIMENSIONS["tree"]

    def tree(pb, r=T["crown_r"], h=T["trunk_h"], leaves="tree_leaves"):
        pb.add("tree_bark", add_cylinder, T["trunk_r"], h + 0.6, center=(0, 0, (h + 0.6) / 2), segments=7, radius2=T["trunk_r"] * 0.6)
        pb.add(leaves, _crown, r, (0, 0, h + r * 0.75))
        pb.add(leaves, _crown, r * 0.7, (0.4, 0.3, h + r * 1.35))
    make("tree", tree)
    make("tree_small", lambda pb: tree(pb, r=1.3, h=1.8, leaves="tree_leaves_2"))
    B = DIMENSIONS["bench"]

    def bench(pb):
        L = B["length"]
        pb.add("eq_wood", add_box, (0.45, L, 0.05), center=(0, 0, B["seat_z"]))
        pb.add("eq_wood", add_box, (0.05, L, 0.35), center=(-0.22, 0, B["seat_z"] + 0.25))
        for y in (-L / 2 + 0.15, L / 2 - 0.15):
            pb.add("eq_post", add_box, (0.45, 0.05, B["seat_z"]), center=(0, y, B["seat_z"] / 2))
    make("bench", bench)
    make("bin", lambda pb: pb.add("eq_housing", add_cylinder, 0.25, 0.95, center=(0, 0, 0.475), segments=12))
    R = DIMENSIONS["bike_rack"]

    def rack(pb):
        for k in range(R["hoops"]):
            y = (k - (R["hoops"] - 1) / 2) * R["spacing"]
            for x in (-R["hoop_w"] / 2, R["hoop_w"] / 2):
                pb.add("eq_post", add_cylinder, 0.025, R["hoop_h"], center=(x, y, R["hoop_h"] / 2), segments=8)
            pb.add("eq_post", add_cylinder, 0.025, R["hoop_w"], center=(0, y, R["hoop_h"]), axis="x", segments=8)
    make("bike_rack", rack)
    P = DIMENSIONS["parking_light"]

    def light(pb):
        pb.add("eq_post", add_cylinder, 0.09, P["pole_h"], center=(0, 0, P["pole_h"] / 2), segments=10, radius2=0.06)
        pb.add("eq_post", add_box, (P["arm"], 0.06, 0.06), center=(P["arm"] / 2, 0, P["pole_h"]))
        pb.add("eq_housing", add_box, (0.6, 0.3, 0.12), center=(P["arm"], 0, P["pole_h"] - 0.05))
        pb.add("lamp_glass", add_box, (0.5, 0.25, 0.02), center=(P["arm"], 0, P["pole_h"] - 0.12))
    make("parking_light", light)
    make("bollard", lambda pb: pb.add("eq_housing", add_cylinder, 0.1, 1.0, center=(0, 0, 0.5), segments=10))
    return out


def place(col, meshes, kind, name, x, y, yaw=0.0, z=0.0, parent=None):
    import bpy
    ob = bpy.data.objects.new(name, meshes[kind])
    col.objects.link(ob)
    ob.location = (x, y, z)
    ob.rotation_euler = (0.0, 0.0, yaw)
    if parent is not None:
        ob.parent = parent
    return ob
