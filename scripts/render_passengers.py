# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Review renders: simple people, station equipment, and stations with their generic surroundings and passengers
placed from a simulation snapshot (passengers/sim.py).

    .venv/bin/python scripts/render_passengers.py [--samples 24] [--scale 0.6] [--stations gta.bramalea ...]
Writes renders/people/, renders/station-equipment/, renders/station-surroundings/<station>/.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure import station_equipment as eq  # noqa: E402
from generators.materials.library import make_material  # noqa: E402
from generators.people import person as P  # noqa: E402
from passengers import sim as S  # noqa: E402
from render_charger import aim, camera, setup_render, setup_world, track_materials  # noqa: E402
from render_station import add_ground  # noqa: E402

TOPS = [(0.06, 0.12, 0.30), (0.35, 0.05, 0.05), (0.08, 0.22, 0.10), (0.15, 0.15, 0.15), (0.55, 0.42, 0.06), (0.22, 0.12, 0.35),
        (0.60, 0.60, 0.58), (0.04, 0.25, 0.30)]
SKINS = [(0.75, 0.55, 0.38), (0.62, 0.42, 0.27), (0.45, 0.28, 0.16), (0.28, 0.16, 0.08), (0.85, 0.68, 0.55)]


def shoot(sc, cam, out, name, shot):
    aim(cam, shot)
    sc.render.resolution_x, sc.render.resolution_y = shot["res"]
    sc.render.filepath = str(out / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("[render]", out.name, name, flush=True)


def person_templates():
    """Each variant x a few clothing/skin colours, as hidden template hierarchies: {(variant, k): [(name, mesh, loc, rot)]}."""
    tmpl = {}
    col = bl.collection("_people_templates")
    for vid in P.VARIANTS:
        root = P.build(vid)
        parts = [(o.name, o.data, tuple(o.location), tuple(o.rotation_euler)) for o in root.children]
        n_col = 1 if vid == "person.staff" else len(TOPS)
        for k in range(n_col):
            out = []
            for name, me, loc, rot in parts:
                m = me.copy() if vid != "person.staff" else me
                if vid != "person.staff":
                    for i, mat in enumerate(m.materials):
                        if mat.name.startswith("person_top"):
                            m.materials[i] = make_material(f"person_top_{k}", dict(color=TOPS[k], roughness=0.85))
                        elif mat.name.startswith("person_skin"):
                            m.materials[i] = make_material(f"person_skin_{k % len(SKINS)}", dict(color=SKINS[k % len(SKINS)], roughness=0.6))
                out.append((name, m, loc, rot))
            tmpl[(vid, k)] = out
        for o in [root] + list(root.children):
            bpy.data.objects.remove(o)
    bpy.data.collections.remove(col)
    return tmpl


def place_person(col, tmpl, key, name, x, y, z, yaw, scale=1.0, phase=None):
    e = bl.empty(name, col=col)
    e.location, e.rotation_euler, e.scale = (x, y, z), (0, 0, yaw), (scale, scale, scale)
    for pname, me, loc, rot in tmpl[key]:
        ob = bpy.data.objects.new(f"{name}/{pname}", me)
        col.objects.link(ob)
        ob.location, ob.rotation_euler = loc, rot
        if phase is not None and pname in ("P_leg_L", "P_leg_R", "P_arm_L", "P_arm_R"):
            amp = 0.45 if "leg" in pname else 0.38
            sgn = {"P_leg_L": 1, "P_leg_R": -1, "P_arm_L": -1, "P_arm_R": 1}[pname]
            ob.rotation_euler = (0.0, sgn * amp * math.sin(phase), 0.0)
        ob.parent = e
    return e


def studio(sc, size=40.0):
    add_ground(size)
    setup_world(sc, True)


def render_people(a):
    out = REPO / "renders" / "people"
    out.mkdir(parents=True, exist_ok=True)
    sc = bl.reset_scene()
    studio(sc)
    setup_render(sc, a.samples, a.scale)
    cam = camera(sc)
    col = sc.collection
    tmpl = person_templates()
    keys = [("person.generic", 0), ("person.generic-suitcase", 1), ("person.generic-backpack", 2), ("person.staff", 0),
            ("person.generic", 3), ("person.generic-suitcase", 4), ("person.generic", 5), ("person.generic-backpack", 6)]
    heights = [1.75, 1.62, 1.85, 1.78, 1.55, 1.70, 1.90, 1.66]
    for i, (k, h) in enumerate(zip(keys, heights)):
        place_person(col, tmpl, k, f"p{i}", 0.0, (i - 3.5) * 1.1, -0.762, math.pi + 0.25, scale=h / 1.75)
    shoot(sc, cam, out, "01_lineup", dict(loc=(-9.5, -2.5, 1.2), tgt=(0, 0, 0.1), lens=50, res=(1920, 1080)))
    shoot(sc, cam, out, "02_lineup_back", dict(loc=(9.5, 2.5, 1.6), tgt=(0, 0, 0.1), lens=50, res=(1920, 1080)))
    # walk cycle: 4 phases of the same person, side view
    sc = bl.reset_scene()
    studio(sc)
    setup_render(sc, a.samples, a.scale)
    cam = camera(sc)
    tmpl = person_templates()
    for i, ph in enumerate((0.0, math.pi / 2, math.pi, 3 * math.pi / 2)):
        place_person(sc.collection, tmpl, ("person.generic-suitcase", 1), f"w{i}", i * 1.6, 0.0, -0.762, 0.0, phase=ph)
    shoot(sc, cam, out, "03_walk_phases", dict(loc=(2.4, -8.0, 0.4), tgt=(2.4, 0, 0.1), lens=45, res=(1920, 900)))


def render_equipment(a):
    out = REPO / "renders" / "station-equipment"
    out.mkdir(parents=True, exist_ok=True)
    sc = bl.reset_scene()
    studio(sc)
    setup_render(sc, a.samples, a.scale)
    cam = camera(sc)
    mats = eq.materials()
    for i, aid in enumerate(eq.EQUIPMENT):
        r = eq.build(aid, mats=mats, prefix=f"{aid}/")
        r.location = (0.0, (i - 2) * 3.6, -0.762)
        r.rotation_euler = (0, 0, -0.5)
    tmpl = person_templates()
    place_person(sc.collection, tmpl, ("person.generic", 0), "scale_ref", 0.8, 9.4, -0.762, -math.pi / 2)
    shoot(sc, cam, out, "01_lineup", dict(loc=(-19.0, -4.0, 3.2), tgt=(0, 0.5, 1.3), lens=28, res=(1920, 1080)))
    shoot(sc, cam, out, "02_lineup_back", dict(loc=(17.0, 5.0, 3.4), tgt=(0, -0.5, 1.3), lens=28, res=(1920, 1080)))


def snapshot(nav):
    sc = S.example_scenario(nav)
    sim = S.Sim(nav, sc)
    tr = sim.trains[0]
    sim.run(until=tr["open_s"] + 25.0)
    return sim


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [o for o in bpy.data.objects if o not in before]


def straight_tracks(nav, tm, stub=False):
    from geometry.alignment import AlignmentBuilder
    from generators.infrastructure.track import build_track
    xs = [p["x0"] for p in nav["platforms"]] + [p["x1"] for p in nav["platforms"]]
    x0, x1 = min(xs) - 120.0, max(xs) + (2.0 if stub else 120.0)
    for t in nav["tracks"]:
        al = AlignmentBuilder(f"t{t['number']}", x0=x0, y0=t["y"]).straight(x1 - x0).build()
        build_track(bpy.context.scene.collection, tm, length=al.length, alignment=al, ds=5.0, ground=False, name=f"track_{t['number']}")


def add_train(nav, tr):
    """The example consist stopped at the platform (front at front_x heading +x), from its positioning file."""
    pos = json.loads((REPO / f"viewer/data/{tr['consist']}.positioning.json").read_text())
    ty = next(t["y"] for t in nav["tracks"] if t["number"] == tr["track_now"])
    cache = {}
    for v in pos["vehicles"]:
        if v["spec"] not in cache:
            objs = import_glb(REPO / f"exports/glb/{v['spec']}.lod1.glb")
            cache[v["spec"]] = [o for o in objs if o.parent is None]
            for o in objs:
                o.hide_render = True
        holder = bl.empty(f"veh{v['index']}")
        for top in cache[v["spec"]]:
            dup = _dup_tree(top, holder)
            dup.hide_render = False
        holder.location = (tr["front_x"] + tr.get("heading", 1) * v["centre_offset"], ty, 0.0)
        holder.rotation_euler = (0, 0, math.pi if v.get("reversed") else 0.0)


def _dup_tree(ob, parent):
    d = ob.copy()
    bpy.context.scene.collection.objects.link(d)
    d.parent = parent
    d.hide_render = False
    for c in ob.children:
        _dup_tree(c, d)
    return d


def render_station(a, sid):
    nav = json.loads((REPO / f"passengers/data/stations/{sid}.nav.json").read_text())
    out = REPO / "renders" / "station-surroundings" / sid
    out.mkdir(parents=True, exist_ok=True)
    sc = bl.reset_scene()
    tm = track_materials()
    if sid.startswith("gta."):
        if sid == "gta.brampton":
            from generators.infrastructure import station_brampton as sb
            sb.build(0)
            straight_tracks(nav, tm)
        else:
            from generators.infrastructure import station_generic as sg
            sg.build(sid, 0, track_mats=tm)
    else:
        straight_tracks(nav, tm, stub=sid.startswith("terminal."))
        if sid.startswith("terminal."):
            import_glb(REPO / "exports/glb/stations/terminal.generic-union-style.n6.glb")
        elif nav.get("station_model"):
            sm = nav["station_model"]
            objs = import_glb(REPO / sm["glb"].replace("{lod}", "0"))
            holder = bl.empty("station_model")
            for o in objs:
                if o.parent is None:
                    o.parent = holder
            holder.location = (sm["x"], sm["y"], 0.0)
            holder.rotation_euler = (0, 0, sm["yaw"])
            if sm["mirror"]:
                holder.scale = (1, -1, 1)
    import_glb(REPO / f"exports/glb/surroundings/{sid}.glb")
    add_ground(900.0)
    setup_world(sc, True)
    setup_render(sc, a.samples, a.scale)
    cam = camera(sc)
    # passengers from the simulation, a little after the first train's doors open
    sim = snapshot(nav)
    tmpl = person_templates()
    col = bl.collection("passengers")
    n = 0
    for ag in sim.agents:
        if ag["state"] in ("boarded", "exited"):
            continue
        key = ("person.generic-suitcase", ag["id"] % len(TOPS)) if ag["luggage"] else \
            (("person.generic-backpack" if ag["id"] % 3 == 0 else "person.generic"), ag["id"] % len(TOPS))
        yaw, phase = 0.0, None
        if ag["legs"]:
            L = ag["legs"][ag["leg"]]
            yaw = math.atan2(L[4] - L[1], L[3] - L[0])
            phase = (ag["id"] * 1.7 + sim.t * 5.0) % (2 * math.pi)
        elif ag["face"]:
            f = next((f for p in nav["platforms"] for f in p["faces"] if f["id"] == ag["face"] and p["id"] == ag["plat"]), None)
            yaw = (-math.pi / 2 if f["side"] > 0 else math.pi / 2) if f else 0.0
        h = 1.55 + 0.35 * ((ag["id"] * 7919) % 1000) / 1000
        place_person(col, tmpl, key, f"pax{ag['id']}", ag["x"], ag["y"], ag["z"], yaw, scale=h / 1.75, phase=phase)
        n += 1
    add_train(nav, sim.trains[0])
    st = next(d for d in nav["devices"] if d["kind"] == "staff_post")
    place_person(col, tmpl, ("person.staff", 0), "staff", st["x"] - 0.5, st["y"] + 0.4, 0.0, -math.pi / 2)
    nodes = {x["id"]: x for x in nav["nodes"]}
    c = nodes["concourse"]
    tr = sim.trains[0]
    P0 = next(p for p in nav["platforms"] if any(f["track"] == tr["track_now"] for f in p["faces"]))
    xd = sum(tr["doors"]) / len(tr["doors"]) if tr["doors"] else (P0["x0"] + P0["x1"]) / 2
    yp = (P0["y_lo"] + P0["y_hi"]) / 2
    xs = [p["x0"] for p in nav["platforms"]] + [p["x1"] for p in nav["platforms"]]
    xm, span = (min(xs) + max(xs)) / 2, max(xs) - min(xs)
    shots = {
        "01_aerial": dict(loc=(xm - span * 0.45, c["y"] + 110.0, 95.0), tgt=(xm, c["y"] - 10.0, 0.0), lens=30, res=(1920, 1080)),
        "02_plaza": dict(loc=(c["x"] + 14.0, nodes["entrance"]["y"] + 16.0, 3.0), tgt=(c["x"], c["y"], 1.5), lens=28, res=(1920, 1080)),
        "03_platform": dict(loc=(xd - 45.0, yp + 3.5, P0["z"] + 2.6), tgt=(xd, yp - 1.0, P0["z"] + 1.0), lens=30, res=(1920, 1080)),
    }
    if sid.startswith("terminal."):
        shots["01_aerial"] = dict(loc=(max(xs) + 120.0, c["y"] + 90.0, 80.0), tgt=(max(xs) - 40.0, c["y"], 0.0), lens=30, res=(1920, 1080))
        shots["02_plaza"] = dict(loc=(nodes["entrance"]["x"] + 10.0, c["y"] - 14.0, 3.0), tgt=(c["x"] - 10.0, c["y"], 1.5), lens=28, res=(1920, 1080))
    for k, s in shots.items():
        shoot(sc, cam, out, k, s)
    (out / "snapshot.json").write_text(json.dumps(dict(station=sid, t=sim.t, people_drawn=n, train=tr["id"], track=tr["track_now"],
                                                       note="Passenger positions from passengers/sim.py on the example scenario (assumed demand)."), indent=1))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--scale", type=float, default=0.6)
    ap.add_argument("--stations", nargs="*", default=["gta.bramalea", "terminal.generic-union-style", "corridor.FF"])
    ap.add_argument("--skip-assets", action="store_true")
    a = ap.parse_args(argv)
    if not a.skip_assets:
        render_people(a)
        render_equipment(a)
    for sid in a.stations:
        render_station(a, sid)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
