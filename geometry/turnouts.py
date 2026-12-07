# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Turnout and crossover geometry from published plan-sheet data.

A turnout is a *diverging alignment that branches from a parent alignment*. The parent is not modified.

Construction (checked against the published spread tables in tests/geometry/test_turnouts.py):

* ``s_ps`` is the parent chainage of the point of switch (P.S.). The diverging **centre line** starts at the
  centre of the straight track at the P.S. (displaced by half a gauge along the switch-angle normal: the
  published gauge-line construction starts on the stock rail) with heading ``switch_angle`` towards the
  diverging side.
* ``switch_construction == "straight"`` (No. 8): a straight switch of ``switch_length`` at the switch angle, then
  the closure curve. ``"curved_from_point"`` (No. 15, 20): circular arcs start at the P.S.
* The published radius is the radius of the centre line; the outer diverging rail line has radius + gauge/2.
* The arcs turn through the published central angles; a tangent leads on past the point of tangency to the frog
  and beyond (length ``tail``). The frog (1/2 inch point) lies at ``s_ps + lead`` along the parent.

Source values live in specifications/track/turnouts.json with a source per value (Union Pacific Railroad
standard drawings; these are not AREMA tables). Nothing here is EMPIRICALLY VALIDATED.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from .alignment import Alignment, AlignmentBuilder

REPO = Path(__file__).resolve().parents[1]
SPEC_PATH = REPO / "specifications" / "track" / "turnouts.json"
GAUGE = 1.435


@dataclass(frozen=True)
class CurveSegment:
    radius: float          # centre-line radius [m]
    central_angle: float   # [rad]

    @property
    def length(self) -> float:
        return self.radius * self.central_angle


@dataclass(frozen=True)
class TurnoutSpec:
    id: str
    number: float
    rail: str
    frog_angle: float
    switch_length: float
    heel_spread: float
    switch_angle: float
    lead: float
    switch_construction: str
    segments: tuple
    spread_table: tuple            # ((distance from heel [m], gauge-line offset [m]), ...)
    sources: tuple
    source_discrepancy: str = ""
    gauge: float = GAUGE

    # ---- loading
    @classmethod
    def from_dict(cls, d: dict, gauge: float = GAUGE) -> "TurnoutSpec":
        v = lambda k: d[k]["value"]
        segs = tuple(CurveSegment(s["radius_centre_line"]["value"], s["central_angle"]["value"]) for s in d["curve_segments"])
        srcs = sorted({x for k in ("number", "frog_angle", "switch_length", "lead") for x in d[k]["sources"]})
        return cls(d["id"], v("number"), d.get("rail", ""), v("frog_angle"), v("switch_length"), v("heel_spread"),
                   v("switch_angle"), v("lead"), d["switch_construction"], segs,
                   tuple((r["distance_from_heel"]["value"], r["offset"]["value"]) for r in d["spread_table"]),
                   tuple(srcs), d.get("source_discrepancy", ""), gauge)

    @classmethod
    def load(cls, turnout_id: str, path: Path = SPEC_PATH) -> "TurnoutSpec":
        doc = json.loads(Path(path).read_text())
        for t in doc["turnouts"]:
            if t["id"] == turnout_id:
                return cls.from_dict(t, doc["gauge"]["value"])
        raise KeyError(turnout_id)

    @staticmethod
    def available(path: Path = SPEC_PATH) -> list[str]:
        return [t["id"] for t in json.loads(Path(path).read_text())["turnouts"]]

    # ---- derived
    @property
    def frog_angle_from_number(self) -> float:
        """Closed form for a frog number n (rail spread 1 in n along the frog centre line): 2 atan(1 / 2n)."""
        return 2.0 * math.atan(1.0 / (2.0 * self.number))

    @property
    def curve_end_heading(self) -> float:
        """Heading (relative to the parent) at the end of the published curve data."""
        return self.switch_angle + sum(s.central_angle for s in self.segments)

    @property
    def heading_residual(self) -> float:
        """Published frog angle minus the heading reached by the published curve data (0 if the sheet is consistent)."""
        return self.frog_angle - self.curve_end_heading

    @property
    def curve_length(self) -> float:
        """Arc length from the P.S. to the end of the curve data (including the straight switch, if any)."""
        extra = self.switch_length if self.switch_construction == "straight" else 0.0
        return extra + sum(s.length for s in self.segments)

    def _local_builder(self, name: str, sign: float, x0=0.0, y0=0.0, h0=0.0) -> AlignmentBuilder:
        b = AlignmentBuilder(name, x0=x0, y0=y0, heading0=h0 + sign * self.switch_angle)
        if self.switch_construction == "straight":
            b.straight(self.switch_length)
        for seg in self.segments:
            b.arc(seg.length, radius=seg.radius, left=(sign > 0))
        return b

    def rail_line_offset(self, x_from_ps: float) -> float:
        """Gauge-line offset of the outer diverging rail from the straight stock rail at distance ``x_from_ps`` along
        the stock rail (the quantity tabulated in the published spread layouts)."""
        a = self.diverging_local(tail=max(300.0, 2 * self.lead))
        # the rail line is the centre line pushed outwards by gauge/2 (it starts on the stock rail)
        lo, hi = 0.0, a.length
        for _ in range(80):                                   # x(s) is monotone: bisect on the rail line
            mid = 0.5 * (lo + hi)
            if self._rail_xy(a, mid)[0] < x_from_ps:
                lo = mid
            else:
                hi = mid
        return self._rail_xy(a, 0.5 * (lo + hi))[1]

    def _rail_xy(self, a: Alignment, s: float):
        p = a.at(s)
        g2 = self.gauge / 2.0
        # outward normal of the centre line (away from the centre of curvature = right of travel for a left turn)
        x, y = p.x + g2 * math.sin(p.heading), p.y - g2 * math.cos(p.heading)
        return x, y + g2          # y measured from the stock rail line, which lies g/2 below the centre line

    def centre_start(self) -> tuple[float, float]:
        """Start of the centre line in the frame of the parent (x along, y towards the diverging side), P.S. at origin."""
        g2 = self.gauge / 2.0
        return -g2 * math.sin(self.switch_angle), -g2 + g2 * math.cos(self.switch_angle)

    def diverging_local(self, tail: float = 100.0, name: str | None = None, left: bool = True) -> Alignment:
        sign = 1.0 if left else -1.0
        x0, y0 = self.centre_start()
        b = self._local_builder(name or self.id, sign, x0, sign * y0)
        if tail > 0:
            b.force_straight(tail)
        return b.build()


