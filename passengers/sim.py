# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Individually tracked passengers at a station: arrive, find out the track, walk, wait, queue, board; alight and leave.

Inputs: a station walking network (``passengers.stations``, ``railwayassets.station-nav/1.0.0``) and a scenario
(``railwayassets.passenger-scenario/1.0.0``): trains with track, arrival and departure times, door positions, how many
board and alight, when the track is announced and any track changes. Those are TransitOps' to supply; the example
scenarios in ``passengers/data/scenarios`` are ASSUMED demand for testing only.

Information: a passenger who does not already know the track learns it from (a) the departure board in the concourse
once the track is announced, (b) a PA announcement heard inside a PA zone, (c) the staff post, (d) a platform display
on their platform after a track change. Each source exists only where the station network lists the device.

Deterministic: fixed time step, a seeded 32-bit generator (mulberry32) and fixed iteration order. ``viewer/js/passengers.js``
is a line-by-line port; ``tests/passengers`` checks that both give the same events.

Not modelled: collisions and crowd density (people pass through each other), elevator capacity, fare gates, ticket
purchase, people who give up, wheelchair ramps on board. Every behavioural value is in PARAMS with its status.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

SCHEMA_SCENARIO = "railwayassets.passenger-scenario/1.0.0"
SCHEMA_RUN = "railwayassets.passenger-run/1.0.0"
REPO = Path(__file__).resolve().parents[1]


def _engine_params():
    try:
        from corridor.engine import PARAMS as E
        return {k: E[k]["value"] for k in ("pax_s_level", "pax_s_step", "door_open_delay_s", "door_close_lead_s")}
    except Exception:  # pragma: no cover - the corridor package is part of this repository
        return dict(pax_s_level=2.0, pax_s_step=3.5, door_open_delay_s=5.0, door_close_lead_s=8.0)


_E = _engine_params()
A = "assumed"
PARAMS = {
    "dt_s": dict(value=0.5, status="numerical", note="Fixed time step."),
    "record_dt_s": dict(value=1.0, status="numerical", note="Position frames are recorded at this interval."),
    "walk_speed_mean": dict(value=1.2, status="estimated", note="Ottawa spec operations.walking_speed."),
    "walk_speed_spread": dict(value=0.2, status=A, note="Each passenger's speed is uniform in mean +- spread."),
    "reduced_mobility_share": dict(value=0.05, status=A, note="Share of passengers who use only accessible routes (no stairs)."),
    "reduced_mobility_speed": dict(value=0.8, status=A, note="Walking speed of those passengers, m/s."),
    "luggage_share": dict(value=0.3, status=A, note="Share carrying a suitcase."),
    "luggage_speed_factor": dict(value=0.9, status=A, note="Walking speed factor with a suitcase."),
    "luggage_door_factor": dict(value=1.3, status=A, note="Door time factor with a suitcase."),
    "stairs_speed_factor": dict(value=0.5, status=A, note="Speed along the stair slope relative to level walking."),
    "ramp_speed_factor": dict(value=0.9, status=A, note="Speed on ramps relative to level walking."),
    "elevator_dwell_s": dict(value=25.0, status="estimated", note="Ottawa spec operations.elevator_dwell (wait plus doors)."),
    "elevator_speed": dict(value=0.5, status="estimated", note="Ottawa spec operations.elevator_speed, m/s."),
    "familiar_share": dict(value=0.3, status=A, note="Regular riders who head for the scheduled track without looking it up."),
    "board_read_s": dict(value=5.0, status=A, note="Time to read a departure board or platform display."),
    "pa_hear_p": dict(value=0.85, status=A, note="Chance that a passenger inside a PA zone takes in one announcement."),
    "pa_repeat_s": dict(value=120.0, status=A, note="Track announcements repeat at this interval until departure."),
    "announce_lead_s": dict(value=600.0, status=A, note="Track announced this long before departure when the scenario gives no time."),
    "staff_ask_before_s": dict(value=300.0, status=A, note="A passenger who still does not know the track this close to departure asks staff."),
    "staff_service_s": dict(value=30.0, status=A, note="Time staff take per question."),
    "pax_s_level": dict(value=_E["pax_s_level"], status=A, note="Seconds per passenger per door, level boarding. Same placeholder as corridor/engine.py PARAMS (no source)."),
    "pax_s_step": dict(value=_E["pax_s_step"], status=A, note="Seconds per passenger per door with steps. Same placeholder as corridor/engine.py PARAMS (no source)."),
    "door_open_delay_s": dict(value=_E["door_open_delay_s"], status=A, note="corridor/engine.py PARAMS."),
    "door_opening_s": dict(value=3.0, status=A, note="Door leaf opening time when the scenario gives none."),
    "door_close_lead_s": dict(value=_E["door_close_lead_s"], status=A, note="corridor/engine.py PARAMS: doors close this long before departure."),
    "wait_back_m": dict(value=1.5, status=A, note="Waiting passengers stand at least this far back from the platform edge."),
    "queue_spacing_m": dict(value=0.6, status=A, note="Spacing of people queuing at a door."),
    "arrive_early_s": dict(value=1200.0, status=A, note="Boarding passengers arrive uniformly between this long and arrive_late_s before departure."),
    "arrive_late_s": dict(value=180.0, status=A, note="See arrive_early_s."),
}


