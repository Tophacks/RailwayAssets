# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Connected Smiths Falls - Ottawa track network: the fitted NRWN alignment + generic control-point (CP) layouts.

* Main line: slices of the fitted centre-line alignment between control points (single track, as NRWN NUMTRACKS=1).
* Control points are *assumed* layouts built from the existing turnout/crossover kit (``geometry.network``):
    SF  Smiths Falls  - 1 track platform (terminal)                      [track count sourced (Wikipedia)]
    L1  loop          - passing loop at an NRWN 'Siding' attach point (~22.4 km)         [loop existence: NRWN class only]
    L2  loop          - passing loop at an NRWN 'Siding' attach point (~35.9 km)         [loop existence: NRWN class only]
    FF  Fallowfield   - 2 tracks, side + island platform                 [counts sourced (Wikipedia)]
    OTT Ottawa        - 5 tracks west crossover ladder, platforms per rev2 spec (500 m provisional)
  Crossover positions, spacings and the loop lengths are ASSUMED; none is verified infrastructure.
* Chainage: metres along the fitted alignment from Smiths Falls (0). Tracks of a CP window are straight, laterally offset
  translations of the main line; ``u`` is the along-window coordinate and every CP track edge is oriented to increase u.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path

from geometry.alignment import Alignment, HorizontalElement, _PiecewiseLinear
from geometry.network import TrackNetwork, slice_alignment
from geometry.turnouts import TurnoutSpec, single_crossover
from signalling.interlocking import Interlocking

from . import smiths_falls_ottawa as sfo

REPO = Path(__file__).resolve().parents[1]
KMH = 1 / 3.6
XO_SPEC = "up.no15-136-141lb"      # same crossover type as the Ottawa ladder sandbox (ESTIMATED there)
LEAD_IN, GAP = 30.0, 30.0          # first crossover offset and gap between ladder crossovers (as ottawa_ops spec)
OTT_SPEC = REPO / "specifications/stations/via-rail.ottawa-station-generic-rev2.json"
CONSIST_LEN = 151.3                # spec operations.design_consist_length (ESTIMATED: Charger + 5 coaches)
STOP_MARGIN = 4.0                  # spec operations.stop_margin_from_platform_end (ESTIMATED)


def straight_alignment(base: Alignment, s0: float, length: float, lateral: float, name: str) -> Alignment:
    """A straight track starting at chainage ``s0`` of ``base``, heading as ``base`` there, offset ``lateral`` m to the left.
    Used for control-point windows, which are chosen where the fitted line is straight (verified by ``window_straightness``)."""
    p = base.at(s0)
    x = p.x - lateral * math.sin(p.heading)
    y = p.y + lateral * math.cos(p.heading)
    e = HorizontalElement("straight", length, 0.0, 0.0, 0.0, x, y, p.heading)
    z = _PiecewiseLinear([0.0, length], [0.0, 0.0])
    return Alignment([e], z, z, [(0.0, math.inf)], 0.0, name, {})


def window_straightness(base: Alignment, s0: float, length: float) -> dict:
    """Deviation of the straight window from the fitted alignment (chord error and end heading error)."""
    st = straight_alignment(base, s0, length, 0.0, "w")
    worst, hd = 0.0, 0.0
    for i in range(0, int(length) + 1, 10):
        a, b = base.at(min(s0 + i, base.length)), st.at(i)
        # only meaningful inside the real alignment
        if s0 + i <= base.length:
            worst = max(worst, math.hypot(a.x - b.x, a.y - b.y))
            hd = max(hd, abs((a.heading - b.heading + math.pi) % (2 * math.pi) - math.pi))
    return {"max_dev_m": round(worst, 3), "max_heading_err_deg": round(math.degrees(hd), 3)}


@dataclass
class Platform:
    id: str
    kind: str                 # side | island
    level: str                # standard (elevated) | low
    serves: list              # track numbers (1-based within the CP)
    u0: float
    u1: float


@dataclass
class CP:
    id: str
    name: str
    kind: str                 # terminal | loop | station | terminal-ladder
    s0: float                 # main-line chainage of window start
    length: float
    lateral: list             # lateral offset of each track (left +) relative to the window axis
    platforms: list = field(default_factory=list)
    track_edges: dict = field(default_factory=dict)       # track no -> [(u0, u1, edge id)] sorted
    spacing: list = field(default_factory=list)
    stops: bool = False
    status: str = "ASSUMED layout"
    hold: dict = field(default_factory=dict)         # (track, dir) -> window u of the holding point (front end)
    berth: dict = field(default_factory=dict)        # (track, dir) -> window u of the platform stop (front end)
    berth2: dict = field(default_factory=dict)       # (track, dir) -> second (shared-track) stop: set stands in the near half of the platform


