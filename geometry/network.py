# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Track network graph: alignments (edges) joined at nodes, switches, crossings and route resolution.

The existing ``Alignment`` API is untouched. An *edge* wraps one alignment (chainage increases from its start node
to its end node). A *route* is an ordered list of (edge, direction) steps; it presents the same query interface as an
``Alignment`` (``length``, ``at``, ``grade``, ``curvature``, ``elevation``, ``cant``, ``speed_limit``, ``sample``) so
physics and the viewer can follow it, and ``Route.to_alignment()`` builds a real ``Alignment`` for consumers that need
one. Reverse-direction steps are traversed with heading + pi, curvature, grade and cant negated.

Rules
* A **switch** at a node has a *toe* end and two *heel* ends (``normal``, ``reverse``). Entering at the toe a train
  takes the heel selected by ``position``. Entering at a heel it always leaves through the toe; if that heel is not the
  one the switch is set to, that is a **run-through** (reported in ``Route.warnings``; ``strict`` raises).
* A **crossing** (diamond) node pairs four ends; a train leaves through the end opposite to the one it entered.
* Any other node with two ends is a plain joint; one end is a buffer/terminal.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace

from .alignment import Alignment, HorizontalElement, TrackPoint, _PiecewiseLinear
from .turnouts import Crossover, Turnout, TurnoutSpec, branch_turnout, double_crossover, single_crossover

START, END = "start", "end"


class RouteError(Exception):
    pass


# ---------------------------------------------------------------------------------------------- alignment helpers
def slice_alignment(al: Alignment, s0: float, s1: float, name: str | None = None) -> Alignment:
    """Exact sub-alignment ``[s0, s1]`` (chainage restarts at 0). Curvature is linear in s, so cutting is exact."""
    if not (0.0 <= s0 < s1 <= al.length + 1e-9):
        raise ValueError("bad slice")
    els, s = [], 0.0
    for e in al.elements:
        a, b = max(s0, e.s0), min(s1, e.s0 + e.length)
        if b - a <= 1e-9:
            continue
        u0, u1 = a - e.s0, b - e.s0
        x, y = e.position(u0)
        els.append(HorizontalElement(e.kind, b - a, e.curvature(u0), e.curvature(u1), s, x, y, e.heading(u0)))
        s += b - a
    gs, gv = _cut(al.grade_fn, s0, s1)
    cs, cv = _cut(al.cant_fn, s0, s1)
    lim = [(max(0.0, a - s0), v) for a, v in al.speed_limits if a < s1]
    # keep the limit in force at s0
    inforce = al.speed_limit(s0)
    lim = [(0.0, inforce)] + [(a, v) for a, v in lim if a > 0.0]
    return Alignment(els, _PiecewiseLinear(gs, gv), _PiecewiseLinear(cs, cv), lim, al.elevation(s0), name or al.name, dict(al.metadata))


def offset_alignment(al: Alignment, d: float, name: str | None = None) -> Alignment:
    """Parallel track ``d`` m to the left (negative: right) of an alignment made of straights and constant-curvature
    arcs. Exact for those elements: an arc of curvature k becomes curvature k / (1 - k d) and length L (1 - k d).
    Clothoids are refused (their offset is not a clothoid). The result is flat with no speed limit."""
    els, s = [], 0.0
    for e in al.elements:
        if abs(e.k1 - e.k0) > 1e-12:
            raise ValueError("offset_alignment: clothoid elements are not supported")
        f = 1.0 - e.k0 * d
        if f <= 0.0:
            raise ValueError("offset_alignment: offset exceeds the radius of curvature")
        k = e.k0 / f if e.k0 else 0.0
        els.append(HorizontalElement(e.kind, e.length * f, k, k, s, e.x0 - d * math.sin(e.h0), e.y0 + d * math.cos(e.h0), e.h0))
        s += e.length * f
    z = _PiecewiseLinear([0.0, s], [0.0, 0.0])
    return Alignment(els, z, z, [(0.0, math.inf)], al.z0, name or f"{al.name}.off{d:g}", {"offset_of": al.name, "offset_m": d})