@dataclass
class Turnout:
    spec: TurnoutSpec
    parent: Alignment
    s_ps: float
    left: bool
    diverging: Alignment
    name: str = "turnout"

    @property
    def sign(self) -> float:
        return 1.0 if self.left else -1.0

    @property
    def s_frog_parent(self) -> float:
        return self.s_ps + self.spec.lead

    def frog_point(self) -> tuple[float, float]:
        """World position of the 1/2 inch frog point on the diverging centre line (at the parent chainage s_ps + lead)."""
        a = self.diverging
        lo, hi = 0.0, a.length
        t0 = self.parent.at(self.s_ps)
        u = (math.cos(t0.heading), math.sin(t0.heading))
        target = (self.parent.at(self.s_frog_parent).x - t0.x) * u[0] + (self.parent.at(self.s_frog_parent).y - t0.y) * u[1]
        proj = lambda s: (a.at(s).x - t0.x) * u[0] + (a.at(s).y - t0.y) * u[1]
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if proj(mid) < target else (lo, mid)
        p = a.at(0.5 * (lo + hi))
        return p.x, p.y

    def s_frog_diverging(self) -> float:
        fx, fy = self.frog_point()
        lo, hi = 0.0, self.diverging.length
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            p = self.diverging.at(mid)
            t = self.diverging.at(mid)
            if (p.x - fx) * math.cos(t.heading) + (p.y - fy) * math.sin(t.heading) < 0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def centre_separation_at_frog(self) -> float:
        """Distance of the diverging centre line from the straight (parent) centre line at the frog."""
        fx, fy = self.frog_point()
        p = self.parent.at(self.s_frog_parent)
        return abs(-(fx - p.x) * math.sin(p.heading) + (fy - p.y) * math.cos(p.heading))


def branch_turnout(parent: Alignment, s_ps: float, spec: TurnoutSpec | str, left: bool = True, tail: float = 150.0,
                   name: str | None = None) -> Turnout:
    """Create a turnout whose point of switch is at chainage ``s_ps`` of ``parent`` (facing direction = increasing chainage).

    Returns the diverging alignment as a new ``Alignment`` (chainage 0 at the point of switch, heading offset by the
    switch angle). The parent alignment is unchanged. Elevation continues from the parent at the P.S. (grade is held
    at the parent's grade at the P.S.; no vertical curves are added).
    """
    if isinstance(spec, str):
        spec = TurnoutSpec.load(spec)
    sign = 1.0 if left else -1.0
    t = parent.at(s_ps)
    x0, y0 = spec.centre_start()
    c, s = math.cos(t.heading), math.sin(t.heading)
    wx, wy = t.x + c * x0 - s * sign * y0, t.y + s * x0 + c * sign * y0
    b = spec._local_builder(name or f"{spec.id}@{s_ps:g}", sign, wx, wy, t.heading)
    b._z0 = t.z
    if tail > 0:
        b.force_straight(tail)
    b.grade(0.0, t.grade)
    b.metadata.update(turnout=spec.id, parent=parent.name, s_ps=s_ps, hand="left" if left else "right")
    return Turnout(spec, parent, s_ps, left, b.build(), name or b.name)


