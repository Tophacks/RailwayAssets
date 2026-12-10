# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Corridor data for TransitOps (docs/TRANSITOPS_INTERFACE.md section 8): per-track geometry, routes, platform faces
and station placement at every multi-track control point, and block-signal placements.

Everything here is derived from ``corridor.network.build()``, the same network that wrote
``corridor_demo/data/geometry.json``; edge ids are the same. Nothing is new infrastructure data: track layouts at the
control points are ASSUMED (see the ``status`` of each CP), station models are generic, and none of it describes
actual VIA Rail operations or infrastructure.

Frames: world x east, y north (m), the geometry.json local tangent plane; top of rail z = 0 everywhere (no
elevation). Track chainage starts at each track's west end (lowest window u) and increases with u.
"""
from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

from geometry.alignment import Alignment, _PiecewiseLinear
from geometry.clearance import lateral_offset

from . import network as N

ROUTES_SCHEMA = "railwayassets.track-routes/1.0.0"
SIGNALS_SCHEMA = "railwayassets.block-signals/1.0.0"
REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "corridor" / "data" / "transitops"
GEOMETRY_JSON = "corridor_demo/data/geometry.json"
FRAME = ("world x east, y north (m): the local tangent plane of corridor_demo/data/geometry.json (origin_lonlat there); "
         "top of rail z = 0 (no elevation modelled); heading CCW from +x. Elements in the viewer/data/tracks.json format "
         "(viewer/js/track.js Track). glTF: (x, z, -y).")
NOT_REAL = ("Illustrative model built on NRWN centre-lines with ASSUMED control-point layouts. It is not VIA Rail's (or "
            "any railway's) actual track layout, signalling or operations.")
STATION_ASSETS = {
    "SF": "via-rail.smiths-falls-station-generic",
    "FF": "via-rail.fallowfield-station-generic",
    "OTT": "via-rail.ottawa-station-generic-rev2",
}


# --------------------------------------------------------------------------- helpers
def _el(e, off: float) -> dict:
    return dict(kind=e.kind, s0=off, length=e.length, k0=e.k0, k1=e.k1, x0=e.x0, y0=e.y0, h0=e.h0)


def alignment_elements(al: Alignment, off: float = 0.0) -> list[dict]:
    base = al.elements[0].s0
    return [_el(e, off + e.s0 - base) for e in al.elements]


def alignment_from_elements(els: list[dict], name: str) -> Alignment:
    from geometry.alignment import HorizontalElement
    hs = [HorizontalElement(e["kind"], e["length"], e["k0"], e["k1"], e["s0"], e["x0"], e["y0"], e["h0"]) for e in els]
    L = els[-1]["s0"] + els[-1]["length"]
    z = _PiecewiseLinear([0.0, L], [0.0, 0.0])
    return Alignment(hs, z, z, [(0.0, math.inf)], 0.0, name, {})


def multi_track_cps(cor) -> list[str]:
    return [c for c in cor.order if len(cor.cps[c].lateral) > 1]


def _role(cp, i: int) -> str:
    if cp.id == "OTT":
        return "approach + yard" if i == cp.approach else ("yard" if i in cp.yard else "platform")
    served = {t for p in cp.platforms for t in p.serves}
    base = "main" if i == cp.approach else ("passing" if cp.kind in ("loop", "station") else "siding")
    return base + (" + platform" if i in served else "")


# --------------------------------------------------------------------------- tracks
def track_def(cor, cp, i: int) -> dict:
    """One CP track as a single track.js alignment: its pieces (network edges) in order of increasing u."""
    els, edges, off = [], [], 0.0
    gaps = []
    prev_end = None
    for u0, u1, eid in cp.track_edges[i]:
        al = cor.net.edges[eid].alignment
        if prev_end is not None:
            p = al.at(0.0)
            gaps.append(math.hypot(p.x - prev_end[0], p.y - prev_end[1]))
        els += alignment_elements(al, off)
        edges.append(dict(edge=eid, s0=off, s1=off + al.length, u0=u0, u1=u1))
        off += al.length
        q = al.at(al.length)
        prev_end = (q.x, q.y)
    steps = element_gaps(els)
    return dict(id=f"{cp.id}.T{i}", number=i, name=f"{cp.name}: track {i}", role=_role(cp, i),
                lateral_offset=cp.lateral[i - 1], u_range=[cp.track_edges[i][0][0], cp.track_edges[i][-1][1]],
                length=off, closed=False, elements=els, edges=edges, max_joint_gap_m=max(gaps, default=0.0),
                max_element_gap_m=max([g for _, g in steps], default=0.0),
                element_gaps=[[a, g] for a, g in steps if g > 0.05])


def element_gaps(els: list[dict]) -> list[tuple[float, float]]:
    """(chainage, position step) between consecutive elements. Steps come from the corridor network: tracks offset from
    the fitted NRWN line inherit its small heading kinks (quality.max_heading_jump_deg) as steps of ~ offset x kink."""
    from geometry.alignment import HorizontalElement
    out = []
    for a, b in zip(els[:-1], els[1:]):
        ea = HorizontalElement(a["kind"], a["length"], a["k0"], a["k1"], a["s0"], a["x0"], a["y0"], a["h0"])
        x, y = ea.position(a["length"])
        out.append((b["s0"], math.hypot(x - b["x0"], y - b["y0"])))
    return out


def _track_s(tracks: dict, cor, cp, i: int, u: float) -> float:
    """Chainage on track i abreast of window coordinate u (projection of the track's own point at u)."""
    t = tracks[i]
    al = t["_al"]
    x, y, _ = cor.to_world(cp, u, cp.lateral[i - 1])
    guess = u - t["u_range"][0]
    return lateral_offset(al, (x, y), guess)[1]


# --------------------------------------------------------------------------- routes
def _cp_paths(net, cp_id: str, start: tuple, goal: str, max_edges: int = 40) -> list[list[tuple]]:
    """All simple paths from ``start`` to ``goal`` that stay on this CP's edges (switch topology obeyed)."""
    from geometry.network import END, START
    out = []

    def walk(cur, path):
        arrive = (cur[0], END if cur[1] > 0 else START)
        node = net._end_of(arrive)
        if node in net.switches:
            sw = net.switches[node]
            opts = [sw.normal, sw.reverse] if arrive == sw.toe else ([sw.toe] if arrive in (sw.normal, sw.reverse) else [])
        else:
            opts = [o for o, _ in net.next_ends(arrive)]
        for o in opts:
            if not o[0].startswith(cp_id + ".") or o[0] in {p[0] for p in path}:
                continue
            nxt = (o[0], +1 if o[1] == START else -1)
            if nxt[0] == goal:
                out.append(path + [nxt])
            elif len(path) < max_edges:
                walk(nxt, path + [nxt])
    if start[0] == goal:
        return [[start]]
    walk(start, [start])
    return out


def routes_for(cor, cp, tracks: dict, faces: list[dict]) -> list[dict]:
    net = cor.net
    sides = []
    if any(b == cp.id for _, b, _ in cor.sections.values()):
        sides.append(("west", +1))
    if any(a == cp.id for a, _, _ in cor.sections.values()):
        sides.append(("east", -1))
    appr = cp.track_edges[cp.approach]
    out = []
    for side, d in sides:
        section = next(k for k, (a, b, _) in cor.sections.items() if (b == cp.id if d > 0 else a == cp.id))
        start = (appr[0][2], +1) if d > 0 else (appr[-1][2], -1)
        for i in sorted(tracks):
            pieces = cp.track_edges[i]
            goal = pieces[-1][2] if d > 0 else pieces[0][2]
            paths = _cp_paths(net, cp.id, start, goal)
            if not paths:
                continue
            # fewest diverging moves first (a curved window can make a crossover detour a little shorter), then length
            path = min(paths, key=lambda p: (sum("diag" in e for e, _ in p), sum(net.edges[e].alignment.length for e, _ in p)))
            pos = net.required_positions(path)
            r = net.route_from(path, f"{cp.id} {side} to T{i}")
            al = r.to_alignment()
            # where the route enters track i for good: the first step after which every step is a piece of track i
            ids = {e for _, _, e in pieces}
            k = len(path)
            while k > 0 and path[k - 1][0] in ids:
                k -= 1
            route_s = r.offsets[k]
            tdef = tracks[i]
            ent = next(e for e in tdef["edges"] if e["edge"] == path[k][0])
            track_s = ent["s0"] if d > 0 else ent["s1"]
            rfaces = []
            for f in faces:
                if f["track"] != i:
                    continue
                a = route_s + d * (f["s0"] - track_s)
                b = route_s + d * (f["s1"] - track_s)
                side_r = f["side"] if d > 0 else {"L": "R", "R": "L"}[f["side"]]
                rfaces.append(dict(f, s0=min(a, b), s1=max(a, b), side=side_r, edge_lateral=(1 if side_r == "L" else -1) * f["edge_offset"]))
            lims, v_div = [], _diverging()["limit_m_s"]
            for st, a, b in zip(r.steps, r.offsets[:-1], r.offsets[1:]):
                v = v_div if "diag" in st.edge.id else None
                if not lims or lims[-1][1] != v:
                    lims.append([a, v])
            sw_ids = sorted({n for n in pos})
            out.append(dict(
                id=f"{cp.id}.{side[0].upper()}{i}", to_track=f"{cp.id}.T{i}", name=f"{cp.name}: main line from the {side} to track {i}",
                from_section=section, entry=side, direction_in_window=d,
                edges=r.edge_ids, switch_positions={n: pos[n] for n in sw_ids}, length=al.length, closed=False,
                platform_track_chainage_offset=(route_s - track_s) if d > 0 else None,
                track_chainage=dict(route_s=route_s, track_s=track_s, direction=d,
                                    rule="s_track = track_s + direction * (s_route - route_s), for s_route >= route_s"),
                elements=alignment_elements(al), speed_limits=lims,
                joint_gaps=[[a, g, h] for a, g, h in r.joint_gaps()], faces=rfaces))
    return out


def _diverging() -> dict:
    from .engine import PARAMS
    d = PARAMS["diverging_kmh"]
    return dict(limit_km_h=d["value"], limit_m_s=d["value"] / 3.6, status=d["status"],
                basis="corridor.engine PARAMS['diverging_kmh'] (the value the corridor runs use): " + d.get("note", ""),
                applies_to="crossover (diag) edges only; main-line and track speeds are in corridor/data/section_speeds.json")


def _turnout_bounds(ids) -> dict:
    from generators.infrastructure.throat import diverging_speed
    from geometry.turnouts import TurnoutSpec
    return {t: diverging_speed(TurnoutSpec.load(t)) for t in ids}


# --------------------------------------------------------------------------- platform faces
def _spec_values(cp_id: str) -> dict:
    """Platform heights / edge offset with their status labels, from the station specs."""
    if cp_id == "OTT":
        s = json.loads((REPO / "specifications/stations/via-rail.ottawa-station-generic-rev2.json").read_text())["groups"]["platforms"]
        return dict(standard=(s["standard_level_top_height"]["value"], s["standard_level_top_height"]["status"]),
                    low=(s["low_level_top_height"]["value"], s["low_level_top_height"]["status"]),
                    edge=(s["edge_offset_from_track_centre"]["value"], s["edge_offset_from_track_centre"]["status"]),
                    strip=(0.6, "assumed"), spec="specifications/stations/via-rail.ottawa-station-generic-rev2.json")
    sid = STATION_ASSETS.get(cp_id, "via-rail.smiths-falls-station-generic")
    s = json.loads((REPO / f"specifications/stations/{sid}.json").read_text())["platform"]
    h = (s["height_atr"]["value"], s["height_atr"]["status"] if cp_id in STATION_ASSETS else "assumed")
    return dict(standard=h, low=h, edge=(s["edge_offset_tangent"]["value"], s["edge_offset_tangent"]["status"] if cp_id in STATION_ASSETS else "assumed"),
                strip=(s["edge_strip_width"]["value"], s["edge_strip_width"]["status"]),
                spec=f"specifications/stations/{sid}.json" + ("" if cp_id in STATION_ASSETS else " (borrowed: no Brockville spec)"))


def faces_for(cor, cp, geom_cp: dict, tracks: dict) -> list[dict]:
    if not cp.platforms:
        return []
    sv = _spec_values(cp.id)
    rects = geom_cp.get("platform_rects") or []
    faces = []
    for k, p in enumerate(cp.platforms):
        rect = rects[k] if k < len(rects) and rects[k]["kind"] == p.kind else None
        for tr in p.serves:
            lat = cp.lateral[tr - 1]
            notes = []
            if rect is not None:
                if rect["v0"] >= lat - 1e-6:
                    side, edge = "L", rect["v0"] - lat
                elif rect["v1"] <= lat + 1e-6:
                    side, edge = "R", lat - rect["v1"]
                else:
                    raise ValueError(f"{cp.id} {p.id}: track {tr} inside the platform rectangle")
                side_status, edge_status = "assumed", sv["edge"][1]
            else:
                # no platform in the station model / no model: put it on the free side of the track (ASSUMED)
                others = [l for j, l in enumerate(cp.lateral, start=1) if j != tr]
                if p.kind == "island":
                    tracks_ = sorted(p.serves, key=lambda t: cp.lateral[t - 1])
                    side = "L" if tr == tracks_[0] else "R"
                    gap = abs(cp.lateral[tracks_[1] - 1] - cp.lateral[tracks_[0] - 1])
                    if gap < 2 * sv["edge"][0] + 2.0:
                        notes.append(f"GEOMETRY CONFLICT: island between tracks {gap:.2f} m apart (centres) leaves "
                                     f"{gap - 2 * sv['edge'][0]:.2f} m of deck; the CP track spacing and this platform are both ASSUMED")
                else:
                    side = "R" if all(o > lat for o in others) else "L"
                edge = sv["edge"][0]
                side_status, edge_status = "assumed", "assumed"
                notes.append("not drawn in any station model; side chosen as the free side of the track (ASSUMED)")
            h, h_status = sv["standard"] if p.level == "standard" else sv["low"]
            s0 = _track_s(tracks, cor, cp, tr, p.u0)
            s1 = _track_s(tracks, cor, cp, tr, p.u1)
            faces.append(dict(
                id=f"T{tr}{side}", platform=p.id, kind=p.kind, track=tr, track_id=f"{cp.id}.T{tr}", side=side,
                s0=min(s0, s1), s1=max(s0, s1), u0=p.u0, u1=p.u1, height_above_rail=h, edge_offset=edge,
                edge_lateral=(1 if side == "L" else -1) * edge, edge_strip_width=sv["strip"][0], level=p.level,
                evidence=dict(height_above_rail=h_status, edge_offset=edge_status, side=side_status,
                              s_range="assumed (platform position in the CP window)", level="assumed" if cp.id != "OTT" else
                              "sourced (one standard-level side platform, three low-level islands); assignment to tracks illustrative",
                              spec=sv["spec"]),
                notes=notes))
    return faces


# --------------------------------------------------------------------------- station placement
def station_placement(cor, cp, geom_cp: dict) -> dict | None:
    st = geom_cp.get("station")
    if not st:
        return None
    ox, oy = geom_cp["origin"]
    h = geom_cp["heading"]
    c, s = math.cos(h), math.sin(h)
    m = -1.0 if st["mirror"] else 1.0
    tx = ox + st["u"] * c - st["v"] * s
    tz = -(oy + st["u"] * s + st["v"] * c)
    # column-major 4x4: glTF model (X, Y, Z) -> glTF world, see docs/TRANSITOPS_INTERFACE.md section 8.2
    mat = [c, 0.0, -s, 0.0, 0.0, 1.0, 0.0, 0.0, m * s, 0.0, m * c, 0.0, tx, 0.0, tz, 1.0]
    meta = json.loads((REPO / f"assets/stations/{st['asset']}/metadata.json").read_text())
    return dict(asset=st["asset"], glb=st["glb"], u=st["u"], v=st["v"], mirror=st["mirror"],
                cp_origin=[ox, oy], cp_heading=h, frame_u0=geom_cp.get("frame_u0", 0.0),
                model_origin_world=[tx, -tz], model_yaw=h,
                gltf_matrix=mat, status=meta["status"], model_frame=meta["coordinate_system"]["origin"],
                rule=("Blender model point (x, y, z) -> cp frame u = station.u + x, v = station.v + y * (-1 if mirror else 1); "
                      "world = cp_origin + u (cos h, sin h) + v (-sin h, cos h); z unchanged (top of rail = 0)."))


MODEL_TRACKS = {"SF": [1], "FF": [1, 2], "OTT": [1, 2, 3, 4, 5]}     # tracks drawn in each station GLB


def _model_half_length(cp_id: str) -> float:
    if cp_id == "OTT":
        g = json.loads((REPO / "specifications/stations/via-rail.ottawa-station-generic-rev2.json").read_text())["groups"]
        return g["platforms"]["modelled_length"]["value"] / 2
    sp = json.loads((REPO / f"specifications/stations/{STATION_ASSETS[cp_id]}.json").read_text())
    return sp["layout"]["platform_length"]["value"] / 2


def station_fit(cp_id: str, pl: dict, tracks: dict, step: float = 25.0) -> dict:
    """How far each track drawn in the (straight) station GLB lies from the exported (possibly curved) track:
    lateral offset of the model's track centreline, + = model left of the track, along the platform length."""
    half = _model_half_length(cp_id)
    n = math.ceil(2 * half / step - 1e-9)
    xs = [round(-half + 2 * half * k / n, 6) for k in range(n + 1)]
    out = {}
    for tr in MODEL_TRACKS[cp_id]:
        t = tracks[tr]
        al = t["_al"]
        lat = t["lateral_offset"]
        y_m = (pl["v"] - lat) if pl["mirror"] else (lat - pl["v"])
        mis = []
        for x in xs:
            wx, wy = model_to_world(pl, x, y_m)
            g = min(range(0, int(al.length) + 1, 5), key=lambda q: (al.at(q).x - wx) ** 2 + (al.at(q).y - wy) ** 2)
            mis.append(round(lateral_offset(al, (wx, wy), float(g))[0], 4))
        out[f"T{tr}"] = dict(model_y=round(y_m, 4), misfit=mis, max_abs=max(abs(m) for m in mis))
    return dict(x_model=xs, tracks=out,
                note=("The station GLB is straight; the exported tracks follow the fitted (curved) line. Platform faces in "
                      "this file are track-relative, so doors stand correctly against the faces; the GLB deck is off the "
                      "track by 'misfit' metres. Not a property of the real station."))


def _misfit_profile(cp_id: str, pl: dict, tracks: dict, du: float, dv: float, dyaw: float, xs: list[float]) -> list[float]:
    """Lateral misfit (m) of every model track at model x positions for the placement shifted by (du, dv) in the cp
    frame and rotated by dyaw about the model origin. Same sign convention as station_fit."""
    out = []
    q = dict(pl, u=pl["u"] + du, v=pl["v"] + dv, cp_heading=pl["cp_heading"] + dyaw)
    for tr in MODEL_TRACKS[cp_id]:
        t = tracks[tr]
        al, lat = t["_al"], t["lateral_offset"]
        y_m = (pl["v"] - lat) if pl["mirror"] else (lat - pl["v"])
        for x in xs:
            wx, wy = model_to_world(q, x, y_m)
            g = min(range(0, int(al.length) + 1, 5), key=lambda s: (al.at(s).x - wx) ** 2 + (al.at(s).y - wy) ** 2)
            out.append(lateral_offset(al, (wx, wy), float(g))[0])
    return out


def station_best_fit(cp_id: str, pl: dict, tracks: dict, step: float = 25.0) -> dict:
    """Additional rigid placement of the same (straight) station GLB that minimises the largest |misfit| over all model
    tracks (minimax, Nelder-Mead on du, dv, dyaw). The default placement (gltf_matrix) is unchanged for backward
    compatibility. A rigid placement cannot follow a curve: the residual is reported, not hidden. Integration 2026-12-09."""
    from scipy.optimize import minimize
    half = _model_half_length(cp_id)
    n = math.ceil(2 * half / step - 1e-9)
    xs = [round(-half + 2 * half * k / n, 6) for k in range(n + 1)]
    before = max(abs(m) for m in _misfit_profile(cp_id, pl, tracks, 0.0, 0.0, 0.0, xs))
    f = lambda p: max(abs(m) for m in _misfit_profile(cp_id, pl, tracks, p[0], p[1], p[2] / 1000.0, xs))   # yaw in mrad
    r = minimize(f, [0.0, 0.0, 0.0], method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-5, maxiter=600))
    du, dv, dyaw = float(r.x[0]), float(r.x[1]), float(r.x[2]) / 1000.0
    after = f(r.x)
    if after >= before:                                   # never publish a worse placement
        du = dv = dyaw = 0.0
        after = before
    q = dict(pl, u=pl["u"] + du, v=pl["v"] + dv, cp_heading=pl["cp_heading"] + dyaw)
    h, c, s = q["cp_heading"], math.cos(q["cp_heading"]), math.sin(q["cp_heading"])
    ox, oy = q["cp_origin"]
    tx = ox + q["u"] * c - q["v"] * s
    tz = -(oy + q["u"] * s + q["v"] * c)
    m = -1.0 if q["mirror"] else 1.0
    prof = _misfit_profile(cp_id, pl, tracks, du, dv, dyaw, xs)
    k = len(xs)
    return dict(
        du=round(du, 4), dv=round(dv, 4), dyaw_rad=round(dyaw, 7), model_origin_world=[round(tx, 4), round(-tz, 4)],
        model_yaw=round(h, 7), gltf_matrix=[c, 0.0, -s, 0.0, 0.0, 1.0, 0.0, 0.0, m * s, 0.0, m * c, 0.0, tx, 0.0, tz, 1.0],
        max_abs_misfit_before=round(before, 4), max_abs_misfit=round(after, 4), x_model=xs,
        tracks={f"T{tr}": [round(v, 4) for v in prof[i * k:(i + 1) * k]] for i, tr in enumerate(MODEL_TRACKS[cp_id])},
        status="GENERATED (visual placement only; platform faces stay track-relative and are unaffected)",
        note=("Optional placement for viewers that want the straight GLB deck closest to the curved track. A rigid "
              "placement cannot follow a curve; where the residual stays large (e.g. a curve confined to one platform end) "
              "a curved station model is needed (OPEN_ISSUES OI-I2)."))