def offset_chainage(al: Alignment, d: float, s: float) -> float:
    """Chainage on ``offset_alignment(al, d)`` of the point abreast of chainage ``s`` of ``al``."""
    out = 0.0
    for e in al.elements:
        if s <= e.s0:
            break
        out += (min(s, e.s0 + e.length) - e.s0) * (1.0 - e.k0 * d)
    return out


def _is_straight(al: Alignment, s0: float, s1: float) -> bool:
    return all(e.k0 == 0.0 and e.k1 == 0.0 for e in al.elements if e.s0 < s1 - 1e-9 and e.s0 + e.length > s0 + 1e-9)


def bent_diagonal(base: Alignment, s_ps: float, c: Crossover, spec: TurnoutSpec, name: str, step: float = 1.0) -> Alignment:
    """Crossover diagonal placed on a CURVED base track by curvilinear mapping: a point (x, y) of the straight-frame
    diagonal goes to base(s_ps + x) + y * left normal. The far end therefore lands exactly on the parallel track
    ``offset_alignment(base, spacing)`` abreast of base chainage ``s_ps + L``. The bent diagonal is rebuilt as short
    constant-curvature arcs (``step`` m) whose start points and headings are exact; on a straight base it reproduces
    the straight-frame diagonal. Geometry status: a curvilinear approximation of a curved crossover, not a
    manufacturer's curved-turnout design."""
    diag = c.diagonals[0]
    Ld = diag.length
    n = max(2, math.ceil(Ld / step))
    # uniform samples plus the straight-frame element boundaries (where its curvature jumps), so no arc spans a kink
    ts = sorted({round(Ld * i / n, 9) for i in range(n + 1)} | {round(e.s0, 9) for e in diag.elements if 0.0 < e.s0 < Ld})
    n = len(ts) - 1

    def pose(t):
        q = diag.at(t)                       # straight frame: x along the base, y to the left, heading th
        b = base.at(s_ps + q.x)
        nx, ny = -math.sin(b.heading), math.cos(b.heading)
        px, py = b.x + q.y * nx, b.y + q.y * ny
        # d/dt = T * cos(th) * (1 - k y) + n * sin(th)
        f = math.cos(q.heading) * (1.0 - b.curvature * q.y)
        g = math.sin(q.heading)
        h = math.atan2(math.sin(b.heading) * f + ny * g, math.cos(b.heading) * f + nx * g)
        return px, py, h, math.hypot(f, g)

    P = [pose(t) for t in ts]
    els, s = [], 0.0
    for i in range(n):
        (x0, y0, h0, v0), (x1, y1, h1, v1) = P[i], P[i + 1]
        vm = pose(0.5 * (ts[i] + ts[i + 1]))[3]
        ln = (ts[i + 1] - ts[i]) * (v0 + 4 * vm + v1) / 6.0          # Simpson: arc length of the mapped piece
        dh = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
        k = dh / ln
        els.append(HorizontalElement("arc" if k else "straight", ln, k, k, s, x0, y0, h0))
        s += ln
    z = _PiecewiseLinear([0.0, s], [0.0, 0.0])
    return Alignment(els, z, z, list(diag.speed_limits), base.at(s_ps).z, name, {"crossover": spec.id, "bent_on_curve": True})


def _cut(fn: _PiecewiseLinear, s0, s1):
    pts = [(s0, fn(s0))] + [(a - 0.0, v) for a, v in zip(fn.s, fn.v) if s0 < a < s1] + [(s1, fn(s1))]
    return [p[0] - s0 for p in pts], [p[1] for p in pts]


def _reverse_element(e: HorizontalElement, total: float) -> HorizontalElement:
    x1, y1 = e.position(e.length)
    return HorizontalElement(e.kind, e.length, -e.curvature(e.length), -e.k0, total - e.s0 - e.length, x1, y1,
                             e.heading(e.length) + math.pi)


# ---------------------------------------------------------------------------------------------- graph elements
@dataclass
class Edge:
    id: str
    alignment: Alignment
    start_node: str
    end_node: str

    def node(self, end: str) -> str:
        return self.start_node if end == START else self.end_node