@dataclass
class Corridor:
    al: Alignment
    net: TrackNetwork
    il: Interlocking
    cps: dict
    order: list
    sections: dict           # id -> (cp_a, cp_b, edge id)
    doc: dict

    # --- geometry helpers
    def edge_u(self, cp: CP, eid: str) -> tuple[float, float, float]:
        """(u_start, u_end, lateral) of a CP edge in window coordinates (start/end swapped if the edge is reversed in u)."""
        a = self.net.edges[eid].alignment
        w = self.window_frame(cp)
        p0, p1 = a.at(0.0), a.at(a.length)
        u0, v0 = w(p0.x, p0.y); u1, v1 = w(p1.x, p1.y)
        return u0, u1, 0.5 * (v0 + v1)

    def window_frame(self, cp: CP):
        p = self.al.at(cp.s0)
        ch, sh = math.cos(p.heading), math.sin(p.heading)
        return lambda x, y: ((x - p.x) * ch + (y - p.y) * sh, -(x - p.x) * sh + (y - p.y) * ch)

    def to_world(self, cp: CP, u: float, v: float):
        p = self.al.at(cp.s0)
        return (p.x + u * math.cos(p.heading) - v * math.sin(p.heading), p.y + u * math.sin(p.heading) + v * math.cos(p.heading), p.heading)

    def edge_at(self, cp: CP, track: int, u: float) -> tuple[str, float, float]:
        """Edge of CP track ``track`` containing window coordinate ``u``: (edge id, u0, u1)."""
        for u0, u1, eid in cp.track_edges[track]:
            if u0 - 1e-6 <= u <= u1 + 1e-6:
                return eid, u0, u1
        raise KeyError((cp.id, track, u))


