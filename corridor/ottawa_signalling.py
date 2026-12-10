# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Ottawa station signalling: fixed signals, the route table and a signal-box recorder for corridor runs.

The real Ottawa signal plan, signal names and rules are not available (BLOCKED). Everything here is a GENERIC, ASSUMED
plan laid over the assumed Ottawa track layout in ``corridor.network`` (west ladder T8 -> T1, platform tracks T1-T5, yard T6-T8):

* ``H``  home signal on the approach (T8), governing movements INTO the station (eastbound, direction +1).
* ``D1``-``D8`` departure (starting) signals at the west end of each track's standing area, governing movements OUT (westbound, -1).
* Routes: ``H-Tn`` (arrival into track n) and ``Dn-L`` (departure from track n onto the line).

Aspects use the project's generic rule set (``signalling.aspects`` R1-R7). A signal shows a proceed aspect only while a route through
it is set and locked by the interlocking, the train it was set for has not yet passed it, and no other train is on the route ahead.
Diverging routes (any switch reversed) show at most RESTRICTING (R3); a route ending at a buffer stop or at the next block shows APPROACH.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from signalling.aspects import Aspect
from signalling.interlocking import Interlocking

HOME_U = 5.0          # ASSUMED: home signal 5 m inside the station window, 15 m before the first switch of the ladder
DEP_U = 585.0         # ASSUMED: departure signals 6 m east of the joint at u = 579 m that ends the ladder on every track
STATUS = "ASSUMED: generic signal plan; the real Ottawa signals, names and rules are BLOCKED"


@dataclass
class FixedSignal:
    id: str
    kind: str                 # home | departure
    track: int
    edge: str
    s: float                  # metres from the edge start
    direction: int            # +1 into the station (eastbound), -1 out (westbound)
    u: float                  # station window coordinate
    xy: tuple = ()
    heading: float = 0.0      # heading of the track at the signal, in the signal's direction of traffic [rad]
    lateral: float = 0.0


@dataclass
class FixedRoute:
    id: str
    entry: str
    exit: str
    path: list
    positions: dict = field(default_factory=dict)
    diverging: bool = False
    length_m: float = 0.0        # from the signal to the end of the route (buffer stop or station limit)


def signals(cor) -> list[FixedSignal]:
    import math
    cp = cor.cps["OTT"]
    out = []

    def make(sid, kind, track, u, d):
        eid, _, _ = cor.edge_at(cp, track, u)
        s = cor.local_s(cp, eid, u)
        p = cor.net.edges[eid].alignment.at(s)
        h = p.heading if d > 0 else p.heading + math.pi
        return FixedSignal(sid, kind, track, eid, round(s, 2), d, u, (round(p.x, 2), round(p.y, 2)), round(h, 5), cp.lateral[track - 1])

    out.append(make("H", "home", cp.approach, HOME_U, +1))
    for t in range(1, len(cp.lateral) + 1):
        out.append(make(f"D{t}", "departure", t, DEP_U, -1))
    return out


def _shortest(net, start, goal_edge, d):
    ps = [p for p in net.find_paths(start, goal_edge, max_edges=16) if p[-1][1] == d]
    return min(ps, key=lambda p: sum(net.edges[e].alignment.length for e, _ in p), default=None)


def routes(cor, sigs: list[FixedSignal] | None = None) -> tuple[list[FixedRoute], Interlocking]:
    """The fixed route table on a private interlocking (it never touches the corridor's live interlocking)."""
    cp = cor.cps["OTT"]
    sigs = sigs or signals(cor)
    by = {s.id: s for s in sigs}
    il = Interlocking(cor.net)
    out = []
    line = next(e for e in cor.net.edges if e.startswith("SEC.") and e.endswith("-OTT"))
    for t in sorted({t for p in cp.platforms for t in p.serves} | set(cp.yard)):
        goal, _, _ = cor.edge_at(cp, t, cp.berth[(t, 1)])
        p = _shortest(cor.net, (by["H"].edge, 1), goal, 1)
        if p:
            out.append(("H", f"T{t}", p))
        sd = by[f"D{t}"]
        p = _shortest(cor.net, (sd.edge, -1), line, -1)
        if p:
            out.append((sd.id, "L", p))
    res = []
    for entry, exit_, path in out:
        path = [x for x in path if not x[0].startswith("SEC.")]          # a route ends at the station limit
        rid = f"{entry}-{exit_}"
        r = il.define_route(rid, path, entry, None)
        sg = by[entry]
        first = cor.net.edges[path[0][0]].alignment.length
        behind = (first - sg.s) if sg.direction < 0 else sg.s          # part of the signal's edge behind the signal
        length = sum(cor.net.edges[e].alignment.length for e, _ in path) - behind
        res.append(FixedRoute(rid, entry, exit_, path, dict(r.positions), r.diverging, round(length, 1)))
    return res, il