@dataclass
class Switch:
    node: str
    toe: tuple          # (edge id, END or START): edge end at the toe
    normal: tuple       # heel end set for the straight/main route
    reverse: tuple      # heel end set for the diverging route
    position: str = "normal"
    turnout: str = ""

    @property
    def heels(self):
        return {"normal": self.normal, "reverse": self.reverse}

    def set(self, position: str):
        if position not in ("normal", "reverse"):
            raise ValueError(position)
        self.position = position


@dataclass
class Crossing:
    node: str
    pairs: tuple        # ((end_a, end_b), (end_c, end_d)): ends that continue into each other


@dataclass
class Step:
    edge: Edge
    direction: int      # +1 along the edge's chainage, -1 against it


class Route:
    """An ordered path through the network, with a continuous route chainage."""

    def __init__(self, steps: list[Step], warnings: list[str] | None = None, name: str = "route"):
        if not steps:
            raise RouteError("empty route")
        self.steps = steps
        self.warnings = list(warnings or [])
        self.name = name
        self.offsets = list(itertools.accumulate([0.0] + [st.edge.alignment.length for st in steps]))

    @property
    def length(self) -> float:
        return self.offsets[-1]

    @property
    def edge_ids(self) -> list[str]:
        return [s.edge.id for s in self.steps]

    @property
    def has_runthrough(self) -> bool:
        return any(w.startswith("run-through") for w in self.warnings)

    def locate(self, s: float) -> tuple[Step, float, float]:
        """(step, local chainage on that edge's alignment, chainage within the step) for route chainage ``s``."""
        s = min(max(s, 0.0), self.length)
        i = max(0, min(len(self.steps) - 1, _bisect(self.offsets, s) - 1))
        st = self.steps[i]
        u = s - self.offsets[i]
        L = st.edge.alignment.length
        return st, (u if st.direction > 0 else L - u), u

    def at(self, s: float) -> TrackPoint:
        st, ls, _ = self.locate(s)
        p = st.edge.alignment.at(ls)
        if st.direction > 0:
            return replace(p, s=s)
        return TrackPoint(s, p.x, p.y, p.z, p.heading + math.pi, -p.curvature, -p.grade, -p.cant, p.speed_limit)

    def grade(self, s):
        return self.at(s).grade

    def elevation(self, s):
        return self.at(s).z

    def cant(self, s):
        return self.at(s).cant

    def curvature(self, s):
        return self.at(s).curvature

    def speed_limit(self, s):
        return self.at(s).speed_limit

    def sample(self, step: float = 1.0):
        n = max(2, int(math.ceil(self.length / step)) + 1)
        return [self.at(i * self.length / (n - 1)) for i in range(n)]

    def joint_gaps(self) -> list[tuple[float, float, float]]:
        """Per joint: (route chainage, position gap [m], heading change [rad]) between consecutive steps."""
        out = []
        for i in range(1, len(self.steps)):
            s = self.offsets[i]
            a, b = self.at(s - 1e-9), self.at(s + 1e-9)
            dh = (b.heading - a.heading + math.pi) % (2 * math.pi) - math.pi
            out.append((s, math.hypot(b.x - a.x, b.y - a.y), dh))
        return out

    def to_alignment(self) -> Alignment:
        """A real ``Alignment`` following this route (elements keep their own start poses, so small joint gaps and the
        switch-angle heading kink are preserved rather than hidden)."""
        els, gs, gv, cs, cv, lim = [], [], [], [], [], []
        for i, st in enumerate(self.steps):
            al, off = st.edge.alignment, self.offsets[i]
            L = al.length
            if st.direction > 0:
                els += [replace(e, s0=e.s0 + off) for e in al.elements]
                g = list(zip(al.grade_fn.s, al.grade_fn.v)); c = list(zip(al.cant_fn.s, al.cant_fn.v)); sl = al.speed_limits
                gs += [off + a for a, _ in g]; gv += [v for _, v in g]; cs += [off + a for a, _ in c]; cv += [v for _, v in c]
                lim += [(off + a, v) for a, v in sl]
            else:
                els += [replace(_reverse_element(e, L), s0=_reverse_element(e, L).s0 + off) for e in reversed(al.elements)]
                g = [(L - a, -v) for a, v in zip(al.grade_fn.s, al.grade_fn.v)][::-1]
                c = [(L - a, -v) for a, v in zip(al.cant_fn.s, al.cant_fn.v)][::-1]
                gs += [off + a for a, _ in g]; gv += [v for _, v in g]; cs += [off + a for a, _ in c]; cv += [v for _, v in c]
                sl = al.speed_limits
                ends = [a for a, _ in sl[1:]] + [L]
                lim += sorted((off + L - e_, v) for (a, v), e_ in zip(sl, ends))
        z0 = self.steps[0].edge.alignment.elevation(0.0 if self.steps[0].direction > 0 else self.steps[0].edge.alignment.length)
        return Alignment(els, _PiecewiseLinear(_mono(gs), gv), _PiecewiseLinear(_mono(cs), cv), sorted(lim) or [(0.0, math.inf)],
                         z0, self.name, dict(route=self.edge_ids))


