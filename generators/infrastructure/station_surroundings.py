# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic surroundings and equipment for a station, from its walking network (passengers/data/stations/<id>.nav.json).

Adds what the station models do not have: an entrance plaza and concourse shelter at the network's concourse, a drop-off
driveway, a parking lot with lit aisles and stall markings, a street, sidewalks, trees, benches, bins, bike racks, bollards,
benches on the platforms, and the information equipment (departure board, platform displays, PA speakers, signs, staff
post) at the positions in the network's ``devices``.

Everything here is GENERIC and ASSUMED: it does not describe the real surroundings of any station (no site plan, aerial
photograph or map was used). Layout values are in ``LAYOUT``. Frame: the network's frame (x along the tracks, y left,
z up, top of rail z = 0), which for the GTA and terminal models is the station model's own frame. The street side is +y
as in the network (terminal: beyond the buffer-stop end).
"""
from __future__ import annotations

import math

import bmesh

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box
from generators.infrastructure import station_equipment as eq
from generators.materials.library import FINISHES, make_material

LAYOUT = {  # ASSUMED [m]
    "plaza_half_length": 26.0, "hall": (20.0, 10.0, 4.2), "driveway_width": 14.0, "stall": (2.6, 5.5), "aisle": 7.0,
    "lot_length_max": 120.0, "lot_length_share": 0.4, "street_width": 9.0, "sidewalk": 2.0, "tree_spacing": 12.0,
    "far_tree_spacing": 15.0, "far_tree_offset": 12.0, "light_spacing": 30.0, "platform_bench_spacing": 40.0, "slab_depth": 0.8,
}
SKIP_PARKING = {"gta.brampton": "the station model already has its own parking (station_brampton.build parking=True)"}
FINISH = {
    "sur_paving": dict(color=(0.42, 0.41, 0.39), roughness=0.85), "sur_asphalt": FINISHES["asphalt"],
    "sur_marking": dict(color=(0.75, 0.75, 0.72), roughness=0.6), "sur_kerb": FINISHES["concrete"],
    "sur_glass": FINISHES["glass_tinted"], "sur_roof": FINISHES["paint_dark_grey"], "sur_column": FINISHES["steel_galvanised"],
    "sur_grass": FINISHES["ground_grass"],
}


def _rand(i, k):
    h = (i * 2654435761 + k * 40503) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFFFF) / 4294967296.0


def build(nav: dict, station_id: str | None = None):
    """Build the surroundings of one station into the current scene; returns (root, info)."""
    import bpy
    sid = station_id or nav["id"]
    col = bpy.context.scene.collection
    mats = {**eq.materials(), **{k: make_material(k, v) for k, v in FINISH.items()}}
    root = bl.empty("SUR_root", col=col)
    L = LAYOUT
    nodes = {n["id"]: n for n in nav["nodes"]}
    plats = nav["platforms"]
    c, en = nodes["concourse"], nodes["entrance"]
    x_lo, x_hi = min(p["x0"] for p in plats), max(p["x1"] for p in plats)
    y_top, y_bot = max(p["y_hi"] for p in plats), min(p["y_lo"] for p in plats)
    stub = en["x"] > x_hi + 1.0          # terminal: street beyond the buffer-stop end (+x)
    slab = L["slab_depth"]
    info = dict(parking=not stub and sid not in SKIP_PARKING, stalls=0, trees=0, lights=0, benches=0)

    ground = PartBuilder("SUR_ground")

    def pave(role, x0, x1, y0, y1, top=0.0):
        if x1 - x0 < 0.05 or y1 - y0 < 0.05:
            return
        ground.add(role, add_box, (x1 - x0, y1 - y0, slab), center=((x0 + x1) / 2, (y0 + y1) / 2, top - slab / 2))

    meshes = eq.furniture_meshes(col, mats)
    count = {"n": 0}

    def put(kind, x, y, yaw=0.0, z=0.0):
        count["n"] += 1
        return eq.place(col, meshes, kind, f"SUR_{kind}_{count['n']}", x, y, yaw, z, parent=root)

    if not stub:
        # plaza from the platforms' back to beyond the entrance; concourse hall over the concourse
        px0, px1 = c["x"] - L["plaza_half_length"], c["x"] + L["plaza_half_length"]
        pave("sur_paving", px0, px1, y_top + 0.3, en["y"] + 3.0, top=0.02)
        y_drive0 = en["y"] + 3.0
        stall_w, stall_d = L["stall"]
        lot_depth = 2 * stall_d + L["aisle"]
        y_street0 = y_drive0 + lot_depth + 2.0
        y_street1 = y_street0 + L["street_width"]
        # driveway / drop-off from the street to the plaza, sidewalks on both sides
        dw = L["driveway_width"]
        pave("sur_asphalt", c["x"] - dw / 2, c["x"] + dw / 2, y_drive0, y_street0)
        for s in (-1, 1):
            xs = c["x"] + s * (dw / 2 + L["sidewalk"] / 2)
            pave("sur_kerb", xs - L["sidewalk"] / 2, xs + L["sidewalk"] / 2, y_drive0, y_street0, top=0.12)
        # street along the station, sidewalk on the station side
        sx0, sx1 = x_lo - 60.0, x_hi + 60.0
        pave("sur_asphalt", sx0, sx1, y_street0, y_street1)
        pave("sur_kerb", sx0, sx1, y_street0 - L["sidewalk"], y_street0, top=0.12)
        mark = PartBuilder("SUR_markings")
        x = sx0 + 2.0
        while x < sx1 - 3.0:                                    # street centre line dashes
            mark.add("sur_marking", add_box, (3.0, 0.12, 0.01), center=(x + 1.5, (y_street0 + y_street1) / 2, 0.006))
            x += 9.0
        # parking lots on both sides of the driveway: double-loaded rows of stalls, lit aisle, trees along the street
        if info["parking"]:
            Lp = min(L["lot_length_max"], L["lot_length_share"] * (x_hi - x_lo))
            for s in (-1, 1):
                a = c["x"] + s * (dw / 2 + L["sidewalk"])
                b = a + s * Lp
                x0, x1 = min(a, b), max(a, b)
                pave("sur_asphalt", x0, x1, y_drive0, y_drive0 + lot_depth)
                n = int((x1 - x0) // stall_w)
                for k in range(n + 1):
                    xk = x0 + k * stall_w
                    for yc in (y_drive0 + stall_d / 2, y_drive0 + lot_depth - stall_d / 2):
                        mark.add("sur_marking", add_box, (0.1, stall_d - 0.3, 0.01), center=(xk, yc, 0.006))
                info["stalls"] += 2 * n
                xl = x0 + 10.0
                while xl < x1 - 5.0:
                    put("parking_light", xl, y_drive0 + lot_depth / 2, yaw=math.pi / 2)
                    info["lights"] += 1
                    xl += L["light_spacing"]
                xt = x0 + 4.0
                while xt < x1:
                    put("tree" if _rand(int(xt * 10), 1) > 0.4 else "tree_small", xt, y_street0 - L["sidewalk"] - 1.2,
                        yaw=_rand(int(xt * 10), 2) * 6.28)
                    info["trees"] += 1
                    xt += L["tree_spacing"]
        mark_ob = mark.to_object(col, mats)
        mark_ob.parent = root
        # plaza furniture: bike racks, benches, bins, bollards along the drop-off kerb
        put("bike_rack", c["x"] - 16.0, en["y"] - 1.0, yaw=0.0)
        put("bike_rack", c["x"] + 16.0, en["y"] - 1.0, yaw=0.0)
        for k, dx in enumerate((-10.0, 10.0, -20.0, 20.0)):
            put("bench", c["x"] + dx, c["y"] - 4.5, yaw=math.pi / 2)
            info["benches"] += 1
        put("bin", c["x"] - 6.0, c["y"] - 4.5)
        put("bin", c["x"] + 6.0, c["y"] - 4.5)
        for k in range(-3, 4):
            put("bollard", c["x"] + k * 2.0, en["y"] + 2.6)
        hall_c = (c["x"], c["y"] + 1.0)
    else:
        # terminal: plaza across the buffer-stop end, a street beyond it, trees along it
        pave("sur_paving", x_hi + 0.5, en["x"] + 4.0, y_bot - 6.0, y_top + 6.0, top=0.02)
        sx = en["x"] + 4.0
        pave("sur_kerb", sx, sx + L["sidewalk"], y_bot - 60.0, y_top + 60.0, top=0.12)
        pave("sur_asphalt", sx + L["sidewalk"], sx + L["sidewalk"] + 2 * L["street_width"], y_bot - 60.0, y_top + 60.0)
        y = y_bot - 55.0
        while y < y_top + 55.0:
            put("tree", sx + 1.0, y, yaw=_rand(int(y * 10), 3) * 6.28)
            info["trees"] += 1
            y += L["tree_spacing"]
        for k, dy in enumerate((-12.0, -4.0, 4.0, 12.0)):
            put("bench", c["x"] - 3.0, c["y"] + dy, yaw=0.0)
            info["benches"] += 1
        put("bike_rack", en["x"] + 2.0, y_top + 3.0, yaw=math.pi / 2)
        hall_c = (c["x"], c["y"])
    # concourse shelter (open-sided hall: roof, columns, glass end walls)
    hl, hw, hh = L["hall"]
    hall = PartBuilder("SUR_concourse_hall")
    if stub:
        hl, hw = hw, max(hl, y_top - y_bot)
    hall.add("sur_roof", add_box, (hl + 2.0, hw + 2.0, 0.35), center=(hall_c[0], hall_c[1], hh + 0.175))
    for sx in (-1, 1):
        for sy in (-1, 1):
            hall.add("sur_column", add_box, (0.3, 0.3, hh), center=(hall_c[0] + sx * hl / 2, hall_c[1] + sy * hw / 2, hh / 2))
    for sx in (-1, 1):
        hall.add("sur_glass", add_box, (0.04, hw, hh - 0.3), center=(hall_c[0] + sx * hl / 2, hall_c[1], (hh - 0.3) / 2 + 0.05))
    hall_ob = hall.to_object(col, mats)
    hall_ob.parent = root
    # far side (away from the street): a row of trees beyond the outermost platform or track
    ys_tr = [t["y"] for t in nav["tracks"]]
    far = min([y_bot] + ys_tr) - L["far_tree_offset"]
    xt = x_lo - 30.0
    while xt < x_hi + 30.0:
        r = _rand(int(xt * 10), 4)
        put("tree" if r > 0.5 else "tree_small", xt, far - 4.0 * r, yaw=r * 6.28)
        info["trees"] += 1
        xt += L["far_tree_spacing"]
    # benches on the platforms (centre line of islands, back third of side platforms)
    for p in plats:
        n = max(1, int((p["x1"] - p["x0"]) // L["platform_bench_spacing"]))
        ym = (p["y_lo"] + p["y_hi"]) / 2 if p["kind"] == "island" else \
            p["faces"][0]["edge_y"] + p["faces"][0]["side"] * 0.66 * (p["y_hi"] - p["y_lo"])
        for k in range(n):
            xb = p["x0"] + (k + 0.25) * (p["x1"] - p["x0"]) / n
            put("bench", xb, ym, yaw=0.0 if p["kind"] == "island" else (math.pi / 2 if p["faces"][0]["side"] < 0 else -math.pi / 2), z=p["z"])
            info["benches"] += 1
    g_ob = ground.to_object(col, mats)
    g_ob.parent = root
    # information equipment at the network's device positions
    info["equipment"] = place_equipment(nav, col, mats, root)
    root["status"] = "AWAITING VISUAL REVIEW"
    root["generic"] = "Surroundings and equipment are generic and ASSUMED; not the real station."
    return root, info


def place_equipment(nav, col, mats, root):
    """Equipment models at the nav devices. Object names start with the device id (e.g. ``board.concourse/EQ_screen``)."""
    import bpy
    tmpl_col = bl.collection("_eq_templates")
    templates = {}
    for aid in eq.EQUIPMENT:
        r = eq.build(aid, col=tmpl_col, mats=mats, prefix=f"tmpl_{aid}/")
        templates[aid] = [(o.name.split("/", 1)[1], o.data, tuple(o.location), tuple(o.rotation_euler)) for o in r.children]
    kind_map = {"departure_board": "equipment.departure-board", "platform_display": "equipment.platform-display",
                "pa_speaker": "equipment.pa-speaker", "staff_post": "equipment.staff-post", "wayfinding_sign": "equipment.wayfinding-sign"}
    plats = {p["id"]: p for p in nav["platforms"]}
    counts = {}
    for d in nav["devices"]:
        aid = kind_map.get(d["kind"])
        if aid is None:
            continue
        z = plats[d["platform"]]["z"] if d.get("platform") in plats else 0.0
        yaw = {"departure_board": -math.pi / 2, "staff_post": -math.pi / 2}.get(d["kind"], 0.0)
        if d["kind"] == "pa_speaker":
            yaw = math.pi if int(d["id"].rsplit(".", 1)[1]) % 2 else 0.0
        e = bl.empty(d["id"], col=col)
        e.location = (d["x"], d["y"], z)
        e.rotation_euler = (0.0, 0.0, yaw)
        e.parent = root
        e["device"] = d["kind"]
        for name, me, loc, rot in templates[aid]:
            ob = bpy.data.objects.new(f"{d['id']}/{name}", me)
            col.objects.link(ob)
            ob.location, ob.rotation_euler = loc, rot
            ob.parent = e
        counts[d["kind"]] = counts.get(d["kind"], 0) + 1
    # drop the templates
    for o in list(tmpl_col.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmpl_col)
    return counts
