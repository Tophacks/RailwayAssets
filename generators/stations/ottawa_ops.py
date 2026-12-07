# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Operations sandbox for the generic Ottawa station (pure Python; no Blender).

Combines: the station layout (platform positions), the turnout/network graph + interlocking (claude/turnouts-signalling), and the
longitudinal train model (claude/physics-advanced) driven by a simple stop-at-berth controller.

WHAT THIS IS: a deterministic time-stepped (1 s) sandbox in which trains arrive from the west, are routed over a generic crossover
ladder to a platform track, stop on a berth, dwell, and leave to the east.  Trains may be *parked* on a track (stabled, standing back
to back) or *wait* outside until a route is free.  Parked/waiting behaviour and arrivals are scenario parameters.

WHAT THIS IS NOT: Ottawa's real track layout, signalling, rules or timetable (all BLOCKED: no operating documents were available).
Speeds and gaps are ESTIMATED assumptions in the spec group ``operations_sim``.  Results compare scenarios; they do not predict reality.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field

from geometry.alignment import Alignment, AlignmentBuilder
from geometry.network import TrackNetwork
from railwayassets.physics import Simulation
from signalling.interlocking import Interlocking

from . import ottawa_layout as L

KMH = 1 / 3.6
CONSIST_ID = "via-rail.venture-standard-6"
X_WEST = -850.0
TRACK_LEN = 1700.0


def P(spec, name):
    return L.val(spec, "operations_sim", name)


# ---------------------------------------------------------------- network
def build_network(spec: dict | None = None):
    """Five parallel tracks joined by a west-end crossover ladder 1-2-3-4-5.  Returns (net, interlocking, routes)."""
    spec = spec or L.load_spec()
    lay = L.layout(spec)
    ys = lay.track_y
    net = TrackNetwork("ottawa-generic")
    for i, y in enumerate(ys, 1):
        net.add_edge(f"T{i}", AlignmentBuilder(f"T{i}", x0=X_WEST, y0=y).straight(TRACK_LEN).build(), f"W{i}", f"E{i}")
    sp = [ys[i + 1] - ys[i] for i in range(4)]
    tid = P(spec, "ladder_crossover_spec")
    from geometry.turnouts import TurnoutSpec, single_crossover
    ts = TurnoutSpec.load(tid)
    ch, c = [], P(spec, "ladder_first_crossover_chainage")
    for i in range(4):
        ch.append(c)
        c += single_crossover(ts, sp[i], 0.0, True).length_ps_to_ps + P(spec, "ladder_gap_between_crossovers")
    for i in (3, 2, 1, 0):                                     # east-most first so chainage origins stay shared
        net.insert_crossover(f"T{i + 1}", f"T{i + 2}" if i == 3 else f"T{i + 2}.a", ch[i], tid, sp[i], True, name=f"X{i + 1}{i + 2}")
    il = Interlocking(net)
    routes = {}
    lim = P(spec, "diverging_speed_limit") * KMH
    for k in range(1, 6):
        goal = next(e.id for e in net.edges.values() if e.end_node == f"E{k}")
        start = next(e.id for e in net.edges.values() if e.start_node == "W1")
        path = net.find_paths((start, +1), goal)[0]
        r = il.define_route(f"R{k}", path, "S_W", None, lim)
        routes[k] = dict(route_id=r.id, path=path, net_route=net.route_from(path, f"to_T{k}"), interlocking=r)
    return net, il, routes, lay


def x_to_s(route, x: float) -> float:
    """Route chainage where the (monotonic in x) route passes x."""
    lo, hi = 0.0, route.length
    for _ in range(60):
        m = (lo + hi) / 2
        if route.at(m).x < x:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


# ---------------------------------------------------------------- physics profiles
_CACHE: dict = {}


def run_profile(distance: float, v_max: float, stop: bool, spec: dict, v0: float = 0.0, dt: float = 0.05) -> list[float]:
    """Front position [m] at each whole second for a run of ``distance`` from rest, cruising at ``v_max``; if ``stop`` the train
    brakes to stand at ``distance`` (stops within a few metres: the controller's own error is reported, not hidden)."""
    key = (round(distance / 5) * 5, round(v_max, 2), stop)
    if key in _CACHE:
        base = _CACHE[key]
        return base if distance == key[0] else _rescale(base, distance, key[0])
    a_serv = json.loads((L.REPO / "specifications/vehicles/via-rail.siemens-venture-coach.json").read_text())["braking"]["service_brake_rate"]["value"]
    frac, lag = P(spec, "brake_plan_fraction"), P(spec, "brake_lag")
    D = key[0]
    sim = Simulation.from_ids(CONSIST_ID, Alignment.straight(D + 2000.0), dt=dt)
    sim.record = False

    def ctl(tr):
        d, v = D - tr.position, tr.velocity
        if stop:
            req = v * v / (2 * max(d - v * lag, 0.3))
            if req > frac * a_serv or (v > 0 and d < v * v / (2 * frac * a_serv) + v * lag):
                tr.set_throttle(0.0); tr.set_train_brake(min(1.0, max(req / a_serv, 0.3))); return
        tr.set_train_brake(0.0)
        tr.set_throttle(1.0 if v < v_max else 0.0)

    out = [0.0]
    while sim.time < 900.0:
        sim.advance(1.0, ctl)
        out.append(sim.position())
        if stop and sim.velocity() < 0.02 and sim.position() > 0.9 * D:
            break
        if not stop and sim.position() >= D:
            break
    _CACHE[key] = out
    return out


