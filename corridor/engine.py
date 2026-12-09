# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Autonomous multi-train operations on the Smiths Falls - Ottawa network (pure Python, deterministic, no Blender).

Reuses: ``geometry.network`` (routes over the track graph, switches), ``signalling.interlocking`` (route conflicts, locking),
``signalling.system`` (signal aspects, edge coverage by a whole consist) and ``railwayassets.physics`` (Venture consist
longitudinal dynamics with grade/curve resistance).  New here: the dispatcher that walks every train hop by hop.

How a train moves
* A *hop* is a route from the train's current edge to a stopping point (platform berth or holding point) in the next control
  point (CP).  The dispatcher asks the interlocking for it; it is granted only if no conflicting route is locked, no edge of
  it is occupied by another consist, and every switch it needs can move (rules R4-R6).  The train's movement authority (MA)
  ends at the end of the last granted hop; the controller brakes to stop there and the next hop is requested early enough
  to let the train run through without braking when it is granted in time.
* Occupancy is edge-based: every edge touched by any part of the whole consist (front minus consist length .. front).
  Insulated joints (see ``network``) split long pieces so that a standing train does not foul switches.
* Opposing movements on the single track are separated by the interlocking (shared sections conflict); meets happen in
  the loops / at Fallowfield; a train waiting for a meet stands at a holding point.

What this is not: a verified operating plan.  Speeds, dwell and turn-around times are scenario parameters (``PARAMS``) whose
statuses are recorded in every result; the real timetable, signalling and speed restrictions are BLOCKED.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field

from geometry.network import Route, Step
from railwayassets.physics import Simulation
from railwayassets.registry import load_consist
from signalling.aspects import Aspect
from signalling.system import Signal, SignalSystem, edges_covered

from . import network as N

KMH = 1 / 3.6
CONSIST_ID = "via-rail.venture-standard-6"
TRUCK_CENTRES = {"via-rail.siemens-scv42": 12.44, "via-rail.siemens-venture-coach": 18.136, "via-rail.siemens-venture-cab-car": 18.136}
GLB_OF = {"via-rail.siemens-scv42": "via-rail.siemens-scv42", "via-rail.siemens-venture-coach": "via-rail.siemens-venture-coach",
          "via-rail.siemens-venture-cab-car": "via-rail.siemens-venture-cab-car"}

PARAMS = {
    "line_speed_kmh": dict(value=160.0, status="founder", source="founder-smiths-falls-sub-speed",
                           note="Founder (2026-12): the Smiths Falls line reaches 160 km/h. Not verified by a timetable; the only dated public figure found is 60 mph for freight (CTA 1991). Curve and station limits still apply."),
    "lateral_accel_ms2": dict(value=0.8, status="assumed", note="Curve speed cap v = sqrt(a*R) on the ESTIMATED radii; not a documented restriction."),
    "diverging_kmh": dict(value=25.0, status="estimated", note="Ottawa ladder sandbox value (spec operations_sim.diverging_speed_limit)."),
    "station_kmh": dict(value=40.0, status="estimated", note="Ottawa sandbox approach speed (spec operations_sim.approach_speed), applied inside station/loop windows."),
    "brake_plan_fraction": dict(value=0.55, status="estimated", note="Fraction of service brake rate planned for stops (ottawa sandbox)."),
    "brake_lag_s": dict(value=2.5, status="estimated", note="Brake build-up lag allowance."),
    "dt_physics_s": dict(value=0.2, status="numerical", note="Physics integration step; the dispatcher steps once per second."),
    "door_open_delay_s": dict(value=5.0, status="assumed", note="Delay from stopping to doors open."),
    "door_close_lead_s": dict(value=8.0, status="assumed", note="Doors close this long before departure."),
    "section_kmh": dict(value={}, status="estimated",
                        note="Optional speed cap per stretch between stations, e.g. {'FF-OTT': 85}. Timetable scenarios use caps fitted to VIA's shortest scheduled times (corridor/data/section_speeds.json); they include schedule padding and are not real speed limits."),
    "pax_s_level": dict(value=2.0, status="assumed",
                        note="Seconds per boarding or alighting passenger per door, level boarding (platform near floor height). Placeholder: no source used."),
    "pax_s_step": dict(value=3.5, status="assumed",
                       note="Seconds per passenger per door with steps from a low-level platform. Placeholder: no source used; only the ordering level < step is intended."),
    "hop_lookahead_s": dict(value=60.0, status="assumed", note="Cab mode only: next hop is requested when the MA end is closer than max(braking distance*1.3, v*lookahead)."),
    "signal_mode": dict(value="lineside", status="assumed",
                        note="'lineside': drivers read the aspect of each signal they pass (generic four-aspect cascade, signalling/aspects.py) and obey it; "
                             "'cab': the earlier model, the train brakes exactly to the end of its movement authority (closer to cab signalling). "
                             "Neither is claimed to be VIA's or CN's practice; the real signalling of these subdivisions is BLOCKED."),
    "signals_ahead": dict(value=4, status="assumed",
                          note="Lineside mode: the line is cleared up to this many signals ahead of the train when free, so a signal shows CLEAR only with "
                               "three clear blocks beyond it (cascade rule R2)."),
    "approach_kmh": dict(value=48.0, status="assumed",
                         note="Lineside mode: passing an APPROACH signal the driver reduces at once to this speed and is ready to stop at the next signal. "
                              "Generic placeholder, not a rulebook value."),
    "engine_response_s": dict(value=8.0, status="estimated",
                              note="Driver allowance for the power still building after shut-off: the Venture consist's diesel response time constant "
                                   "(tau_engine 8 s in the consist physics data, itself ESTIMATED)."),
    "protection": dict(value=True, status="assumed",
                       note="Generic train protection check every second: overspeed above the modelled limit + margin, or passing the end of the "
                            "movement authority, applies the emergency brake and is logged. Not a model of PTC, ITCS or any VIA/CN system."),
    "protection_margin_kmh": dict(value=5.0, status="assumed", note="Overspeed tolerance before the protection check intervenes."),
    "meet_priority": dict(value="first_come", status="assumed",
                          note="'first_come': the first train to ask gets the single line. 'late_first': a train waits at a passing place for an opposing "
                               "train that is already holding at the far end of the single line and is later than it by more than meet_priority_margin_s. "
                               "VIA's real dispatching priorities are BLOCKED."),
    "meet_priority_margin_s": dict(value=120.0, status="assumed", note="Lateness difference needed before 'late_first' makes a train yield."),
    "rail_condition": dict(value="dry", status="assumed",
                           note="dry | wet | leaves: scales the planned braking rate and the traction effort the driver uses (adhesion). "
                                "Factors in RAIL_CONDITION are ASSUMED placeholders, not measured adhesion."),
}