def _mono(xs):
    out, last = [], -math.inf
    for x in xs:
        last = max(last, x)
        out.append(last)
    return out


def _bisect(a, x):
    import bisect
    return bisect.bisect_right(a, x)


# ---------------------------------------------------------------------------------------------- network
class TrackNetwork:
    def __init__(self, name: str = "network"):
        self.name = name
        self.edges: dict[str, Edge] = {}
        self.switches: dict[str, Switch] = {}       # by node id
        self.crossings: dict[str, Crossing] = {}
        self._n = 0

    # ---- construction
    def add_edge(self, edge_id: str, alignment: Alignment, start_node: str, end_node: str) -> Edge:
        if edge_id in self.edges:
            raise ValueError(f"duplicate edge {edge_id}")
        self.edges[edge_id] = Edge(edge_id, alignment, start_node, end_node)
        return self.edges[edge_id]

    def ends_at(self, node: str) -> list[tuple[str, str]]:
        out = []
        for e in self.edges.values():
            if e.start_node == node:
                out.append((e.id, START))
            if e.end_node == node:
                out.append((e.id, END))
        return out

    def nodes(self) -> set[str]:
        return {n for e in self.edges.values() for n in (e.start_node, e.end_node)}

    def _split(self, edge_id: str, s: float, node: str, a_id: str | None = None, b_id: str | None = None):
        e = self.edges.pop(edge_id)
        a_id, b_id = a_id or f"{edge_id}.a", b_id or f"{edge_id}.b"
        a = self.add_edge(a_id, slice_alignment(e.alignment, 0.0, s, e.alignment.name + ".a"), e.start_node, node)
        b = self.add_edge(b_id, slice_alignment(e.alignment, s, e.alignment.length, e.alignment.name + ".b"), node, e.end_node)
        # references to the old edge's ends move to the matching new edge
        remap = lambda ref: ((a_id, START) if ref[1] == START else (b_id, END)) if ref[0] == edge_id else ref
        for sw in self.switches.values():
            sw.toe, sw.normal, sw.reverse = remap(sw.toe), remap(sw.normal), remap(sw.reverse)
        for cr in self.crossings.values():
            cr.pairs = tuple(tuple(remap(x) for x in pr) for pr in cr.pairs)
        return a, b

    def insert_turnout(self, edge_id: str, s_ps: float, spec: TurnoutSpec | str, left: bool = True, node: str | None = None,
                       tail: float = 150.0, diverging_id: str | None = None) -> Switch:
        """Insert a facing turnout (facing direction = increasing chainage of ``edge_id``) at chainage ``s_ps``.

        Splits the edge into ``<id>.a`` (toe side) and ``<id>.b`` (straight route), adds the diverging edge and a switch."""
        e = self.edges[edge_id]
        t = branch_turnout(e.alignment, s_ps, spec, left, tail, name=diverging_id or f"{edge_id}.div@{s_ps:g}")
        node = node or f"N{self._n}"; self._n += 1
        a, b = self._split(edge_id, s_ps, node)
        dnode = f"{node}.end"
        d = self.add_edge(diverging_id or f"{edge_id}.div@{s_ps:g}", t.diverging, node, dnode)
        sw = Switch(node, (a.id, END), (b.id, START), (d.id, START), "normal", t.spec.id)
        self.switches[node] = sw
        return sw

    def insert_crossover(self, edge_a: str, edge_b: str, s_ps: float, spec: TurnoutSpec | str, spacing: float,
                         left: bool = True, name: str = "xo", s_pb: float | None = None) -> tuple[Switch, Switch]:
        """Single crossover between two parallel tracks (edge_a at y = 0, edge_b at lateral offset ``spacing``), same
        direction. The diagonal leaves ``edge_a`` at ``s_ps`` and joins ``edge_b`` at ``s_ps + L`` (straight track:
        unchanged behaviour). On curved track give ``s_pb``, the chainage on ``edge_b`` abreast of ``s_ps + L`` on
        ``edge_a`` (see ``offset_chainage``); the diagonal is then bent onto the curve (``bent_diagonal``)."""
        spec = TurnoutSpec.load(spec) if isinstance(spec, str) else spec
        c = single_crossover(spec, spacing, 0.0, left)
        base = self.edges[edge_a].alignment
        if s_pb is None and _is_straight(base, s_ps, s_ps + c.length_ps_to_ps):
            al = self._placed_diagonal(base, s_ps, c, spec, f"{name}.diag", left)
            s_pb = s_ps + c.length_ps_to_ps
        else:
            # curved track (or explicit far-end chainage): curvilinear placement; edge_b must be parallel to edge_a
            al = bent_diagonal(base, s_ps, c, spec, f"{name}.diag")
            if s_pb is None:
                raise ValueError("insert_crossover on curved track needs s_pb (chainage of the far P.S. on edge_b)")
        na, nb = f"{name}.A", f"{name}.B"
        a1, a2 = self._split(edge_a, s_ps, na)
        b1, b2 = self._split(edge_b, s_pb, nb)
        d = self.add_edge(f"{name}.diag", al, na, nb)
        sw_a = Switch(na, (a1.id, END), (a2.id, START), (d.id, START), "normal", spec.id)
        sw_b = Switch(nb, (b2.id, START), (b1.id, END), (d.id, END), "normal", spec.id)
        self.switches[na], self.switches[nb] = sw_a, sw_b
        return sw_a, sw_b

    @staticmethod
    def _placed_diagonal(base: Alignment, s_ps: float, c: Crossover, spec: TurnoutSpec, name: str, left: bool) -> Alignment:
        """Move the crossover diagonal (built in the frame of a straight track at y = 0, heading 0, P.S. at x = 0) to
        the point of switch at chainage ``s_ps`` of ``base``."""
        diag = c.diagonals[0]
        pa = base.at(s_ps)
        ch, sn = math.cos(pa.heading), math.sin(pa.heading)
        els = [replace(e, x0=ch * e.x0 - sn * e.y0 + pa.x, y0=sn * e.x0 + ch * e.y0 + pa.y, h0=e.h0 + pa.heading)
               for e in diag.elements]
        return Alignment(els, diag.grade_fn, diag.cant_fn, diag.speed_limits, pa.z, name, {"crossover": spec.id})

    def insert_double_crossover(self, edge_a: str, edge_b: str, s_ps: float, spec: TurnoutSpec | str, spacing: float,
                                name: str = "dx") -> dict:
        """Double crossover (two single crossovers overlapping in an X; 'scissors' in the cited usage) between straight
        parallel tracks ``edge_a`` (y = 0) and ``edge_b`` (``spacing`` to the left). Four switches and one diamond
        crossing; the diagonals A->B and B->A are each split at the diamond. Returns the created node/edge ids."""
        spec = TurnoutSpec.load(spec) if isinstance(spec, str) else spec
        ab = single_crossover(spec, spacing, 0.0, True)
        ba = single_crossover(spec, spacing, 0.0, False)
        L = ab.length_ps_to_ps
        al_ab = self._placed_diagonal(self.edges[edge_a].alignment, s_ps, ab, spec, f"{name}.AB", True)
        al_ba = self._placed_diagonal(self.edges[edge_b].alignment, s_ps, ba, spec, f"{name}.BA", False)
        nA0, nB0, nA1, nB1, nX = f"{name}.A0", f"{name}.B0", f"{name}.A1", f"{name}.B1", f"{name}.X"
        a1, a_rest = self._split(edge_a, s_ps, nA0)
        b1, b_rest = self._split(edge_b, s_ps, nB0)
        a_mid, a2 = self._split(a_rest.id, L, nA1)
        b_mid, b2 = self._split(b_rest.id, L, nB1)
        half_ab, half_ba = al_ab.length / 2, al_ba.length / 2
        ab1, ab2 = slice_alignment(al_ab, 0.0, half_ab, f"{name}.AB.1"), slice_alignment(al_ab, half_ab, al_ab.length, f"{name}.AB.2")
        ba1, ba2 = slice_alignment(al_ba, 0.0, half_ba, f"{name}.BA.1"), slice_alignment(al_ba, half_ba, al_ba.length, f"{name}.BA.2")
        e_ab1 = self.add_edge(f"{name}.AB.1", ab1, nA0, nX); e_ab2 = self.add_edge(f"{name}.AB.2", ab2, nX, nB1)
        e_ba1 = self.add_edge(f"{name}.BA.1", ba1, nB0, nX); e_ba2 = self.add_edge(f"{name}.BA.2", ba2, nX, nA1)
        self.switches[nA0] = Switch(nA0, (a1.id, END), (a_mid.id, START), (e_ab1.id, START), "normal", spec.id)
        self.switches[nB0] = Switch(nB0, (b1.id, END), (b_mid.id, START), (e_ba1.id, START), "normal", spec.id)
        self.switches[nA1] = Switch(nA1, (a2.id, START), (a_mid.id, END), (e_ba2.id, END), "normal", spec.id)
        self.switches[nB1] = Switch(nB1, (b2.id, START), (b_mid.id, END), (e_ab2.id, END), "normal", spec.id)
        self.crossings[nX] = Crossing(nX, (((e_ab1.id, END), (e_ab2.id, START)), ((e_ba1.id, END), (e_ba2.id, START))))
        return dict(switches=[nA0, nB0, nA1, nB1], crossing=nX, edges_a=[a1.id, a_mid.id, a2.id], edges_b=[b1.id, b_mid.id, b2.id],
                    diagonals=[e_ab1.id, e_ab2.id, e_ba1.id, e_ba2.id], length=L)

    # ---- queries
    def _end_of(self, ref: tuple) -> str:
        return self.edges[ref[0]].node(ref[1])

    def other_end(self, ref: tuple) -> tuple:
        return (ref[0], END if ref[1] == START else START)

    def next_ends(self, entering: tuple) -> list[tuple[tuple, str | None]]:
        """Edge ends a train entering the node through ``entering`` (the edge end it arrives at) may leave by, as
        ``(leaving edge end, warning or None)``. ``leaving end`` is the end at the node (the train then runs away from it)."""
        node = self._end_of(entering)
        if node in self.switches:
            sw = self.switches[node]
            if entering == sw.toe:
                return [(sw.heels[sw.position], None)]
            for name, heel in sw.heels.items():
                if entering == heel:
                    if name == sw.position:
                        return [(sw.toe, None)]
                    return [(sw.toe, f"run-through at {node}: switch set {sw.position}, entered {name} heel")]
            raise RouteError(f"{entering} is not attached to switch {node}")
        if node in self.crossings:
            for a, b in self.crossings[node].pairs:
                if entering == a:
                    return [(b, None)]
                if entering == b:
                    return [(a, None)]
        others = [r for r in self.ends_at(node) if r != entering]
        return [(o, None) for o in others]

    def trace(self, edge_id: str, direction: int = +1, max_length: float = math.inf, strict: bool = False, name: str = "route") -> Route:
        """Follow the current switch positions from the start of ``edge_id`` in ``direction`` until a terminal, a loop,
        or ``max_length``."""
        steps, warns, seen = [], [], set()
        e = self.edges[edge_id]
        cur = (edge_id, direction)
        total = 0.0
        while cur is not None and total < max_length:
            if cur in seen:
                break
            seen.add(cur)
            ed = self.edges[cur[0]]
            steps.append(Step(ed, cur[1]))
            total += ed.alignment.length
            arrive = (cur[0], END if cur[1] > 0 else START)
            nxt = self.next_ends(arrive)
            if not nxt:
                break
            (leave, warn), = nxt[:1]
            if warn:
                if strict:
                    raise RouteError(warn)
                warns.append(warn)
            cur = (leave[0], +1 if leave[1] == START else -1)
        return Route(steps, warns, name)

    def find_paths(self, start: tuple, goal_edge: str | None = None, max_edges: int = 12) -> list[list[tuple]]:
        """All simple edge paths leaving ``start = (edge id, direction)`` that obey node topology, ignoring set switch
        positions; each path is a list of (edge id, direction). If ``goal_edge`` is given only paths reaching it."""
        out = []

        def walk(cur, path):
            arrive = (cur[0], END if cur[1] > 0 else START)
            node = self._end_of(arrive)
            options = []
            if node in self.switches:
                sw = self.switches[node]
                if arrive == sw.toe:
                    options = [sw.normal, sw.reverse]
                elif arrive in (sw.normal, sw.reverse):
                    options = [sw.toe]
            elif node in self.crossings:
                options = [o for o, _ in self.next_ends(arrive)]
            else:
                options = [o for o, _ in self.next_ends(arrive)]
            terminal = not options or len(path) >= max_edges
            if terminal and goal_edge is None:
                out.append(path)
            for o in options:
                nxt = (o[0], +1 if o[1] == START else -1)
                if nxt[0] in {p[0] for p in path}:
                    continue
                if goal_edge is not None and nxt[0] == goal_edge:
                    out.append(path + [nxt])
                    continue
                walk(nxt, path + [nxt])
        walk(start, [start])
        return out

    def required_positions(self, path: list[tuple]) -> dict[str, str]:
        """Switch positions required for a train to take ``path`` without run-through (facing switches fix the
        position; for trailing movements the switch must be set for the heel being used)."""
        need: dict[str, str] = {}
        for (eid, d), (nid, nd) in zip(path, path[1:]):
            arrive = (eid, END if d > 0 else START)
            node = self._end_of(arrive)
            if node in self.switches:
                sw = self.switches[node]
                leave = (nid, START if nd > 0 else END)
                if arrive == sw.toe:
                    pos = "normal" if leave == sw.normal else "reverse"
                else:
                    pos = "normal" if arrive == sw.normal else "reverse"
                if need.get(node, pos) != pos:
                    raise RouteError(f"path needs switch {node} in both positions")
                need[node] = pos
        return need

    def set_path(self, path: list[tuple]) -> dict[str, str]:
        need = self.required_positions(path)
        for n, p in need.items():
            self.switches[n].set(p)
        return need

    def route_from(self, path: list[tuple], name: str = "route") -> Route:
        return Route([Step(self.edges[e], d) for e, d in path], [], name)

    def validate(self, pos_tol: float = 0.05) -> list[str]:
        """Report node mismatches: edges meeting at a node must start/end at the same place (tolerance ``pos_tol``)."""
        problems = []
        for node in self.nodes():
            pts = []
            for eid, end in self.ends_at(node):
                al = self.edges[eid].alignment
                p = al.at(0.0 if end == START else al.length)
                pts.append((eid, p.x, p.y))
            for (a, ax, ay), (b, bx, by) in itertools.combinations(pts, 2):
                if math.hypot(ax - bx, ay - by) > pos_tol:
                    problems.append(f"node {node}: {a} and {b} are {math.hypot(ax - bx, ay - by):.3f} m apart")
        for node, sw in self.switches.items():
            for k in ("toe", "normal", "reverse"):
                if self._end_of(getattr(sw, k)) != node:
                    problems.append(f"switch {node}: {k} end is not at the node")
        return problems