def _rescale(base, distance, d0):
    return base  # distance is rounded to 5 m by the caller; the berth error is reported against the real berth


# ---------------------------------------------------------------- scenario / sim
@dataclass
class Train:
    id: str
    arrive_t: float                 # time it first requests a route [s]
    dwell: float = 300.0            # [s] standing at the platform
    track: int | None = None        # requested track; None = first usable of ``Scenario.preference``
    length: float = 151.3           # design consist length (spec operations.design_consist_length)


@dataclass
class Parked:
    track: int
    front_x: float                  # x of the front end [m]
    length: float = 151.3
    label: str = "parked"


@dataclass
class Scenario:
    name: str
    description: str
    trains: list
    parked: list = field(default_factory=list)
    preference: tuple = (3, 2, 4, 5, 1)
    horizon: float = 4 * 3600.0


def _geom(route, s_front, length):
    """(non-final edge ids covered, (x_rear, x_front) on the final track edge or None) for a train at route chainage ``s_front``."""
    ids = route.edge_ids
    last = len(ids) - 1
    lo, hi = max(0.0, s_front - length), min(route.length, s_front)
    edges = set()
    for i, e in enumerate(ids[:-1]):
        if route.offsets[i] < hi and route.offsets[i + 1] > lo:
            edges.add(e)
    off = route.offsets[last]
    if hi > off and lo < route.length:
        a, b = max(lo, off), hi
        return edges, (route.at(a).x - (0.0 if lo >= off else 0.0), route.at(b).x) if a < b else None
    return edges, None


def _x_extent(route, s_front, length):
    """x of the rear and front of a train at ``s_front`` even when partly west of / beyond the network (extrapolated linearly)."""
    def x(s):
        return route.at(min(max(s, 0.0), route.length)).x + (s - min(max(s, 0.0), route.length))
    return x(s_front - length), x(s_front)


