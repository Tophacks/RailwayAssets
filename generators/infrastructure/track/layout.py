# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Plan layout of a turnout (pure Python, no Blender): rail lines, switch points, frog, guard rails, ties.

Frame: the straight route runs along +x at y = 0 with the point of switch at x = 0; the diverging side is +y
(left-hand turnout). A right-hand turnout is the mirror image in y. Everything is derived from
``railwayassets.geometry.turnouts.TurnoutSpec`` (published geometry) so models and track geometry cannot disagree.

Published (UP std dwg 5008 sheet 1-2, No. 8 only): tie positions and lengths. Everything else here that is not in the
turnout spec is an ESTIMATE and is labelled in ``ESTIMATES`` (frog length scaled from No. 8's 8'-11", guard rail length,
switch-rod positions, tie spacing for No. 15/20).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from railwayassets.geometry.turnouts import GAUGE, TurnoutSpec

FT, IN = 0.3048, 0.0254
HEAD_HALF = 0.0349           # half head width of the 115RE-class section used by track.py (rail centre = gauge line + this)

#: values not taken from a published sheet for the selected turnout
ESTIMATES = {
    "frog_length": "No. 8 frog total length 8'-11\" (UP 5008 sheet 4) scaled in proportion to the frog number",
    "guard_rail_length": "3.0 m, typical visual length; no sheet value",
    "switch_rod_positions": "rod #1 17\" and rod #2 35\" further, from UP 5008 sheet 1 (No. 8), reused for other numbers",
    "tie_spacing_no15_no20": "0.50 m, within the 18-22 in spacings printed on the No. 8 sheet",
    "tie_lengths_no15_no20": "rule: next whole foot covering the rails plus 0.45 m each side (checked against the No. 8 sheet)",
}

# UP std dwg 5008 sheets 1-2: accumulative tie positions from tie #1 (feet-inches) and tie lengths (ft) by tie number group.
_NO8_POS_IN = [
    0, 20, 39.25, 59.5, 79.5, 100.5, 121.5, 142.5, 162.5, 183.5, 203, 223.5, 244.5, 264, 285, 307, 328, 349, 370, 391, 409, 427,
    451, 468, 487, 505, 525,
    # sheet 2 (ties 28-56) are listed from the sheet-1 origin
    544, 563, 582, 601, 621, 641, 661, 679, 698, 717, 737, 757, 775, 794, 813, 831, 850.5, 872, 892.5, 913, 931, 951, 972, 993,
    1012, 1033, 1054, 1075, 1096]
_NO8_LENGTHS_FT = ([9, 17, 17] + [9] * 7 + [10] * 18 + [11] * 6 + [12] * 5 + [13] * 6 + [14] * 4 + [15] * 4 + [16] * 4)
# tie 0 (9') precedes tie 1; positions above are for ties 0..55 (56 ties). Counts per sheet-3 bill: 1+2+7+18+6+5+6+4+4+4 = 57.


def no8_ties() -> list[tuple[float, float]]:
    """[(x from the point of switch [m], tie length [m])] as printed on UP std dwg 5008. Positions are transcribed from the
    sheet image and are accurate to about +/- 1 in (the printed accumulative spacings); lengths follow the bill of ties."""
    n = min(len(_NO8_POS_IN), len(_NO8_LENGTHS_FT))
    # the sheet's tie #1 sits 4 in behind the P.S. (dimension '4"' on sheet 1), tie 0 is 20 in earlier
    return [((p - 20) * IN + (-4 * IN), _NO8_LENGTHS_FT[i] * FT) for i, p in enumerate(_NO8_POS_IN[:n])]


@dataclass
class TurnoutLayout:
    spec: TurnoutSpec
    left: bool
    gauge: float
    rails: dict = field(default_factory=dict)         # name -> (N,2) polyline of rail CENTRE lines (x, y)
    switch_points: dict = field(default_factory=dict)  # name -> (N,2)
    frog_point: tuple = (0.0, 0.0)
    frog_polygon: np.ndarray = None
    guard_rails: dict = field(default_factory=dict)
    rods: list = field(default_factory=list)          # [(x, y_from, y_to)]
    ties: list = field(default_factory=list)          # [(x, y_centre, length, angle)]
    x_end: float = 0.0
    x_start: float = 0.0

    def mirrored(self):
        return -1.0 if not self.left else 1.0


def _polyline_at(al, s_values, g_off, side_sign):
    """Offset polyline of an alignment at lateral offset g_off (+ left of travel) for the given chainages."""
    pts = []
    for s in s_values:
        p = al.at(s)
        pts.append((p.x - g_off * math.sin(p.heading), p.y + g_off * math.cos(p.heading)))
    return np.array(pts)


