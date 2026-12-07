# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Route interlocking over a ``TrackNetwork``: route definition, conflict analysis, locking (rules R4-R6)."""
from __future__ import annotations

from dataclasses import dataclass, field

from railwayassets.geometry.network import END, START, TrackNetwork


@dataclass
class Route:
    id: str
    path: list                       # [(edge id, direction)]
    entry_signal: str
    exit_signal: str | None = None
    speed_limit: float | None = None  # m/s, for diverging routes (supplied by the designer; no default is assumed)
    # derived
    positions: dict = field(default_factory=dict)     # switch node -> required position
    edges: frozenset = frozenset()
    crossings: frozenset = frozenset()
    diverging: bool = False


@dataclass
class RouteResult:
    granted: bool
    reasons: list[str] = field(default_factory=list)


class Interlocking:
    def __init__(self, network: TrackNetwork):
        self.net = network
        self.routes: dict[str, Route] = {}
        self.active: dict[str, Route] = {}         # route id -> route (set and locked)

    # ---- definition
    def define_route(self, route_id: str, path: list, entry_signal: str, exit_signal: str | None = None,
                     speed_limit: float | None = None) -> Route:
        positions = self.net.required_positions(path)
        edges = frozenset(e for e, _ in path)
        crossings = set()
        for (eid, d), (nid, nd) in zip(path, path[1:]):
            node = self.net.edges[eid].node(END if d > 0 else START)
            if node in self.net.crossings:
                crossings.add(node)
        diverging = False
        for node, pos in positions.items():
            sw = self.net.switches[node]
            first = path[0][0]
            # facing movement through a reverse switch is a diverging route; trailing movements are not restrictive here
            for (eid, d), (nid, nd) in zip(path, path[1:]):
                arrive = (eid, END if d > 0 else START)
                if self.net.edges[eid].node(arrive[1]) == node and arrive == sw.toe and pos == "reverse":
                    diverging = True
        r = Route(route_id, list(path), entry_signal, exit_signal, speed_limit, positions, edges, frozenset(crossings), diverging)
        self.routes[route_id] = r
        return r

    # ---- analysis (R6)
    def conflicts(self, a: str, b: str) -> list[str]:
        ra, rb = self.routes[a], self.routes[b]
        out = []
        for node in sorted(set(ra.positions) & set(rb.positions)):
            if ra.positions[node] != rb.positions[node]:
                out.append(f"switch {node}: {a} needs {ra.positions[node]}, {b} needs {rb.positions[node]}")
        for e in sorted(ra.edges & rb.edges):
            da = dict(ra.path)[e]
            db = dict(rb.path)[e]
            out.append(f"section {e}: shared ({'opposing' if da != db else 'same'} direction)")
        for x in sorted(ra.crossings & rb.crossings):
            out.append(f"diamond {x}: both routes cross it")
        return out

    def conflict_table(self) -> dict:
        ids = sorted(self.routes)
        return {(a, b): c for i, a in enumerate(ids) for b in ids[i + 1:] if (c := self.conflicts(a, b))}

    # ---- operation (R4, R5)
    def locked_switches(self) -> dict[str, str]:
        out = {}
        for r in self.active.values():
            out.update(r.positions)
        return out

    def request(self, route_id: str, occupied_edges: set[str] | frozenset = frozenset()) -> RouteResult:
        r = self.routes[route_id]
        if route_id in self.active:
            return RouteResult(True, ["already set"])
        reasons = []
        for rid, other in self.active.items():
            for c in self.conflicts(route_id, rid):
                reasons.append(f"conflicts with active route {rid}: {c}")
        for e in sorted(r.edges & set(occupied_edges)):
            reasons.append(f"section {e} is occupied")
        if reasons:
            return RouteResult(False, reasons)
        for node, pos in r.positions.items():
            self.net.switches[node].set(pos)
        self.active[route_id] = r
        return RouteResult(True)

    def release(self, route_id: str, occupied_edges: set[str] | frozenset = frozenset()) -> RouteResult:
        """Release a route. Refused while any of its sections is occupied (the train is still in it)."""
        r = self.routes[route_id]
        busy = sorted(r.edges & set(occupied_edges))
        if busy:
            return RouteResult(False, [f"section {e} is occupied" for e in busy])
        self.active.pop(route_id, None)
        return RouteResult(True)

    def can_move_switch(self, node: str, position: str, occupied_edges: set[str] | frozenset = frozenset()) -> RouteResult:
        sw = self.net.switches[node]
        reasons = []
        locked = self.locked_switches()
        if node in locked and locked[node] != position:
            owner = [r for r, rt in self.active.items() if node in rt.positions]
            reasons.append(f"switch {node} is locked {locked[node]} by route {owner[0]}")
        for ref in (sw.toe, sw.normal, sw.reverse):
            if ref[0] in set(occupied_edges):
                reasons.append(f"section {ref[0]} at the switch is occupied")
        return RouteResult(not reasons, reasons)

    def move_switch(self, node: str, position: str, occupied_edges=frozenset()) -> RouteResult:
        res = self.can_move_switch(node, position, occupied_edges)
        if res.granted:
            self.net.switches[node].set(position)
        return res