def simulate(sc: Scenario, spec: dict | None = None) -> dict:
    spec = spec or L.load_spec()
    net, il, routes, lay = build_network(spec)
    gap = P(spec, "standing_gap")
    v_app = P(spec, "approach_speed") * KMH
    v_lim = P(spec, "diverging_speed_limit") * KMH
    v_dep = P(spec, "departure_speed") * KMH
    plat = {t: p for p in lay.platforms for t in p["serves"]}
    margin = L.val(spec, "operations", "stop_margin_from_platform_end")
    parked = [dict(k=pk.track, rear=pk.front_x - pk.length, front=pk.front_x, label=pk.label) for pk in sc.parked]
    log: list = []
    waiting = sorted(sc.trains, key=lambda t: (t.arrive_t, t.id))
    active: dict = {}
    done: list = []
    noted: set = set()

    def state(excl=None):
        """Occupied non-final edges (set) and final-edge intervals per track at this instant."""
        edges: set = set()
        iv: dict = {k: [] for k in routes}
        for pk in parked:
            iv[pk["k"]].append((pk["rear"], pk["front"], pk["label"]))
        for tid, a in active.items():
            if tid == excl:
                continue
            e, f = _geom(a["route"], a["s"], a["train"].length)
            edges |= e
            if f:
                iv[a["k"]].append((f[0], f[1], tid))
        return edges, iv

    t = 0.0
    while t <= sc.horizon:
        # ---- move trains
        for tid, a in list(active.items()):
            tr = a["train"]
            if a["phase"] == "arriving":
                i = int(t - a["t0"]); prof = a["prof"]
                a["s"] = prof[min(i, len(prof) - 1)]
                if i >= len(prof) - 1:
                    a["phase"] = "dwelling"; a["t_stop"] = t; a["stop_err"] = round(a["s_berth"] - a["s"], 2)
                    log.append((t, tid, f"stopped on T{a['k']} ({a['stop_err']:+.2f} m from berth; negative = past it)"))
            elif a["phase"] == "dwelling" and t - a["t_stop"] >= tr.dwell:
                _, iv = state(excl=tid)
                xr, xf = _x_extent(a["route"], a["s"], tr.length)
                if not any(r0 > xf - 1e-6 for r0, f0, _ in iv[a["k"]]):
                    D = a["route"].length - a["s"] + tr.length
                    a["prof"] = run_profile(D, v_dep, False, spec); a["t1"] = t; a["s0"] = a["s"]; a["phase"] = "departing"
                    log.append((t, tid, f"departs T{a['k']}"))
                elif (tid, "dep") not in noted:
                    noted.add((tid, "dep")); log.append((t, tid, f"ready to depart T{a['k']}, blocked by a train ahead"))
            elif a["phase"] == "departing":
                i = int(t - a["t1"]); prof = a["prof"]
                a["s"] = a["s0"] + prof[min(i, len(prof) - 1)]
                if i >= len(prof) - 1 or a["s"] - tr.length >= a["route"].length:   # profile exhausted: the train has left the area
                    a["t_gone"] = t; il.release(routes[a["k"]]["route_id"]); done.append(active.pop(tid)); continue
            rid = routes[a["k"]]["route_id"]
            if rid in il.active and a["phase"] != "arriving":
                e, _ = _geom(a["route"], a["s"], tr.length)
                il.release(rid, occupied_edges=e)
        # ---- dispatch (FIFO)
        for tr in [w for w in waiting if w.arrive_t <= t]:
            cands = [tr.track] if tr.track else list(sc.preference)
            granted = False
            for k in cands:
                r = routes[k]["net_route"]; p = plat[k]
                edges, iv = state()
                head_x = p["x1"] - margin
                for r0, f0, _ in iv[k]:
                    head_x = min(head_x, r0 - gap)
                if head_x - tr.length < p["x0"] - 1e-6:
                    continue                                       # does not fit on this platform track
                if any(f0 < head_x for r0, f0, _ in iv[k]):
                    continue                                       # a train west of the berth on this track
                if any(e in edges for e in r.edge_ids[:-1]):
                    continue                                       # lead/ladder occupied
                if routes[k]["route_id"] in il.active:
                    continue                                       # route already locked for another train
                res = il.request(routes[k]["route_id"], occupied_edges=edges)
                if not res.granted:
                    continue
                s_b = x_to_s(r, head_x)
                v = v_app if k == 1 else min(v_app, v_lim)
                prof = run_profile(s_b, v, True, spec)
                active[tr.id] = dict(train=tr, k=k, route=r, s=0.0, phase="arriving", t0=t, prof=prof, s_berth=s_b, berth_x=head_x, t_req=tr.arrive_t)
                waiting.remove(tr)
                log.append((t, tr.id, f"route to T{k} granted after waiting {t - tr.arrive_t:.0f} s"))
                granted = True
                break
            if not granted and (tr.id, "wait") not in noted:
                noted.add((tr.id, "wait")); log.append((t, tr.id, "waiting outside: no usable track/route"))
        if not waiting and not active:
            break
        t += 1.0
    rows = [dict(train=a["train"].id, track=a["k"], requested_s=a["t_req"], granted_s=a["t0"], wait_s=a["t0"] - a["t_req"], stopped_s=a["t_stop"],
                 stop_error_m=a["stop_err"], dwell_s=a["train"].dwell, departed_s=a["t1"], cleared_s=a["t_gone"],
                 berth_head_x=round(a["berth_x"], 1)) for a in done]
    return dict(scenario=sc.name, description=sc.description, trains=len(sc.trains), completed=len(done), still_waiting=[w.id for w in waiting],
                stuck_at_horizon=bool(waiting or active), end_time_s=t, rows=rows, log=[f"{a:7.0f} s  {b}: {c}" for a, b, c in log],
                max_wait_s=max((r["wait_s"] for r in rows), default=0.0),
                mean_wait_s=round(sum(r["wait_s"] for r in rows) / max(1, len(rows)), 1))


# ---------------------------------------------------------------- generic scenarios (generated arrivals; NOT a timetable)
def scenarios() -> list[Scenario]:
    n = 151.3
    gen = lambda k, step, dwell=600.0: [Train(f"G{i + 1}", i * step, dwell) for i in range(k)]
    return [
        Scenario("baseline", "Five generated arrivals 5 min apart, 10 min dwell, no parked trains.", gen(5, 300.0)),
        Scenario("parked-back-to-back", "As baseline, but track 3 holds two stabled sets standing back to back (the platform face is unusable) "
                 "and track 5 holds one set at the platform's east end.",
                 gen(5, 300.0), parked=[Parked(3, 70.0, n, "stabled-A"), Parked(3, 70.0 - n - 5.0, n, "stabled-B"), Parked(5, 70.0, n, "stabled-C")]),
        Scenario("platforms-full-wait", "Six arrivals 2 min apart with 30 min dwell: all five platform tracks fill and the sixth train waits outside.",
                 gen(6, 120.0, 1800.0)),
        Scenario("stabled-ahead-blocks", "One short set is stabled ahead of the berth on track 3 (a through track, so a train that stops behind it cannot leave until it moves); two arrivals ask for track 3. Expected result: G1 stops, G2 waits, nothing moves.",
                 [Train("G1", 0.0, 600.0, 3), Train("G2", 120.0, 600.0, 3)], parked=[Parked(3, 150.0, 60.0, "stabled-short")]),
    ]


def summarize(rep: dict) -> dict:
    return {k: rep[k] for k in ("scenario", "trains", "completed", "stuck_at_horizon", "end_time_s", "max_wait_s", "mean_wait_s", "still_waiting")}
