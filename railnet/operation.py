# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Movement authority and automatic train operation over the connected network (``railnet.build.RailNet``).

Reuses the existing systems: ``signalling.Interlocking`` / ``SignalSystem`` for routes and aspects, the physics
``Simulation`` for train dynamics, and the corridor driver's parameters and control law (``corridor.engine.PARAMS``)
so the driver behaves like the corridor engine's. Generic and illustrative: not VIA, CN or Metrolinx practice.

Movement-authority interface (for RailOps):
    path    = plan_path(rn, ["union", "guildwood", ...])            # [(edge id, direction)]
    rids    = routes_on_path(rn, path)                               # interlocking routes the path needs, in order
    granted = set_routes(rn, rids, occupied)                         # request them (interlocking R4-R6)
    ma      = movement_authority(rn, path, s_front, occupied)        # aspects ahead and the end of authority
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from railwayassets.physics import Simulation
from signalling.aspects import Aspect

from .build import KMH, REPO, RailNet

CONSIST = "via-rail.venture-standard-6"
SPEEDS = REPO / "railnet" / "data" / "section_speeds.json"
EXISTING_CAPS = REPO / "corridor" / "data" / "section_speeds.json"
EXISTING_KEYS = {("brockville", "smiths-falls"): "BRK-SF", ("smiths-falls", "fallowfield"): "SF-FF", ("fallowfield", "ottawa"): "FF-OTT"}
EXISTING_STATIONS = {"ottawa": "OTT", "fallowfield": "FF", "smiths-falls": "SF"}


def _P():
    from corridor.engine import PARAMS
    return {k: v["value"] for k, v in PARAMS.items()}


# ====================================================================================== stations and paths
def stop_point(rn: RailNet, station: str, track: int | None = None) -> tuple[str, float]:
    """(edge id, local chainage of the platform centre) for a station of the new lines or the existing corridor."""
    if station in rn.stations:
        st = rn.stations[station]
        p = st["platforms"][0]
        t = track or p["serves"][0]
        eid = rn.edge_on_track(st["window"], t, st["x"])
        return eid, st["x"] - rn.meta[eid]["x0"]
    cor = rn.corridor
    cp = cor.cps[EXISTING_STATIONS[station]]
    p = cp.platforms[0]
    t = track or p.serves[0]
    u = 0.5 * (p.u0 + p.u1)
    eid, _, _ = cor.edge_at(cp, t, u)
    return eid, cor.local_s(cp, eid, u)


def plan_path(rn: RailNet, stations: list[str], tracks: dict | None = None) -> tuple[list, list]:
    """Shortest path through the platform of every station in order. Returns (path, stops) where stops are
    (station, edge, local s of the platform centre)."""
    tracks = tracks or {}
    stops = [(s, *stop_point(rn, s, tracks.get(s))) for s in stations]
    best = None
    for d0 in (+1, -1):
        try:
            path = [(stops[0][1], d0)]
            for (_, e, _) in stops[1:]:
                leg = rn.shortest_path(path[-1], e)
                path += leg[1:]
        except KeyError:
            continue
        L = sum(rn.net.edges[e].alignment.length for e, _ in path)
        if best is None or L < best[0]:
            best = (L, path)
    if best is None:
        raise KeyError(f"no path through {stations}")
    return best[1], stops


def chainage_of(rn: RailNet, path: list, edge: str, local: float, after: float = -1.0) -> float:
    off = 0.0
    for e, d in path:
        L = rn.net.edges[e].alignment.length
        if e == edge:
            s = off + (local if d > 0 else L - local)
            if s > after:
                return s
        off += L
    raise KeyError(edge)


# ====================================================================================== movement authority
def routes_on_path(rn: RailNet, path: list) -> list[str]:
    """Interlocking routes whose edge sequence appears in ``path`` (in path order)."""
    pos = {}
    for i, st in enumerate(path):
        pos.setdefault(st, []).append(i)
    found = []
    for r in rn.il.routes.values():
        rp = [tuple(x) for x in r.path]
        for i in pos.get(rp[0], []):
            seg = [tuple(x) for x in path[i:i + len(rp)]]
            # whole route on the path, or the path ends inside the route (a train stopping at a platform before the
            # route's exit signal still needs the route set to enter)
            if seg == rp or (i + len(rp) > len(path) and seg == rp[:len(seg)]):
                found.append((i, r.id))
    found.sort()
    out, last_end = [], -1
    for i, rid in found:                        # keep a chain of non-overlapping routes
        r = rn.il.routes[rid]
        if i > last_end:
            out.append(rid)
            last_end = i + len(r.path) - 1
    return out


