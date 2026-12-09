# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Station walking networks and information equipment (``railwayassets.station-nav/1.0.0``).

Every station in the repository with platform data is covered:

* the generic GTA stations (``specifications/stations/gta.*.json`` arrangement, through
  ``generators.infrastructure.station_generic.plan``; Brampton from its own spec),
* the generic terminal (``assets/stations/terminal.generic-union-style/layout.n6.json``),
* the corridor stations with platforms (``corridor/data/transitops/{SF,FF,OTT}.routes.json`` faces).

What is NOT in the source data and is therefore ASSUMED here (each item carries ``status``):

* where the street, entrance and concourse are (the street is taken on the +y / left side of the layout),
* how people get between platforms when the spec does not say (an at-grade crossing at the platform's west end),
* every information device: departure boards, platform displays, PA zones and speakers, signs, the staff post.

The real stations' access, equipment and staffing were not surveyed; nothing here describes them.

Frame (``local``): x along the tracks, y to the left (north on the straight models), z up, top of rail z = 0.
For the GTA and terminal models it is the station model's own frame (glTF (x, z, -y)). For corridor stations it is
the CP window frame (x = u, y = v); ``frame.ref_samples`` maps it to corridor world coordinates.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCHEMA = "railwayassets.station-nav/1.0.0"
OUT = REPO / "passengers" / "data" / "stations"

A = "assumed"
# Layout values used when the station data has none. All ASSUMED, none sourced.
LAYOUT = {
    "street_offset_m": dict(value=22.0, status=A, note="Entrance (street / parking edge) this far beyond the outermost platform's back edge."),
    "concourse_offset_m": dict(value=10.0, status=A, note="Concourse (waiting hall with board and staff post) this far beyond the outermost platform's back edge."),
    "crossing_gap_m": dict(value=4.0, status=A, note="At-grade crossing this far beyond the platform's west end, when no tunnel is in the data."),
    "tunnel_floor_z": dict(value=-3.2, status=A, note="Same placeholder as the Brampton spec (access.tunnel_floor_depth_below_rail)."),
    "elevator_offset_m": dict(value=4.2, status=A, note="Elevator this far east of the tunnel stairs, as in station_generic.build."),
    "long_platform_m": dict(value=250.0, status=A, note="Platforms longer than this with no access data get an ASSUMED underpass with "
                                                        "stairs and elevators at mid-length instead of an end crossing."),
    "side_platform_width_m": dict(value=4.0, status=A, note="Corridor side platforms only (their data has no width)."),
    "stair_run_per_rise": dict(value=1.75, status="estimated", note="Ottawa spec operations.stair_run_per_rise."),
    "board_range_m": dict(value=30.0, status=A, note="Distance at which a departure board or platform display can be read."),
    "pid_spacing_m": dict(value=60.0, status=A, note="Spacing of platform displays along a platform."),
    "speaker_spacing_m": dict(value=30.0, status=A, note="Spacing of PA speakers along a platform (visual; PA reach is by zone)."),
}


def _v(k):
    return LAYOUT[k]["value"]


# --------------------------------------------------------------------------- layouts (station-specific readers)

def _platform(pid, kind, x0, x1, faces, width=None, source=""):
    """faces: list of (face id, track number, track y, edge lateral (signed from the track), height, level)."""
    fs = []
    for fid, tr, ty, el, h, level in faces:
        fs.append(dict(id=fid, track=tr, edge_y=round(ty + el, 4), side=1 if el > 0 else -1, height=h, level=level))
    if kind == "island" and len(fs) == 2:
        ys = sorted(f["edge_y"] for f in fs)
        y_lo, y_hi = ys
    else:
        f = fs[0]
        w = width
        y_lo, y_hi = sorted((f["edge_y"], f["edge_y"] + f["side"] * w))
    z = max(f["height"] for f in fs)
    return dict(id=pid, kind=kind, x0=round(x0, 3), x1=round(x1, 3), y_lo=round(y_lo, 4), y_hi=round(y_hi, 4), z=z, faces=fs,
                source=source)


def layout_gta(station_id):
    """GTA generic station from its spec through station_generic.plan (imports bpy; run with .venv/bin/python)."""
    from generators.infrastructure.station_layout import load_station_spec, val
    spec = load_station_spec(station_id)
    if station_id == "gta.brampton":
        return layout_brampton(spec)
    import bpy  # noqa: F401  (bmesh, needed by the station_generic import, is only importable after bpy)
    from generators.infrastructure.station_generic import plan
    ys, pls = plan(spec)
    L = val(spec, "layout", "platform_length")
    h = val(spec, "platform", "height_atr")
    e = val(spec, "platform", "edge_offset_tangent")
    feats = {k: v.get("value") for k, v in spec.get("features", {}).items()}
    plats = []
    for k, p in enumerate(pls):
        if p["kind"] == "island":
            fs = [(f"T{p['north'] + 1}R", p["north"] + 1, ys[p["north"]], -e, h, "low"),
                  (f"T{p['south'] + 1}L", p["south"] + 1, ys[p["south"]], +e, h, "low")]
            plats.append(_platform(f"P{k}", "island", -L / 2, L / 2, fs, source="station_generic.plan"))
        else:
            t = p["south"] if p["north"] is None else p["north"]
            el = +e if p["north"] is None else -e
            fs = [(f"T{t + 1}{'L' if el > 0 else 'R'}", t + 1, ys[t], el, h, "low")]
            plats.append(_platform(f"P{k}", "side", -L / 2, L / 2, fs, width=p["y_n"] - p["y_s"], source="station_generic.plan"))
    access = []
    if feats.get("pedestrian_tunnel"):
        access.append(dict(kind="tunnel", x=0.0, elevators=bool(feats.get("elevators")), status="sourced feature, assumed position",
                           note="Spec feature pedestrian_tunnel (sourced); position at mid-platform as in station_generic.build (assumed)."))
    return dict(id=station_id, name=spec.get("name", station_id), frame_kind="model",
                tracks=[dict(number=i + 1, y=round(y, 4)) for i, y in enumerate(ys)], platforms=plats, access=access,
                source=f"specifications/stations/{station_id}.json")


def layout_brampton(spec):
    from generators.infrastructure.station_layout import val
    sp = val(spec, "layout", "tracks", "centre_spacing")
    L = val(spec, "platform", "length")
    h, e, w = val(spec, "platform", "height_atr"), val(spec, "platform", "edge_offset_tangent"), val(spec, "platform", "width")
    ys = [sp / 2, -sp / 2]
    plats = [_platform("north", "side", -L / 2, L / 2, [("T1L", 1, ys[0], +e, h, "low")], width=w, source="station_brampton.platforms"),
             _platform("south", "side", -L / 2, L / 2, [("T2R", 2, ys[1], -e, h, "low")], width=w, source="station_brampton.platforms")]
    pos = spec["layout"]["positions_along_platform"]
    fx = lambda f: -L / 2 + f * L
    access = [dict(kind="tunnel", x=round(fx(pos["west_tunnel"]["value"]), 3), elevators=False, status="estimated (station map)",
                   note="Brampton spec layout.positions_along_platform.west_tunnel."),
              dict(kind="tunnel", x=round(fx(pos["east_tunnel"]["value"]), 3), elevators=True, status="estimated (station map)",
                   note="Brampton spec: elevators at the east tunnel.")]
    return dict(id="gta.brampton", name=spec.get("name", "gta.brampton"), frame_kind="model",
                tracks=[dict(number=i + 1, y=y) for i, y in enumerate(ys)], platforms=plats, access=access,
                source="specifications/stations/gta.brampton.json")


def layout_terminal():
    d = json.loads((REPO / "assets/stations/terminal.generic-union-style/layout.n6.json").read_text())
    ty = {t["number"]: t["y"] for t in d["tracks"]}
    fmap = {f["id"]: f for f in d["faces"]}
    plats = []
    for p in d["platforms"]:
        fs = [fmap[i] for i in p["faces"]]
        faces = [(f["id"], f["track"], ty[f["track"]], f["edge_lateral"], f["height_above_rail"], "low") for f in fs]
        plats.append(_platform(p["id"], p["kind"], min(f["s0"] for f in fs), max(f["s1"] for f in fs), faces, width=p["width"],
                               source="layout.n6.json"))
    return dict(id="terminal.generic-union-style", name="Generic terminal (6 tracks)", frame_kind="model",
                tracks=[dict(number=n, y=y) for n, y in sorted(ty.items())], platforms=plats, access=[],
                concourse_at="east_end",
                source="assets/stations/terminal.generic-union-style/layout.n6.json")


def layout_corridor(cp_id, cor=None):
    from corridor import network as N
    cor = cor or N.build()
    cp = cor.cps[cp_id]
    d = json.loads((REPO / f"corridor/data/transitops/{cp_id}.routes.json").read_text())
    by_plat = {}
    for f in d["faces"]:
        by_plat.setdefault(f["platform"], []).append(f)
    plats = []
    for pid, fs in by_plat.items():
        kind = fs[0]["kind"]
        faces = [(f["id"], f["track"], cp.lateral[f["track"] - 1], f["edge_lateral"], f["height_above_rail"],
                  "standard" if f["level"] == "standard" else "low") for f in fs]
        plats.append(_platform(pid, kind, min(f["u0"] for f in fs), max(f["u1"] for f in fs), faces,
                               width=_v("side_platform_width_m"), source=f"corridor/data/transitops/{cp_id}.routes.json faces"))
    samples = []
    u = 0.0
    while u <= cp.length + 1e-9:
        x, y, hd = cor.to_world(cp, u, 0.0)
        samples.append([round(u, 2), round(x, 3), round(y, 3), round(hd, 6)])
        u += 5.0
    model = None
    if d.get("station"):
        from corridor import transitops as T
        st = d["station"]
        o = _world_to_window(samples, *T.model_to_world(st, 0.0, 0.0))
        ex = _world_to_window(samples, *T.model_to_world(st, 10.0, 0.0))
        ey = _world_to_window(samples, *T.model_to_world(st, 0.0, 10.0))
        yaw = math.atan2(ex[1] - o[1], ex[0] - o[0])
        # model +y maps to window +y (det > 0) or -y (mirrored)
        det = (ex[0] - o[0]) * (ey[1] - o[1]) - (ex[1] - o[1]) * (ey[0] - o[0])
        model = dict(glb=st["glb"], x=round(o[0], 3), y=round(o[1], 3), yaw=round(yaw, 6), mirror=det < 0,
                     note="Station GLB placement in this frame, from corridor/transitops.py model_to_world (window drawn straight; "
                          "the model's own fit on curves is in the routes file, station.fit).")
    return dict(id=f"corridor.{cp_id}", name=d.get("name", cp_id), frame_kind="cp_window", cp=cp_id, station_model=model,
                tracks=[dict(number=i + 1, y=round(v, 4)) for i, v in enumerate(cp.lateral)], platforms=plats, access=[],
                ref_samples=samples, source=f"corridor/data/transitops/{cp_id}.routes.json")


def _world_to_window(samples, X, Y):
    """World point -> (u, v) of the CP window, by the nearest sample segment of the reference line."""
    best = None
    for a, b in zip(samples, samples[1:]):
        dx, dy = b[1] - a[1], b[2] - a[2]
        L2 = dx * dx + dy * dy
        f = max(0.0, min(1.0, ((X - a[1]) * dx + (Y - a[2]) * dy) / L2))
        px, py = a[1] + f * dx, a[2] + f * dy
        d = math.hypot(X - px, Y - py)
        if best is None or d < best[0]:
            h = a[3] + (b[3] - a[3]) * f
            v = -(X - px) * math.sin(h) + (Y - py) * math.cos(h)
            best = (d, a[0] + f * (b[0] - a[0]), v)
    return best[1], best[2]


# --------------------------------------------------------------------------- the walking network

def build_nav(lay: dict) -> dict:
    """Nodes, edges, platform access points and information devices for one layout."""
    nodes, edges = {}, []
    plats = lay["platforms"]
    rpr = _v("stair_run_per_rise")
    y_top = max(p["y_hi"] for p in plats)
    x_lo, x_hi = min(p["x0"] for p in plats), max(p["x1"] for p in plats)

    def node(nid, x, y, z, kind, status=A):
        nodes[nid] = dict(id=nid, x=round(x, 3), y=round(y, 3), z=round(z, 3), kind=kind, status=status)

    def edge(a, b, kind, accessible, status=A, ride_s=None):
        pa, pb = nodes[a], nodes[b]
        dx, dy, dz = pb["x"] - pa["x"], pb["y"] - pa["y"], pb["z"] - pa["z"]
        if kind == "stairs":
            run = max(math.sqrt(dx * dx + dy * dy), abs(dz) * rpr)   # stairs drawn in plan, or vertical in the graph
            length = math.sqrt(run * run + dz * dz)
        else:
            length = math.sqrt(dx * dx + dy * dy + dz * dz)
        e = dict(a=a, b=b, kind=kind, length=round(length, 3), accessible=accessible, status=status)
        if kind == "elevator":
            e["rise"] = round(abs(dz), 3)
        edges.append(e)

    if not lay["access"] and not lay.get("concourse_at") and max(p["x1"] - p["x0"] for p in plats) > _v("long_platform_m"):
        lay = dict(lay, access=[dict(kind="tunnel", x=round(0.5 * (x_lo + x_hi), 3), elevators=True, status=A,
                                     note="ASSUMED underpass: long platforms and no access data in the source.")])
    tunnels = [a for a in lay["access"] if a["kind"] == "tunnel"]
    x_main = tunnels[0]["x"] if tunnels else 0.5 * (x_lo + x_hi)
    x_main = min(max(x_main, x_lo), x_hi)
    stub = lay.get("concourse_at") == "east_end"     # terminal: concourse across the buffer-stop end (ASSUMED)
    if stub:
        y_mid = 0.5 * (y_top + min(p["y_lo"] for p in plats))
        node("entrance", x_hi + _v("street_offset_m"), y_mid, 0.0, "entrance")
        node("concourse", x_hi + _v("concourse_offset_m"), y_mid, 0.0, "concourse")
    else:
        node("entrance", x_main, y_top + _v("street_offset_m"), 0.0, "entrance")
        node("concourse", x_main, y_top + _v("concourse_offset_m"), 0.0, "concourse")
    edge("entrance", "concourse", "walk", True)
    access_pts = {p["id"]: [] for p in plats}
    top = max(plats, key=lambda p: p["y_hi"])

    def plat_node(p, x, tag):
        nid = f"{p['id']}.{tag}"
        node(nid, x, 0.5 * (p["y_lo"] + p["y_hi"]), p["z"], "platform_access")
        access_pts[p["id"]].append(nid)
        return nid

    if not stub:
        # the outermost (street-side) platform: level path from the concourse to its back edge (ASSUMED)
        n_top = plat_node(top, x_main, "street")
        node(f"{top['id']}.back", x_main, top["y_hi"], top["z"], "platform_back")
        edge("concourse", f"{top['id']}.back", "ramp" if top["z"] > 0.3 else "walk", True)
        edge(f"{top['id']}.back", n_top, "walk", True)

    if stub:
        for p in plats:
            ym = 0.5 * (p["y_lo"] + p["y_hi"])
            end = f"{p['id']}.east"
            node(end, p["x1"], ym, p["z"], "platform_end")
            edge("concourse", end, "ramp" if p["z"] > 0.3 else "walk", True)
            head = plat_node(p, p["x1"] - 2.0, "east")
            edge(end, head, "walk", True)
    elif tunnels:
        fz = _v("tunnel_floor_z")
        for k, t in enumerate(tunnels):
            tx = t["x"]
            st = t.get("status", A)
            # tunnel spine from the street side to the far side, one node under each platform
            node(f"tun{k}.street", tx, y_top + 3.0, fz, "tunnel", st)
            node(f"tun{k}.street_top", tx, y_top + 3.0 + abs(fz) * rpr, 0.0, "stair_head", st)
            edge("concourse", f"tun{k}.street_top", "walk", True)
            edge(f"tun{k}.street_top", f"tun{k}.street", "stairs", False)
            if t.get("elevators"):
                node(f"tun{k}.street_lift_top", tx + _v("elevator_offset_m"), y_top + 3.0, 0.0, "elevator", st)
                node(f"tun{k}.street_lift", tx + _v("elevator_offset_m"), y_top + 3.0, fz, "elevator", st)
                edge("concourse", f"tun{k}.street_lift_top", "walk", True)
                edge(f"tun{k}.street_lift_top", f"tun{k}.street_lift", "elevator", True)
                edge(f"tun{k}.street_lift", f"tun{k}.street", "walk", True)
            prev = f"tun{k}.street"
            for p in sorted(plats, key=lambda q: -q["y_hi"]):
                ym = 0.5 * (p["y_lo"] + p["y_hi"])
                tn = f"tun{k}.{p['id']}"
                node(tn, tx, ym, fz, "tunnel", st)
                edge(prev, tn, "walk", True)
                prev = tn
                head = plat_node(p, tx, f"tun{k}")
                edge(tn, head, "stairs", False)
                if t.get("elevators"):
                    lt, lb = f"tun{k}.{p['id']}.lift_top", f"tun{k}.{p['id']}.lift"
                    node(lt, tx + _v("elevator_offset_m"), ym, p["z"], "elevator", st)
                    node(lb, tx + _v("elevator_offset_m"), ym, fz, "elevator", st)
                    edge(tn, lb, "walk", True)
                    edge(lb, lt, "elevator", True)
                    edge(lt, head, "walk", True)
    else:
        # ASSUMED at-grade crossing past the west end of the platforms (no access data in the source)
        cx = x_lo - _v("crossing_gap_m")
        node("crossing.street", cx, y_top + 1.0, 0.0, "crossing")
        edge("concourse", "crossing.street", "walk", True)
        prev = "crossing.street"
        for p in sorted(plats, key=lambda q: -q["y_hi"]):
            ym = 0.5 * (p["y_lo"] + p["y_hi"])
            cn = f"crossing.{p['id']}"
            node(cn, cx, ym, 0.0, "crossing")
            edge(prev, cn, "walk", True)
            prev = cn
            end = f"{p['id']}.west"
            node(end, p["x0"], ym, p["z"], "platform_end")
            edge(cn, end, "ramp" if p["z"] > 0.3 else "walk", True)
            head = plat_node(p, p["x0"] + 2.0, "west")
            edge(end, head, "walk", True)

    devices = _devices(lay, nodes, access_pts, x_main, y_top)
    return dict(nodes=list(nodes.values()), edges=edges, access=access_pts, devices=devices, access_features=lay["access"])


def _devices(lay, nodes, access_pts, x_main, y_top):
    """Information equipment. Every item is ASSUMED: the stations' real equipment was not surveyed."""
    dev = []
    c = nodes["concourse"]
    dev.append(dict(id="board.concourse", kind="departure_board", x=c["x"] - 3.0, y=c["y"] + 2.0, z=2.4, range=_v("board_range_m"),
                    shows="all departures with track once announced", status=A))
    dev.append(dict(id="staff.concourse", kind="staff_post", x=c["x"] + 3.0, y=c["y"] + 1.0, z=0.0, staffed=True,
                    shows="answers: which track, accessible route", status=A))
    dev.append(dict(id="pa.concourse", kind="pa_zone", zone=dict(shape="circle", x=c["x"], y=c["y"], r=25.0), status=A))
    dev.append(dict(id="sign.concourse", kind="wayfinding_sign", x=c["x"], y=c["y"] - 3.0, z=2.6,
                    shows="to platforms (track numbers)", status=A))
    for p in lay["platforms"]:
        ym = 0.5 * (p["y_lo"] + p["y_hi"])
        tracks = [f["track"] for f in p["faces"]]
        dev.append(dict(id=f"pa.{p['id']}", kind="pa_zone", platform=p["id"],
                        zone=dict(shape="rect", x0=p["x0"], x1=p["x1"], y0=p["y_lo"], y1=p["y_hi"]), status=A))
        n = max(1, int((p["x1"] - p["x0"]) // _v("speaker_spacing_m")))
        for i in range(n):
            x = p["x0"] + (i + 0.5) * (p["x1"] - p["x0"]) / n
            dev.append(dict(id=f"spk.{p['id']}.{i}", kind="pa_speaker", platform=p["id"], x=round(x, 2), y=round(ym, 3), z=round(p["z"] + 3.2, 3), status=A))
        xs = sorted({nodes[a]["x"] for a in access_pts[p["id"]]})
        m = max(1, int((p["x1"] - p["x0"]) // _v("pid_spacing_m")))
        xs += [p["x0"] + (i + 0.5) * (p["x1"] - p["x0"]) / m for i in range(m)]
        seen = []
        for x in xs:
            if all(abs(x - s) > 15.0 for s in seen):
                seen.append(x)
        for i, x in enumerate(seen):
            dev.append(dict(id=f"pid.{p['id']}.{i}", kind="platform_display", platform=p["id"], tracks=tracks, x=round(x, 2), y=round(ym, 3),
                            z=round(p["z"] + 2.6, 3), range=_v("board_range_m"), shows="next departure on this platform's tracks", status=A))
        for a in access_pts[p["id"]]:
            dev.append(dict(id=f"sign.{a}", kind="wayfinding_sign", platform=p["id"], x=nodes[a]["x"], y=nodes[a]["y"], z=round(p["z"] + 2.6, 3),
                            shows=f"platform {p['id']}, tracks {tracks}", status=A))
    return dev


def export_station(lay: dict) -> dict:
    nav = build_nav(lay)
    out = dict(schema=SCHEMA, id=lay["id"], name=lay["name"], status="GENERATED", source=lay["source"],
               not_real="Walking routes, entrance, concourse and every information device are generic and ASSUMED unless an item says "
                        "otherwise. They do not describe the real station.",
               frame=dict(kind=lay["frame_kind"],
                          text="x along the tracks, y left (+y north on straight models), z up, top of rail z = 0" +
                               ("; station model frame, glTF (x, z, -y)" if lay["frame_kind"] == "model" else
                                "; CP window frame (x = u, y = v). World: (X, Y) = P(u) + v (-sin h, cos h) with P(u), h from ref_samples [u, X, Y, h]")),
               layout_values=LAYOUT, tracks=lay["tracks"], platforms=lay["platforms"], **nav)
    if lay.get("ref_samples"):
        out["frame"]["ref_samples"] = lay["ref_samples"]
        out["frame"]["cp"] = lay["cp"]
        out["station_model"] = lay.get("station_model")
    return out


# Every GTA station spec is covered unless listed in NOT_COVERED (integration 2026-12-09: the hard-coded list of 16
# missed the 46 stations merged from claude/stations-gta).
GTA = sorted(p.stem for p in (REPO / "specifications" / "stations").glob("gta.*.json") if p.stem != "gta.toronto-union")
CORRIDOR = ["SF", "FF", "OTT"]
NOT_COVERED = {
    "gta.toronto-union": "Schematic model only: no platform faces in the data. The generic terminal (terminal.generic-union-style) is covered.",
    "corridor.BRK": "No station model; its island P2 conflicts with the track spacing (docs/TRANSITOPS_INTERFACE.md §8).",
    "platform.generic-side": "A single platform asset without a station around it.",
}


def all_layouts():
    from corridor import network as N
    cor = N.build()
    out = [layout_gta(s) for s in GTA] + [layout_terminal()] + [layout_corridor(c, cor) for c in CORRIDOR]
    return out


def export(out_dir: Path = OUT) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for lay in all_layouts():
        nav = export_station(lay)
        name = f"{nav['id']}.nav.json"
        (out_dir / name).write_text(json.dumps(nav, separators=(",", ":")))
        index.append(dict(id=nav["id"], file=f"passengers/data/stations/{name}", platforms=len(nav["platforms"]),
                          tracks=len(nav["tracks"]), devices=len(nav["devices"]),
                          access=("assumed underpass" if nav["access_features"] and nav["access_features"][0]["status"] == A else "tunnel")
                          if nav["access_features"] else ("assumed concourse at the buffer-stop end" if lay.get("concourse_at")
                                                                          else "assumed at-grade crossing")))
    idx = dict(schema="railwayassets.station-nav-index/1.0.0", stations=index, not_covered=NOT_COVERED)
    (out_dir / "index.json").write_text(json.dumps(idx, indent=1))
    return idx
