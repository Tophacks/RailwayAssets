# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Connected Smiths Falls - Ottawa track network: the fitted NRWN alignment + generic control-point (CP) layouts.

* Main line: slices of the fitted centre-line alignment between control points (single track, as NRWN NUMTRACKS=1).
* Control points are *assumed* layouts built from the existing turnout/crossover kit (``geometry.network``):
    SF  Smiths Falls  - 1 track platform (terminal)                      [track count sourced (Wikipedia)]
    L1  Dwyer Hill    - passing siding (~22.4 km)                        [existence: founder + NRWN 'Siding' class]
    L2  Richmond      - passing loop at an NRWN 'Siding' (~35.9 km)      [NRWN class only; not on the founder's list]
    FF  Fallowfield   - 2 tracks, side + island platform                 [counts sourced (Wikipedia)]
    OTT Ottawa        - 5 platform tracks + 3 yard tracks (founder), platforms centred on the building (founder), west ladder
                        laid ON THE CURVE west of the station (curved crossovers, geometry.network.bent_diagonal)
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
from geometry.network import TrackNetwork, offset_alignment, offset_chainage, slice_alignment
from geometry.turnouts import TurnoutSpec, single_crossover
from signalling.interlocking import Interlocking

from . import smiths_falls_ottawa as sfo

REPO = Path(__file__).resolve().parents[1]
KMH = 1 / 3.6
XO_SPEC = "up.no15-136-141lb"      # same crossover type as the Ottawa ladder sandbox (ESTIMATED there)
LEAD_IN, GAP = 30.0, 30.0          # first crossover offset and gap between ladder crossovers (as ottawa_ops spec)
# Ottawa (founder 2026-12: yard has 3 tracks; platforms centred on the building). Ladder type, gaps and yard spacing ASSUMED.
OTT_XO_SPEC = "up.no8-136lb"       # compact ladder so the throat fits west of centred 500 m platforms (ASSUMED type)
OTT_LEAD_IN, OTT_GAP = 20.0, 10.0  # ASSUMED
OTT_YARD_TRACKS = 3                # founder
OTT_YARD_SPACING = 4.5             # ASSUMED (yard track centres, and yard to platform track 5)
OTT_BUILDING_LONLAT = (-75.65167, 45.41639)   # wikipedia-ottawa-station coordinates (building)
OTT_TAIL = 150.0                   # track beyond the platform east end (ASSUMED)
BLOCK_SPACING = 3000.0             # intermediate block signals about every 3 km between passing places (ASSUMED)
BLOCK_WINDOW = 60.0                # length of the short window that carries a block signal location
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
    ref: Alignment | None = None                     # curved window: reference line (u = its chainage, v = left offset); None = straight
    approach: int = 1                                # track joined to the main line at the window's west end
    yard: list = field(default_factory=list)         # tracks without platforms (stabling)
    ladder: list = field(default_factory=list)       # curved-window ladder: (track a, track b, u_a, u_b, spacing[, left, turnout spec id])
    through_holds: tuple | None = None               # curved two-track station: (u of west joint, u of east joint) for hold points

    def s_of_u(self, track: int, u: float) -> float:
        """Chainage along CP track ``track`` (from the window start) abreast of window coordinate ``u``."""
        if self.ref is None:
            return u
        return offset_chainage(self.ref, self.lateral[track - 1], u)

    def u_of_s(self, track: int, s: float) -> float:
        if self.ref is None:
            return s
        lo, hi = 0.0, self.ref.length
        for _ in range(60):
            m = 0.5 * (lo + hi)
            if self.s_of_u(track, m) < s:
                lo = m
            else:
                hi = m
        return 0.5 * (lo + hi)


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
        e = self.net.edges[eid]
        if hasattr(e, "_u1") and hasattr(e, "_track"):
            return e._u0, e._u1, cp.lateral[e._track - 1]
        a = e.alignment
        w = self.window_frame(cp)
        p0, p1 = a.at(0.0), a.at(a.length)
        u0, v0 = w(p0.x, p0.y); u1, v1 = w(p1.x, p1.y)
        return u0, u1, 0.5 * (v0 + v1)

    def local_s(self, cp: CP, eid: str, u: float) -> float:
        """Distance along edge ``eid`` from its start to the point abreast of window coordinate ``u``."""
        e = self.net.edges[eid]
        u0, u1, _ = self.edge_u(cp, eid)
        if cp.ref is None or not hasattr(e, "_track"):
            return (u - u0) if u1 >= u0 else (u0 - u)
        return cp.s_of_u(e._track, u) - cp.s_of_u(e._track, u0)

    def u_along(self, cp: CP, eid: str, loc: float) -> float:
        """Window coordinate of the point ``loc`` m from the start of edge ``eid`` (inverse of ``local_s``)."""
        e = self.net.edges[eid]
        u0, u1, _ = self.edge_u(cp, eid)
        if cp.ref is None or not hasattr(e, "_track"):
            return u0 + loc if u1 >= u0 else u0 - loc
        return cp.u_of_s(e._track, cp.s_of_u(e._track, u0) + loc)

    def window_frame(self, cp: CP):
        if cp.ref is not None:
            ref = cp.ref
            pts = ref.sample(2.0)

            def proj(x, y):
                i = min(range(len(pts)), key=lambda k: (pts[k].x - x) ** 2 + (pts[k].y - y) ** 2)
                s = pts[i].s
                for _ in range(4):                         # Newton on the along-track residual
                    p = ref.at(s)
                    s += (x - p.x) * math.cos(p.heading) + (y - p.y) * math.sin(p.heading)
                p = ref.at(s)
                return s, -(x - p.x) * math.sin(p.heading) + (y - p.y) * math.cos(p.heading)
            return proj
        p = self.al.at(cp.s0)
        ch, sh = math.cos(p.heading), math.sin(p.heading)
        return lambda x, y: ((x - p.x) * ch + (y - p.y) * sh, -(x - p.x) * sh + (y - p.y) * ch)

    def to_world(self, cp: CP, u: float, v: float):
        p = cp.ref.at(u) if cp.ref is not None else self.al.at(cp.s0)
        if cp.ref is not None:
            return (p.x - v * math.sin(p.heading), p.y + v * math.cos(p.heading), p.heading)
        return (p.x + u * math.cos(p.heading) - v * math.sin(p.heading), p.y + u * math.sin(p.heading) + v * math.cos(p.heading), p.heading)

    def edge_at(self, cp: CP, track: int, u: float) -> tuple[str, float, float]:
        """Edge of CP track ``track`` containing window coordinate ``u``: (edge id, u0, u1)."""
        for u0, u1, eid in cp.track_edges[track]:
            if u0 - 1e-6 <= u <= u1 + 1e-6:
                return eid, u0, u1
        raise KeyError((cp.id, track, u))


LINES = ("brockville-ottawa", "smiths-falls-ottawa")
DEFAULT_LINE = "brockville-ottawa"
BRK_TRACK_SPACING = 4.5            # Brockville: 3 tracks (founder); spacing ASSUMED
SF_PASSING_SPACING = 4.5           # Smiths Falls passing track, left of the platform track (ASSUMED)


def build(spec_path: Path = OTT_SPEC, blocks: bool = True, line: str = DEFAULT_LINE) -> Corridor:
    """``line``: "brockville-ottawa" (default; Smiths Falls is a single-track through station) or "smiths-falls-ottawa"
    (the original 65.7 km line with Smiths Falls as a terminal)."""
    if line not in LINES:
        raise ValueError(f"line must be one of {LINES}")
    from . import brockville_ottawa as bo
    doc = json.loads((bo.OUT if line == "brockville-ottawa" else sfo.OUT).read_text())
    al = sfo.load_alignment(doc)
    L = al.length
    from generators.stations import ottawa_layout as OL
    ospec = OL.load_spec(spec_path)
    ol = OL.layout(ospec)
    ottawa_plat_len = OL.val(ospec, "platforms", "modelled_length")
    edge_off = OL.val(ospec, "platforms", "edge_offset_from_track_centre")
    island_w = OL.val(ospec, "platforms", "island_width")

    net = TrackNetwork(line)
    cps: dict[str, CP] = {}

    # ---- control point definitions (window start chainage, length, track lateral offsets, platforms)
    ott_sp = [ol.track_y[i + 1] - ol.track_y[i] for i in range(4)]
    ott_lat = [0.0]
    for sp in ott_sp:
        ott_lat.append(ott_lat[-1] + sp)
    plat160 = 160.0
    off = doc["source"].get("smiths_falls_ottawa_offset_m", 0.0) if line == "brockville-ottawa" else 0.0
    W = [{"s0": w["s0"] + off, "length": w["length"]} for w in json.loads(sfo.OUT.read_text())["quality"]["straight_windows"]]
    ff_sp = 2 * edge_off + island_w
    if line == "smiths-falls-ottawa":
        sf = CP("SF", "Smiths Falls", "terminal", 40.0, 340.0, [0.0], platforms=[Platform("P1", "side", "low", [1], 100.0, 100.0 + plat160)], stops=True)
        extra = []
    else:
        # Smiths Falls: single-track through station centred on the NRWN station point (ASSUMED layout; NRWN shows a through route)
        s_sf = next(st["chainage_m"] for st in doc["stations"] if st["name"] == "Smiths Falls")
        sf_len = 600.0
        sf = CP("SF", "Smiths Falls", "station", s_sf - sf_len / 2, sf_len, [0.0, SF_PASSING_SPACING], spacing=[SF_PASSING_SPACING],
                platforms=[Platform("P1", "side", "low", [1], sf_len / 2 - plat160 / 2, sf_len / 2 + plat160 / 2),
                           Platform("P2", "side", "low", [2], sf_len / 2 - plat160 / 2, sf_len / 2 + plat160 / 2)], stops=True,
                status="ASSUMED layout: two tracks, each with a platform (NRWN shows a 292 m siding at Smiths Falls; the VIA "
                       "timetable has trains crossing there; with one platform, stopping trains in both directions can lock "
                       "each other out). P2 is not drawn in the 3D station model. NOT the real layout. Founder: a passing siding at "
                       "Smiths Falls East, just northeast of the station; NRWN has a 'Siding' piece ~0.9-1.0 km NE (mile ~34.2). "
                       "Not modelled separately: its length is unknown and this 2-track station already lets trains pass")
        sf.ref = slice_alignment(al, sf.s0, sf.s0 + sf_len, "SF.ref")     # the station lies on a curve: window follows the line
        ts = TurnoutSpec.load(XO_SPEC)
        ln = single_crossover(ts, SF_PASSING_SPACING, 0.0, True).length_ps_to_ps
        far = lambda u: _u_of_s(sf.ref, SF_PASSING_SPACING, offset_chainage(sf.ref, SF_PASSING_SPACING, u) + ln)
        ue = sf_len - LEAD_IN - ln                                          # east crossover leaves T2 at ue, joins T1 LEAD_IN from the end
        for _ in range(4):
            ue -= far(ue) - (sf_len - LEAD_IN)
        sf.ladder = [(1, 2, LEAD_IN, LEAD_IN + ln, SF_PASSING_SPACING, True, XO_SPEC),
                     (2, 1, ue, far(ue), SF_PASSING_SPACING, False, XO_SPEC)]
        sf.through_holds = (LEAD_IN + ln + 20.0, sf.ladder[1][2] - 20.0)
        nw = dict(zip(doc["source"]["window_names"], doc["quality"]["straight_windows"]))
        wb, w0 = nw["BRK"], nw["L0"]
        # founder (2026-12): Brockville has 3 tracks and trains wait there to pass. Positions, spacing and platforms ASSUMED.
        brk = CP("BRK", "Brockville (model boundary)", "terminal", wb["s0"] + 0.01, wb["length"] - 0.02,
                 [0.0, BRK_TRACK_SPACING, 2 * BRK_TRACK_SPACING], spacing=[BRK_TRACK_SPACING, BRK_TRACK_SPACING],
                 platforms=[Platform("P1", "side", "low", [1], 40.0, 40.0 + plat160), Platform("P2", "island", "low", [2, 3], 40.0, 40.0 + plat160)],
                 stops=True,
                 status="Track count FOUNDER (3 tracks, trains wait there to pass); placed as a model boundary ~2 km north of the "
                        "Brockville station point because the line curves tightly before it; spacing and platforms ASSUMED")
        l0 = CP("L0", "Loop 0 (NRWN siding ~10.4-10.9 km south of Smiths Falls)", "loop", w0["s0"] + 0.01, w0["length"] - 0.02, [0.0, 4.5], spacing=[4.5])
        extra = [brk, l0]
    defs = extra + [
        sf,
        CP("L1", "Dwyer Hill (passing siding)", "loop", W[0]["s0"] + 0.01, W[0]["length"] - 0.02, [0.0, 4.5], spacing=[4.5],
           status="Passing siding FOUNDER (Dwyer Hill, a primary meeting point). Placed at the NRWN 'Siding' ~22.4-22.8 km "
                  "from Smiths Falls (Smiths Falls Sub mile ~20.7-20.9), beside the NRWN Dwyer Hill Road crossing (22.0 km). "
                  "Siding length, crossovers and spacing ASSUMED"),
        CP("L2", "Richmond (NRWN siding)", "loop", W[1]["s0"] + 0.01, W[1]["length"] - 0.02, [0.0, 4.5], spacing=[4.5],
           status="NRWN 'Siding' class only, in Richmond between the McBean St and Ottawa St crossings (mile ~12.5-12.8). "
                  "NOT on the founder's list of passing sidings (2026-12-08); kept as a passing place, UNCONFIRMED"),
        CP("FF", "Fallowfield", "station", W[2]["s0"] + 0.01, W[2]["length"] - 0.02, [0.0, -ff_sp],
           platforms=[Platform("P1", "side", "low", [1], 370.0, 370.0 + plat160), Platform("P2", "island", "low", [1, 2], 370.0, 370.0 + plat160)],
           spacing=[-ff_sp], stops=True,
           status="Passing siding alongside the platforms FOUNDER (2026-12-08; mile 3.37, NRWN station point ~mile 3.5); "
                  "2 tracks and platforms per Wikipedia; spacing and crossovers ASSUMED"),
        _ottawa_cp(al, doc, ott_sp, ottawa_plat_len),
    ]
    # Ottawa platforms (rev2): S1 elevated side platform at track 1 (building side), then three islands
    u0 = defs[-1].platforms_u0
    defs[-1].platforms = [Platform(p["id"], p["kind"], "standard" if p["level"] == "standard" else "low", list(p["serves"]), u0, u0 + ottawa_plat_len)
                          for p in ol.platforms]
    if blocks:
        defs = defs + _block_cps(al, defs)
    defs.sort(key=lambda c: c.s0)
    for cp in defs:
        cps[cp.id] = cp
    order = [c.id for c in defs]

    # ---- track edges per CP
    for cp in defs:
        if cp.ref is not None:              # curved window (Ottawa): approach track = reference line, others exact parallels
            for i, lat in enumerate(cp.lateral, start=1):
                if i == cp.approach:
                    a, u_start = cp.ref, 0.0
                else:   # parallel tracks begin 30 m before their first crossover (short stub, not a full-length parallel)
                    u_start = min([x[3] for x in cp.ladder if x[1] == i] + [x[2] for x in cp.ladder if x[0] == i]) - 30.0
                    full = offset_alignment(cp.ref, lat, f"{cp.id}.T{i}")
                    a = slice_alignment(full, cp.s_of_u(i, u_start), full.length, f"{cp.id}.T{i}")
                e = net.add_edge(f"{cp.id}.T{i}", a, f"{cp.id}.W{i}", f"{cp.id}.E{i}")
                e._u0, e._u1, e._track = u_start, cp.ref.length, i
            continue
        for i, lat in enumerate(cp.lateral, start=1):
            if len(cp.lateral) == 1 or (i == 1 and cp.id != "OTT"):
                a = slice_alignment(al, cp.s0, cp.s0 + cp.length, f"{cp.id}.T{i}")     # track 1 IS the fitted main line
            else:
                a = straight_alignment(al, cp.s0, cp.length, lat if (cp.id != "FF" or i == 1) else lat, f"{cp.id}.T{i}")
            net.add_edge(f"{cp.id}.T{i}", a, f"{cp.id}.W{i}", f"{cp.id}.E{i}")
            net.edges[f"{cp.id}.T{i}"]._u0 = 0.0
    # ---- crossover ladders (loop/FF: both ends, 2 tracks; OTT: west ladder only; SF none)
    for cp in defs:
        if len(cp.lateral) == 1:
            continue
        n = len(cp.spacing)
        spacings = [abs(s) for s in cp.spacing]
        if cp.id == "FF":
            # track 2 is to the RIGHT of track 1: build ladder with track order reversed in lateral sense via left=False
            _ff_ladder(net, cp)
        elif cp.ref is not None:
            for x in cp.ladder:
                a_t, b_t, u_a, u_b, sp = x[:5]
                left, spec = (x[5], x[6]) if len(x) > 5 else (True, OTT_XO_SPEC)
                nm = f"XW{a_t}{b_t}" if u_a < cp.length / 2 or cp.id == "OTT" else f"XE{a_t}{b_t}"
                _xo(net, cp, f"T{a_t}", f"T{b_t}", u_a, u_b, sp, left, nm, TurnoutSpec.load(spec))
        elif cp.kind == "terminal":         # line-start boundary (Brockville): ladder towards the line only
            _ladder_tag(net, cp, spacings, west=False, east=True)
        else:
            _ladder_tag(net, cp, spacings, west=True, east=cp.kind == "loop")
    # ---- sections between CPs (slices of the fitted alignment)
    sections = {}
    for a_id, b_id in zip(order[:-1], order[1:]):
        a, b = cps[a_id], cps[b_id]
        s_a, s_b = a.s0 + a.length, b.s0
        eid = f"SEC.{a_id}-{b_id}"
        net.add_edge(eid, slice_alignment(al, s_a, s_b, eid), f"{a_id}.E{a.approach}", f"{b_id}.W{b.approach}")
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
    if cp.ref is None:
        a, b = net._split(eid, u - u0, f"{cp.id}.J{track}@{u:g}")
        a._u0, b._u0 = u0, u
        return
    u1 = net.edges[eid]._u1
    a, b = net._split(eid, cp.s_of_u(track, u) - cp.s_of_u(track, u0), f"{cp.id}.J{track}@{u:g}")
    a._u0, a._u1, a._track = u0, u, track
    b._u0, b._u1, b._track = u, u1, track


def _add_joints(net: TrackNetwork, cp: CP, ott_plat_len: float):
    """Joints so a train standing at a hold point or platform does not foul the switches at either end of its piece (assumed)."""
    if cp.kind in ("loop", "station") or (cp.kind == "terminal" and len(cp.lateral) > 1):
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
    if cp.through_holds:                                  # curved two-track station: hold points clear of both crossovers
        jw, je = cp.through_holds
        for i in range(1, len(cp.lateral) + 1):
            _joint(net, cp, i, jw); _joint(net, cp, i, je)
            cp.hold[(i, +1)] = je - 2.0
            cp.hold[(i, -1)] = jw + 2.0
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
    for tr in cp.yard:                                   # stabling points on yard tracks, abreast of the platform ends (ASSUMED)
        cp.berth[(tr, +1)] = cp.platforms[0].u1 - STOP_MARGIN
        cp.berth[(tr, -1)] = cp.platforms[0].u0 + STOP_MARGIN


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
    if cp.ref is None:
        sw_a, sw_b = net.insert_crossover(pa[0], pb[0], u_a - pa[1], ts, spacing, left, name=f"{cp.id}.{name}")
        # new split pieces: '<id>.a' keeps u0, '<id>.b' starts at the crossover point
        for (eid, u0), u in ((pa, u_a), (pb, u_b)):
            net.edges[f"{eid}.a"]._u0 = u0
            net.edges[f"{eid}.b"]._u0 = u
        return
    ta, tb = int(a_name[1:]), int(b_name[1:])
    ends = {eid: net.edges[eid]._u1 for eid in (pa[0], pb[0])}
    s_ps = cp.s_of_u(ta, u_a) - cp.s_of_u(ta, pa[1])
    s_pb = cp.s_of_u(tb, u_b) - cp.s_of_u(tb, pb[1])
    net.insert_crossover(pa[0], pb[0], s_ps, ts, spacing, left, name=f"{cp.id}.{name}", s_pb=s_pb)
    for (eid, u0), u, t in ((pa, u_a, ta), (pb, u_b, tb)):
        a, b = net.edges[f"{eid}.a"], net.edges[f"{eid}.b"]
        a._u0, a._u1, a._track = u0, u, t
        b._u0, b._u1, b._track = u, ends[eid], t


def _piece_at(net, track_id: str, u: float):
    for eid, e in net.edges.items():
        if (eid == track_id or eid.startswith(track_id + ".")) and hasattr(e, "_u0") and "diag" not in eid:
            u1 = getattr(e, "_u1", e._u0 + e.alignment.length)
            if e._u0 - 1e-6 <= u <= u1 + 1e-6:
                return eid, e._u0
    raise KeyError((track_id, u))


def _block_cps(al: Alignment, passing: list) -> list:
    """Intermediate block signal locations (ASSUMED spacing) on the single line between consecutive passing places.
    Each is a one-track window; a train may stop at its signal (hold point) and a following train may then enter the
    block behind it. Opposing movements are kept apart by the engine's traffic-direction lock over the whole stretch."""
    out, k = [], 1
    ps = sorted(passing, key=lambda c: c.s0)
    for a, b in zip(ps[:-1], ps[1:]):
        start, end = a.s0 + a.length + 300.0, b.s0 - 300.0 - BLOCK_WINDOW
        n = int((end - start) // BLOCK_SPACING)
        for i in range(1, n + 1):
            s0 = start + (end - start) * i / (n + 1)
            cp = CP(f"B{k:02d}", f"Block signal {s0 / 1000:.1f} km", "block", s0, BLOCK_WINDOW, [0.0],
                    status="ASSUMED (block spacing not sourced)")
            cp.ref = slice_alignment(al, s0, s0 + BLOCK_WINDOW, f"{cp.id}.ref")
            cp.hold[(1, +1)] = BLOCK_WINDOW - 2.0
            cp.hold[(1, -1)] = 2.0
            out.append(cp)
            k += 1
    return out


def _u_of_s(ref: Alignment, d: float, s: float) -> float:
    lo, hi = 0.0, ref.length
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if offset_chainage(ref, d, m) < s:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def _ottawa_reference(al: Alignment, s0: float, length: float) -> Alignment:
    """Fitted line from chainage ``s0`` to its end, then a straight extension (ASSUMED) to ``length``."""
    L = al.length
    sl = slice_alignment(al, s0, L, "OTT.ref")
    els = list(sl.elements)
    if length > sl.length + 1e-6:
        p = sl.at(sl.length)
        els.append(HorizontalElement("straight", length - sl.length, 0.0, 0.0, sl.length, p.x, p.y, p.heading))
    z = _PiecewiseLinear([0.0, max(length, sl.length)], [0.0, 0.0])
    return Alignment(els, z, z, [(0.0, math.inf)], 0.0, "OTT.ref", {"note": "fitted NRWN line, then ASSUMED straight extension"})


def ottawa_building_chainage(al: Alignment, doc: dict) -> tuple[float, float]:
    """(chainage, left offset) of the Ottawa station building (wikipedia-ottawa-station coordinates) on the fitted line."""
    from .georef import LocalPlane
    bx, by = LocalPlane(*doc["source"]["origin_lonlat"]).fwd(*OTT_BUILDING_LONLAT)
    L = al.length
    s = min((al.at(L - k).s for k in range(0, 3000, 5)), key=lambda t: (al.at(t).x - bx) ** 2 + (al.at(t).y - by) ** 2)
    for _ in range(5):
        p = al.at(s)
        s = min(L, max(0.0, s + (bx - p.x) * math.cos(p.heading) + (by - p.y) * math.sin(p.heading)))
    p = al.at(s)
    return s, -(bx - p.x) * math.sin(p.heading) + (by - p.y) * math.cos(p.heading)


def _ottawa_cp(al: Alignment, doc: dict, ott_sp: list, plat_len: float) -> CP:
    """Ottawa: T1 (building side, elevated platform) ... T5 platform tracks, T6-T8 yard (founder: 3 yard tracks); T8 is the
    fitted line and the approach. A west ladder T8->T7->...->T1 is laid on the curve so that the platforms are centred on
    the building (founder). Ladder type, gaps and yard spacing are ASSUMED."""
    nT = 5 + OTT_YARD_TRACKS
    gaps = list(ott_sp) + [OTT_YARD_SPACING] * OTT_YARD_TRACKS          # T1-T2 ... T4-T5, T5-T6, T6-T7, T7-T8
    lat = [0.0] * nT
    for i in range(nT - 2, -1, -1):
        lat[i] = lat[i + 1] + gaps[i]
    ts = TurnoutSpec.load(OTT_XO_SPEC)
    s_b, _ = ottawa_building_chainage(al, doc)

    def plan(s0):
        ref = _ottawa_reference(al, s0, al.length - s0 + 2000.0)
        u, xs = OTT_LEAD_IN, []
        for a_t in range(nT, 1, -1):
            b_t = a_t - 1
            sp = lat[b_t - 1] - lat[a_t - 1]
            lps = single_crossover(ts, sp, 0.0, True).length_ps_to_ps
            u_far = _u_of_s(ref, lat[a_t - 1], offset_chainage(ref, lat[a_t - 1], u) + lps)
            xs.append((a_t, b_t, u, u_far, sp))
            u = u_far + OTT_GAP
        return xs, u + 20.0      # joint OTT_GAP after the last crossover, platforms 20 m beyond it (as the straight ladders)

    s0 = s_b - plat_len / 2 - 700.0
    for _ in range(6):
        xs, u0 = plan(s0)
        s0 -= (s0 + u0 + plat_len / 2) - s_b
    xs, u0 = plan(s0)
    ref = _ottawa_reference(al, s0, u0 + plat_len + OTT_TAIL)
    cp = CP("OTT", "Ottawa", "terminal-ladder", s0, ref.length, lat, spacing=gaps, stops=True, ref=ref, approach=nT,
            yard=list(range(6, nT + 1)), status="ASSUMED layout (founder: 3 yard tracks, platforms centred on the building)")
    cp.ladder, cp.platforms_u0, cp.building_s = xs, u0, s_b
    return cp


def _index_tracks(cor: Corridor, cp: CP):
    for i in range(1, len(cp.lateral) + 1):
        pieces = []
        for eid, e in cor.net.edges.items():
            if not (eid == f"{cp.id}.T{i}" or eid.startswith(f"{cp.id}.T{i}.")) or "diag" in eid:
                continue
            u0, u1, v = cor.edge_u(cp, eid)
            if abs(v - cp.lateral[i - 1]) < 0.3 or len(cp.lateral) == 1:
                pieces.append((min(u0, u1), max(u0, u1), eid))
        cp.track_edges[i] = sorted(pieces)
