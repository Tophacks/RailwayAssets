# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Independent engineering checks on a ``TrackNetwork`` / ``RailNet`` (phase 5.2).

These checks are deliberately separate from the construction code: they read only the finished graph and its alignments
(``Alignment.at``), so a defect in the builder cannot hide itself. Used by ``tests/geometry/test_engineering_validation.py``
and ``scripts/validate_infrastructure.py``.
"""
from __future__ import annotations

import collections
import math

from .network import END, START, TrackNetwork

TOL_GAP_M = 0.05
TOL_HEADING_RAD = math.radians(0.05)


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def _end_pose(net: TrackNetwork, eid: str, end: str):
    al = net.edges[eid].alignment
    p = al.at(0.0 if end == START else al.length)
    # outward heading: the direction of travel leaving the edge through this end
    h = p.heading if end == END else p.heading + math.pi
    k = p.curvature if end == END else -p.curvature
    return p.x, p.y, h, k


def joint_audit(net: TrackNetwork, check_curvature: bool = True) -> dict:
    """Position, heading and curvature continuity at every ordinary (degree-2) node and at every switch.

    At a switch the toe must continue tangentially into the normal heel; the reverse heel departs by at most the frog angle
    (reported, not a defect). Degree-1 nodes are open ends (reported as a count).
    """
    by_node: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for e in net.edges.values():
        by_node[e.start_node].append((e.id, START))
        by_node[e.end_node].append((e.id, END))
    rep = dict(curvature_steps_over_1e4=0, joints=0, open_ends=0, switches=0, crossings=0, max_gap_m=0.0, max_heading_deg=0.0, max_curvature_step=0.0,
               worst={}, defects=[])
    for node, ends in by_node.items():
        if node in net.crossings:
            rep["crossings"] += 1
            continue
        if node in net.switches:
            rep["switches"] += 1
            sw = net.switches[node]
            toe = _end_pose(net, *sw.toe)
            for name in ("normal", "reverse"):
                hp = _end_pose(net, *getattr(sw, name))
                gap = math.hypot(toe[0] - hp[0], toe[1] - hp[1])
                dh = abs(_wrap(toe[2] - hp[2] - math.pi))                  # outward headings of two collinear ends differ by pi
                rep["max_gap_m"] = max(rep["max_gap_m"], gap)
                if gap > TOL_GAP_M:
                    rep["defects"].append(f"switch {node} {name}: gap {gap:.3f} m")
                if name == "normal" and dh > math.radians(2.0):
                    rep["defects"].append(f"switch {node}: normal route turns {math.degrees(dh):.2f} deg at the points")
            continue
        if len(ends) == 1:
            rep["open_ends"] += 1
            continue
        if len(ends) != 2:
            rep["defects"].append(f"node {node}: {len(ends)} edges meet without a switch or crossing")
            continue
        a, b = (_end_pose(net, *ends[0]), _end_pose(net, *ends[1]))
        gap = math.hypot(a[0] - b[0], a[1] - b[1])
        dh = abs(_wrap(a[2] - b[2] - math.pi))
        dk = abs(a[3] + b[3])                                  # outward curvature of one + outward of the other should cancel
        rep["joints"] += 1
        if dk > 1e-4:
            rep["curvature_steps_over_1e4"] += 1
        for key, v in (("max_gap_m", gap), ("max_heading_deg", math.degrees(dh)), ("max_curvature_step", dk if check_curvature else 0.0)):
            if v > rep[key]:
                rep[key] = v
                rep["worst"][key] = node
        if gap > TOL_GAP_M:
            rep["defects"].append(f"node {node}: gap {gap:.3f} m")
        if dh > TOL_HEADING_RAD:
            rep["defects"].append(f"node {node}: heading kink {math.degrees(dh):.3f} deg")
    return rep


def radius_audit(net: TrackNetwork, sample: float = 25.0, min_radius_m: float = 150.0) -> dict:
    """Minimum radius and maximum rate of curvature change along every edge (curvature sampled every ``sample`` m)."""
    rmin, where = math.inf, None
    kmax_rate, rate_where = 0.0, None
    short = []
    for e in net.edges.values():
        al = e.alignment
        n = max(2, int(al.length / sample) + 1)
        prev = None
        for i in range(n + 1):
            s = al.length * i / n
            k = abs(al.at(s).curvature)
            if k > 1e-9 and 1 / k < rmin:
                rmin, where = 1 / k, e.id
            if prev is not None:
                rate = abs(k - prev) / (al.length / n)
                if rate > kmax_rate:
                    kmax_rate, rate_where = rate, e.id
            prev = k
        if any(abs(al.at(al.length * i / n).curvature) > 1 / min_radius_m for i in range(n + 1)):
            short.append(e.id)
    return dict(min_radius_m=rmin, min_radius_edge=where, max_curvature_rate_per_m=kmax_rate, max_rate_edge=rate_where,
                edges_below_min_radius=short, min_radius_limit_m=min_radius_m)


def parallel_spacing_audit(rn, expected_m: float | None = None, tol_m: float = 0.01) -> dict:
    """Track-centre spacing between adjacent tracks of each window (measured from alignments, not from the data file)."""
    exp = expected_m or rn.frame["spacing"]
    bad, worst = [], 0.0
    by_win: dict[str, dict[int, str]] = collections.defaultdict(dict)
    for eid, m in rn.meta.items():
        if m.get("window") and m.get("kind") in ("window-main", "window-loop"):
            by_win[m["window"]][m["track"]] = eid
    for w, tr in by_win.items():
        for t, eid in tr.items():
            if t + 1 in tr:
                a = rn.net.edges[eid].alignment
                b = rn.net.edges[tr[t + 1]].alignment
                mid = a.length / 2
                pa = a.at(mid)
                # perpendicular distance from the midpoint of a to the infinite line of b
                pb = b.at(min(b.length, mid))
                d = abs(-(pb.x - pa.x) * math.sin(pa.heading) + (pb.y - pa.y) * math.cos(pa.heading))
                worst = max(worst, abs(d - exp))
                if abs(d - exp) > tol_m:
                    bad.append((w, t, round(d, 3)))
    return dict(expected_m=exp, max_error_m=worst, windows=len(by_win), defects=bad)


def traversal_audit(rn, pairs: list[tuple[str, str]] | None = None) -> dict:
    """Every window must be reachable from its neighbour on a main track in BOTH directions through the graph (ignoring set
    switch positions: the interlocking decides which route is available, the graph says whether one exists)."""
    ids = list(rn.windows)
    pairs = pairs or list(zip(ids, ids[1:]))
    bad = []

    def first_edge(w, track, lo):
        eids = [e for e, m in rn.meta.items() if m.get("window") == w and m.get("track") == track and m.get("kind") in ("window-main", "window-loop")]
        return eids[0] if eids else None
    for a, b in pairs:
        ea, eb = first_edge(a, 1, True), first_edge(b, 1, True)
        if not ea or not eb:
            continue
        for src, dst, d in ((ea, eb, +1), (eb, ea, -1)):
            try:
                rn.shortest_path((src, d), dst)
            except KeyError:
                bad.append(f"{src} -> {dst} ({'up' if d > 0 else 'down'})")
    return dict(pairs=len(pairs), unreachable=bad)