def route_table(cor) -> dict:
    sigs = signals(cor)
    rts, il = routes(cor, sigs)
    conf = {}
    for i, a in enumerate(rts):
        for b in rts[i + 1:]:
            c = il.conflicts(a.id, b.id)
            if c:
                conf.setdefault(a.id, {})[b.id] = c
                conf.setdefault(b.id, {})[a.id] = c
    return {"status": STATUS,
            "signals": [{"id": s.id, "kind": s.kind, "track": s.track, "edge": s.edge, "s": s.s, "direction": s.direction, "u": s.u,
                         "xy": list(s.xy), "heading": s.heading} for s in sigs],
            "switches": sorted(n for n in cor.net.switches if n.startswith("OTT.")),
            "routes": [{"id": r.id, "entry": r.entry, "exit": r.exit, "diverging": r.diverging, "length_m": r.length_m,
                        "switches": {k: v for k, v in sorted(r.positions.items())}, "edges": [e for e, _ in r.path]} for r in rts],
            "conflicts": {a: sorted(v) for a, v in conf.items()}}


class OttawaRecorder:
    """Engine observer: records the Ottawa signal box (switch positions, signal aspects, track occupancy, routes) whenever it changes."""

    def __init__(self, cor):
        self.cor = cor
        self.cp = cor.cps["OTT"]
        self.sigs = signals(cor)
        self.switches = sorted(n for n in cor.net.switches if n.startswith("OTT."))
        self.tracks = list(range(1, len(self.cp.lateral) + 1))
        self.track_of = {eid: t for t in self.tracks for _, _, eid in self.cp.track_edges[t]}
        self.frames: list = []              # [t, switch bits, aspect digits, occupancy per track]
        self.log: list = []                 # [t, "proceed" | "stop", route, train]: a signal clears for a route / returns to STOP
        self.moves = {n: 0 for n in self.switches}
        self._last = None
        self._routes_on: dict = {}

    # which fixed route a live interlocking route corresponds to (by the signal it passes and where it ends)
    def _fixed_name(self, sig: FixedSignal, r) -> str:
        if sig.kind == "home":
            last = r.path[-1][0]
            return f"H-T{self.track_of.get(last, '?')}"
        return f"{sig.id}-L"

    def _signal_index(self, rt, sig):
        for i, st in enumerate(rt.steps):
            if st.edge.id == sig.edge and st.direction == sig.direction:
                el = st.edge.alignment.length
                return rt.offsets[i] + (sig.s if sig.direction > 0 else el - sig.s)
        return None

    def sample(self, eng):
        cover = {tr.id: eng.coverage(tr) for tr in eng.trains if tr.phase in ("standing", "moving")}
        owner = {tr.hop_id: tr for tr in eng.trains if tr.hop_id}
        asp, on = [], {}
        for sig in self.sigs:
            a = Aspect.STOP
            for rid, r in eng.il.active.items():
                if (sig.edge, sig.direction) not in r.path:
                    continue
                tr = owner.get(rid)
                if tr is None or tr.rt is None:
                    continue
                s_sig = self._signal_index(tr.rt, sig)
                if s_sig is None or tr.s > s_sig + 0.5:          # the train has passed the signal: back to STOP (R4)
                    continue
                k = r.path.index((sig.edge, sig.direction))
                ahead = {e for e, _ in r.path[k + 1:]}
                if any(ahead & c for tid, c in cover.items() if tid != tr.id):
                    continue
                a = Aspect.RESTRICTING if r.diverging else Aspect.APPROACH
                on[self._fixed_name(sig, r)] = tr.id
            asp.append(str(int(a)))
        occ = []
        for t in self.tracks:
            ids = sorted(tid for tid, c in cover.items() if any(self.track_of.get(e) == t for e in c))
            occ.append(",".join(ids))
        bits = "".join("1" if eng.net.switches[n].position == "reverse" else "0" for n in self.switches)
        if self._last and self._last[1] != bits:
            for i, (a, b) in enumerate(zip(self._last[1], bits)):
                if a != b:
                    self.moves[self.switches[i]] += 1
        for name, tid in on.items():
            if name not in self._routes_on:
                self.log.append([round(eng.t, 1), "proceed", name, tid])
        for name, tid in self._routes_on.items():
            if name not in on:
                self.log.append([round(eng.t, 1), "stop", name, tid])
        self._routes_on = on
        state = (bits, "".join(asp), occ)
        if self._last is None or self._last[1:] != state:
            self.frames.append([round(eng.t, 1), bits, "".join(asp), occ])
        self._last = (eng.t, *state)

    def result(self) -> dict:
        return {"status": STATUS, "signals": [s.id for s in self.sigs], "switches": self.switches, "tracks": self.tracks,
                "frames": self.frames, "log": self.log, "switch_moves": self.moves}