def model_to_world(pl: dict, x: float, y: float) -> tuple[float, float]:
    """Blender model point of a placed station -> world (x, y)."""
    u = pl["u"] + x
    v = pl["v"] + (-y if pl["mirror"] else y)
    (ox, oy), h = pl["cp_origin"], pl["cp_heading"]
    return ox + u * math.cos(h) - v * math.sin(h), oy + u * math.sin(h) + v * math.cos(h)


# --------------------------------------------------------------------------- place document
def place(cor, cp_id: str, geom: dict) -> dict:
    cp = cor.cps[cp_id]
    gcp = geom["cps"][cp_id]
    tracks = {}
    for i in range(1, len(cp.lateral) + 1):
        t = track_def(cor, cp, i)
        t["_al"] = alignment_from_elements(t["elements"], t["id"])
        tracks[i] = t
    faces = faces_for(cor, cp, gcp, tracks)
    station = station_placement(cor, cp, gcp)
    if station:
        station["fit"] = station_fit(cp_id, station, tracks)
        station["best_fit"] = station_best_fit(cp_id, station, tracks)
    routes = routes_for(cor, cp, tracks, faces)
    switches = []
    for n, sw in sorted(cor.net.switches.items()):
        if n.startswith(cp_id + "."):
            switches.append(dict(id=n, toe=list(sw.toe), normal=list(sw.normal), reverse=list(sw.reverse), turnout=sw.turnout,
                                 crossover=n.rsplit(".", 1)[0]))
    edges = {}
    for eid, e in cor.net.edges.items():
        if eid.startswith(cp_id + "."):
            d = dict(start_node=e.start_node, end_node=e.end_node, length=e.alignment.length,
                     kind="crossover" if "diag" in eid else "track")
            if "diag" in eid:
                d["elements"] = alignment_elements(e.alignment)
            else:                                   # a piece of one track: see tracks[...].edges for its chainage range
                t = next(t for t in tracks.values() if any(x["edge"] == eid for x in t["edges"]))
                x = next(x for x in t["edges"] if x["edge"] == eid)
                d.update(track=t["id"], track_s=[x["s0"], x["s1"]])
            edges[eid] = d
    for t in tracks.values():
        t.pop("_al")
    turnouts = sorted({s["turnout"] for s in switches})
    return dict(
        schema=ROUTES_SCHEMA, id=f"corridor.{cp_id}", cp=cp_id, name=cp.name, kind=cp.kind,
        layout=GEOMETRY_JSON, status="GENERATED", cp_status=cp.status, not_real=NOT_REAL, frame=FRAME,
        turnout=turnouts[0] if len(turnouts) == 1 else turnouts,
        diverging_speed=_diverging(), turnout_speed_upper_bound=_turnout_bounds(turnouts),
        chainage=("route chainage s = 0 where the main-line section joins the CP window (window start for 'west' routes, "
                  "window end for 'east' routes) and increases into the CP; track chainage: from each track's west end. "
                  "track_chainage maps one to the other; platform_track_chainage_offset is given for west routes only."),
        speed_limits_format="[[start chainage m, limit m/s or null = no limit from this geometry], ...], piecewise constant",
        window=dict(s0=cp.s0, length=cp.length, origin=gcp["origin"], heading=gcp["heading"], lateral=cp.lateral,
                    curved=cp.ref is not None),
        tracks={t["id"]: t for t in tracks.values()}, switches=switches, edges=edges, routes=routes, faces=faces,
        station=station,
        not_modelled=["signals and interlocking (TransitOps / corridor engine)", "vertical geometry (flat, z = 0)", "cant",
                      "the real track layout, platform positions and lengths"])


