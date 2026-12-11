# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Capacity benchmark of infrastructure variants on identical timetables, fleets and controller settings (phase 5.2).

This is NOT a railway physics or signalling engine and replaces neither: it is a deterministic, token-block *dispatching
benchmark* on the node/section structure of a built network. Run times per section come from the fitted section caps (which
already encode the existing physics runs, ``railnet/data/section_speeds.json`` and ``corridor/data/section_speeds.json``);
occupancy rules are the conservative single-track rules below. Results compare variants with each other. They are NOT predictions
of real VIA, GO or CN performance, and every number inherits the ESTIMATED / ASSUMED status of the inputs.

Rules (identical for every variant, ASSUMED):
* A *hop* runs from a node to the next node a train can wait at (a node with >= 2 tracks, or its terminal). Stops at single-track
  stations inside a hop happen while the train holds the whole hop (no overtaking or meeting there).
* A single-track section is held by one direction at a time; trains of the same direction follow at >= ``headway_s``.
* A double-track section carries each direction on its own track; same-direction trains follow at >= ``headway_s``.
* A node with ``tracks`` tracks holds at most ``tracks`` trains (stopped or waiting); a train may pass a stopped one only if a
  free track remains. Entering a hop reserves the end node first, so no hop can strand a train without a place to wait.
* Priority: longest waiting first, ties by scheduled departure then id (the same "controller setting" for every variant).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field

DEFAULT_KMH = 100.0


@dataclass
class Node:
    id: str
    x: float                 # metres along the line
    tracks: int
    stop: bool = True        # a station where trains may stop
    local: bool = True       # served by local (GO-like) trains
    via: bool = True         # served by long-distance (VIA-like) trains
    wait_cap: int = 0        # trains that can stand clear of the through line (0: use tracks)


@dataclass
class Segment:
    a: int
    b: int
    length: float
    mains: int
    run_s: float             # free run time at the fitted cap (same both ways)
    status: str = ""


@dataclass
class LineModel:
    name: str
    nodes: list[Node]
    segs: list[Segment]
    classification: str = "existing"
    notes: list[str] = field(default_factory=list)

    def passing(self, i: int) -> bool:
        n = self.nodes[i]
        return n.tracks >= 2 or i in (0, len(self.nodes) - 1)


@dataclass
class TrainPlan:
    id: str
    kind: str                # local | via
    origin: int
    dest: int
    depart_s: float
    dwell_s: float = 60.0


def _cap_at(ranges: list[dict], axis: str, x: float) -> float:
    for r in ranges:
        if r["axis"] == axis and r["x0"] <= x <= r["x1"]:
            return float(r["cap_kmh"])
    return DEFAULT_KMH