#: ASSUMED adhesion placeholders: (fraction of planned braking kept, max throttle the driver uses)
RAIL_CONDITION = {"dry": (1.0, 1.0), "wet": (0.8, 0.85), "leaves": (0.55, 0.6)}


class OccupiedError(Exception):
    pass


@dataclass
class Call:
    cp: str
    dwell: float = 120.0           # seconds standing here (terminal: turn-around, reversal included)
    track: int | None = None       # preferred platform track
    board: int | None = None       # passengers boarding here (ASSUMED demand; None = fixed ``dwell``)
    alight: int | None = None      # passengers alighting here
    arr_t: float | None = None     # timetabled arrival (scenario seconds), for punctuality only
    dep_t: float | None = None     # timetabled departure: the train does not leave before it
    time_estimated: bool = False   # the timetabled time here is ESTIMATED (not in the source timetable)


@dataclass
class TrainPlan:
    id: str
    calls: list                    # calls[0] = spawn location (standing, ready after ``depart_t``)
    depart_t: float = 0.0
    spawn_t: float = 0.0
    track0: int = 1
    facing: int = +1
    despawn_at_end: bool = True


@dataclass
class Scenario:
    name: str
    description: str
    trains: list
    horizon: float = 4 * 3600.0
    track_pref: dict = field(default_factory=dict)      # (cp, dir) -> ordered tracks for stops
    clock_origin_s: float = 0.0                         # wall-clock time of t = 0 (timetables), for display only
    params: dict = field(default_factory=dict)          # engine parameter overrides for this scenario (e.g. section_kmh)


class Train:
    def __init__(self, plan: TrainPlan):
        self.plan = plan
        self.id = plan.id
        self.call_i = 0
        self.phase = "unspawned"      # unspawned | standing | moving | gone
        self.cp = plan.calls[0].cp
        self.track = plan.track0
        self.facing = plan.facing
        self.steps: list = []
        self.rt: Route | None = None
        self.s = 0.0
        self.v = 0.0
        self.sim: Simulation | None = None
        self.ma_stop = 0.0
        self.ma_hold = False          # MA ends at a holding point (not the final target)
        self.hop_id: str | None = None
        self.hop_target: str | None = None
        self.va = None
        self.ready_t = plan.depart_t
        self.t_stop = 0.0
        self.log_once: set = set()
        self.cons = load_consist(CONSIST_ID)
        self.L = float(self.cons.length)
        self.odo = 0.0
        self.sigs: list = []          # (route chainage, cp id) of signals between the front and the MA end (lineside mode)
        self.lim = None               # (ds, permitted speed) along the route, for the protection check
        self.aspects_seen: dict = {}  # aspect name -> count of signals passed showing it
        self.late_s = 0.0             # latest known lateness against the timetable (0 without one)
        self.next_try = 0.0           # lineside mode: next time to try clearing further ahead

    @property
    def cab_leading(self):
        return self.facing < 0


