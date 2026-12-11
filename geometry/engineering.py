# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Engineering post-processing of sourced horizontal alignments (phase 5.2).

The geographic alignments fitted from NRWN centrelines are chains of straights and circular arcs: curvature jumps from 0 to
1/R at every tangent point, which no real track does (there is a transition curve) and which gives a vehicle an
infinite lateral jerk. This module derives an *engineered* alignment from a sourced one without touching the original:

* ``with_transitions`` bridges every curvature step or heading kink with two clothoids whose length is taken symmetrically
  from the two neighbouring elements; the sourced elements are re-anchored (see its docstring). Total chainage is
  preserved; position moves by decimetres around bridges (reported). Where an element is too short, the bridge is
  shortened and counted in ``bridges_length_limited``.
* ``estimate_cant`` adds cant (superelevation) from the equilibrium relation ``e = G v^2 k / g - unbalance``, clamped.

Cant, design speed, jerk and unbalance limits are **ESTIMATED engineering parameters** (no Canadian standard values were
available to this workstream); they are arguments, recorded in ``Alignment.metadata['engineering']``. Nothing here is a
survey value and nothing changes the sourced geographic centreline beyond the reported shift.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .alignment import Alignment, HorizontalElement, _PiecewiseLinear

G_ACC = 9.80665
EPS_K = 1e-7


@dataclass(frozen=True)
class TransitionParams:
    design_speed_ms: float = 160 / 3.6      # ESTIMATED: line speed upper bound used by railnet
    max_jerk_ms3: float = 0.35              # ESTIMATED comfort limit on lateral jerk
    min_length_m: float = 20.0              # ESTIMATED practical minimum
    max_fraction: float = 0.9               # at most this fraction of a neighbouring element may be consumed (both sides share)