def build_layout(spec: TurnoutSpec | str, left: bool = True, run_before: float = 12.0, run_after: float = 18.0,
                 step: float = 0.5) -> TurnoutLayout:
    if isinstance(spec, str):
        spec = TurnoutSpec.load(spec)
    g = spec.gauge
    lo = TurnoutLayout(spec, left, g)
    x_frog_lead = spec.lead
    x_end = x_frog_lead + run_after
    lo.x_start, lo.x_end = -run_before, x_end
    d = spec.diverging_local(tail=x_end * 1.5, left=True)
    # chainage along the centre line where the x-projection reaches the end
    s_end = _s_at_x(d, x_end)
    s_vals = np.linspace(0.0, s_end, max(8, int(s_end / step)))
    hw = g / 2 + HEAD_HALF
    # centre lines of the four rails (rail centre = gauge line shifted outward by half the head width)
    xs = np.array([-run_before, x_end])
    lo.rails["R_s"] = np.array([[xs[0], -hw], [xs[1], -hw]])
    lo.rails["L_s"] = np.array([[xs[0], hw], [xs[1], hw]])
    lo.rails["R_d"] = _polyline_at(d, s_vals, -hw, 1)       # right rail of the diverging track (starts on the stock rail)
    lo.rails["L_d"] = _polyline_at(d, s_vals, +hw, 1)       # left rail of the diverging track
    # frog point: where the gauge lines of R_d and L_s cross (the published 1/2 in point lies 6.5-10 in beyond it)
    gl_d = _polyline_at(d, s_vals, -g / 2, 1)
    k = int(np.argmax(gl_d[:, 1] >= g / 2))
    t = (g / 2 - gl_d[k - 1, 1]) / (gl_d[k, 1] - gl_d[k - 1, 1])
    fx = float(gl_d[k - 1, 0] + t * (gl_d[k, 0] - gl_d[k - 1, 0]))
    lo.frog_point = (fx, g / 2)
    # frog block: V polygon; length scaled with the frog number (ESTIMATE, see ESTIMATES)
    flen = (8 * FT + 11 * IN) * spec.number / 8.0
    a = spec.frog_angle
    back, front, w = 0.42 * flen, 0.58 * flen, 0.09
    lo.frog_polygon = np.array([[fx - back, g / 2 + w], [fx - back, g / 2 - w],
                                [fx + front, g / 2 - w + front * math.tan(a) * 0.0], [fx + front, g / 2 + w + front * math.tan(a)],
                                [fx, g / 2]])
    # switch points: from the P.S. to the heel, narrow blades following R_d / L_d lines (heel spread opens them)
    s_heel = _s_at_x(d, spec.switch_length)
    sp = np.linspace(0.0, s_heel, max(4, int(s_heel / 0.25)))
    lo.switch_points["P_R"] = _polyline_at(d, sp, -hw, 1) + np.array([0.0, 0.004])
    lo.switch_points["P_L"] = np.array([[0.0, hw - 0.004], [spec.switch_length, hw - 0.004]])
    # guard rail opposite the frog on the straight route (ESTIMATE length), inside the right rail
    gl = 3.0
    ygr = -hw + 2 * HEAD_HALF + 0.045
    lo.guard_rails["G_s"] = np.array([[fx - gl / 2, ygr], [fx + gl / 2, ygr]])
    lo.rods = [(17 * IN, -hw, 3 * hw), (17 * IN + 35 * IN, -hw, 3 * hw)]
    # ties: perpendicular to the straight route
    if spec.id == "up.no8-136lb":
        ties = no8_ties()
    else:
        ties, x = [], -9 * IN
        while x < x_end - 0.5:
            ties.append((x, 0.0))
            x += 0.50
        ties = [(x, 0.0) for x, _ in ties]
        out = []
        for x, _ in ties:
            ymax = max(float(np.interp(x, lo.rails["L_d"][:, 0], lo.rails["L_d"][:, 1])) if x > 0 else hw, hw)
            width = (ymax + hw + 2 * 0.45) if x > 0 else 2.59
            out.append((x, max(2.59, math.ceil(width / FT) * FT)))
        ties = out
    if run_before > 9 * IN:                      # plain 9 ft ties on the approach, 0.5 m pitch (ESTIMATED)
        xe = min(x for x, _ in ties) - 0.5
        while xe > -run_before - 0.3:
            ties = [(xe, 2.59)] + list(ties)
            xe -= 0.5
    for x, ln in ties:
        # tie centred so that one end is 0.45 m outside the right rail
        yc = -hw - 0.45 + ln / 2 if x > 0 else 0.0
        lo.ties.append((float(x), float(yc), float(ln), 0.0))
    if not left:
        lo = mirror(lo)
    return lo


def _s_at_x(al, x):
    lo, hi = 0.0, al.length
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if al.at(mid).x < x:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def mirror(lo: TurnoutLayout) -> TurnoutLayout:
    m = lambda a: a * np.array([1.0, -1.0])
    lo.rails = {k: m(v) for k, v in lo.rails.items()}
    lo.switch_points = {k: m(v) for k, v in lo.switch_points.items()}
    lo.guard_rails = {k: m(v) for k, v in lo.guard_rails.items()}
    lo.frog_point = (lo.frog_point[0], -lo.frog_point[1])
    lo.frog_polygon = m(lo.frog_polygon)
    lo.rods = [(x, -a, -b) for x, a, b in lo.rods]
    lo.ties = [(x, -y, ln, a) for x, y, ln, a in lo.ties]
    lo.left = False
    return lo
