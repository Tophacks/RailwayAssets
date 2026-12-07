# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Signals, occupancy and aspect computation (rules R1-R4, R7)."""
from __future__ import annotations

from dataclasses import dataclass, field

from railwayassets.geometry.network import Route as NetRoute

from .aspects import Aspect, cascade
from .interlocking import Interlocking


@dataclass
class Signal:
    id: str
    edge: str                    # edge the signal stands on
    direction: int               # +1 / -1: direction of traffic it governs
    s: float                     # local chainage on that edge's alignment [m]
    protects: tuple              # edge ids of the section ahead that must be clear for a non-STOP aspect
    controlled: bool = True      # True: needs a set route; False: automatic block signal
    next_signal: str | None = None   # for automatic signals (controlled signals use their route's exit signal)
    side: str = "right"          # lineside position for models


Occupancy = dict   # edge id -> set of train ids


def occupied_edges(occ: Occupancy) -> set[str]:
    return {e for e, trains in occ.items() if trains}


def edges_covered(route: NetRoute, s_front: float, length: float) -> set[str]:
    """Edge ids covered by a train whose front is at route chainage ``s_front`` and which is ``length`` long."""
    lo, hi = max(0.0, s_front - length), min(route.length, s_front)
    out = set()
    for i, st in enumerate(route.steps):
        a, b = route.offsets[i], route.offsets[i + 1]
        if a < hi and b > lo:
            out.add(st.edge.id)
    return out


class SignalSystem:
    def __init__(self, il: Interlocking, signals: list[Signal]):
        self.il = il
        self.signals = {s.id: s for s in signals}

    def route_of(self, signal_id: str):
        for r in self.il.active.values():
            if r.entry_signal == signal_id:
                return r
        return None

    def aspect(self, signal_id: str, occupied: set[str] | frozenset = frozenset(), _seen=None) -> Aspect:
        sig = self.signals[signal_id]
        _seen = _seen or set()
        if signal_id in _seen:
            return Aspect.STOP
        _seen = _seen | {signal_id}
        occ = set(occupied)
        diverging = False
        nxt = sig.next_signal
        if sig.controlled:
            r = self.route_of(signal_id)
            if r is None or (r.edges & occ):                      # R1, R4
                return Aspect.STOP
            diverging, nxt = r.diverging, r.exit_signal
        if set(sig.protects) & occ:                               # R1
            return Aspect.STOP
        nasp = self.aspect(nxt, occ, _seen) if nxt else None      # R7: unknown next -> treated as STOP
        a = cascade(nasp, diverging)
        if diverging and (route := self.route_of(signal_id)) is not None and route.speed_limit is None:
            return Aspect.STOP                                    # a diverging route needs a designer-supplied speed limit
        return a

    def aspects(self, occupied=frozenset()) -> dict[str, Aspect]:
        return {sid: self.aspect(sid, occupied) for sid in self.signals}