# --------------------------------------------------------------------------- block signals
SIGNAL_ASSET = "signal.generic-mast-3"


def block_signals(cor) -> dict:
    meta = json.loads((REPO / f"assets/track/{SIGNAL_ASSET}/metadata.json").read_text())
    off = next(s for s in meta["sockets"] if s["id"] == "default_offset")["position"][1]
    sigs = []
    for cid in cor.order:
        cp = cor.cps[cid]
        if cp.kind != "block":
            continue
        for d, u in ((+1, cp.length), (-1, 0.0)):
            v = -off if d > 0 else off             # right of the direction of travel
            x, y, h = cor.to_world(cp, u, v)
            yaw = ((h if d > 0 else h + math.pi) + math.pi) % (2 * math.pi) - math.pi
            tx, ty, _ = cor.to_world(cp, u, 0.0)
            sigs.append(dict(id=f"{cid}.{'up' if d > 0 else 'down'}", cp=cid, direction=d,
                             governs="towards Ottawa (increasing chainage)" if d > 0 else "towards Brockville (decreasing chainage)",
                             chainage=cp.s0 + u, edge=f"{cid}.T1", edge_s=u, track_point=[tx, ty],
                             position=[x, y, 0.0], yaw=yaw, side="right", lateral_offset=off,
                             hold_point_window_u=cp.hold[(1, d)]))
    return dict(schema=SIGNALS_SCHEMA, layout=GEOMETRY_JSON, status="GENERATED", not_real=NOT_REAL, frame=FRAME,
                asset=dict(id=SIGNAL_ASSET, status=meta["status"],
                           glb=[l["file"] for l in meta["lods"]],
                           content_digest={str(l["level"]): l["content_digest"] for l in meta["lods"]},
                           node=f"signal_{SIGNAL_ASSET.split('.', 1)[1]}",
                           lamp_materials=meta["aspect_lamps"], lamp_states=meta["lamp_states"],
                           lamps_are_nodes=False,
                           forward="+X = direction of travel the signal governs (faces approaching trains)"),
                placement=dict(
                    rule=("glTF: translate to (position.x, 0, -position.y), rotate about +Y by yaw; the asset's foot socket "
                          "(0,0,0) is the mast foot"),
                    location="ASSUMED: at the end of the 60 m block window the train leaves (the engine's hold point is 2 m before it)",
                    side="ASSUMED: right of the direction of travel (signalling.system.Signal default 'right')",
                    lateral_offset=f"ESTIMATED: {off} m, the asset's default_offset socket",
                    spacing="ASSUMED: blocks about every 3 km (corridor.network.BLOCK_SPACING); not sourced"),
                signals=sigs)


# --------------------------------------------------------------------------- export
def export(out_dir: Path = OUT) -> dict:
    cor = N.build()
    geom = json.loads((REPO / GEOMETRY_JSON).read_text())
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for cid in multi_track_cps(cor):
        d = place(cor, cid, geom)
        p = out_dir / f"{cid}.routes.json"
        p.write_text(json.dumps(d, separators=(",", ":")) + "\n")   # compact: curved crossovers are sampled at 1 m
        written[cid] = f"corridor/data/transitops/{p.name}"
    p = out_dir / "block_signals.json"
    p.write_text(json.dumps(block_signals(cor), indent=1) + "\n")
    written["block_signals"] = f"corridor/data/transitops/{p.name}"
    idx = dict(schema="railwayassets.corridor-transitops-index/1.0.0", layout=GEOMETRY_JSON, not_real=NOT_REAL,
               places={c: dict(file=written[c], name=cor.cps[c].name, kind=cor.cps[c].kind, tracks=len(cor.cps[c].lateral),
                               station=STATION_ASSETS.get(c)) for c in multi_track_cps(cor)},
               block_signals=written["block_signals"])
    (out_dir / "index.json").write_text(json.dumps(idx, indent=1) + "\n")
    return written