def build(spec_path: Path = OTT_SPEC) -> Corridor:
    doc = json.loads(sfo.OUT.read_text())
    al = sfo.load_alignment(doc)
    L = al.length
    from generators.stations import ottawa_layout as OL
    ospec = OL.load_spec(spec_path)
    ol = OL.layout(ospec)
    ottawa_plat_len = OL.val(ospec, "platforms", "modelled_length")
    edge_off = OL.val(ospec, "platforms", "edge_offset_from_track_centre")
    island_w = OL.val(ospec, "platforms", "island_width")

    net = TrackNetwork("smiths-falls-ottawa")
    cps: dict[str, CP] = {}

    # ---- control point definitions (window start chainage, length, track lateral offsets, platforms)
    ott_sp = [ol.track_y[i + 1] - ol.track_y[i] for i in range(4)]
    ott_lat = [0.0]
    for sp in ott_sp:
        ott_lat.append(ott_lat[-1] + sp)
    plat160 = 160.0
    W = doc["quality"]["straight_windows"]
    ff_sp = 2 * edge_off + island_w
    defs = [
        CP("SF", "Smiths Falls", "terminal", 40.0, 340.0, [0.0], platforms=[Platform("P1", "side", "low", [1], 100.0, 100.0 + plat160)], stops=True),
        CP("L1", "Loop 1 (NRWN siding ~22.4 km)", "loop", W[0]["s0"] + 0.01, W[0]["length"] - 0.02, [0.0, 4.5], spacing=[4.5]),
        CP("L2", "Loop 2 (NRWN siding ~35.9 km)", "loop", W[1]["s0"] + 0.01, W[1]["length"] - 0.02, [0.0, 4.5], spacing=[4.5]),
        CP("FF", "Fallowfield", "station", W[2]["s0"] + 0.01, W[2]["length"] - 0.02, [0.0, -ff_sp],
           platforms=[Platform("P1", "side", "low", [1], 370.0, 370.0 + plat160), Platform("P2", "island", "low", [1, 2], 370.0, 370.0 + plat160)],
           spacing=[-ff_sp], stops=True),
        CP("OTT", "Ottawa", "terminal-ladder", L - 300.0, 1400.0, ott_lat, spacing=ott_sp, stops=True),
    ]
    # Ottawa platforms (rev2): S1 elevated side platform at track 1, then three islands (founder: first platform nearest the building)
    u_ladder_end = LEAD_IN + sum(single_crossover(TurnoutSpec.load(XO_SPEC), sp, 0.0, True).length_ps_to_ps + GAP for sp in ott_sp)
    u0 = u_ladder_end + 20.0
    defs[-1].platforms = [Platform(p["id"], p["kind"], "standard" if p["level"] == "standard" else "low", list(p["serves"]), u0, u0 + ottawa_plat_len)
                          for p in ol.platforms]
    for cp in defs:
        cps[cp.id] = cp
    order = [c.id for c in defs]

    # ---- track edges per CP
    for cp in defs:
        for i, lat in enumerate(cp.lateral, start=1):
            if cp.id == "SF" or (i == 1 and cp.id != "OTT"):
                a = slice_alignment(al, cp.s0, cp.s0 + cp.length, f"{cp.id}.T{i}")     # track 1 IS the fitted main line
            else:
                a = straight_alignment(al, cp.s0, cp.length, lat if (cp.id != "FF" or i == 1) else lat, f"{cp.id}.T{i}")
            net.add_edge(f"{cp.id}.T{i}", a, f"{cp.id}.W{i}", f"{cp.id}.E{i}")
            net.edges[f"{cp.id}.T{i}"]._u0 = 0.0
    # ---- crossover ladders (loop/FF: both ends, 2 tracks; OTT: west ladder only; SF none)
    for cp in defs:
        if cp.id == "SF":
            continue
        n = len(cp.spacing)
        spacings = [abs(s) for s in cp.spacing]
        if cp.id == "FF":
            # track 2 is to the RIGHT of track 1: build ladder with track order reversed in lateral sense via left=False
            _ff_ladder(net, cp)
        else:
            _ladder_tag(net, cp, spacings, west=True, east=cp.kind == "loop")
    # ---- sections between CPs (slices of the fitted alignment)
    sections = {}
    for a_id, b_id in zip(order[:-1], order[1:]):
        a, b = cps[a_id], cps[b_id]
        s_a, s_b = a.s0 + a.length, b.s0
        eid = f"SEC.{a_id}-{b_id}"
        net.add_edge(eid, slice_alignment(al, s_a, s_b, eid), f"{a_id}.E1", f"{b_id}.W1")
        sections[eid] = (a_id, b_id, eid)
    for cp in defs:
        _add_joints(net, cp, ottawa_plat_len)
    cor = Corridor(al, net, Interlocking(net), cps, order, sections, doc)
    for cp in defs:
        _index_tracks(cor, cp)
    return cor


def _joint(net: TrackNetwork, cp: CP, track: int, u: float):
    """Insulated joint (plain two-ended node) on a CP track at window coordinate ``u``: makes occupancy finer than one switch-to-switch piece."""
    eid, u0 = _piece_at(net, f"{cp.id}.T{track}", u)
    a, b = net._split(eid, u - u0, f"{cp.id}.J{track}@{u:g}")
    a._u0, b._u0 = u0, u


def _add_joints(net: TrackNetwork, cp: CP, ott_plat_len: float):
    """Joints so a train standing at a hold point or platform does not foul the switches at either end of its piece (assumed)."""
    if cp.kind in ("loop", "station"):
        L = cp.length
        for i in range(1, len(cp.lateral) + 1):
            if cp.kind == "loop":
                xe = {1: L - LEAD_IN, 2: L - LEAD_IN - single_crossover(TurnoutSpec.load(XO_SPEC), cp.spacing[0], 0.0, True).length_ps_to_ps}[i]
                xw = {1: LEAD_IN, 2: LEAD_IN + single_crossover(TurnoutSpec.load(XO_SPEC), cp.spacing[0], 0.0, True).length_ps_to_ps}[i]
                ju, jd = xe - 20.0, xw + 20.0
                _joint(net, cp, i, jd); _joint(net, cp, i, ju)
                cp.hold[(i, +1)] = ju - 2.0
                cp.hold[(i, -1)] = jd + 2.0
            else:
                pl = cp.platforms[0]
                _joint(net, cp, i, pl.u0 - 20.0); _joint(net, cp, i, pl.u1 + 20.0)
    if cp.id == "OTT":
        for i in range(1, len(cp.lateral) + 1):
            _joint(net, cp, i, cp.platforms[0].u0 - 20.0)
    for p in cp.platforms:
        for tr in p.serves:
            cp.berth[(tr, +1)] = p.u1 - STOP_MARGIN
            cp.berth[(tr, -1)] = p.u0 + STOP_MARGIN
            if cp.id == "OTT":
                # Double berthing (founder-observed practice, rules ASSUMED): an insulated joint at mid-platform lets a second set stand in the
                # near half behind a set at the far end. Each half (>= 240 m of a 500 m platform) holds one 151 m set.
                mid = 0.5 * (p.u0 + p.u1)
                if (tr, +1) not in cp.berth2:
                    _joint(net, cp, tr, mid)
                cp.berth2[(tr, +1)] = mid - STOP_MARGIN
                cp.berth2[(tr, -1)] = mid + STOP_MARGIN