def from_railnet(rn, label: str, classification: str = "existing") -> LineModel:
    """Union - Sarnia chain from a built RailNet (window structure, mains from the (possibly patched) data, fitted caps)."""
    from railnet.operation import cap_ranges
    ranges = cap_ranges()
    sar = rn.data["lines"][1]
    wins = [w for w in rn.windows.values() if w.line in ("union", "toronto-sarnia")]
    wins.sort(key=lambda w: w.xc)
    x_union = rn.data["_x_union"]
    nodes = []
    for w in wins:
        st = w.station or {}
        is_pass = w.kind == "passing"
        # a passing siding holds as many ~350 m trains (12-car GO set, ASSUMED) as fit in its usable length, plus one on the main
        cap = int((w.tracks - 1) * max(1, w.middle // 350.0) + 1) if is_pass else w.tracks
        nodes.append(Node(w.id, w.xc - x_union, w.tracks, wait_cap=cap, stop=not is_pass,
                          local=(not is_pass) and w.kind != "terminal" or w.id == "UNI.union",
                          via=bool(st.get("via_stop", True)) and not is_pass))
    segs = []
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        mid = (a.x + b.x) / 2
        m = next(r["count"] for r in sar["main_tracks"] if r["from_x"] - 1e-6 <= mid <= r["to_x"] + 1e-6)
        L = b.x - a.x
        v = _cap_at(ranges, "railnet", x_union + mid) / 3.6
        segs.append(Segment(i, i + 1, L, m, L / v))
    return LineModel(label, nodes, segs, classification)


def from_corridor(cor, label: str, double_from: str | None = None, classification: str = "existing") -> LineModel:
    """Brockville - Ottawa chain from the existing corridor model. ``double_from`` (a control point id, e.g. "SF") makes every
    section from there to Ottawa two-track (HYPOTHETICAL experiment). NOTE: no double-track implementation exists in the corridor
    model on claude/integration-v0.2; this changes the benchmark structure only, not the corridor geometry or interlocking."""
    from railnet.operation import cap_ranges
    ranges = [r for r in cap_ranges() if r["axis"] == "corridor"]
    cps = sorted(cor.cps.values(), key=lambda c: c.s0)
    cps = [c for c in cps if not c.id.startswith("B") or c.id in ("BRK",)]
    nodes = [Node(c.id, c.s0 + c.length / 2, max(len(c.lateral), 1), stop=c.id in ("BRK", "SF", "FF", "OTT"), local=True, via=True) for c in cps]
    segs = []
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        mid = (a.x + b.x) / 2
        v = _cap_at(ranges, "corridor", mid) / 3.6
        L = b.x - a.x
        segs.append(Segment(i, i + 1, L, 1, L / v))
    if double_from:
        j0 = next(i for i, n in enumerate(nodes) if n.id == double_from)
        for k in range(j0, len(segs)):
            segs[k].mains = 2
    return LineModel(label, nodes, segs, classification)


@dataclass
class _T:
    plan: TrainPlan
    pos: int
    d: int
    state: str = "idle"          # idle | dwell | wait | run | done
    until: float = 0.0
    wait_since: float = 0.0
    hop: tuple | None = None
    arrived_s: float | None = None
    meet_flag: bool = False
    blocked_by: dict = field(default_factory=dict)


def simulate(model: LineModel, plans: list[TrainPlan], horizon_s: float = 14 * 3600, tick: float = 5.0, headway_s: float = 180.0) -> dict:
    nodes, segs = model.nodes, model.segs
    trains = [_T(p, p.origin, +1 if p.dest > p.origin else -1) for p in plans]
    held_at = [0] * len(nodes)                    # trains occupying a track at the node (waiting/dwelling/stopped)
    seg_dir = [0] * len(segs)                      # direction currently holding a single-track section
    seg_n = [0] * len(segs)
    seg_last = [[-1e9, -1e9] for _ in segs]        # last entry time per direction (0: +1, 1: -1)
    busy = [0.0] * len(segs)
    t = 0.0
    last_progress = 0.0
    conflicts = 0

    # single-track zones: maximal runs of single-track sections. Admission control (the same for every variant, ASSUMED): a train
    # may enter a zone only while the trains already inside are fewer than one more than the places they could wait to meet
    # (n interior passing places allow n + 1 trains, so every pair can meet). It is deadlock-avoiding and conservative.
    zones, k0 = [], None
    for k, sg in enumerate(segs + [Segment(-1, -1, 0, 2, 0)]):
        if sg.mains == 1 and k0 is None:
            k0 = k
        elif sg.mains != 1 and k0 is not None:
            zones.append((k0, k - 1))
            k0 = None
    zone_cap = {z: 1 + sum(max(nodes[n].tracks - 1, 0) for n in range(z[0] + 1, z[1] + 1) if model.passing(n)) for z in zones}

    def inside(z, tr):
        if tr.state in ("done", "idle"):
            return False
        if tr.state == "run":
            lo, hi = sorted(tr.hop)
            return lo <= z[1] and hi - 1 >= z[0]
        return z[0] < tr.pos <= z[1]

    def stops_at(tr: _T, i: int) -> bool:
        n = nodes[i]
        return i == tr.plan.dest or (n.stop and (n.local if tr.plan.kind == "local" else n.via))

    def hop_end(tr: _T) -> int:
        """A hop ends at the next node where a train can wait out of the way (>= 2 tracks, or the terminal/destination). Single-track
        stations inside a hop are served while the train holds the whole hop: it cannot be overtaken or met there."""
        i = tr.pos + tr.d
        while 0 <= i < len(nodes) and i != tr.plan.dest and not model.passing(i):
            i += tr.d
        return i

    def can_enter(tr: _T, now: float) -> tuple[bool, str]:
        j = hop_end(tr)
        lo, hi = sorted((tr.pos, j))
        di = 0 if tr.d > 0 else 1
        for k in range(lo, hi):
            s = segs[k]
            if s.mains == 1 and seg_n[k] and seg_dir[k] != tr.d:
                return False, f"opposing on section {k}"
            if now - seg_last[k][di] < headway_s:
                return False, "headway"
        for z in zones:
            enters = (tr.d > 0 and tr.pos == z[0] and j > z[0]) or (tr.d < 0 and tr.pos == z[1] + 1 and j < z[1] + 1)
            if enters and sum(1 for o in trains if o is not tr and inside(z, o)) >= zone_cap[z]:
                return False, "zone full"
        # Trains waiting at j to travel the opposite way are waiting for exactly this meet: they clear j as soon as this train has
        # passed, so they do not count against j's room (otherwise two opposing queues deadlock each other: a rule artefact).
        stay = sum(1 for o in trains if o is not tr and o.pos == j and o.state in ("dwell", "wait") and not (o.state == "wait" and o.d != tr.d))
        if stay >= (nodes[j].wait_cap or nodes[j].tracks):
            return False, f"node {nodes[j].id} full"
        return True, ""

    while t < horizon_s:
        moved = False
        order = sorted((tr for tr in trains if tr.state in ("idle", "wait")), key=lambda tr: (tr.wait_since if tr.state == "wait" else tr.plan.depart_s, tr.plan.depart_s, tr.plan.id))
        for tr in trains:
            if tr.state == "run" and t >= tr.until:
                lo, hi = sorted(tr.hop)
                for k in range(lo, hi):
                    seg_n[k] -= 1
                tr.pos = tr.hop[1]
                tr.hop = None
                moved = True
                if tr.pos == tr.plan.dest:
                    tr.state, tr.arrived_s = "done", t
                    held_at[tr.pos] -= 1                  # the set leaves the modelled line (to the yard or the next working)
                elif stops_at(tr, tr.pos):
                    tr.state, tr.until = "dwell", t + tr.plan.dwell_s
                else:
                    tr.state, tr.wait_since = "wait", t
            elif tr.state == "dwell" and t >= tr.until:
                tr.state, tr.wait_since = "wait", t
        for tr in order:
            if tr.state == "idle":
                if t < tr.plan.depart_s:
                    continue
                if held_at[tr.pos] >= (nodes[tr.pos].wait_cap or nodes[tr.pos].tracks):
                    continue
                held_at[tr.pos] += 1
                tr.state, tr.wait_since = "wait", max(t, tr.plan.depart_s)
            if tr.state != "wait":
                continue
            ok, why = can_enter(tr, t)
            if not ok:
                cause = ("opposing traffic on a single-track section" if why.startswith("opposing") else "headway" if why == "headway"
                         else "single-track zone at capacity (no place to meet)" if why == "zone full" else "no free track at " + why.split(" ")[1])
                tr.blocked_by[cause] = tr.blocked_by.get(cause, 0.0) + tick
                if why.startswith("opposing") and not tr.meet_flag:
                    tr.meet_flag = True
                    conflicts += 1                      # one conflict = one train held for a meet (counted once per wait episode)
                continue
            j = hop_end(tr)
            lo, hi = sorted((tr.pos, j))
            di = 0 if tr.d > 0 else 1
            run = sum(segs[k].run_s for k in range(lo, hi)) + sum(
                tr.plan.dwell_s for m in range(lo + 1, hi) if nodes[m].stop and (nodes[m].local if tr.plan.kind == "local" else nodes[m].via))
            for k in range(lo, hi):
                seg_n[k] += 1
                seg_dir[k] = tr.d
                seg_last[k][di] = t
                busy[k] += segs[k].run_s
            tr.meet_flag = False
            held_at[tr.pos] -= 1
            held_at[j] += 1
            tr.hop = (tr.pos, j)
            tr.state, tr.until = "run", t + run
            moved = True
        if moved:
            last_progress = t
        if all(tr.state == "done" for tr in trains):
            break
        if t - last_progress > 3600.0 and any(tr.state == "wait" for tr in trains) and not any(tr.state in ("run", "dwell") for tr in trains) and t > max(p.depart_s for p in plans):
            return dict(deadlock=True, t=t, **_metrics(model, plans, trains, busy, t, conflicts))
        t += tick
    return dict(deadlock=False, t=t, **_metrics(model, plans, trains, busy, t, conflicts))


def _free_time(model: LineModel, plan: TrainPlan) -> float:
    lo, hi = sorted((plan.origin, plan.dest))
    run = sum(model.segs[k].run_s for k in range(lo, hi))
    n_stops = sum(1 for i in range(lo + 1, hi) if model.nodes[i].stop and (model.nodes[i].local if plan.kind == "local" else model.nodes[i].via))
    return run + n_stops * plan.dwell_s


def _metrics(model, plans, trains, busy, t, conflicts):
    done = [tr for tr in trains if tr.arrived_s is not None]
    delays = [tr.arrived_s - tr.plan.depart_s - _free_time(model, tr.plan) for tr in done]
    by_cause: dict[str, float] = {}
    for tr in trains:
        for k, v in tr.blocked_by.items():
            by_cause[k] = by_cause.get(k, 0.0) + v
    span = max(max((tr.arrived_s for tr in trains if tr.arrived_s is not None), default=t), 1.0)
    util = [(i, b / span / max(model.segs[i].mains, 1)) for i, b in enumerate(busy)]       # share of the section's track-time in use
    top = sorted(util, key=lambda x: -x[1])[:3]
    return dict(
        trains=len(plans), completed=len(done), completion=round(len(done) / max(len(plans), 1), 4),
        mean_delay_s=round(sum(delays) / len(delays), 1) if delays else None, max_delay_s=round(max(delays), 1) if delays else None,
        total_delay_h=round(sum(delays) / 3600, 2), meet_conflicts=conflicts,
        hold_s_by_cause={k: round(v) for k, v in sorted(by_cause.items(), key=lambda kv: -kv[1])[:6]},
        busiest_sections=[dict(section=f"{model.nodes[model.segs[i].a].id}~{model.nodes[model.segs[i].b].id}", mains=model.segs[i].mains,
                               utilisation=round(u, 3)) for i, u in top],
        mean_section_utilisation=round(sum(u for _, u in util) / max(len(util), 1), 3),
    )


def railnet_scenario(model: LineModel, local_gap_s: float = 1800.0, local_hours: float = 8.0, via_trips: tuple = (0.0, 4 * 3600.0)) -> list[TrainPlan]:
    """Identical for every variant: GO-like locals Union - Kitchener every ``local_gap_s`` each way for ``local_hours``, and
    VIA-like long trains Union - Sarnia each way at ``via_trips``. ASSUMED demand: a stress scenario, not a timetable."""
    ids = {n.id: i for i, n in enumerate(model.nodes)}
    u, k, s = ids["UNI.union"], ids["SAR.kitchener"], ids["SAR.sarnia"]
    plans = []
    n = int(local_hours * 3600 // local_gap_s)
    for q in range(n):
        plans.append(TrainPlan(f"L{q:02d}E", "local", u, k, q * local_gap_s, 60.0))
        plans.append(TrainPlan(f"L{q:02d}W", "local", k, u, q * local_gap_s + 300.0, 60.0))
    for q, t0 in enumerate(via_trips):
        plans.append(TrainPlan(f"V{q}W", "via", u, s, t0 + 120.0, 120.0))
        plans.append(TrainPlan(f"V{q}E", "via", s, u, t0 + 600.0, 120.0))
    return plans


def corridor_scenario(model: LineModel, gap_s: float = 3600.0, trips: int = 6) -> list[TrainPlan]:
    """VIA-like trains Brockville <-> Ottawa hourly each way (ASSUMED; the VIA timetable is not used)."""
    ids = {n.id: i for i, n in enumerate(model.nodes)}
    b, o = ids["BRK"], ids["OTT"]
    plans = []
    for q in range(trips):
        plans.append(TrainPlan(f"C{q}N", "via", b, o, q * gap_s, 120.0))
        plans.append(TrainPlan(f"C{q}S", "via", o, b, q * gap_s + 900.0, 120.0))
    return plans