def required_transition_length(dk: float, p: TransitionParams, v: float | None = None) -> float:
    v = p.design_speed_ms if v is None else v
    return max(p.min_length_m, v ** 3 * abs(dk) / p.max_jerk_ms3)


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def with_transitions(al: Alignment, params: TransitionParams = TransitionParams(), name: str | None = None) -> tuple[Alignment, dict]:
    """Return (engineered alignment, report). The input alignment is not modified.

    The sourced elements are *re-anchored*: each carries its own start pose, and consecutive elements meet with position
    gaps of a few centimetres and heading kinks of up to ~0.8 degrees (the NRWN fit joins straights and arcs without
    enforcing tangent continuity). Integrating curvature alone would therefore drift kilometres, so every retained piece
    ("core") keeps its sourced start pose, and each junction is bridged by two clothoids (curvature k_a -> k_m -> k_b)
    whose middle curvature is solved so that the heading turned equals the heading between the two core poses. This gives
    continuous curvature and continuous heading at both ends of the bridge; the position gap that remains is measured and
    reported (``max_joint_gap_m``).
    """
    els = al.elements
    n = len(els)
    h_end = lambda e, u: e.heading(u)
    bridges: dict[int, tuple[float, float, float]] = {}          # junction i -> (L, k_m, dtheta)
    take_start = [0.0] * n
    take_end = [0.0] * n
    limited = 0
    for i in range(n - 1):
        a, b = els[i], els[i + 1]
        # the pose and curvature the bridge starts from/ends at depend on how much is taken; first estimate with the planned length
        dh_src = _wrap(b.h0 - a.heading(a.length))              # heading kink already present in the sourced joint
        ka, kb = a.k1, b.k0
        if abs(kb - ka) < EPS_K and abs(dh_src) < 1e-5:
            continue
        L = params.min_length_m
        for _ in range(6):
            half = L / 2
            dth = (ka + kb) / 2 * L + dh_src                    # heading to turn through the bridge (step part + the kink)
            km = 2 * dth / L - (ka + kb) / 2
            dk = max(abs(km - ka), abs(kb - km))
            L = max(params.min_length_m, 2 * params.design_speed_ms ** 3 * dk / params.max_jerk_ms3)
        want = L
        room_a = a.length * params.max_fraction - take_start[i] - take_end[i]
        room_b = b.length * params.max_fraction - take_start[i + 1]
        if i + 2 < n and (abs(els[i + 2].k0 - b.k1) >= EPS_K or abs(_wrap(els[i + 2].h0 - b.heading(b.length))) >= 1e-5):
            room_b = b.length * params.max_fraction / 2 - take_start[i + 1]
        L = min(want, 2 * max(room_a, 0.0), 2 * max(room_b, 0.0))
        if L < want - 1e-9:
            limited += 1
        if L < 2.0:
            continue
        dth = (ka + kb) / 2 * L + dh_src
        bridges[i] = (L, 2 * dth / L - (ka + kb) / 2, dth)
        take_end[i] += L / 2
        take_start[i + 1] += L / 2
    out: list[HorizontalElement] = []
    s = 0.0
    for i, e in enumerate(els):
        u0, u1 = take_start[i], e.length - take_end[i]
        if u1 - u0 > 1e-9:
            x, y = e.position(u0)
            out.append(HorizontalElement(e.kind, u1 - u0, e.curvature(u0), e.curvature(u1), s, x, y, e.heading(u0)))
            s += u1 - u0
        if i in bridges:
            L, km, _ = bridges[i]
            ka = e.curvature(u1) if u1 - u0 > 1e-9 else e.k1
            kb = els[i + 1].curvature(take_start[i + 1])
            # start pose of the bridge: end of the previous core (as built, so the bridge is G1-continuous with it)
            pe = out[-1]
            x, y = pe.position(pe.length)
            h = pe.heading(pe.length)
            c1 = HorizontalElement("clothoid", L / 2, ka, km, s, x, y, h)
            x2, y2 = c1.position(c1.length)
            c2 = HorizontalElement("clothoid", L / 2, km, kb, s + L / 2, x2, y2, c1.heading(c1.length))
            out += [c1, c2]
            s += L
    eng = Alignment(out, al.grade_fn, al.cant_fn, al.speed_limits, al.z0, name or f"{al.name}.engineered", dict(al.metadata))
    # report: joint quality of the result, and the shift against the sourced centreline sampled every 10 m
    gaps, kinks, steps = [], [], []
    for a_, b_ in zip(out, out[1:]):
        x, y = a_.position(a_.length)
        gaps.append(math.hypot(x - b_.x0, y - b_.y0))
        kinks.append(abs(_wrap(a_.heading(a_.length) - b_.h0)))
        steps.append(abs(a_.k1 - b_.k0))
    shift = 0.0
    for k in range(int(al.length // 10) + 1):
        ss = min(k * 10.0, al.length)
        p, q = al.at(ss), eng.at(ss)
        shift = max(shift, math.hypot(p.x - q.x, p.y - q.y))
    pe_, qe_ = al.at(al.length), eng.at(eng.length)
    src_gaps = [math.hypot(a_.position(a_.length)[0] - b_.x0, a_.position(a_.length)[1] - b_.y0) for a_, b_ in zip(els, els[1:])]
    src_kinks = [abs(_wrap(a_.heading(a_.length) - b_.h0)) for a_, b_ in zip(els, els[1:])]
    report = dict(
        source_joints=n - 1, source_heading_kinks_over_1e5_rad=sum(1 for k in src_kinks if k > 1e-5),
        source_max_heading_kink_deg=round(math.degrees(max(src_kinks, default=0.0)), 4),
        source_curvature_steps=sum(1 for a_, b_ in zip(els, els[1:]) if abs(b_.k0 - a_.k1) >= EPS_K),
        source_max_joint_gap_m=round(max(src_gaps, default=0.0), 4),
        bridges_inserted=len(bridges), bridges_length_limited=limited,
        total_length_before_m=al.length, total_length_after_m=eng.length,
        max_joint_gap_m=round(max(gaps, default=0.0), 4), max_heading_kink_deg=round(math.degrees(max(kinks, default=0.0)), 5),
        max_curvature_step=max(steps, default=0.0),
        max_lateral_shift_m=round(shift, 4), end_drift_m=round(math.hypot(pe_.x - qe_.x, pe_.y - qe_.y), 4),
        params=dict(design_speed_ms=params.design_speed_ms, max_jerk_ms3=params.max_jerk_ms3, min_length_m=params.min_length_m),
        status="ESTIMATED engineering parameters; sourced centreline preserved within max_lateral_shift_m")
    eng.metadata["engineering"] = dict(report, derived_from=al.name)
    return eng, report


def estimate_cant(al: Alignment, speed_ms: float | None = None, max_cant_m: float = 0.125, unbalance_m: float = 0.075,
                  gauge_centres_m: float = 1.5) -> Alignment:
    """Alignment with cant from the equilibrium relation (ESTIMATED). Cant follows curvature, hence is linear on clothoids.

    ``speed_ms`` None uses each element's own speed limit when finite, else 160 km/h. The result is a new Alignment.
    """
    s_pts: list[float] = []
    v_pts: list[float] = []
    for e in al.elements:
        v = speed_ms if speed_ms is not None else (al.speed_limit(e.s0 + e.length / 2) if math.isfinite(al.speed_limit(e.s0 + e.length / 2)) else 160 / 3.6)
        def cant(k):
            c = gauge_centres_m * v * v * abs(k) / G_ACC - unbalance_m
            return math.copysign(min(max(c, 0.0), max_cant_m), k) if abs(k) > 0 else 0.0
        for s, k in ((e.s0, e.k0), (e.s0 + e.length, e.k1)):
            if s_pts and abs(s - s_pts[-1]) < 1e-9:
                if abs(v_pts[-1] - cant(k)) < 1e-9:
                    continue
                s += 1e-6                       # tiny step where adjacent elements disagree (kept monotone)
            s_pts.append(s)
            v_pts.append(cant(k))
    md = dict(al.metadata)
    md["cant"] = dict(status="ESTIMATED", max_cant_m=max_cant_m, unbalance_m=unbalance_m, gauge_centres_m=gauge_centres_m,
                      speed_ms=speed_ms)
    return Alignment(al.elements, al.grade_fn, _PiecewiseLinear(s_pts, v_pts), al.speed_limits, al.z0, al.name, md)