class Engine:
    def __init__(self, sc: Scenario, cor: N.Corridor | None = None, params: dict | None = None):
        self.sc = sc
        self.cor = cor or N.build()
        self.P = {k: dict(v) for k, v in PARAMS.items()}
        for k, v in {**sc.params, **(params or {})}.items():
            self.P[k]["value"] = v
        self.net, self.il = self.cor.net, self.cor.il
        self.ss = SignalSystem(self.il, [])
        self.trains = [Train(p) for p in sc.trains]
        self.t = 0.0
        self.events: list = []
        self.rows: list = []
        self.samples: list = []
        self.paths: dict = {}
        self.max_overlap = 0
        self._viol: set = set()
        self.refusals: dict = {}
        self.observers: list = []        # objects with .sample(engine), called every tick (e.g. corridor.ottawa_signalling.OttawaRecorder)
        self.a_serv = 0.9
        import json
        from pathlib import Path
        coach = json.loads((N.REPO / "specifications/vehicles/via-rail.siemens-venture-coach.json").read_text())
        self.a_serv = coach["braking"]["service_brake_rate"]["value"]
        self.door_open_s = coach["doors"]["nominal_open_time"]["value"]          # ESTIMATED in the vehicle spec
        self.protection_log: list = []
        # edge -> (cp id, track, u0, u1): where a hold point (signal) can sit
        self.edge_track = {}
        for cid, c in self.cor.cps.items():
            for t, pieces in c.track_edges.items():
                for a, b, eid in pieces:
                    self.edge_track[eid] = (cid, t, a, b)
        # single-line stretches between passing places: their sections and block-signal windows share one traffic direction
        self.territory: dict = {}
        o = self.cor.order
        # passing places: multi-track control points and the line ends (a single-track station is part of the single line)
        passing = [i for i, c in enumerate(o) if self.cor.cps[c].kind != "block" and (len(self.cor.cps[c].lateral) > 1 or i in (0, len(o) - 1))]
        self.passing = {o[i] for i in passing}
        self.terr_order = [f"{o[a]}-{o[b]}" for a, b in zip(passing[:-1], passing[1:])]
        for a, b in zip(passing[:-1], passing[1:]):
            tid = f"{o[a]}-{o[b]}"
            for i in range(a, b):
                self.territory[f"SEC.{o[i]}-{o[i + 1]}"] = tid
                if i > a:
                    for eid in self.net.edges:
                        if eid.startswith(o[i] + "."):
                            self.territory[eid] = tid

    # ------------------------------------------------------------------ helpers
    def val(self, k):
        return self.P[k]["value"]

    @property
    def lineside(self) -> bool:
        return self.val("signal_mode") == "lineside"

    def adhesion(self):
        return RAIL_CONDITION[self.val("rail_condition")]

    def brake_plan(self) -> float:
        """Planned braking deceleration (m/s^2): plan fraction x service rate x rail-condition factor."""
        return self.val("brake_plan_fraction") * self.a_serv * self.adhesion()[0]

    def signals_on_route(self, tr) -> list:
        """Signals (hold points in direction of travel) ahead of the front, up to the MA end, as (route chainage, cp id)."""
        rt, d, out = tr.rt, tr.facing, []
        for idx, st in enumerate(rt.steps):
            info = self.edge_track.get(st.edge.id)
            if not info:
                continue
            cid, t, a, b = info
            cp = self.cor.cps[cid]
            u = cp.hold.get((t, d))
            if u is None or not (a - 1e-6 <= u <= b + 1e-6):
                continue
            sc = self.route_chainage(rt, idx, cp, u)
            if sc + 2.0 > tr.s + 0.1 and sc <= tr.ma_stop + 0.5:       # signal 2 m beyond its hold point not yet passed
                out.append((sc, cid))
        out.sort()
        if not tr.ma_hold:                       # MA ends at a platform stop: only signals before it count
            out = [x for x in out if x[0] < tr.ma_stop - 1.0]
        return out

    def may_clear_beyond(self, tr, d: float) -> bool:
        """Lineside mode: the line is cleared ahead freely within one single-line stretch. Past a passing place into the next
        stretch it is cleared early only if no opposing train is ahead; otherwise only when the train is as close as the
        dispatcher would set it in cab mode (``hop_lookahead_s``), because clearing earlier would lock the next stretch's
        direction against the opposing train long before this one gets there. ASSUMED dispatching rule."""

        def nxt_far(self, terr, d):
            a, b = terr.split("-", 1)
            return b if d > 0 else a
        here = tr.hop_target[0]
        o = self.cor.order
        j = o.index(here) + tr.facing
        if not 0 <= j < len(o):
            return False
        a, b = sorted((here, o[j]), key=o.index)
        nxt = self.territory.get(f"SEC.{a}-{b}")
        held = {self.territory.get(st.edge.id) for st in tr.rt.steps}
        if nxt is None or nxt in held:
            return True
        # set early unless an opposing train holds the next stretch or the one after it (or stands at the passing place between)
        k = self.terr_order.index(nxt)
        near = set(self.terr_order[k:k + 2] if tr.facing > 0 else self.terr_order[max(0, k - 1):k + 1])
        if not any(o is not tr and o.phase in ("standing", "moving") and o.facing != tr.facing
                   and (self.train_territories(o) & near or self.passing_place_of(o) == nxt_far(self, nxt, tr.facing))
                   for o in self.trains):
            return True
        brake_d = tr.v * tr.v / (2 * self.brake_plan())
        return d < max(1.3 * brake_d + 200.0, tr.v * self.val("hop_lookahead_s"))

    def train_territories(self, o) -> set:
        edges = set(self.coverage(o))
        if o.hop_id and o.hop_id in self.il.active:
            edges |= set(self.il.routes[o.hop_id].edges)
        return {self.territory[e] for e in edges if e in self.territory}

    def passing_place_of(self, o):
        """Passing place (CP id) a train stands in or is stopping at, else None."""
        cp = o.cp if o.phase == "standing" else (o.hop_target[0] if o.hop_target else None)
        return cp if cp and cp in self.passing else None

    def aspect_ahead(self, tr, k: int) -> Aspect:
        """Aspect of the k-th signal ahead (cascade R2 from the MA end; a platform stop is not a signal)."""
        if not tr.ma_hold:
            return Aspect.CLEAR
        left = len(tr.sigs) - 1 - k           # signals beyond this one up to the MA end
        return (Aspect.STOP, Aspect.APPROACH, Aspect.ADVANCE_APPROACH)[left] if left < 3 else Aspect.CLEAR

    def ev(self, tr, kind, **kw):
        self.events.append(dict(t=round(self.t, 1), train=tr.id if tr else None, type=kind, **kw))

    def dir_to(self, a: str, b: str) -> int:
        o = self.cor.order
        return +1 if o.index(b) > o.index(a) else -1

    def next_cp(self, cp: str, d: int) -> str:
        o = self.cor.order
        return o[o.index(cp) + d]

    def step_index(self, rt: Route, s: float) -> int:
        s = min(max(s, 0.0), rt.length)
        return max(0, min(len(rt.steps) - 1, bisect.bisect_right(rt.offsets, s) - 1))

    def coverage(self, tr: Train) -> set:
        if tr.phase in ("unspawned", "gone") or tr.rt is None:
            return set()
        return edges_covered(tr.rt, tr.s, tr.L)

    def occupied_by_others(self, tr: Train) -> set:
        out = set()
        for o in self.trains:
            if o is not tr:
                out |= self.coverage(o)
        return out

    def route_chainage(self, rt: Route, idx: int, cp: N.CP, u: float) -> float:
        st = rt.steps[idx]
        d = self.cor.local_s(cp, st.edge.id, u)
        local = d if st.direction > 0 else st.edge.alignment.length - d
        return rt.offsets[idx] + local

    def edge_of(self, cp: N.CP, track: int, u: float) -> str:
        return self.cor.edge_at(cp, track, u)[0]

    # ------------------------------------------------------------------ spawn
    def spawn(self, tr: Train):
        cp = self.cor.cps[tr.cp]
        d = tr.facing
        u_f = cp.berth.get((tr.track, d)) if (tr.track, d) in cp.berth else None
        if u_f is None:
            raise ValueError(f"{tr.id}: no berth on {cp.id} track {tr.track} direction {d}")
        pieces = cp.track_edges[tr.track]
        if d > 0:
            steps = [(e, +1) for a, b, e in pieces if a <= u_f + 1e-6]
        else:
            steps = [(e, -1) for a, b, e in reversed(pieces) if b >= u_f - 1e-6]
        rt = self.net.route_from(steps, tr.id)
        s = self.route_chainage(rt, len(steps) - 1, cp, u_f)
        tr.steps, tr.rt, tr.s, tr.v = steps, rt, s, 0.0
        cov = edges_covered(rt, s, tr.L)
        locked = set()
        for rid in self.il.active:
            locked |= self.il.routes[rid].edges
        if cov & locked:
            tr.steps, tr.rt = [], None
            raise OccupiedError(f"{tr.id}: spawn location is locked by an active route")
        for o in self.trains:
            if o is not tr and o.phase != "unspawned" and cov & self.coverage(o):
                tr.steps, tr.rt = [], None
                raise OccupiedError(f"{tr.id}: spawn location is occupied by {o.id}")
        tr.phase = "standing"
        tr.t_stop = self.t
        tr.ready_t = max(tr.plan.depart_t, self.t)
        self.ev(tr, "spawn", cp=tr.cp, track=tr.track, facing=tr.facing)

    # ------------------------------------------------------------------ hop requests
    def find_path(self, start, goal_edge):
        key = (start, goal_edge)
        if key in self.paths:
            return self.paths[key]
        if start[0] == goal_edge:
            best = [start]
        else:
            ps = self.net.find_paths(start, goal_edge, max_edges=16)
            best = min(ps, key=lambda p: sum(self.net.edges[e].alignment.length for e, _ in p), default=None)
        self.paths[key] = best
        return best

    def track_candidates(self, tr: Train, cp: N.CP, final: bool, d: int):
        if final:
            call = tr.plan.calls[tr.call_i + 1]
            pref = self.sc.track_pref.get((cp.id, d)) or []
            if call.track:
                pref = [call.track] + [t for t in pref if t != call.track]
            allt = sorted({t for p in cp.platforms for t in p.serves})
            pref = list(pref) + [t for t in allt if t not in pref]
            # a free full track is always preferred; the shared (double-berth) stop is the last resort
            return [(t, cp.berth[(t, d)]) for t in pref if (t, d) in cp.berth] + [(t, cp.berth2[(t, d)]) for t in pref if (t, d) in cp.berth2]
        return [(t, cp.hold[(t, d)]) for t in (1, 2) if (t, d) in cp.hold]

    def opposing_in_territory(self, tr: Train, path, d: int):
        """Traffic-direction lock: refuse to enter a single-line stretch that holds (or has authority for) a train
        travelling the other way, so opposing trains meet only at passing places."""
        terrs = {self.territory[e] for e, _ in path if e in self.territory}
        if not terrs:
            return None
        for o in self.trains:
            if o is tr or o.phase not in ("standing", "moving") or o.facing == d:
                continue
            edges = set(self.coverage(o))
            if o.hop_id and o.hop_id in self.il.active:
                edges |= set(self.il.routes[o.hop_id].edges)
            for e in edges:
                if self.territory.get(e) in terrs:
                    return self.territory[e], o.id
        return None

    def would_block_passing_place(self, tr: Train, cp: N.CP, track: int, d: int):
        """Deadlock rule: do not take the last free track of a passing place while an opposing train is already on the
        single line beyond it (it would have nowhere to go). Returns the opposing train's id, or None."""
        if cp.kind == "block" or len(cp.lateral) < 2:
            return None
        o = self.cor.order
        i = o.index(cp.id)
        j = i + 1 if d > 0 else i - 1
        if not 0 <= j < len(o):
            return None
        a, b = (o[i], o[j]) if d > 0 else (o[j], o[i])
        terr = self.territory.get(f"SEC.{a}-{b}")
        if terr is None:
            return None
        busy, here = set(), []
        cp_edges = {eid for t in cp.track_edges for _, _, eid in cp.track_edges[t]}
        for x in self.trains:
            if x is tr or x.phase not in ("standing", "moving"):
                continue
            ex = set(self.coverage(x))
            if x.hop_id and x.hop_id in self.il.active:
                ex |= set(self.il.routes[x.hop_id].edges)
            busy |= ex
            if ex & cp_edges:
                here.append(x)
        free = [t for t in cp.track_edges if t != track and not any(eid in busy for _, _, eid in cp.track_edges[t])]
        if free:
            return None
        if any(x.facing != d for x in here):     # a train at the passing place faces the other way: it leaves onto the line we vacate
            return None
        for x in self.trains:
            if x is tr or x.phase not in ("standing", "moving") or x.facing == d:
                continue
            edges = set(self.coverage(x))
            if x.hop_id and x.hop_id in self.il.active:
                edges |= set(self.il.routes[x.hop_id].edges)
            if any(self.territory.get(e) == terr for e in edges):
                return x.id
        return None

    def yields_to(self, tr: Train, path, d: int):
        """Meet priority 'late_first': return the id of an opposing train that already stands (or is braking) at the far end of the
        single line this path enters and is later than ``tr`` by more than the margin; ``tr`` then waits at its passing place."""
        if self.val("meet_priority") != "late_first":
            return None
        terrs = {self.territory[e] for e, _ in path if e in self.territory}
        if not terrs:
            return None
        margin = self.val("meet_priority_margin_s")
        for o in self.trains:
            if o is tr or o.phase not in ("standing", "moving") or o.facing == d or not o.hop_target:
                continue
            if o.late_s <= tr.late_s + margin:
                continue
            o_cp = o.hop_target[0] if o.phase == "moving" else o.cp
            nxt = self.cor.order.index(o_cp) + o.facing
            if not 0 <= nxt < len(self.cor.order):
                continue
            a, b = sorted((o_cp, self.cor.order[nxt]), key=self.cor.order.index)
            if self.territory.get(f"SEC.{a}-{b}") in terrs:
                if o.phase == "moving" and not o.ma_hold:
                    continue                       # it is running to a stop of its own, not waiting for the single line
                return o.id
        return None

    def request_hop(self, tr: Train, here: str, d: int, quiet: bool = False) -> bool:
        """Try to extend the train's movement authority from CP ``here`` to the next CP in direction ``d``.
        ``quiet``: an anticipatory request (lineside mode, clearing further ahead); a refusal is not logged or counted."""
        goal_cp = tr.plan.calls[tr.call_i + 1].cp
        tgt = self.next_cp(here, d)
        final = tgt == goal_cp
        cp = self.cor.cps[tgt]
        i_f = self.step_index(tr.rt, tr.s)
        start = (tr.rt.steps[i_f].edge.id, tr.rt.steps[i_f].direction)
        others = self.occupied_by_others(tr)
        reasons = []
        for track, u_t in self.track_candidates(tr, cp, final, d):
            ge = self.edge_of(cp, track, u_t)
            path = self.find_path(start, ge)
            if not path or path[-1][1] != d:
                continue
            opp = self.opposing_in_territory(tr, path, d)
            if opp:
                reasons.append(f"T{track}: single line {opp[0]} is in use by {opp[1]} in the opposite direction")
                continue
            yl = self.yields_to(tr, path, d)
            if yl:
                reasons.append(f"T{track}: gives way to the later train {yl} (meet priority)")
                continue
            blk = self.would_block_passing_place(tr, cp, track, d)
            if blk:
                reasons.append(f"T{track}: would take the last free track at {cp.id} while {blk} is coming the other way")
                continue
            rid = "R:" + ">".join(f"{e}{'+' if x > 0 else '-'}" for e, x in path)
            try:
                sid = "S:" + rid[2:].split(">")[0]
                if rid not in self.il.routes:
                    self.il.define_route(rid, path, sid, None, self.val("diverging_kmh") * KMH)
                if sid not in self.ss.signals:                 # the corridor (and its interlocking) may be shared between engines
                    self.ss.signals[sid] = Signal(sid, path[0][0], path[0][1], 0.0, (), True)
                r = self.il.routes[rid]
            except Exception as e:                          # invalid path through switches
                reasons.append(f"{track}: {e}")
                continue
            # switches: may only move if nothing foul is occupied by ANOTHER train
            bad = [n for n, pos in r.positions.items() if self.net.switches[n].position != pos and not self.il.can_move_switch(n, pos, others).granted]
            if bad:
                reasons.append(f"T{track}: switch {bad[0]} cannot move")
                continue
            old = tr.hop_id
            if old and old in self.il.active:
                self.il.release(old)
            res = self.il.request(rid, occupied_edges=others)
            if not res.granted:
                if old and old in self.il.routes:
                    self.il.request(old)                   # restore the previous authority
                reasons.append(f"T{track}: " + res.reasons[0])
                continue
            # granted: rebuild the route (history + new path) and the physics model
            self.extend(tr, path, cp, track, u_t, rid, final, d)
            sig = self.ss.signals["S:" + rid[2:].split(">")[0]]
            asp = self.ss.aspect(sig.id, others)
            self.ev(tr, "authority", to=tgt, track=track, route=rid, aspect=asp.name, final=final, hold=not final)
            tr.log_once.discard("refused")
            return True
        if quiet:
            return False
        if "refused" not in tr.log_once:
            tr.log_once.add("refused")
            self.ev(tr, "waiting", at=here, next=tgt, reason=reasons[0] if reasons else "no path")
        self.refusals[tr.id] = self.refusals.get(tr.id, 0) + 1
        return False

    def extend(self, tr: Train, path, cp: N.CP, track: int, u_t: float, rid: str, final: bool, d: int):
        rt = tr.rt
        i_f = self.step_index(rt, tr.s)
        # trim history behind the rear (keep one extra edge), then append the new path (its first element is the front edge)
        i_r = self.step_index(rt, max(tr.s - tr.L - 1.0, 0.0))
        steps = [(st.edge.id, st.direction) for st in rt.steps[i_r:i_f]] + list(path)
        local_front = tr.s - rt.offsets[i_f]
        new = self.net.route_from(steps, tr.id)
        k_f = i_f - i_r
        s_new = new.offsets[k_f] + local_front
        tr.steps, tr.rt, tr.s = steps, new, s_new
        tr.ma_stop = self.route_chainage(new, len(steps) - 1, cp, u_t)
        tr.ma_hold = not final
        tr.hop_id = rid
        tr.hop_target = (cp.id, track)
        tr.sigs = self.signals_on_route(tr)
        tr.va = self.speed_profile(tr)
        tr.sim = Simulation.from_ids(CONSIST_ID, new, dt=self.val("dt_physics_s"), s0=s_new, v0=tr.v)
        tr.sim.record = False

    # ------------------------------------------------------------------ speed profile / control
    def section_of(self, eid: str) -> str | None:
        """Station pair (e.g. 'FF-OTT') whose stretch an edge belongs to; a station's own edges count with the next stretch."""
        if not hasattr(self, "_sec_of"):
            o = self.cor.order
            st = [i for i, c in enumerate(o) if self.cor.cps[c].kind in ("terminal", "station", "terminal-ladder")]
            sec = {}
            for i, c in enumerate(o):
                k = max([j for j in st if j <= i], default=st[0])
                nxt = [j for j in st if j > k]
                sec[c] = f"{o[k]}-{o[nxt[0]]}" if nxt else f"{o[st[-2]]}-{o[k]}"
            self._sec_of = sec
        own = eid.split(".", 1)[0] if not eid.startswith("SEC.") else eid[4:].split("-", 1)[0]
        return self._sec_of.get(own)

    def speed_profile(self, tr: Train):
        rt = tr.rt
        ds = 10.0
        n = int(rt.length / ds) + 2
        a_b = self.brake_plan()
        vl, a_lat = self.val("line_speed_kmh") * KMH, self.val("lateral_accel_ms2")
        v_div, v_st = self.val("diverging_kmh") * KMH, self.val("station_kmh") * KMH
        caps = self.val("section_kmh")
        lim = []
        for i in range(n):
            s = min(i * ds, rt.length)
            p = rt.at(s)
            v = vl
            if p.curvature != 0.0:
                v = min(v, math.sqrt(a_lat / abs(p.curvature)))
            eid = rt.steps[self.step_index(rt, s)].edge.id
            if "diag" in eid:
                v = min(v, v_div)
            if eid.startswith(("SF.", "FF.", "OTT.", "BRK.")):
                v = min(v, v_st)
            cap = caps.get(self.section_of(eid)) if caps else None
            if cap:
                v = min(v, cap * KMH)
            lim.append(v)
        # a limit holds until the REAR of the train has cleared it: the front may not accelerate before then
        k = int(math.ceil(tr.L / ds))
        lim = [min(lim[max(0, i - k):i + 1]) for i in range(n)]
        tr.lim = (ds, lim)
        i_end = min(n - 1, int(round(tr.ma_stop / ds)))
        va = lim[:]
        for i in range(i_end, n):
            va[i] = 0.0
        for i in range(i_end - 1, -1, -1):
            va[i] = min(lim[i], math.sqrt(va[i + 1] ** 2 + 2 * a_b * ds))
        if self.lineside and tr.ma_hold:
            # the last signal before the MA end shows APPROACH: from there (not before: the driver reacts on passing it) the train
            # runs at no more than approach speed. With no signal left before the MA end the train is already past it.
            before = [x for x, _ in tr.sigs if x < tr.ma_stop - 1.0]
            s_app = before[-1] if before else tr.s
            v_app = self.val("approach_kmh") * KMH
            for i in range(max(0, int(s_app / ds) + 1), i_end):
                va[i] = min(va[i], v_app)
        return (ds, va)

    def target_speed(self, tr: Train, s: float) -> float:
        ds, va = tr.va
        i = min(int(s / ds), len(va) - 2)
        f = (s - i * ds) / ds
        return va[i] * (1 - f) + va[i + 1] * f

    def advance(self, tr: Train):
        lag = self.val("brake_lag_s")
        a_serv = self.a_serv
        frac = self.brake_plan() / a_serv
        thr = self.adhesion()[1]
        ma = tr.ma_stop
        prot = self.val("protection")
        margin = self.val("protection_margin_kmh") * KMH
        hit = {}
        # the hold point is 2 m before the block/home signal at the window end; a platform stop mark is not a signal
        spad_at = ma + 2.0 if tr.ma_hold else None

        tau = self.val("engine_response_s")
        prev = {}

        def ctl(t):
            s, v = t.position, t.velocity
            ts = getattr(t, "t", None)
            acc = 0.0
            if "v" in prev and ts is not None and ts > prev["t"]:
                acc = (v - prev["v"]) / (ts - prev["t"])
            elif "v" in prev:
                acc = (v - prev["v"]) / self.val("dt_physics_s")
            prev.update(v=v, t=ts if ts is not None else 0.0)
            carry = max(acc, 0.0) * tau
            if prot:
                ds_, lim = tr.lim
                vp = lim[min(int(s / ds_), len(lim) - 1)]
                why = "overspeed" if v > vp + margin else ("passed a stop signal" if spad_at is not None and s > spad_at else None)
                if why:
                    hit.setdefault(why, (round(s, 1), round(v * 3.6, 1), round(vp * 3.6, 1)))
                    t.set_throttle(0.0); t.set_train_brake(1.0); return
            d = ma - s
            need = v * v / (2 * max(d - v * lag, 0.3))
            if v > 0.05 and (need > frac * a_serv or d < v * v / (2 * frac * a_serv) + v * lag):
                t.set_throttle(0.0); t.set_train_brake(min(1.0, max(need / a_serv, 0.3))); return
            vt = min(self.target_speed(tr, s), self.target_speed(tr, min(s + v * (lag + 2.0), ma)))   # brakes take ``lag`` (+ release/apply response) to build: act early
            if d > 1.0:
                vt = max(vt, min(1.0, 0.5 * math.sqrt(d)))      # creep the last metres instead of stopping short
            if d < 1.0 and v < 0.3:
                t.set_throttle(0.0); t.set_train_brake(1.0); return
            if v > vt + 1.0:                                   # above the target: brake harder the further behind the curve
                t.set_throttle(0.0); t.set_train_brake(min(1.0, max(0.35, frac + 0.3 * (v - vt - 1.0))))
            elif v > vt + 0.2:
                t.set_throttle(0.0); t.set_train_brake(0.0)
            elif d > 2.0 and v + carry < min(vt, self.target_speed(tr, min(s + v * (lag + 4.0), ma))) - 0.3:
                # power only if the speed the train will still gain after shutting off (engine response) stays under the target
                # here and a few seconds ahead
                t.set_throttle(thr); t.set_train_brake(0.0)
            else:
                t.set_throttle(0.0); t.set_train_brake(0.0)

        s_before = tr.s
        tr.sim.advance(1.0, ctl)
        tr.s, tr.v = tr.sim.position(), tr.sim.velocity()
        for why, (s_at, v_kmh, vp_kmh) in hit.items():
            ch = round(self.corridor_chainage(tr), 1)
            self.protection_log.append(dict(t=round(self.t, 1), train=tr.id, kind=why, speed_kmh=v_kmh, permitted_kmh=vp_kmh, ch=ch))
            self.ev(tr, "protection", reason=why, speed_kmh=v_kmh, permitted_kmh=vp_kmh)
        if self.lineside:
            # the signal itself stands 2 m beyond its hold point; a train stopping at the hold does not pass it
            while tr.sigs and tr.sigs[0][0] + 2.0 <= tr.s and tr.sigs[0][0] + 2.0 > s_before - 1e-6:
                asp = self.aspect_ahead(tr, 0)
                tr.aspects_seen[asp.name] = tr.aspects_seen.get(asp.name, 0) + 1
                if asp in (Aspect.APPROACH, Aspect.ADVANCE_APPROACH):
                    self.ev(tr, "signal", cp=tr.sigs[0][1], aspect=asp.name)
                tr.sigs.pop(0)

    # ------------------------------------------------------------------ state machine (1 s)
    def depart_ready(self, tr: Train) -> bool:
        return tr.phase == "standing" and self.t >= tr.ready_t and tr.call_i + 1 < len(tr.plan.calls)

    def maybe_reverse(self, tr: Train):
        goal_cp = tr.plan.calls[tr.call_i + 1].cp
        want = self.dir_to(tr.cp, goal_cp)
        if want == tr.facing:
            return
        cp = self.cor.cps[tr.cp]
        if not cp.platforms:
            raise ValueError(f"{tr.id}: reversal only at stations")
        rt = tr.rt
        i_f = self.step_index(rt, tr.s)
        i_r = self.step_index(rt, max(tr.s - tr.L, 0.0))
        sub = rt.steps[i_r:i_f + 1]
        new_steps = [(st.edge.id, -st.direction) for st in reversed(sub)]
        s_new = rt.offsets[i_f + 1] - (tr.s - tr.L)
        tr.steps = new_steps
        tr.rt = self.net.route_from(new_steps, tr.id)
        tr.s = s_new
        tr.facing = -tr.facing
        self.ev(tr, "reverse", cp=tr.cp, leading="cab car" if tr.cab_leading else "locomotive")

    def step_train(self, tr: Train):
        P = tr.plan
        if tr.phase == "unspawned":
            if self.t >= P.spawn_t:
                try:
                    self.spawn(tr)
                except OccupiedError:
                    if "spawn_blocked" not in tr.log_once:
                        tr.log_once.add("spawn_blocked"); self.ev(tr, "spawn_blocked", cp=tr.cp)
            return
        if tr.phase == "standing":
            if tr.call_i + 1 >= len(P.calls):
                if P.despawn_at_end and math.isfinite(P.calls[tr.call_i].dwell) and self.t >= tr.ready_t:
                    tr.phase = "gone"; self.ev(tr, "despawn", cp=tr.cp)
                return
            if self.depart_ready(tr):
                self.maybe_reverse(tr)
                goal_cp = P.calls[tr.call_i + 1].cp
                if self.request_hop(tr, tr.cp, self.dir_to(tr.cp, goal_cp)):
                    tr.phase = "moving"
                    delay = round(self.t - tr.ready_t, 1)
                    here = P.calls[tr.call_i]
                    if here.dep_t is not None:
                        tr.late_s = self.t - here.dep_t
                    self.ev(tr, "depart", cp=tr.cp, ready_at=round(tr.ready_t, 1), delay_s=delay)
                    self.rows.append(dict(train=tr.id, kind="departure", cp=tr.cp, t=self.t, ready=tr.ready_t, delay=delay))
            return
        if tr.phase == "moving":
            self.advance(tr)
            d = tr.ma_stop - tr.s
            if tr.ma_hold and self.lineside:
                # the line ahead clears signal by signal as far as it is free (anticipatory requests are quiet); only a train that
                # is down to its last signal logs a wait
                if self.t >= tr.next_try and len(tr.sigs) < self.val("signals_ahead") and self.may_clear_beyond(tr, d):
                    if not self.request_hop(tr, tr.hop_target[0], tr.facing, quiet=len(tr.sigs) > 1):
                        tr.next_try = self.t + 5.0
                    d = tr.ma_stop - tr.s
            elif tr.ma_hold:                                      # authority ends at a holding point: ask for the next hop early
                brake_d = tr.v * tr.v / (2 * self.brake_plan())
                if d < max(1.3 * brake_d + 200.0, tr.v * self.val("hop_lookahead_s")):
                    self.request_hop(tr, tr.hop_target[0], tr.facing)
                    d = tr.ma_stop - tr.s
            if d < 3.0 and tr.v < 0.05:
                self.arrive(tr, d)

    def doors_per_side(self) -> int:
        """Passenger doors per side of the whole consist, from the vehicle specifications (cars with doors only)."""
        if not hasattr(self, "_doors"):
            n = 0
            for car in load_consist(CONSIST_ID).vehicles:
                n += int(car.spec.raw.get("doors", {}).get("passenger_doors_per_side", {}).get("value", 0))
            self._doors = n
        return self._doors

    def dwell_for(self, call: Call, cp_id: str, track: int) -> dict:
        """Dwell at a call. Without passenger counts it is the call's fixed ``dwell``.  With counts:
        door-open delay + door opening + (board+alight) x seconds-per-passenger / doors + close lead, and never less than
        ``call.dwell`` (the scheduled minimum or turn-around).  Level boarding when a standard-height platform serves the track."""
        if call.board is None and call.alight is None:
            return {"dwell_s": call.dwell}
        cp = self.cor.cps[cp_id]
        level = any(track in p.serves and p.level == "standard" for p in cp.platforms)
        doors = max(1, self.doors_per_side())
        k = self.val("pax_s_level") if level else self.val("pax_s_step")
        pax = (call.board or 0) + (call.alight or 0)
        flow = pax * k / doors
        need = self.val("door_open_delay_s") + self.door_open_s + flow + self.val("door_close_lead_s")
        return {"dwell_s": round(max(call.dwell, need), 1), "boarding": "level" if level else "step",
                "passengers": pax, "doors": doors, "flow_s": round(flow, 1), "needed_s": round(need, 1), "scheduled_min_s": call.dwell}

    def arrive(self, tr: Train, d_err: float):
        cp_id, track = tr.hop_target
        tr.cp, tr.track = cp_id, track
        tr.phase = "standing"
        tr.t_stop = self.t
        if tr.hop_id in self.il.active:
            self.il.release(tr.hop_id)                    # standing consist is protected by occupancy
        goal = tr.plan.calls[tr.call_i + 1]
        if cp_id == goal.cp and not tr.ma_hold:
            tr.call_i += 1
            call = tr.plan.calls[tr.call_i]
            dw = self.dwell_for(call, cp_id, track)
            tr.ready_t = self.t + dw["dwell_s"]
            if call.arr_t is not None:
                tr.late_s = self.t - call.arr_t
            if call.dep_t is not None:
                tr.ready_t = max(tr.ready_t, call.dep_t)
            self.ev(tr, "arrive", cp=cp_id, track=track, stop_error_m=round(d_err, 2))
            plats = [p.id for p in self.cor.cps[cp_id].platforms if track in p.serves]
            elev = [p.id for p in self.cor.cps[cp_id].platforms if track in p.serves and p.level == "standard"]
            self.ev(tr, "doors_open", cp=cp_id, platforms=plats, delay_s=self.val("door_open_delay_s"),
                    boarding="elevated platform: step/gap not assumed level" if elev else "low-level platform: steps")
            self.ev(tr, "boarding_window", cp=cp_id, **dw)
            self.rows.append(dict(train=tr.id, kind="arrival", cp=cp_id, track=track, t=self.t, stop_error_m=round(d_err, 2), dwell=dw["dwell_s"],
                                  boarding=dw.get("boarding"),
                                  late_s=None if call.arr_t is None else round(self.t - call.arr_t, 1), time_estimated=call.time_estimated))
        else:
            tr.ready_t = self.t
            self.ev(tr, "hold", cp=cp_id, track=track, stop_error_m=round(d_err, 2))

    def invariants(self):
        covs = [(o.id, self.coverage(o)) for o in self.trains if o.phase in ("standing", "moving")]
        for i in range(len(covs)):
            for j in range(i + 1, len(covs)):
                if covs[i][1] & covs[j][1]:
                    self.max_overlap += 1
                    key = ("viol", covs[i][0], covs[j][0])
                    if key not in self._viol:
                        self._viol.add(key)
                        self.ev(None, "VIOLATION", a=covs[i][0], b=covs[j][0], edges=sorted(covs[i][1] & covs[j][1]))

    # ------------------------------------------------------------------ recording
    def car_poses(self, tr: Train):
        cons = tr.cons
        rt = tr.rt
        out = []
        for i, v in enumerate(cons.vehicles):
            c = float(cons.centre_offset[i])
            if tr.cab_leading:
                c = -(tr.L + c)
            tc = self._tc(v)
            sc = tr.s + c
            pf, pr = rt.at(min(max(sc + tc / 2, 0.0), rt.length)), rt.at(min(max(sc - tc / 2, 0.0), rt.length))
            yaw = math.atan2(pf.y - pr.y, pf.x - pr.x)
            out.append((round((pf.x + pr.x) / 2, 2), round((pf.y + pr.y) / 2, 2), round(yaw + (math.pi if tr.cab_leading else 0.0), 4)))
        return out

    def _tc(self, v):
        sid = getattr(v.spec, "id", None) or str(v.spec)
        return TRUCK_CENTRES.get(sid, 18.0)

    def corridor_chainage(self, tr: Train) -> float:
        """Position of the front along the main line (metres from Smiths Falls) for schematics: section local chainage, or the CP window
        coordinate of the front edge (diagonals use their start)."""
        i = self.step_index(tr.rt, tr.s)
        st = tr.rt.steps[i]
        loc = tr.s - tr.rt.offsets[i]
        eid = st.edge.id
        if eid.startswith("SEC."):
            a = self.cor.cps[self.cor.sections[eid][0]]
            base = a.s0 + a.length
            return base + (loc if st.direction > 0 else st.edge.alignment.length - loc)
        cp = self.cor.cps[eid.split(".")[0]]
        return cp.s0 + self.cor.u_along(cp, eid, loc if st.direction > 0 else st.edge.alignment.length - loc)

    def record(self):
        row = {"t": round(self.t, 1), "trains": {}}
        for tr in self.trains:
            if tr.phase in ("standing", "moving"):
                row["trains"][tr.id] = {"v": round(tr.v, 2), "ch": round(self.corridor_chainage(tr), 1), "cars": self.car_poses(tr), "ph": tr.phase[0]}
        self.samples.append(row)

    # ------------------------------------------------------------------ run
    def run(self, rec_dt: float = 2.0) -> dict:
        t_end = self.sc.horizon
        last_rec = -1e9
        while self.t <= t_end:
            for tr in self.trains:
                self.step_train(tr)
            self.invariants()
            for ob in self.observers:
                ob.sample(self)
            if self.t - last_rec >= rec_dt - 1e-9:
                self.record(); last_rec = self.t
            if all(tr.phase == "gone" or (tr.phase == "standing" and tr.call_i + 1 >= len(tr.plan.calls) and not tr.plan.despawn_at_end) for tr in self.trains):
                break
            self.t += 1.0
        return self.result()

    def result(self) -> dict:
        arr = [r for r in self.rows if r["kind"] == "arrival"]
        dep = [r for r in self.rows if r["kind"] == "departure"]
        done = all(tr.phase == "gone" or tr.call_i + 1 >= len(tr.plan.calls) for tr in self.trains)
        return dict(scenario=self.sc.name, description=self.sc.description, end_time_s=self.t, completed=done,
                    trains=[tr.id for tr in self.trains], rows=self.rows, events=self.events, overlaps=self.max_overlap,
                    params=self.P, max_stop_error_m=max((abs(r["stop_error_m"]) for r in arr), default=0.0),
                    total_delay_s=round(sum(r["delay"] for r in dep), 1), refusals=self.refusals,
                    signal_mode=self.val("signal_mode"), aspects_seen={tr.id: dict(tr.aspects_seen) for tr in self.trains},
                    protection=self.protection_log)
