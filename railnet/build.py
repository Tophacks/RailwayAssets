# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the connected Ottawa - Toronto Union - Sarnia network (``RailNet``).

* Ottawa - Brockville: ``corridor.network.build()`` unchanged (NRWN geometry, existing ids such as ``SEC.L1-FF``).
* Brockville link: slice s = 0 .. BRK window of the existing fitted alignment (NRWN; contains the junction curve).
* Brockville - Union - Sarnia: chainage-true STRAIGHT schematic axis. Station chainage is sourced (VIA timetable km,
  subdivision mileposts); curvature and gradient are BLOCKED (no surveyed geometry reachable), so they are not invented.
  Display coordinates (lon/lat) are interpolated between sourced station points and are labelled ESTIMATED.
* Windows (stations, interlockings, passing places, Union, Sarnia terminal) carry universal crossovers; sections are split
  into ~3 km blocks; every main track is signalled in both directions (controlled home/starting signals with interlocking
  routes, automatic block signals between). Layouts are ASSUMED unless the data file says otherwise.
"""
from __future__ import annotations

import heapq
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from geometry.alignment import AlignmentBuilder
from geometry.network import END, START, Route, Step, TrackNetwork, slice_alignment
from geometry.turnouts import TurnoutSpec, single_crossover
from signalling.interlocking import Interlocking
from signalling.system import Signal, SignalSystem

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "railnet" / "data" / "lines.json"
KMH = 1 / 3.6
LEAD = 30.0            # plain track between a window end and its first switch (ASSUMED)
XO_GAP = 10.0          # gap between consecutive crossovers of a ladder (ASSUMED)
PASSING_LOOP = 1000.0  # usable length of a hypothetical/assumed passing siding (ASSUMED)
XO_SPACING_KM = 25.0   # add a crossover interlocking midway when stations are further apart (ASSUMED rule)
SCHEMA = "railwayassets.rail-network/1.1.0"


def haversine(a, b) -> float:
    R = 6371008.8
    lo1, la1, lo2, la2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


@dataclass
class Window:
    id: str
    name: str
    line: str                 # line id ("brockville-toronto", "toronto-sarnia", "union")
    kind: str                 # station | interlocking | passing | union | terminal
    xc: float                 # absolute axis chainage of the window centre (platform centre for stations)
    tracks: int
    status: str
    middle: float = 0.0       # platform / loop zone length
    platforms: list = field(default_factory=list)
    station: dict | None = None
    mains_lo: int = 0
    mains_hi: int = 0
    ladder_lo: bool = False
    ladder_hi: bool = False
    x0: float = 0.0
    x1: float = 0.0
    sources: list = field(default_factory=list)
    note: str = ""


@dataclass
class RailNet:
    net: TrackNetwork
    il: Interlocking
    ss: SignalSystem
    corridor: object                      # existing corridor.network.Corridor (unchanged)
    windows: dict                         # id -> Window, in axis order
    sections: list                        # dicts: id, a, b, track, blocks [edge ids], line
    signals: dict                         # id -> Signal
    stations: dict                        # station id -> dict (window, line, platforms with edges and absolute x)
    boundaries: list
    meta: dict                            # edge id -> dict(kind, line, track, x0, x1, window/section)
    frame: dict                           # origin xy, heading, spacing
    data: dict
    displays: dict                        # line id -> [(x_line, lon, lat)]
    quality: dict = field(default_factory=dict)
    _ends: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- geometry helpers
    def xy(self, X: float, Y: float = 0.0) -> tuple[float, float]:
        f = self.frame
        c, s = math.cos(f["heading"]), math.sin(f["heading"])
        return f["x0"] + X * c - Y * s, f["y0"] + X * s + Y * c

    def lonlat(self, X: float, Y: float = 0.0) -> tuple[float, float]:
        """ESTIMATED display position of axis chainage X (lateral Y, left +) on the new lines."""
        x_union = self.data["_x_union"]
        line, x = ("brockville-toronto", X) if X <= x_union else ("toronto-sarnia", X - x_union)
        pts = self.displays[line]
        if x <= pts[0][0]:
            a, b = pts[0], pts[1]
        elif x >= pts[-1][0]:
            a, b = pts[-2], pts[-1]
        else:
            a, b = next((p, q) for p, q in zip(pts, pts[1:]) if p[0] <= x <= q[0])
        f = (x - a[0]) / (b[0] - a[0])
        lon, lat = a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])
        if Y:
            m_lat = 111132.0
            m_lon = 111320.0 * math.cos(math.radians(lat))
            dx, dy = (b[1] - a[1]) * m_lon, (b[2] - a[2]) * m_lat
            n = math.hypot(dx, dy) or 1.0
            lon += (-dy / n) * Y / m_lon
            lat += (dx / n) * Y / m_lat
        return lon, lat

    # ---------------------------------------------------------------- topology helpers
    def ends_index(self) -> dict:
        if not self._ends:
            idx = {}
            for e in self.net.edges.values():
                idx.setdefault(e.start_node, []).append((e.id, START))
                idx.setdefault(e.end_node, []).append((e.id, END))
            self._ends = idx
        return self._ends

    def options(self, state: tuple) -> list[tuple]:
        """States (edge, dir) a train on ``state`` may continue into at the far node, ignoring switch positions."""
        eid, d = state
        arrive = (eid, END if d > 0 else START)
        node = self.net.edges[eid].node(arrive[1])
        if node in self.net.switches:
            sw = self.net.switches[node]
            outs = [sw.normal, sw.reverse] if arrive == sw.toe else ([sw.toe] if arrive in (sw.normal, sw.reverse) else [])
        elif node in self.net.crossings:
            outs = [o for o, _ in self.net.next_ends(arrive)]
        else:
            outs = [r for r in self.ends_index().get(node, []) if r != arrive]
        return [(o[0], +1 if o[1] == START else -1) for o in outs]

    def shortest_path(self, start: tuple, goal_edge: str, diag_penalty: float = 300.0, allowed=None) -> list[tuple]:
        """Dijkstra over (edge, direction) states from ``start`` to any state on ``goal_edge``."""
        dist = {start: 0.0}
        prev = {}
        pq = [(0.0, start)]
        while pq:
            d0, st = heapq.heappop(pq)
            if d0 > dist.get(st, math.inf):
                continue
            if st[0] == goal_edge and st != start:
                out = [st]
                while out[-1] in prev:
                    out.append(prev[out[-1]])
                return out[::-1]
            for nx in self.options(st):
                if allowed is not None and not allowed(nx[0]):
                    continue
                e = self.net.edges[nx[0]]
                c = d0 + e.alignment.length + (diag_penalty if ".diag" in nx[0] else 0.0)
                if c < dist.get(nx, math.inf):
                    dist[nx], prev[nx] = c, st
                    heapq.heappush(pq, (c, nx))
        raise KeyError(f"no path from {start} to {goal_edge}")

    def route(self, path: list[tuple], name: str = "route") -> Route:
        return Route([Step(self.net.edges[e], d) for e, d in path], [], name)

    def edge_on_track(self, window_id: str, track: int, X: float) -> str:
        for eid, m in self.meta.items():
            if m.get("window") == window_id and m.get("track") == track and m["x0"] - 1e-6 <= X <= m["x1"] + 1e-6:
                return eid
        raise KeyError((window_id, track, X))


# ====================================================================================== construction
def _straight(name, xy0, heading, length, limit_ms=None):
    b = AlignmentBuilder(name, xy0[0], xy0[1], heading).straight(length)
    if limit_ms:
        b.speed_limit(0.0, limit_ms)
    return b.build()


def _mains(line: dict, x: float) -> int:
    for r in line["main_tracks"]:
        if r["from_x"] - 1e-6 <= x <= r["to_x"] + 1e-6:
            return r["count"]
    raise ValueError((line["id"], x))


def _xo_len(spec_id: str, spacing: float) -> float:
    return single_crossover(TurnoutSpec.load(spec_id), spacing, 0.0, True).length_ps_to_ps


def _windows(data: dict) -> tuple[list[Window], float]:
    D = data["defaults"]
    plat = D["platform_length_m"]["value"]
    kgs, sar = data["lines"]
    x_union = 335000.0
    data["_x_union"] = x_union
    W: list[Window] = []
    # ---- Kingston line
    st = kgs["stations"]
    for s in st:
        W.append(Window(f"KGS.{s['id']}", s["name"], kgs["id"], "station", float(s["x"]), s["tracks"], "sourced station position; layout ASSUMED",
                        middle=plat, platforms=s["platforms"], station=s, sources=s.get("sources", [s.get("lonlat_source")])))
    xs = [s["x"] for s in st] + [x_union]
    for a, b in zip(xs, xs[1:]):
        if (b - a) / 1000 > XO_SPACING_KM:
            W.append(Window(f"KGS.xo-{(a + b) / 2000:.1f}", f"Interlocking km {(a + b) / 2000:.1f}", kgs["id"], "interlocking", (a + b) / 2.0,
                            _mains(kgs, (a + b) / 2), "ASSUMED (generic universal crossover interlocking)"))
    # ---- Union (shared by both lines)
    U = data["union"]
    W.append(Window("UNI.union", U["name"], "union", "union", x_union, U["tracks_modelled"], "sourced position; 6 of 14-16 tracks modelled (ASSUMED)",
                    middle=plat, platforms=U["platforms"], station=dict(U, x=0.0, via_stop=True), sources=U["sources"]))
    # ---- Sarnia line
    sst = sar["stations"]
    tor = data["union"]["lonlat"]
    for s in sst:
        if s["x"] is None:      # Malton: ESTIMATED from straight-line distances, scaled to the Union - Brampton timetable distance
            br = next(q for q in sst if q["id"] == "brampton")
            d1, d2 = haversine(tor, s["lonlat"]), haversine(s["lonlat"], br["lonlat"])
            s["x"] = round(br["x"] * d1 / (d1 + d2), 0)
            s["x_status"] = "estimated"
        kind = "terminal" if s.get("terminal") else "station"
        W.append(Window(f"SAR.{s['id']}", s["name"], sar["id"], kind, x_union + s["x"], s["tracks"], "sourced station position; layout ASSUMED",
                        middle=plat, platforms=s["platforms"], station=s, sources=s.get("sources", [])))
    for p in sar["passing_places"]:
        x = p["x"] if "x" in p else 79000.0 + (p["mile"] - 48.8) * 1609.344
        p["x"] = round(x, 1)
        W.append(Window(f"SAR.{p['id']}", p["name"], sar["id"], "passing", x_union + x, p.get("tracks", 2), p["status"].upper() + " passing siding",
                        middle=float(p.get("length_m", PASSING_LOOP)), sources=p.get("sources", []), note=p.get("note", "")))
    W.sort(key=lambda w: w.xc)

    def mains_at(X):
        return _mains(kgs, X) if X < x_union else _mains(sar, X - x_union)
    for i, w in enumerate(W):
        w.mains_lo = 0 if i == 0 else mains_at((W[i - 1].xc + w.xc) / 2)
        w.mains_hi = 0 if i == len(W) - 1 else mains_at((w.xc + W[i + 1].xc) / 2)
        if w.id == "KGS.brockville":
            w.mains_lo = 2          # link (track 1) and boundary stub (track 2)
        w.ladder_lo = w.tracks >= 2 and w.mains_lo > 0
        w.ladder_hi = w.tracks >= 2 and w.mains_hi > 0
        if w.kind == "interlocking":
            w.ladder_hi = False     # one universal crossover per interlocking
    return W, x_union


def _ladder_len(w: Window, side: str, spacing: float, D: dict) -> float:
    if not (w.ladder_lo if side == "lo" else w.ladder_hi):
        return 0.0
    m = w.mains_lo if side == "lo" else w.mains_hi
    tot = 0.0
    for k in range(1, w.tracks):
        spec = D["mainline_crossover"]["value"] if k + 1 <= m else D["loop_crossover"]["value"]
        tot += 2 * (_xo_len(spec, spacing) + XO_GAP)
    return tot


def build(data_path: Path = DATA, signals: bool = True) -> RailNet:
    from corridor import georef as g
    from corridor import network as CN

    data = json.loads(Path(data_path).read_text())
    D = data["defaults"]
    sp = D["track_spacing_m"]["value"]
    v_main_div = D["mainline_crossover"]["diverging_kmh"] * KMH
    v_loop = D["loop_crossover"]["diverging_kmh"] * KMH

    cor = CN.build()                                   # existing corridor, unchanged
    net = cor.net
    origin = cor.doc["source"]["origin_lonlat"]
    plane = g.LocalPlane(*origin)
    p0 = cor.al.at(0.0)
    kgs, sar = data["lines"]
    gx, gy = plane.fwd(*kgs["stations"][1]["lonlat"])          # towards Gananoque
    heading_towards_gananoque = math.atan2(gy - p0.y, gx - p0.x)
    # Tangent continuity (phase 5.2): the schematic axis leaves the Brockville station point along the reverse tangent of the existing
    # alignment, instead of the straight line to Gananoque, which left a ~5 degree heading kink at the first joint. The axis is
    # schematic (display positions come from lon/lat interpolation), so this changes no sourced value.
    heading = p0.heading + math.pi
    heading = math.atan2(math.sin(heading), math.cos(heading))
    heading_kink_removed_deg = math.degrees(abs((heading - heading_towards_gananoque + math.pi) % (2 * math.pi) - math.pi))
    frame = dict(x0=p0.x, y0=p0.y, heading=heading, spacing=sp, plane_origin_lonlat=origin, heading_kink_removed_deg=round(heading_kink_removed_deg, 3),
                 note="Schematic straight axis from the Brockville station point (existing corridor plane) towards Gananoque; "
                      "x = chainage. Not real geometry: use lon/lat for display.")

    W, x_union = _windows(data)
    # ---- window extents
    for w in W:
        lo, hi = _ladder_len(w, "lo", sp, D), _ladder_len(w, "hi", sp, D)
        mid = w.middle if w.kind in ("station", "union", "terminal", "passing") else 0.0
        w.x0 = w.xc - mid / 2 - (LEAD + lo if w.ladder_lo else 20.0)
        w.x1 = w.xc + mid / 2 + (hi + LEAD if w.ladder_hi else 20.0)
    bw = W[0]
    shift = -bw.x0                 # Brockville: window starts at the station point (x = 0), within the 1 km timetable rounding
    bw.x0, bw.x1, bw.xc = bw.x0 + shift, bw.x1 + shift, bw.xc + shift
    bw.note = f"Window shifted {shift:.0f} m west so that it starts at the NRWN station point, where the existing corridor ends (zero joint gap)."
    for a, b in zip(W, W[1:]):
        if a.x1 >= b.x0:
            raise ValueError(f"windows overlap: {a.id} {a.x0:.0f}-{a.x1:.0f} and {b.id} {b.x0:.0f}-{b.x1:.0f}")

    rn = RailNet(net, Interlocking(net), None, cor, {w.id: w for w in W}, [], {}, {}, [], {}, frame, data, {})
    rn.displays["brockville-toronto"] = [(0.0, *kgs["stations"][0]["lonlat"])] + [(float(s["x"]), *s["lonlat"]) for s in kgs["stations"][1:]] + [(x_union, *data["union"]["lonlat"])]
    rn.displays["toronto-sarnia"] = [(0.0, *data["union"]["lonlat"])] + [(float(s["x"]), *s["lonlat"]) for s in sorted(sar["stations"], key=lambda s: s["x"])]
    Y = lambda t: -(t - 1) * sp

    def reindex():
        """Axis coordinates of railnet edges (meta entries are kept explicitly; geometry gives x0/x1/track)."""
        c, s_ = math.cos(heading), math.sin(heading)
        for eid in [k for k in rn.meta if k not in net.edges]:
            rn.meta.pop(eid)
        for eid, m in rn.meta.items():
            a = net.edges[eid].alignment
            P, Q = a.at(0.0), a.at(a.length)
            X0 = (P.x - p0.x) * c + (P.y - p0.y) * s_
            X1 = (Q.x - p0.x) * c + (Q.y - p0.y) * s_
            Y0 = -(P.x - p0.x) * s_ + (P.y - p0.y) * c
            Y1 = -(Q.x - p0.x) * s_ + (Q.y - p0.y) * c
            m.update(x0=min(X0, X1), x1=max(X0, X1))
            if m.get("kind") not in ("crossover", "turnout") and abs(Y0 - Y1) < 1e-3:
                m["track"] = int(round(-Y0 / sp)) + 1

    # ---- window track edges
    for w in W:
        for t in range(1, w.tracks + 1):
            main = t <= max(w.mains_lo, w.mains_hi)
            eid = f"{w.id}.T{t}"
            net.add_edge(eid, _straight(eid, rn.xy(w.x0, Y(t)), heading, w.x1 - w.x0, None if main else v_loop),
                         f"{eid}.lo", f"{eid}.hi")
            rn.meta[eid] = dict(kind="window-main" if main else "window-loop", line=w.line, window=w.id, track=t, x0=w.x0, x1=w.x1)
    # ---- crossover ladders (universal crossover between each pair of adjacent tracks at each laddered end)
    for w in W:
        for side in ("lo", "hi"):
            if not (w.ladder_lo if side == "lo" else w.ladder_hi):
                continue
            m = w.mains_lo if side == "lo" else w.mains_hi
            xs = w.x0 + LEAD if side == "lo" else w.x1 - LEAD - _ladder_len(w, "hi", sp, D)
            # lo end: pairs (1,2), (2,3), ... in increasing x, so a +X train on a main can cascade out to the loops and a -X
            # train on a loop can cascade back; hi end: the mirror order (.., (2,3), (1,2))
            for k in (range(1, w.tracks) if side == "lo" else range(w.tracks - 1, 0, -1)):
                spec = D["mainline_crossover"]["value"] if k + 1 <= m else D["loop_crossover"]["value"]
                L = _xo_len(spec, sp)
                vdiv = v_main_div if spec == D["mainline_crossover"]["value"] else v_loop
                for a_t, b_t, left in ((k, k + 1, False), (k + 1, k, True)):
                    ea = rn.edge_on_track(w.id, a_t, xs + 0.01)
                    eb = rn.edge_on_track(w.id, b_t, xs + L - 0.01)
                    name = f"{w.id}.X{side}{a_t}{b_t}"
                    net.insert_crossover(ea, eb, xs - rn.meta[ea]["x0"], spec, sp, left=left, name=name,
                                         s_pb=xs + L - rn.meta[eb]["x0"])
                    d = net.edges[f"{name}.diag"]
                    d.alignment.speed_limits = [(0.0, vdiv)]
                    rn.meta[f"{name}.diag"] = dict(kind="crossover", line=w.line, window=w.id, track=None, spec=spec,
                                                   diverging_kmh=round(vdiv / KMH, 1))
                    for base in (ea, eb):
                        for half in ("a", "b"):
                            rn.meta[f"{base}.{half}"] = dict(rn.meta[base])
                    reindex()
                    xs += L + XO_GAP
    reindex()
    # ---- sections between windows, split into blocks
    BL = D["block_length_m"]["value"]
    for a, b in zip(W, W[1:]):
        mid = (a.x1 + b.x0) / 2
        line = kgs if mid < x_union else sar
        m = _mains(line, mid if mid < x_union else mid - x_union)
        if a.tracks < m or b.tracks < m:
            raise ValueError(f"section {a.id}-{b.id} needs {m} mains; windows have {a.tracks}/{b.tracks}")
        length = b.x0 - a.x1
        nb = max(1, round(length / BL))
        for t in range(1, m + 1):
            blocks = []
            for i in range(nb):
                xa, xb = a.x1 + length * i / nb, a.x1 + length * (i + 1) / nb
                eid = f"S.{a.id}~{b.id}.T{t}.{i + 1}"
                na = f"{a.id}.T{t}.hi" if i == 0 else f"S.{a.id}~{b.id}.T{t}.n{i}"
                nbn = f"{b.id}.T{t}.lo" if i == nb - 1 else f"S.{a.id}~{b.id}.T{t}.n{i + 1}"
                net.add_edge(eid, _straight(eid, rn.xy(xa, Y(t)), heading, xb - xa), na, nbn)
                rn.meta[eid] = dict(kind="block", line=line["id"], section=f"{a.id}~{b.id}", track=t, x0=xa, x1=xb, block=i + 1)
                blocks.append(eid)
            rn.sections.append(dict(id=f"{a.id}~{b.id}.T{t}", a=a.id, b=b.id, track=t, blocks=blocks, line=line["id"],
                                    length_m=round(length, 1)))
    # ---- Silver junction (CN Halton Sub branch, Guelph Sub mile 30.0)
    jn = next(j for j in sar["junctions"] if j["id"] == "silver")
    xs_silver = x_union + 79000.0 + (jn["mile"] - 48.8) * 1609.344
    eid = next(e for e, m in rn.meta.items() if m["kind"] == "block" and m["track"] == 1 and m["x0"] <= xs_silver <= m["x1"] and m["x0"] > x_union)
    sw = net.insert_turnout(eid, xs_silver - rn.meta[eid]["x0"], D["loop_crossover"]["value"], left=True, node="SAR.silver", diverging_id="SAR.silver.div")
    for half in ("a", "b"):
        rn.meta[f"{eid}.{half}"] = dict(rn.meta[eid])
    rn.meta.pop(eid)
    sec = next(s for s in rn.sections if eid in s["blocks"])
    i = sec["blocks"].index(eid)
    sec["blocks"][i:i + 1] = [f"{eid}.a", f"{eid}.b"]
    rn.meta["SAR.silver.div"] = dict(kind="turnout", line=sar["id"], x0=xs_silver, x1=xs_silver, track=None)
    net.edges["SAR.silver.div"].alignment.speed_limits = [(0.0, v_loop)]
    da = net.edges["SAR.silver.div"].alignment
    pe = da.at(da.length)
    stub = _straight("BND.silver", (pe.x, pe.y), pe.heading, jn["branch"]["length_m"])
    net.add_edge("BND.silver", stub, net.edges["SAR.silver.div"].end_node, "BND.silver.end")
    rn.meta["BND.silver"] = dict(kind="boundary", line=sar["id"], x0=xs_silver, x1=xs_silver, track=None)
    rn.boundaries.append(dict(id="silver", edge="BND.silver", node="BND.silver.end", to=jn["branch"]["to"], status=jn["status"], sources=jn["sources"],
                              switch="SAR.silver"))
    reindex()
    # ---- boundary stubs at window ends
    stubs = [dict(b, window="KGS.brockville") for b in kgs["boundaries"]] + \
            [dict(b, window="UNI.union") for b in data["union"]["boundaries"]] + \
            [dict(j, window=f"SAR.{j['at']}") for j in sar["junctions"] if "at" in j]
    for b in stubs:
        w = rn.windows[b["window"]]
        node = f"{w.id}.T{b['track']}.{b['end']}"
        if len(net.ends_at(node)) != 1:
            raise ValueError(f"boundary {b['id']}: node {node} is not free")
        L = b["length_m"]
        eid = f"BND.{b['id']}"
        if b["end"] == "lo":
            net.add_edge(eid, _straight(eid, rn.xy(w.x0 - L, Y(b["track"])), heading, L), f"{eid}.end", node)
            rn.meta[eid] = dict(kind="boundary", line=w.line, track=b["track"], x0=w.x0 - L, x1=w.x0)
        else:
            net.add_edge(eid, _straight(eid, rn.xy(w.x1, Y(b["track"])), heading, L), node, f"{eid}.end")
            rn.meta[eid] = dict(kind="boundary", line=w.line, track=b["track"], x0=w.x1, x1=w.x1 + L)
        rn.boundaries.append(dict(id=b["id"], edge=eid, node=f"{eid}.end", to=b["to"], status=b["status"], sources=b.get("sources", []), note=b.get("note", "")))
    # ---- link to the existing corridor (NRWN geometry, unchanged alignment)
    brk = cor.cps["BRK"]
    L0 = data["existing_link"]
    link = slice_alignment(cor.al, 0.0, brk.s0, "LINK.brockville-sub")
    link.speed_limits = [(0.0, L0["speed_kmh"]["value"] * KMH)]
    if "BRK.W1" not in net.nodes():
        raise ValueError("existing corridor node BRK.W1 not found")
    net.add_edge("LINK.brockville-sub", link, "KGS.brockville.T1.lo", "BRK.W1")
    rn.meta["LINK.brockville-sub"] = dict(kind="link", line="brockville-toronto", track=1, x0=None, x1=None)
    for eid in net.edges:
        if eid not in rn.meta:
            rn.meta[eid] = dict(kind="existing", line="ottawa-brockville", track=None, x0=None, x1=None)
    rn._ends = {}
    # ---- stations index (platform edges, absolute chainage)
    for w in W:
        if not w.station:
            continue
        plats = []
        for p in w.platforms:
            pa, pb = w.xc - w.middle / 2, w.xc + w.middle / 2
            plats.append(dict(id=p["id"], kind=p["kind"], serves=p["serves"], x0=pa, x1=pb,
                              edges={t: rn.edge_on_track(w.id, t, w.xc) for t in p["serves"]},
                              status=p.get("status", "sourced" if w.station.get("sources") else "assumed"), note=p.get("note", "")))
        sid = w.station.get("id", w.id.split(".", 1)[1])
        rn.stations[sid] = dict(id=sid, name=w.name, window=w.id, line=w.line, x=w.xc, lonlat=w.station.get("lonlat"), via_stop=w.station.get("via_stop", False),
                                platforms=plats, spec=w.station.get("spec"), sources=w.sources, x_status=w.station.get("x_status", "sourced"))
    rn.quality = dict(joint_gaps=_joint_gaps(rn), windows=len(W), sections=len(rn.sections))
    if signals:
        _signals_and_routes(rn)
    return rn


def _joint_gaps(rn: RailNet) -> list:
    """Node position mismatches > 5 cm among railnet edges and the link (the existing corridor is validated elsewhere)."""
    out = []
    idx = {}
    for e in rn.net.edges.values():
        if rn.meta.get(e.id, {}).get("kind") == "existing":
            continue
        for end, s in ((START, 0.0), (END, e.alignment.length)):
            p = e.alignment.at(s)
            idx.setdefault(e.node(end), []).append((e.id, p.x, p.y))
    for node, pts in idx.items():
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                d = math.hypot(pts[i][1] - pts[j][1], pts[i][2] - pts[j][2])
                if d > 0.05:
                    out.append(dict(node=node, a=pts[i][0], b=pts[j][0], gap_m=round(d, 3)))
    return out


# ====================================================================================== signals and interlocking routes
def _signals_and_routes(rn: RailNet):
    """Every main track signalled both ways. Window entry (E) and starting (S) signals are controlled (need a route);
    block signals between are automatic. Routes start on the edge after their entry signal so consecutive routes of one
    train never share a section (they would conflict in the interlocking)."""
    net, sigs = rn.net, {}
    W = list(rn.windows.values())
    secs = {}
    for s in rn.sections:
        secs.setdefault((s["a"], s["b"]), {})[s["track"]] = s["blocks"]

    def add(sid, edge, s, d, controlled, protects=(), nxt=None):
        sigs[sid] = Signal(sid, edge, d, s, tuple(protects), controlled, nxt)

    # automatic block signals and window entry signals
    for (a, b), tracks in secs.items():
        for t, blocks in tracks.items():
            k = len(blocks)
            for i in range(1, k):                    # +X: signal at the end of block i protects block i+1
                e = net.edges[blocks[i - 1]]
                add(f"{blocks[i]}+", blocks[i - 1], e.alignment.length - 2.0, +1, False, (blocks[i],),
                    f"{blocks[i + 1]}+" if i + 1 < k else f"{b}.E+{t}")
            for i in range(k - 2, -1, -1):           # -X: signal at the start of block i+1 protects block i
                add(f"{blocks[i]}-", blocks[i + 1], 2.0, -1, False, (blocks[i],), f"{blocks[i - 1]}-" if i - 1 >= 0 else f"{a}.E-{t}")
            e = net.edges[blocks[-1]]
            add(f"{b}.E+{t}", blocks[-1], e.alignment.length - 2.0, +1, True)
            add(f"{a}.E-{t}", blocks[0], 2.0, -1, True)
    # entry signals where a boundary stub or the existing-corridor link enters a window
    for b in rn.boundaries:
        if b["id"] == "silver":
            continue
        e = net.edges[b["edge"]]
        w = next(w for w in W if e.start_node.startswith(w.id + ".") or e.end_node.startswith(w.id + "."))
        t = rn.meta[b["edge"]]["track"]
        if e.end_node.startswith(w.id + "."):          # stub on the lo side, oriented towards the window
            add(f"{w.id}.E+{t}", b["edge"], e.alignment.length - 2.0, +1, True)
        else:                                           # stub on the hi side, oriented away from the window
            add(f"{w.id}.E-{t}", b["edge"], 2.0, -1, True)
    add("KGS.brockville.E+1", "LINK.brockville-sub", 2.0, -1, True)
    # starting signals just before the first switch of each laddered (or plain) window end
    D = rn.data["defaults"]
    for w in W:
        for t in range(1, w.tracks + 1):
            if w.ladder_hi or (0 < t <= w.mains_hi):
                X = (w.x1 - LEAD - _ladder_len(w, "hi", rn.frame["spacing"], D) - 1.0) if w.ladder_hi else w.x1 - 1.0
                e = rn.edge_on_track(w.id, t, X)
                add(f"{w.id}.S+{t}", e, net.edges[e].alignment.length - 2.0, +1, True)
            if w.ladder_lo or (0 < t <= w.mains_lo):
                X = (w.x0 + LEAD + _ladder_len(w, "lo", rn.frame["spacing"], D) + 1.0) if w.ladder_lo else w.x0 + 1.0
                e = rn.edge_on_track(w.id, t, X)
                add(f"{w.id}.S-{t}", e, 2.0, -1, True)
    rn.signals = sigs
    # signal lookup by (edge, direction)
    by_edge = {}
    for s in sigs.values():
        by_edge.setdefault((s.edge, s.direction), []).append(s)

    def window_edges(w):
        return lambda eid: rn.meta.get(eid, {}).get("window") == w.id

    il = rn.il
    nroutes = 0
    for w in W:
        inside = window_edges(w)
        for d, side_in, side_out in ((+1, "lo", "hi"), (-1, "hi", "lo")):
            sgn = "+" if d > 0 else "-"
            # entry signals of this window (from the section / link / stub on side_in)
            entries = [s for s in sigs.values() if s.id.startswith(f"{w.id}.E{sgn}")]
            starts = [s for s in sigs.values() if s.id.startswith(f"{w.id}.S{sgn}")]
            for e in entries:
                for st in starts:
                    try:
                        first = _next_states(rn, (e.edge, e.direction))
                        path = None
                        for f0 in first:
                            if not inside(f0[0]):
                                continue
                            p = rn.shortest_path(f0, st.edge, allowed=inside) if f0[0] != st.edge else [f0]
                            if p[0] != f0:
                                p = [f0] + p
                            path = p if path is None or _plen(rn, p) < _plen(rn, path) else path
                    except KeyError:
                        path = None
                    if path:
                        il.define_route(f"{e.id}>{st.id}", path, e.id, st.id, _div_speed(rn, path))
                        nroutes += 1
            # terminal (no starting signal ahead): routes from the entry signal to the buffer stop of each track
            if not starts:
                ends = [f"{w.id}.T{t}.{side_out}" for t in range(1, w.tracks + 1)]
                for e in entries:
                    for node in ends:
                        last = next((eid for eid, _ in rn.ends_index().get(node, []) if rn.meta.get(eid, {}).get("window") == w.id), None)
                        if last is None or len(rn.ends_index().get(node, [])) != 1:
                            continue
                        try:
                            f0 = next(f for f in _next_states(rn, (e.edge, e.direction)) if inside(f[0]))
                            path = rn.shortest_path(f0, last, allowed=inside) if f0[0] != last else [f0]
                        except (KeyError, StopIteration):
                            continue
                        il.define_route(f"{e.id}>{node}", path, e.id, None, _div_speed(rn, path))
                        nroutes += 1
            # out routes: from each starting signal into the first block of each main of the next section, or a boundary/link
            for st in starts:
                targets = _exit_targets(rn, w, d)
                for (edge0, exit_sig) in targets:
                    try:
                        p0 = _next_states(rn, (st.edge, d))
                        best = None
                        for f0 in p0:
                            if f0[0] == edge0:
                                cand = [f0]
                            elif inside(f0[0]):
                                cand = [f0] + rn.shortest_path(f0, edge0, allowed=lambda eid: inside(eid) or eid == edge0)[1:] \
                                    if f0[0] != edge0 else [f0]
                                if cand[-1][0] != edge0:
                                    continue
                            else:
                                continue
                            best = cand if best is None or _plen(rn, cand) < _plen(rn, best) else best
                    except KeyError:
                        best = None
                    if best:
                        il.define_route(f"{st.id}>{exit_sig or edge0}", best, st.id, exit_sig, _div_speed(rn, best))
                        nroutes += 1
    rn.ss = SignalSystem(il, list(sigs.values()))
    rn.quality.update(signals=len(sigs), routes=nroutes)


def _plen(rn, path):
    return sum(rn.net.edges[e].alignment.length + (300.0 if ".diag" in e else 0.0) for e, _ in path)


def _next_states(rn, state):
    return rn.options(state)


def _div_speed(rn, path):
    v = [rn.net.edges[e].alignment.speed_limits[0][1] for e, _ in path if ".diag" in e or ".div" in e]
    return min(v) if v else None


def _exit_targets(rn: RailNet, w: Window, d: int) -> list:
    """(first edge beyond the window, exit signal id or None) for each way out of window ``w`` in direction ``d``."""
    out = []
    side = "hi" if d > 0 else "lo"
    for t in range(1, w.tracks + 1):
        node = f"{w.id}.T{t}.{side}"
        for eid, end in rn.ends_index().get(node, []):
            m = rn.meta.get(eid, {})
            if m.get("window") == w.id:
                continue
            if m.get("kind") == "block":
                sec = next(s for s in rn.sections if eid in s["blocks"])
                blocks = sec["blocks"]
                k = len(blocks)
                i = blocks.index(eid)
                if d > 0:
                    nxt = f"{blocks[i + 1]}+" if i + 1 < k else f"{sec['b']}.E+{sec['track']}"
                else:
                    nxt = f"{blocks[i - 1]}-" if i - 1 >= 0 else f"{sec['a']}.E-{sec['track']}"
                # a block split by the Silver turnout: protect through to the next signal
                out.append((eid, nxt if nxt in rn.signals else None))
            else:
                out.append((eid, None))          # boundary stub or link: leaves railnet signalling
    return out