def set_routes(rn: RailNet, route_ids: list[str], occupied=frozenset()) -> dict:
    res = {}
    for rid in route_ids:
        r = rn.il.request(rid, occupied)
        res[rid] = (r.granted, r.reasons)
    return res


def signals_on_path(rn: RailNet, path: list) -> list[tuple[float, str]]:
    """(route chainage, signal id) of every signal standing on the path and governing the direction of travel."""
    by_edge = {}
    for s in rn.signals.values():
        by_edge.setdefault((s.edge, s.direction), []).append(s)
    out, off = [], 0.0
    for e, d in path:
        L = rn.net.edges[e].alignment.length
        for s in by_edge.get((e, d), []):
            out.append((off + (s.s if d > 0 else L - s.s), s.id))
        off += L
    return sorted(out)


def movement_authority(rn: RailNet, path: list, s_front: float, occupied=frozenset(), sigs: list | None = None) -> dict:
    """End of movement authority: the first signal ahead showing STOP (the train must stop before it), with the aspects
    of the signals ahead up to it. Outside railnet signalling (existing corridor, boundaries) no limit is imposed here."""
    sigs = sigs if sigs is not None else signals_on_path(rn, path)
    ahead = []
    for s, sid in sigs:
        if s < s_front - 1e-6:
            continue
        a = rn.ss.aspect(sid, set(occupied))
        ahead.append(dict(signal=sid, s=round(s, 1), aspect=a.name))
        if a == Aspect.STOP:
            return dict(ma_end=s - 2.0, limited_by=sid, signals=ahead)
    return dict(ma_end=math.inf, limited_by=None, signals=ahead)


# ====================================================================================== automatic train operation
def cap_ranges(fitted: list | None = None) -> list[dict]:
    """Speed caps as chainage ranges. ``axis`` "railnet": absolute axis X of the new lines (railnet/data/section_speeds.json,
    fitted here); ``axis`` "corridor": chainage of the existing corridor alignment (the corridor's own fitted caps,
    corridor/data/section_speeds.json, reused unchanged). All are ESTIMATED, include schedule padding, and are not limits."""
    out = []
    if fitted is None and SPEEDS.exists():
        fitted = json.loads(SPEEDS.read_text())["ranges"]
    out += [dict(r, axis="railnet") for r in (fitted or []) if r.get("cap_kmh")]
    ex = json.loads(EXISTING_CAPS.read_text())["section_kmh"]
    ch = {"brockville": 0.0, "smiths-falls": 44945.0, "fallowfield": 95320.0, "ottawa": 1e9}
    for (a, b), k in EXISTING_KEYS.items():
        if k in ex:
            out.append(dict(key=k, axis="corridor", x0=ch[a], x1=ch[b], cap_kmh=ex[k], source="corridor/data/section_speeds.json"))
    return out


class _CapLookup:
    def __init__(self, rn: RailNet, ranges: list):
        import numpy as np
        self.rn, self.ranges = rn, ranges
        al = rn.corridor.al
        ss = np.arange(0.0, al.length, 5.0)
        self.ss = ss
        self.xy = np.array([[al.at(s).x, al.at(s).y] for s in ss])
        self._ch = {}

    def corridor_chainage(self, eid: str, local: float) -> float:
        import numpy as np
        if eid == "LINK.brockville-sub":
            return local
        if eid not in self._ch:
            a = self.rn.net.edges[eid].alignment
            res = []
            for s in (0.0, a.length):
                p = a.at(s)
                i = int(np.argmin((self.xy[:, 0] - p.x) ** 2 + (self.xy[:, 1] - p.y) ** 2))
                res.append(float(self.ss[i]))
            self._ch[eid] = (res[0], res[1], a.length)
        c0, c1, L = self._ch[eid]
        return c0 + (c1 - c0) * (local / L if L else 0.0)

    def cap(self, eid: str, local: float):
        m = self.rn.meta.get(eid, {})
        if m.get("kind") in ("existing", "link"):
            axis, x = "corridor", self.corridor_chainage(eid, local)
        elif m.get("x0") is not None:
            axis, x = "railnet", m["x0"] + local
        else:
            return None
        for r in self.ranges:
            if r["axis"] == axis and r["x0"] - 1e-6 <= x <= r["x1"] + 1e-6:
                return r["cap_kmh"]
        return None