def _ladder_tag(net, cp: CP, spacings, west: bool, east: bool):
    # Insert while tracking each edge's window-coordinate start (needed to find the right split piece)
    ts = TurnoutSpec.load(XO_SPEC)
    lens = [single_crossover(ts, sp, 0.0, True).length_ps_to_ps for sp in spacings]
    n = len(spacings)
    if east:   # east end first so that both edges of every crossover still share the chainage origin 0
        c = cp.length - LEAD_IN
        ch = []
        for i in range(n):
            c -= lens[i]
            ch.append(c)
            c -= GAP
        for i in range(n):
            _xo(net, cp, f"T{i + 2}", f"T{i + 1}", ch[i], ch[i] + lens[i], spacings[i], False, f"XE{i + 1}{i + 2}", ts)
    if west:
        ch, c = [], LEAD_IN
        for i in range(n):
            ch.append(c)
            c += lens[i] + GAP
        for i in range(n - 1, -1, -1):
            _xo(net, cp, f"T{i + 1}", f"T{i + 2}", ch[i], ch[i] + lens[i], spacings[i], True, f"XW{i + 1}{i + 2}", ts)


def _ff_ladder(net, cp: CP):
    """Fallowfield: track 2 lies to the right of track 1; crossovers mirror the generic case (west: T1->T2 'right', east: T2->T1 'left')."""
    ts = TurnoutSpec.load(XO_SPEC)
    sp = abs(cp.spacing[0])
    ln = single_crossover(ts, sp, 0.0, True).length_ps_to_ps
    # east end first (T2 -> T1, T1 is to the left of T2), then west end (T1 -> T2, T2 to the right)
    _xo(net, cp, "T2", "T1", cp.length - LEAD_IN - ln, cp.length - LEAD_IN, sp, True, "XE12", ts)
    _xo(net, cp, "T1", "T2", LEAD_IN, LEAD_IN + ln, sp, False, "XW12", ts)


def _xo(net, cp: CP, a_name, b_name, u_a, u_b, spacing, left, name, ts):
    pa = _piece_at(net, f"{cp.id}.{a_name}", u_a)
    pb = _piece_at(net, f"{cp.id}.{b_name}", u_b)
    sw_a, sw_b = net.insert_crossover(pa[0], pb[0], u_a - pa[1], ts, spacing, left, name=f"{cp.id}.{name}")
    # new split pieces: '<id>.a' keeps u0, '<id>.b' starts at the crossover point
    for (eid, u0), u in ((pa, u_a), (pb, u_b)):
        net.edges[f"{eid}.a"]._u0 = u0
        net.edges[f"{eid}.b"]._u0 = u


def _piece_at(net, track_id: str, u: float):
    for eid, e in net.edges.items():
        if (eid == track_id or eid.startswith(track_id + ".")) and hasattr(e, "_u0") and "diag" not in eid:
            if e._u0 - 1e-6 <= u <= e._u0 + e.alignment.length + 1e-6:
                return eid, e._u0
    raise KeyError((track_id, u))


def _index_tracks(cor: Corridor, cp: CP):
    for i in range(1, len(cp.lateral) + 1):
        pieces = []
        for eid, e in cor.net.edges.items():
            if not (eid == f"{cp.id}.T{i}" or eid.startswith(f"{cp.id}.T{i}.")) or "diag" in eid:
                continue
            u0, u1, v = cor.edge_u(cp, eid)
            if abs(v - cp.lateral[i - 1]) < 0.3 or cp.id == "SF":
                pieces.append((min(u0, u1), max(u0, u1), eid))
        cp.track_edges[i] = sorted(pieces)