def param_values(overrides=None):
    p = {k: v["value"] for k, v in PARAMS.items()}
    p.update(overrides or {})
    return p


# --------------------------------------------------------------------------- deterministic helpers (ported to JS)

M32 = 0xFFFFFFFF


class Rng:
    """mulberry32, identical to the JS version in viewer/js/passengers.js."""

    def __init__(self, seed: int):
        self.a = seed & M32

    def next(self) -> float:
        self.a = (self.a + 0x6D2B79F5) & M32
        a = self.a
        t = ((a ^ (a >> 15)) * (1 | a)) & M32
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & M32)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296.0


def dist(ax, ay, az, bx, by, bz):
    dx, dy, dz = bx - ax, by - ay, bz - az
    return math.sqrt(dx * dx + dy * dy + dz * dz)


# --------------------------------------------------------------------------- simulation

class Sim:
    def __init__(self, nav: dict, scenario: dict, params: dict | None = None):
        self.nav, self.sc = nav, scenario
        self.p = param_values(params or scenario.get("params"))
        self.rng = Rng(int(scenario.get("seed", 1)))
        self.t = 0.0
        self.step_no = 0
        self.nodes = nav["nodes"]
        self.nidx = {n["id"]: i for i, n in enumerate(self.nodes)}
        self.adj = [[] for _ in self.nodes]
        for e in nav["edges"]:
            a, b = self.nidx[e["a"]], self.nidx[e["b"]]
            self.adj[a].append((b, e))
            self.adj[b].append((a, e))
        self.plats = {p["id"]: p for p in nav["platforms"]}
        self.plat_order = [p["id"] for p in nav["platforms"]]
        self.access = nav["access"]
        dev = nav["devices"]
        self.boards = [d for d in dev if d["kind"] == "departure_board"]
        self.pids = [d for d in dev if d["kind"] == "platform_display"]
        self.pa_zones = [d for d in dev if d["kind"] == "pa_zone"]
        staff = [d for d in dev if d["kind"] == "staff_post" and d.get("staffed", True)]
        self.staff = staff[0] if staff else None
        self.staff_queue, self.staff_busy_until, self.staff_serving = [], 0.0, None
        self.trains = []
        for tr in scenario["trains"]:
            t = dict(tr)
            t["track_now"] = tr["track"]
            if t.get("announce_s") is None:
                t["announce_s"] = tr["depart_s"] - self.p["announce_lead_s"]
            t["open_s"] = tr["arrive_s"] + self.p["door_open_delay_s"] + tr.get("door_opening_s", self.p["door_opening_s"])
            t["close_s"] = tr["depart_s"] - self.p["door_close_lead_s"]
            t["doors_open"] = False
            t["servers"] = []
            self.trains.append(t)
        self.tidx = {t["id"]: i for i, t in enumerate(self.trains)}
        self.agents = []
        self.events = []
        self.frames = []
        self._schedule()

    # ------------------------------------------------------------------ schedule
    def _schedule(self):
        p, rng = self.p, self.rng
        sched = []          # (time, order, kind, payload)
        k = 0
        spawns = []
        for ti, tr in enumerate(self.trains):
            for i in range(int(tr.get("board", 0))):
                ts = tr["depart_s"] - p["arrive_early_s"] + rng.next() * (p["arrive_early_s"] - p["arrive_late_s"])
                ts = math.floor(ts / p["dt_s"]) * p["dt_s"]
                spawns.append((max(0.0, ts), ti, i))
        spawns.sort(key=lambda s: (s[0], s[1], s[2]))
        for ts, ti, i in spawns:
            sched.append((ts, k, "spawn", ti)); k += 1
        for ti, tr in enumerate(self.trains):
            t = tr["announce_s"]
            while t < tr["depart_s"]:
                sched.append((max(0.0, t), k, "pa", ti)); k += 1
                t += p["pa_repeat_s"]
            for ch in self.sc.get("track_changes", []):
                if ch["train"] == tr["id"]:
                    sched.append((ch["at_s"], k, "change", (ti, ch["track"]))); k += 1
            sched.append((tr["open_s"], k, "open", ti)); k += 1
            sched.append((tr["close_s"], k, "close", ti)); k += 1
        sched.sort(key=lambda s: (s[0], s[1]))
        self.sched = sched
        self.si = 0

    # ------------------------------------------------------------------ logging
    def log(self, kind, agent=None, **kw):
        e = dict(t=self.t, event=kind)
        if agent is not None:
            e["agent"] = agent["id"]
        e.update(kw)
        self.events.append(e)

    # ------------------------------------------------------------------ agents
    def spawn(self, train_i, kind, x=None, y=None, z=None, plat=None):
        p, rng = self.p, self.rng
        tr = self.trains[train_i]
        r1, r2, r3, r4 = rng.next(), rng.next(), rng.next(), rng.next()
        rm = r1 < p["reduced_mobility_share"]
        lug = r2 < p["luggage_share"]
        v = p["reduced_mobility_speed"] if rm else p["walk_speed_mean"] + (2.0 * r3 - 1.0) * p["walk_speed_spread"]
        if lug:
            v = v * p["luggage_speed_factor"]
        a = dict(id=len(self.agents), train=tr["id"], ti=train_i, kind=kind, v=v, rm=rm, luggage=lug,
                 familiar=(kind == "board" and r4 < p["familiar_share"]), state="new", legs=[], leg=0, leg_t=0.0,
                 x=0.0, y=0.0, z=0.0, track=None, plat=None, face=None, server=None, read_until=None,
                 t0=self.t, look=rng.next(), info=None)
        self.agents.append(a)
        if kind == "board":
            n = self.nodes[self.nidx["entrance"]]
            a["x"], a["y"], a["z"] = n["x"], n["y"], n["z"]
            if a["familiar"]:
                a["track"] = tr["track"]
                a["info"] = "familiar"
            self.log("enter", a, train=tr["id"], reduced_mobility=rm, luggage=lug, familiar=a["familiar"])
            self.go(a, {"node": "concourse"}, "to_concourse")
        else:
            a["x"], a["y"], a["z"], a["plat"] = x, y, z, plat
            self.log("alight", a, train=tr["id"], platform=plat)
            self.go(a, {"node": "entrance"}, "exiting")
        return a

    # ------------------------------------------------------------------ routing
    def edge_time(self, a, e):
        k = e["kind"]
        if k == "elevator":
            return self.p["elevator_dwell_s"] + e["rise"] / self.p["elevator_speed"]
        f = self.p["stairs_speed_factor"] if k == "stairs" else (self.p["ramp_speed_factor"] if k == "ramp" else 1.0)
        return e["length"] / (a["v"] * f)

    def dijkstra(self, a, src):
        n = len(self.nodes)
        INF = float("inf")
        d = [INF] * n
        prev = [-1] * n
        pe = [None] * n
        done = [False] * n
        d[src] = 0.0
        for _ in range(n):
            u, best = -1, INF
            for i in range(n):
                if not done[i] and d[i] < best:
                    u, best = i, d[i]
            if u < 0:
                break
            done[u] = True
            for v, e in self.adj[u]:
                if a["rm"] and not e["accessible"]:
                    continue
                nd = d[u] + self.edge_time(a, e)
                if nd < d[v]:
                    d[v], prev[v], pe[v] = nd, u, e
        return d, prev, pe

    def go(self, a, dst, state):
        """Plan legs from the agent's position to dst ({'node': id} or {'plat': id, 'pt': (x, y, z)}); set state."""
        src_nodes = [self.nidx[n] for n in self.access[a["plat"]]] if a["plat"] is not None else None
        if src_nodes is None:
            src_nodes = [self._nearest_node(a)]
        dst_nodes = [self.nidx[dst["node"]]] if "node" in dst else [self.nidx[n] for n in self.access[dst["plat"]]]
        best = None
        for s in src_nodes:
            sn = self.nodes[s]
            c0 = dist(a["x"], a["y"], a["z"], sn["x"], sn["y"], sn["z"]) / a["v"]
            d, prev, pe = self.dijkstra(a, s)
            for t in dst_nodes:
                if d[t] == float("inf"):
                    continue
                tn = self.nodes[t]
                c1 = 0.0
                if "pt" in dst:
                    px, py, pz = dst["pt"]
                    c1 = dist(tn["x"], tn["y"], tn["z"], px, py, pz) / a["v"]
                c = c0 + d[t] + c1
                if best is None or c < best[0]:
                    best = (c, s, t, prev, pe)
        if best is None:
            a["state"] = "no_accessible_route"
            a["legs"], a["leg"], a["leg_t"] = [], 0, 0.0
            self.log("no_accessible_route", a, to=dst.get("node", dst.get("plat")))
            return False
        _, s, t, prev, pe = best
        chain = []
        u = t
        while u != s:
            chain.append((prev[u], u, pe[u]))
            u = prev[u]
        chain.reverse()
        legs = []
        sn = self.nodes[s]
        self._leg(legs, a["x"], a["y"], a["z"], sn["x"], sn["y"], sn["z"], dist(a["x"], a["y"], a["z"], sn["x"], sn["y"], sn["z"]) / a["v"], "walk")
        for u, v, e in chain:
            nu, nv = self.nodes[u], self.nodes[v]
            self._leg(legs, nu["x"], nu["y"], nu["z"], nv["x"], nv["y"], nv["z"], self.edge_time(a, e), e["kind"])
        if "pt" in dst:
            tn = self.nodes[t]
            px, py, pz = dst["pt"]
            self._leg(legs, tn["x"], tn["y"], tn["z"], px, py, pz, dist(tn["x"], tn["y"], tn["z"], px, py, pz) / a["v"], "walk")
            a["plat_next"] = dst["plat"]
        else:
            a["plat_next"] = None
        a["legs"], a["leg"], a["leg_t"], a["state"] = legs, 0, 0.0, state
        return True

    @staticmethod
    def _leg(legs, x0, y0, z0, x1, y1, z1, dur, kind):
        if dur > 0.0:
            legs.append((x0, y0, z0, x1, y1, z1, dur, kind))

    def _nearest_node(self, a):
        best, bi = float("inf"), 0
        for i, n in enumerate(self.nodes):
            d = dist(a["x"], a["y"], a["z"], n["x"], n["y"], n["z"])
            if d < best:
                best, bi = d, i
        return bi

    def walk_to(self, a, x, y, z, state):
        """Straight walk on the same level (platform or concourse)."""
        legs = []
        self._leg(legs, a["x"], a["y"], a["z"], x, y, z, dist(a["x"], a["y"], a["z"], x, y, z) / a["v"], "walk")
        a["legs"], a["leg"], a["leg_t"], a["state"] = legs, 0, 0.0, state

    def move(self, a, dt):
        """Advance along the legs; True when the last leg has just been completed."""
        if not a["legs"]:
            return False
        a["leg_t"] += dt
        while a["leg"] < len(a["legs"]) and a["leg_t"] >= a["legs"][a["leg"]][6]:
            a["leg_t"] -= a["legs"][a["leg"]][6]
            a["leg"] += 1
        if a["leg"] >= len(a["legs"]):
            L = a["legs"][-1]
            a["x"], a["y"], a["z"] = L[3], L[4], L[5]
            a["legs"], a["leg"], a["leg_t"] = [], 0, 0.0
            return True
        L = a["legs"][a["leg"]]
        f = a["leg_t"] / L[6]
        a["x"], a["y"], a["z"] = L[0] + (L[3] - L[0]) * f, L[1] + (L[4] - L[1]) * f, L[2] + (L[5] - L[2]) * f
        return False

    # ------------------------------------------------------------------ station knowledge
    def faces_for(self, track):
        out = []
        for pid in self.plat_order:
            for f in self.plats[pid]["faces"]:
                if f["track"] == track:
                    out.append((pid, f))
        return out

    def wait_spot(self, a, pid, f):
        tr = self.trains[a["ti"]]
        P = self.plats[pid]
        xs = tr.get("doors") or [0.5 * (P["x0"] + P["x1"])]
        lo, hi = max(P["x0"] + 2.0, min(xs) - 5.0), min(P["x1"] - 2.0, max(xs) + 5.0)
        if hi < lo:
            lo, hi = P["x0"] + 2.0, P["x1"] - 2.0
        x = lo + (hi - lo) * a["look"]
        width = P["y_hi"] - P["y_lo"]
        back = self.p["wait_back_m"]
        room = width - back - 0.5 if P["kind"] == "side" else 0.5 * width - back - 0.3
        y = f["edge_y"] + f["side"] * (back + max(0.0, room) * 0.5 * a["look"])
        return (x, y, P["z"])

    def go_platform(self, a):
        """Head for the platform serving the known track that is quickest to reach."""
        best, bd = None, 0.0
        for pid, f in self.faces_for(a["track"]):
            spot = self.wait_spot(a, pid, f)
            if a["plat"] == pid:
                best = (pid, f, spot)
                break
            d = float("inf")
            for nid in self.access[pid]:
                n = self.nodes[self.nidx[nid]]
                d = min(d, dist(a["x"], a["y"], a["z"], n["x"], n["y"], n["z"]))
            if best is None or d < bd:
                best, bd = (pid, f, spot), d
        if best is None:
            self.log("unknown_track", a, track=a["track"])
            a["state"] = "lost"
            return
        pid, f, spot = best
        a["face"] = f["id"]
        if a["plat"] == pid:
            self.walk_to(a, spot[0], spot[1], spot[2], "to_platform")
            a["plat_next"] = pid
        else:
            self.go(a, {"plat": pid, "pt": spot}, "to_platform")

    def announced(self, tr):
        return self.t >= tr["announce_s"]

    def in_pa(self, a):
        for z in self.pa_zones:
            s = z["zone"]
            if s["shape"] == "circle":
                dx, dy = a["x"] - s["x"], a["y"] - s["y"]
                if dx * dx + dy * dy <= s["r"] * s["r"] and a["z"] > -1.0:
                    return True
            elif s["x0"] <= a["x"] <= s["x1"] and s["y0"] <= a["y"] <= s["y1"] and a["z"] > -1.0:
                return True
        return False

    def near(self, a, devs, platform=None):
        for d in devs:
            if platform is not None and d.get("platform") != platform:
                continue
            dx, dy = a["x"] - d["x"], a["y"] - d["y"]
            if dx * dx + dy * dy <= d["range"] * d["range"]:
                return True
        return False

    def learn(self, a, source):
        tr = self.trains[a["ti"]]
        old = a["track"]
        a["track"] = tr["track_now"]
        a["info"] = source
        self.log("info", a, source=source, track=a["track"])
        if a["state"] in ("wait_info",):
            self.go_platform(a)
        elif a["state"] == "waiting" and old != a["track"]:
            self.go_platform(a)
        # walking agents act on it when they arrive (concourse: head for the platform; platform: re-check the face)

    # ------------------------------------------------------------------ doors
    def open_doors(self, ti):
        tr = self.trains[ti]
        tr["doors_open"] = True
        p = self.p
        servers = []
        for pid, f in self.faces_for(tr["track_now"]):
            P = self.plats[pid]
            for x in tr.get("doors", []):
                if P["x0"] <= x <= P["x1"]:
                    servers.append(dict(plat=pid, face=f["id"], x=x, y=f["edge_y"] + f["side"] * 0.5, z=P["z"], side=f["side"],
                                        edge_y=f["edge_y"], pax_s=p["pax_s_level"] if f["level"] == "standard" else p["pax_s_step"],
                                        queue=[], alight=0, busy=0.0, n=len(servers)))
        tr["servers"] = servers
        self.log("doors_open", train=tr["id"], track=tr["track_now"], doors=len(servers))
        if servers:
            for i in range(int(tr.get("alight", 0))):
                servers[i % len(servers)]["alight"] += 1

    def choose_door(self, a):
        tr = self.trains[a["ti"]]
        best, bc = None, 0.0
        for s in tr["servers"]:
            if s["face"] != a["face"]:
                continue
            c = dist(a["x"], a["y"], 0.0, s["x"], s["y"], 0.0) / a["v"] + (len(s["queue"]) + s["alight"]) * s["pax_s"]
            if best is None or c < bc:
                best, bc = s, c
        if best is None:
            self.log("no_door", a, face=a["face"])
            a["state"] = "waiting_no_door"
            return
        best["queue"].append(a["id"])
        a["server"] = best["n"]
        self.to_slot(a, best, len(best["queue"]) - 1)

    def to_slot(self, a, s, k):
        q = self.p["queue_spacing_m"]
        x = s["x"] + (0.3 if k % 2 else 0.0) * (1 if (k // 2) % 2 else -1)
        y = s["y"] + s["side"] * k * q
        self.walk_to(a, x, y, s["z"], "queueing")
        a["slot"] = k

    def close_doors(self, ti):
        tr = self.trains[ti]
        tr["doors_open"] = False
        left = 0
        for a in self.agents:
            if a["ti"] == ti and a["kind"] == "board" and a["state"] not in ("boarded", "missed", "to_concourse_missed", "no_accessible_route"):
                left += 1
                self.log("missed", a, state=a["state"])
                if a["state"] in ("waiting", "queueing", "waiting_no_door"):
                    self.go(a, {"node": "concourse"}, "to_concourse_missed")
                else:
                    a["missed"] = True
        for s in tr["servers"]:
            s["queue"] = []
        self.log("doors_closed", train=tr["id"], left_behind=left)

    # ------------------------------------------------------------------ step
    def step(self):
        p = self.p
        dt = p["dt_s"]
        while self.si < len(self.sched) and self.sched[self.si][0] <= self.t + 1e-9:
            _, _, kind, pl = self.sched[self.si]
            self.si += 1
            if kind == "spawn":
                self.spawn(pl, "board")
            elif kind == "pa":
                self.pa(pl)
            elif kind == "change":
                ti, track = pl
                self.trains[ti]["track_now"] = track
                self.log("track_change", train=self.trains[ti]["id"], track=track)
                self.pa(ti)
            elif kind == "open":
                self.open_doors(pl)
            elif kind == "close":
                self.close_doors(pl)
        for a in list(self.agents):
            self.update(a, dt)
        for tr in self.trains:
            if tr["doors_open"]:
                for s in tr["servers"]:
                    self.serve(tr, s)
        if self.staff is not None:
            self.serve_staff()
        rec = int(round(p["record_dt_s"] / dt))
        if self.step_no % rec == 0:
            self.frames.append([self.t, [[a["id"], a["x"], a["y"], a["z"], a["state"]] for a in self.agents if a["state"] not in ("boarded", "exited")]])
        self.step_no += 1
        self.t = self.step_no * dt

    def pa(self, ti):
        tr = self.trains[ti]
        if self.t < tr["announce_s"]:
            return
        self.log("pa", train=tr["id"], track=tr["track_now"])
        for a in self.agents:
            if a["ti"] != ti or a["kind"] != "board" or a["state"] in ("boarded", "missed", "to_concourse_missed", "no_accessible_route"):
                continue
            if not self.in_pa(a):
                continue
            if self.rng.next() < self.p["pa_hear_p"] and a["track"] != tr["track_now"]:
                self.learn(a, "pa")

    def serve(self, tr, s):
        if self.t < s["busy"]:
            return
        if s["alight"] > 0:
            s["alight"] -= 1
            a = self.spawn(self.tidx[tr["id"]], "alight", s["x"], s["y"], s["z"], s["plat"])
            s["busy"] = self.t + s["pax_s"] * (self.p["luggage_door_factor"] if a["luggage"] else 1.0)
            return
        if s["queue"]:
            a = self.agents[s["queue"][0]]
            if a["state"] == "queueing" and not a["legs"] and a["slot"] == 0:
                s["queue"].pop(0)
                a["state"] = "boarded"
                self.log("board", a, train=tr["id"], wait_s=self.t - a["t0"], door=s["n"], face=s["face"], platform=s["plat"], info=a["info"])
                s["busy"] = self.t + s["pax_s"] * (self.p["luggage_door_factor"] if a["luggage"] else 1.0)
                for k, i in enumerate(s["queue"]):
                    self.to_slot(self.agents[i], s, k)

    def serve_staff(self):
        st = self.staff
        if self.staff_serving is not None and self.t >= self.staff_busy_until:
            a = self.agents[self.staff_serving]
            self.staff_serving = None
            a["state"] = "wait_info"
            self.learn(a, "staff")
        if self.staff_serving is None and self.staff_queue:
            a = self.agents[self.staff_queue[0]]
            if a["state"] == "at_staff":
                self.staff_queue.pop(0)
                self.staff_serving = a["id"]
                self.staff_busy_until = self.t + self.p["staff_service_s"]

    def update(self, a, dt):
        st = a["state"]
        if st in ("boarded", "exited", "missed", "no_accessible_route", "lost"):
            return
        arrived = self.move(a, dt)
        tr = self.trains[a["ti"]]
        if arrived:
            if st == "to_concourse":
                self.at_concourse(a)
            elif st == "to_platform":
                a["plat"] = a["plat_next"]
                a["state"] = "waiting"
                self.log("on_platform", a, platform=a["plat"], face=a["face"])
                serves = any(f["track"] == a["track"] and f["id"] == a["face"] for f in self.plats[a["plat"]]["faces"])
                if a.get("missed"):
                    self.go(a, {"node": "concourse"}, "to_concourse_missed")
                elif not serves:
                    self.go_platform(a)          # learned of a track change on the way
                elif tr["doors_open"] and a["track"] == tr["track_now"]:
                    self.choose_door(a)
            elif st == "to_wait_info":
                a["state"] = "wait_info"
            elif st == "to_staff":
                a["state"] = "at_staff"
                self.staff_queue.append(a["id"])
            elif st == "exiting":
                a["state"] = "exited"
                self.log("exit", a)
            elif st == "to_concourse_missed":
                a["state"] = "missed"
                a["plat"] = None
        st = a["state"]
        if st == "wait_info":
            if a.get("missed"):
                self.log("missed_arrived_late", a)
                a["state"] = "missed"
                return
            if a["read_until"] is not None:
                if self.t >= a["read_until"]:
                    a["read_until"] = None
                    self.learn(a, "board")
                return
            if self.announced(tr) and self.near(a, self.boards):
                a["read_until"] = self.t + self.p["board_read_s"]
            elif self.staff is not None and self.announced(tr) and self.t >= tr["depart_s"] - self.p["staff_ask_before_s"]:
                self.go_staff(a)
        elif st == "waiting":
            if a.get("missed"):
                return
            if a["read_until"] is not None:
                if self.t >= a["read_until"]:
                    a["read_until"] = None
                    if a["track"] != tr["track_now"]:
                        self.learn(a, "platform_display")
                return
            if a["track"] != tr["track_now"] and self.announced(tr) and self.near(a, self.pids, a["plat"]):
                a["read_until"] = self.t + self.p["board_read_s"]
            elif tr["doors_open"] and a["track"] == tr["track_now"]:
                self.choose_door(a)

    def at_concourse(self, a):
        tr = self.trains[a["ti"]]
        a["plat"] = None
        if a.get("missed"):
            a["state"] = "missed"
            self.log("missed_arrived_late", a)
            return
        if a["track"] is not None:
            self.go_platform(a)
            return
        # stand near the departure board (or near the concourse if there is none)
        c = self.nodes[self.nidx["concourse"]]
        bx, by = (self.boards[0]["x"], self.boards[0]["y"]) if self.boards else (c["x"], c["y"])
        r = 2.0 + 4.0 * a["look"]
        self.walk_to(a, bx + r * (2.0 * self.rng.next() - 1.0), by - 2.0 - 0.5 * r, c["z"], "to_wait_info")

    def go_staff(self, a):
        s = self.staff
        k = len(self.staff_queue)
        self.walk_to(a, s["x"], s["y"] - 1.0 - 0.6 * k, 0.0, "to_staff")

    # ------------------------------------------------------------------ run
    def run(self, until=None):
        end = until if until is not None else self.sc.get("horizon_s", max(t["depart_s"] for t in self.trains) + 900.0)
        while self.t <= end + 1e-9:
            self.step()
        return self.result()

    def result(self):
        per = []
        for tr in self.trains:
            ag = [a for a in self.agents if a["ti"] == self.tidx[tr["id"]]]
            b = [a for a in ag if a["kind"] == "board"]
            src = {}
            for a in b:
                if a["state"] == "boarded":
                    src[a["info"]] = src.get(a["info"], 0) + 1
            per.append(dict(train=tr["id"], track=tr["track_now"], board_demand=len(b),
                            boarded=sum(a["state"] == "boarded" for a in b),
                            missed=sum(a["state"] in ("missed", "to_concourse_missed") or bool(a.get("missed")) for a in b),
                            no_accessible_route=sum(a["state"] == "no_accessible_route" for a in b),
                            alighted=sum(a["kind"] == "alight" for a in ag),
                            exited=sum(a["kind"] == "alight" and a["state"] == "exited" for a in ag),
                            boarded_by_info_source=dict(sorted(src.items(), key=lambda kv: str(kv[0])))))
        return dict(schema=SCHEMA_RUN, station=self.nav["id"], scenario=self.sc.get("id"), seed=self.sc.get("seed", 1),
                    status="GENERATED", not_real="Demand and timings are scenario inputs; behaviour values are assumed (see params).",
                    params=self.p, trains=per, events=self.events)


# --------------------------------------------------------------------------- example scenarios (ASSUMED demand)

def train_doors(positioning: dict, front_x: float, heading: int = 1, side: str = "L") -> list:
    """Door centre x positions of a consist whose front is at ``front_x`` heading +x (heading=1) or -x (-1),
    from a ``railwayassets.train-positioning`` file (vehicle centre_offset + leaf x_range middle)."""
    xs = []
    for v in positioning["vehicles"]:
        d = v.get("doors")
        if not d:
            continue
        for lf in d["leaves"]:
            if lf["side"] != side:
                continue
            xm = 0.5 * (lf["x_range"][0] + lf["x_range"][1])
            off = v["centre_offset"] + (-xm if v.get("reversed") else xm)
            xs.append(round(front_x + heading * off, 3))
    return sorted(xs)


def example_scenario(nav: dict, seed: int = 7, board: int = 60, alight: int = 40, consist="go-transit.mp40-bilevel-10") -> dict:
    """One train per platform track, ASSUMED demand; doors from the consist positioning file, stopped with the
    front 4 m short of the platform's east end (Ottawa spec stop_margin_from_platform_end, estimated)."""
    pos = json.loads((REPO / f"viewer/data/{consist}.positioning.json").read_text())
    trains = []
    seen = set()
    t0 = 900.0
    for P in nav["platforms"]:
        for f in P["faces"]:
            if f["track"] in seen:
                continue
            seen.add(f["track"])
            front = P["x1"] - 4.0
            doors = [x for x in train_doors(pos, front) if P["x0"] <= x <= P["x1"]]
            k = len(trains)
            trains.append(dict(id=f"train{k + 1}", track=f["track"], arrive_s=t0 + 240.0 * k, depart_s=t0 + 240.0 * k + 120.0,
                               doors=doors, board=board, alight=alight, consist=consist, front_x=front, heading=1))
    sc = dict(schema=SCHEMA_SCENARIO, id=f"{nav['id']}.example", station=nav["id"], seed=seed,
              status="assumed", note="Illustrative demand for testing; not ridership data.", trains=trains, track_changes=[])
    if len(trains) >= 2:
        # one track change, announced 4 minutes before the first train departs
        sc["track_changes"].append(dict(train=trains[0]["id"], at_s=trains[0]["depart_s"] - 240.0, track=trains[1]["track"]))
    return sc
