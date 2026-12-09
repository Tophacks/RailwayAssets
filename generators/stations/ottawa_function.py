# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Functional model of the generic Ottawa station (pure Python, no Blender).

* **Circulation graph**: building entrance, spiral ramp, underground walkway, stair heads and elevators on each platform, with
  edge lengths, vertical changes and an accessible flag (ramp / elevator vs stairs). Shortest routes by Dijkstra on walking time.
* **Boarding geometry** per platform: step-up and horizontal gap to the approved Venture coach, from its sourced floor height and
  width and ``geometry.clearance.platform_extent`` on the approved GLB. Reported values only: no accessibility standard is applied.
* **Berths**: stopping marks for the design consist on each platform face, checked against the modelled platform length.

All dimensions and speeds are the spec's ESTIMATED values (specs/stations/...json); results compare design options and are not
predictions of real passenger flow.  The elevator spur (walkway to elevator) is assumed and not in the GLB.
"""
from __future__ import annotations

import heapq
import json
import math
from pathlib import Path

from . import ottawa_layout as L

REPO = L.REPO
COACH_SPEC = REPO / "specifications" / "vehicles" / "via-rail.siemens-venture-coach.json"
COACH_GLB = REPO / "exports" / "glb" / "via-rail.siemens-venture-coach.lod0.glb"


def _coach():
    s = json.loads(COACH_SPEC.read_text())["geometry"]
    return {k: s[k]["value"] for k in ("floor_height", "width", "truck_centres", "length_over_couplers")}


def build_graph(spec: dict | None = None, lay: L.Layout | None = None) -> dict:
    spec = spec or L.load_spec()
    lay = lay or L.layout(spec)
    V = lambda n: L.val(spec, "operations", n)
    v, run, dwell, vel, spur = V("walking_speed"), V("stair_run_per_rise"), V("elevator_dwell"), V("elevator_speed"), V("elevator_spur_length")
    w, r = lay.walkway, lay.ramp
    nodes, edges = {}, []

    def node(name, x, y, z):
        nodes[name] = (x, y, z)

    def edge(a, b, length, time, kind, accessible):
        edges.append(dict(a=a, b=b, length=round(length, 3), time=round(time, 2), kind=kind, accessible=accessible))

    def walk(a, b, kind="walk", accessible=True, length=None):
        (x0, y0, z0), (x1, y1, z1) = nodes[a], nodes[b]
        d = length if length is not None else math.dist((x0, y0, z0), (x1, y1, z1))
        edge(a, b, d, d / v, kind, accessible)

    b = lay.building
    if "glass_y" in b:                   # rev2: inside the hall, just behind its platform-side glass
        node("entrance", 0.0, b["glass_y"] - 2.0, b["floor_z"])
    else:
        node("entrance", 0.0, b["centre"][1] + b["width"] / 2 + 2.0, 0.0)
    cx, cy = r["centre"]
    node("ramp_top", cx + r["radius"] * math.cos(r["theta0"]), cy + r["radius"] * math.sin(r["theta0"]), r["z_top"])
    node("walkway_start", 0.0, w["y0"], w["floor_top"])
    walk("entrance", "ramp_top")
    walk("ramp_top", "walkway_start", kind="ramp", accessible=True, length=r["path_length"])   # slope 1:12 by construction
    for p in lay.platforms:
        yc = (p["y0"] + p["y1"]) / 2
        node(f"walk_{p['id']}", 0.0, yc, w["floor_top"])
        node(f"stair_{p['id']}", 0.0, yc, p["top"])
        rise = p["top"] - w["floor_top"]
        walk(f"walk_{p['id']}", f"stair_{p['id']}", kind="stairs", accessible=False, length=math.hypot(rise * run, rise))
    ids = [p["id"] for p in lay.platforms]
    walk("walkway_start", f"walk_{ids[0]}", kind="walkway")
    for a, c in zip(ids, ids[1:]):
        walk(f"walk_{a}", f"walk_{c}", kind="walkway")
    if "apron" in b:                     # rev2: the hall opens onto the side platform by the apron steps (founder photos)
        p = lay.platforms[0]
        node("apron", 0.0, (b["apron"]["y0"] + b["apron"]["y1"]) / 2, b["apron"]["z"])
        walk("entrance", "apron")
        rise = p["top"] - b["apron"]["z"]
        walk("apron", f"stair_{p['id']}", kind="stairs", accessible=False, length=math.hypot(rise * run, rise) + (p["y1"] - p["y0"]) / 2)
    for c in lay.cores:
        if c["kind"] != "elevator":
            continue
        p = next(q for q in lay.platforms if q["id"] == c["platform"])
        node(f"elev_{p['id']}", c["x"], c["y"], p["top"])
        node(f"elevfoot_{p['id']}", c["x"], c["y"], w["floor_top"])
        walk(f"walk_{p['id']}", f"elevfoot_{p['id']}", kind="elevator_spur_assumed", length=spur)
        rise = p["top"] - w["floor_top"]
        edge(f"elevfoot_{p['id']}", f"elev_{p['id']}", rise, dwell + rise / vel, "elevator", True)
        # walking from the elevator door to the stair head on the same platform
        walk(f"elev_{p['id']}", f"stair_{p['id']}", kind="walk")
    return dict(nodes=nodes, edges=edges)


def shortest(graph: dict, src: str, dst: str, accessible_only: bool = False):
    adj: dict = {}
    for e in graph["edges"]:
        if accessible_only and not e["accessible"]:
            continue
        adj.setdefault(e["a"], []).append((e["b"], e))
        adj.setdefault(e["b"], []).append((e["a"], e))
    best, prev, pq = {src: 0.0}, {}, [(0.0, src)]
    while pq:
        t, u = heapq.heappop(pq)
        if u == dst:
            break
        if t > best.get(u, math.inf):
            continue
        for w_, e in adj.get(u, []):
            nt = t + e["time"]
            if nt < best.get(w_, math.inf):
                best[w_], prev[w_] = nt, (u, e)
                heapq.heappush(pq, (nt, w_))
    if dst not in best:
        return None
    path, edges, u = [dst], [], dst
    while u != src:
        u, e = prev[u]
        path.append(u); edges.append(e)
    return dict(path=path[::-1], time=round(best[dst], 1), length=round(sum(e["length"] for e in edges), 1),
                stairs=any(e["kind"] == "stairs" for e in edges), accessible=all(e["accessible"] for e in edges))


def boarding(spec: dict | None = None, lay: L.Layout | None = None) -> list[dict]:
    """Step-up and gap between each platform face and the approved Venture coach at its door sill."""
    from geometry.clearance import VehicleGeometry, platform_extent
    spec = spec or L.load_spec()
    lay = lay or L.layout(spec)
    c = _coach()
    g = VehicleGeometry.from_glb(COACH_GLB)
    edge = L.val(spec, "platforms", "edge_offset_from_track_centre")
    out = []
    for p in lay.platforms:
        ext_t = platform_extent(g, c["truck_centres"], p["top"])
        ext_c = platform_extent(g, c["truck_centres"], p["top"], 300.0, "inside")
        out.append(dict(platform=p["id"], level=p["level"], serves=p["serves"], top=p["top"],
                        step_up=round(c["floor_height"] - p["top"], 3),
                        gap_tangent=round(edge - c["width"] / 2, 3),
                        gap_to_body_tangent=round(edge - ext_t, 3), gap_to_body_R300_inside=round(edge - ext_c, 3)))
    return out


def berths(spec: dict | None = None, lay: L.Layout | None = None) -> list[dict]:
    spec = spec or L.load_spec()
    lay = lay or L.layout(spec)
    n = L.val(spec, "operations", "design_consist_length")
    m = L.val(spec, "operations", "stop_margin_from_platform_end")
    out = []
    for p in lay.platforms:
        plen = p["x1"] - p["x0"]
        for t in p["serves"]:
            out.append(dict(platform=p["id"], track=t, platform_length=plen, consist_length=n,
                            fits=bool(n + 2 * m <= plen),
                            head_stop_x_arriving_plus_x=round(p["x1"] - m, 3), tail_x_arriving_plus_x=round(p["x1"] - m - n, 3),
                            spare=round(plen - n - 2 * m, 3)))
    return out


def report(spec: dict | None = None) -> dict:
    spec = spec or L.load_spec()
    lay = L.layout(spec)
    g = build_graph(spec, lay)
    routes = {}
    for p in lay.platforms:
        d = f"stair_{p['id']}"
        routes[p["id"]] = dict(any=shortest(g, "entrance", d), accessible=shortest(g, "entrance", d, True))
    transfers = {f"{a['id']}->{b['id']}": shortest(g, f"stair_{a['id']}", f"stair_{b['id']}") for a in lay.platforms for b in lay.platforms if a["id"] < b["id"]}
    return dict(asset_id=spec["id"], status="GENERATED",
                note="ESTIMATED inputs and assumed speeds; compares design options, not real passenger flow; no accessibility standard applied.",
                graph=g, routes_from_entrance=routes, transfers=transfers, boarding=boarding(spec, lay), berths=berths(spec, lay))