# ------------------------------------------------------------------------------------------------ crossovers
@dataclass
class Crossover:
    """Crossover between two parallel straight tracks, ``spacing`` apart (centre to centre).

    ``kind``: "single" (one diagonal) or "double" (two single crossovers overlapping in an X: a *double
    crossover*, also called *scissors* in the cited usage, meeting at one diamond).
    """
    kind: str
    spec: TurnoutSpec
    spacing: float
    diagonals: list = field(default_factory=list)       # connecting Alignments (chainage 0 at the first P.S.)
    s_ps: float = 0.0
    tangent_length: float = 0.0
    length_ps_to_ps: float = 0.0
    crossing_point: tuple | None = None                  # world (x, y) of the diamond (double only)
    crossing_angle: float = 0.0                          # between the diagonals at the diamond [rad]


def _half_displacement(spec: TurnoutSpec) -> tuple[float, float, float]:
    """(x advance, lateral displacement, heading) from the P.S. to the end of the curve data on the diverging line."""
    a = spec.diverging_local(tail=0.0)
    p = a.at(a.length) if a.length > 0 else a.at(0)
    x0, y0 = spec.centre_start()
    return p.x - x0, p.y - y0, p.heading


def single_crossover(spec: TurnoutSpec | str, spacing: float, s_ps: float = 0.0, left: bool = True,
                     name: str = "crossover") -> Crossover:
    """Diagonal from straight track A (y = 0, heading 0) to parallel straight track B at lateral offset ``spacing``.

    Built as the published turnout curve, a straight tangent of length ``T`` at the frog heading, and the mirror
    image of the curve. Closed form: ``T = (spacing - 2 y_c) / sin(phi)`` with ``y_c`` the lateral displacement
    over the curve data and ``phi`` the heading at its end.
    """
    if isinstance(spec, str):
        spec = TurnoutSpec.load(spec)
    xc, yc, phi = _half_displacement(spec)
    sign = 1.0 if left else -1.0
    phi_abs = phi
    T = (spacing - 2 * abs(yc)) / math.sin(phi_abs)
    if T < 0:
        raise ValueError("track spacing too small for this turnout (curves would overlap)")
    x0, y0 = spec.centre_start()
    b = AlignmentBuilder(name, x0=s_ps + x0, y0=sign * y0, heading0=sign * spec.switch_angle)
    if spec.switch_construction == "straight":
        b.straight(spec.switch_length)
    for seg in spec.segments:
        b.arc(seg.length, radius=seg.radius, left=left)
    b.force_straight(T)
    for seg in reversed(spec.segments):
        b.arc(seg.length, radius=seg.radius, left=not left)
    if spec.switch_construction == "straight":
        b.force_straight(spec.switch_length)
    al = b.build()
    xe = 2 * xc + T * math.cos(phi_abs)
    co = Crossover("single", spec, spacing, [al], s_ps, T, xe)
    return co


def double_crossover(spec: TurnoutSpec | str, spacing: float, s_ps: float = 0.0, name: str = "xover") -> Crossover:
    """Two single crossovers of opposite hand overlapping in an X (diamond at the midpoint).

    The A->B diagonal starts at the P.S. on track A (y = 0); the B->A diagonal starts at the same chainage on track B.
    They are mirror images about the line y = spacing / 2 and meet at the diamond at x = s_ps + L / 2 where L is the
    P.S.-to-P.S. length of one diagonal. The crossing angle is twice the heading of the straight tangent.
    """
    one = single_crossover(spec, spacing, s_ps, True, name + "_AB")
    two = single_crossover(spec, spacing, s_ps, False, name + "_BA")
    # shift B->A: starts at (s_ps, spacing) heading towards -y
    from dataclasses import replace
    els = [replace(e, y0=spacing + (e.y0 - 0.0)) for e in two.diagonals[0].elements]
    two.diagonals[0].elements[:] = els
    phi = _half_displacement(one.spec)[2]
    # the diagonals are mirror images about y = spacing/2: the diamond is on that line, at half the x extent
    xm = s_ps + one.length_ps_to_ps / 2 + one.spec.centre_start()[0]
    co = Crossover("double", one.spec, spacing, [one.diagonals[0], two.diagonals[0]], s_ps, one.tangent_length,
                   one.length_ps_to_ps, (xm, spacing / 2), 2 * phi)
    return co