def run(rn: RailNet, calls: list, consist: str = CONSIST, caps: dict | None = None, dwell_s: float = 60.0, record_dt: float = 30.0,
        line_kmh: float | None = None, set_signals: bool = True, tracks: dict | None = None) -> dict:
    """Drive one train through ``calls`` = [station id or (station id, dwell s)] and stop at each platform centre.
    Speed limits: line speed, curvature (NRWN part only), diverging/loop/link limits on the edges, and the section caps
    keyed "<from>~<to>" (fitted, ESTIMATED; railnet/data/section_speeds.json and the corridor's own fitted caps)."""
    P = _P()
    caps = _CapLookup(rn, cap_ranges(caps))
    line = (line_kmh or rn.data["defaults"]["line_speed_kmh"]["value"]) * KMH
    names = [c if isinstance(c, str) else c[0] for c in calls]
    dwells = [dwell_s if isinstance(c, str) else c[1] for c in calls]
    path, stops = plan_path(rn, names, tracks)
    rt = rn.route(path, "-".join(names))
    al = rt.to_alignment()
    coach = json.loads((REPO / "specifications/vehicles/via-rail.siemens-venture-coach.json").read_text())
    a_serv = coach["braking"]["service_brake_rate"]["value"]
    a_b = P["brake_plan_fraction"] * a_serv
    from railwayassets.registry import load_consist
    L_train = load_consist(consist).length
    # stop positions (front of train, train centred on the platform)
    s_stop, after = [], -1.0
    for (nm, e, loc) in stops:
        c = chainage_of(rn, path, e, loc, after)
        s_stop.append(c)
        after = c
    ds = 10.0
    n = int(al.length / ds) + 2
    lim, j = [], 0
    for i in range(n):
        s = min(i * ds, al.length)
        p = al.at(s)
        v = line
        if p.curvature != 0.0:
            v = min(v, math.sqrt(P["lateral_accel_ms2"] / abs(p.curvature)))
        v = min(v, al.speed_limit(s))
        while j + 1 < len(rt.steps) and rt.offsets[j + 1] <= s:
            j += 1
        st = rt.steps[j]
        loc = s - rt.offsets[j]
        cap = caps.cap(st.edge.id, loc if st.direction > 0 else st.edge.alignment.length - loc)
        if cap:
            v = min(v, cap * KMH)
        lim.append(v)
    kk = int(math.ceil(L_train / ds))
    lim = [min(lim[max(0, i - kk):i + 1]) for i in range(n)]          # hold a limit until the rear has cleared it
    sigs = signals_on_path(rn, path)
    if set_signals:
        rids = routes_on_path(rn, path)
        res = set_routes(rn, rids)
        refused = {k: v[1] for k, v in res.items() if not v[0]}
    else:
        rids, refused = [], {}

    s0 = s_stop[0] + L_train / 2
    sim = Simulation.from_ids(consist, al, dt=P["dt_physics_s"], s0=min(s0, al.length - 1.0), v0=0.0)
    t, log, calls_out, prot = 0.0, [], [], []
    calls_out.append(dict(station=names[0], arr=None, dep=round(dwells[0] if False else 0.0, 1)))
    lag, tau = P["brake_lag_s"], P["engine_response_s"]
    frac = P["brake_plan_fraction"]
    aspects_seen = {}
    ma_events = []
    for k in range(1, len(names)):
        target = s_stop[k] + L_train / 2
        i_end = min(n - 1, int(round(target / ds)))
        va = lim[:]
        for i in range(i_end, n):
            va[i] = 0.0
        for i in range(i_end - 1, -1, -1):
            va[i] = min(lim[i], math.sqrt(va[i + 1] ** 2 + 2 * a_b * ds))

        def vt_at(s):
            i = min(int(s / ds), len(va) - 2)
            f = (s - i * ds) / ds
            return va[i] * (1 - f) + va[i + 1] * f
        prev = {}

        def ctl(tr):
            s, v = tr.position, tr.velocity
            ts = getattr(tr, "t", None)
            acc = (v - prev["v"]) / max(ts - prev["t"], 1e-6) if "v" in prev and ts is not None and ts > prev["t"] else 0.0
            prev.update(v=v, t=ts if ts is not None else 0.0)
            carry = max(acc, 0.0) * tau
            vp = lim[min(int(s / ds), n - 1)]
            if v > vp + P["protection_margin_kmh"] * KMH:
                prot.append(dict(t=round(t, 1), s=round(s, 1), v_kmh=round(v / KMH, 1), permitted_kmh=round(vp / KMH, 1)))
                tr.set_throttle(0.0); tr.set_train_brake(1.0); return
            d = target - s
            need = v * v / (2 * max(d - v * lag, 0.3))
            if v > 0.05 and (need > frac * a_serv or d < v * v / (2 * frac * a_serv) + v * lag):
                tr.set_throttle(0.0); tr.set_train_brake(min(1.0, max(need / a_serv, 0.3))); return
            vt = min(vt_at(s), vt_at(min(s + v * (lag + 2.0), target)))
            if d > 1.0:
                vt = max(vt, min(1.0, 0.5 * math.sqrt(d)))
            if d < 1.0 and v < 0.3:
                tr.set_throttle(0.0); tr.set_train_brake(1.0); return
            if v > vt + 1.0:
                tr.set_throttle(0.0); tr.set_train_brake(min(1.0, max(0.35, frac + 0.3 * (v - vt - 1.0))))
            elif v > vt + 0.2:
                tr.set_throttle(0.0); tr.set_train_brake(0.0)
            elif d > 2.0 and v + carry < min(vt, vt_at(min(s + v * (lag + 4.0), target))) - 0.3:
                tr.set_throttle(1.0); tr.set_train_brake(0.0)
            else:
                tr.set_throttle(0.0); tr.set_train_brake(0.0)

        t_dep = t
        last_rec = -1e9
        stop_target = target
        for _ in range(6 * 3600):
            if set_signals and int(t) % 10 == 0:
                ma = movement_authority(rn, path, sim.position(), frozenset(), sigs)
                new_target = min(stop_target, ma["ma_end"])
                if abs(new_target - target) > 0.5:
                    if new_target < stop_target:
                        ma_events.append(dict(t=t, limited_by=ma["limited_by"], ma_end=round(ma["ma_end"], 1)))
                    target = new_target
                    i_end = min(n - 1, int(round(target / ds)))
                    va[:] = lim[:]
                    for i in range(i_end, n):
                        va[i] = 0.0
                    for i in range(i_end - 1, -1, -1):
                        va[i] = min(lim[i], math.sqrt(va[i + 1] ** 2 + 2 * a_b * ds))
            sim.advance(1.0, ctl)
            t += 1.0
            s, v = sim.position(), sim.velocity()
            if t - last_rec >= record_dt:
                ma = movement_authority(rn, path, s, frozenset(), sigs) if set_signals else None
                if ma:
                    for x in ma["signals"][:1]:
                        aspects_seen[x["aspect"]] = aspects_seen.get(x["aspect"], 0) + 1
                log.append(dict(t=t, s=round(s, 1), v_kmh=round(v / KMH, 1), leg=f"{names[k - 1]}~{names[k]}"))
                last_rec = t
            if abs(stop_target - s) < 3.0 and v < 0.05:
                break
        else:
            raise RuntimeError(f"train did not reach {names[k]}")
        arr = t
        dep = arr + (dwells[k] if k < len(names) - 1 else 0.0)
        if k < len(names) - 1:
            for _ in range(int(dwells[k])):
                sim.advance(1.0, lambda tr: (tr.set_throttle(0.0), tr.set_train_brake(1.0)))
            t = dep
        calls_out.append(dict(station=names[k], arr=round(arr, 1), dep=round(dep, 1) if k < len(names) - 1 else None,
                              run_s=round(arr - t_dep, 1), stop_error_m=round(sim.position() - stop_target, 2)))
    for rid in rids:
        rn.il.release(rid)
    return dict(calls=calls_out, path_length_m=round(al.length, 1), route_ids=len(rids), refused_routes=refused,
                protection=prot, max_speed_kmh=round(max(x["v_kmh"] for x in log), 1) if log else 0.0,
                first_signal_aspects=aspects_seen, ma_limited=ma_events, trace=log, caps_used=[r["key"] for r in caps.ranges])
