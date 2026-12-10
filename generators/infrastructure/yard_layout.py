# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Rail yard layout and a planning-level functional model (no Blender).

A yard is a single lead track with a ladder of turnouts; each yard track leaves the lead through a diverging
curve of radius R and angle alpha = 2*atan(1/(2N)) for frog number N (pure geometry), runs straight, and curves back
parallel (an S-curve). Tracks carry a ROLE (stabling, inspection, fuelling, wash, maintenance, storage). The model
answers: how many train units fit on each track (capacity), the path and distance of a move between two tracks, and a
greedy servicing plan (arrival -> inspection -> fuel -> wash -> stabling) with a timeline.

Everything numeric that is not geometry (frog number, radius, dwell times, speed, track length) comes from the yard
spec and is flagged assumed/estimated/sourced there. It is a planning model, not a signalling or timetable simulation,
and it is kinematic and static only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

ROLES = ("stabling", "inspection", "fuelling", "wash", "maintenance", "storage")


def frog_angle(n: float) -> float:
    """Frog angle (rad) for frog number N: alpha = 2 atan(1 / 2N) (N = cot(alpha/2) / 2)."""
    if n <= 0:
        raise ValueError("frog number must be positive")
    return 2.0 * math.atan(1.0 / (2.0 * n))


def branch_geometry(n: float, radius: float, offset: float) -> dict:
    """S-curve from the lead to a parallel track ``offset`` m away: arc (alpha), straight, reverse arc (alpha).
    Returns arc length, straight length and the longitudinal length consumed. Raises if the tracks are too close
    for two arcs of this radius."""
    a = frog_angle(n)
    gain = 2.0 * radius * (1.0 - math.cos(a))          # lateral offset of the two arcs alone
    if offset < gain - 1e-9:
        raise ValueError(f"offset {offset:.3f} m is less than the {gain:.3f} m gained by two arcs of R={radius} at N={n}")
    straight = (offset - gain) / math.sin(a)
    dx = 2.0 * radius * math.sin(a) + straight * math.cos(a)
    return dict(alpha=a, arc=radius * a, straight=straight, dx=dx, path=2.0 * radius * a + straight)


@dataclass
class YardTrack:
    id: str
    role: str
    side: int              # +1 north of the lead, -1 south
    index: int             # 1 = nearest the lead on its side
    x_turnout: float       # chainage of the turnout on the lead
    offset: float          # lateral distance from the lead centreline
    x_parallel: float      # where it becomes parallel (end of the S-curve)
    length: float          # usable length from x_parallel to the dead end
    path_to_parallel: float


@dataclass
class Yard:
    id: str
    frog_number: float
    lead_radius: float
    track_spacing: float
    turnout_pitch: float           # distance between successive turnouts on the lead
    x_end: float                   # common dead-end chainage of all tracks
    x_first_turnout: float
    lead_length: float             # lead from its entry (x = 0) to the last turnout
    tracks: list[YardTrack] = field(default_factory=list)

    def track(self, tid: str) -> YardTrack:
        for t in self.tracks:
            if t.id == tid:
                return t
        raise KeyError(tid)

    def of_role(self, role: str) -> list[YardTrack]:
        return [t for t in self.tracks if t.role == role]

    def capacity(self, tid: str, unit_length: float, gap: float = 5.0) -> int:
        """Whole train units of ``unit_length`` that fit on a track with ``gap`` between and at the clearance point."""
        t = self.track(tid)
        return max(0, int((t.length - gap) // (unit_length + gap)))

    def total_capacity(self, role: str, unit_length: float, gap: float = 5.0) -> int:
        return sum(self.capacity(t.id, unit_length, gap) for t in self.of_role(role))

    def route(self, a: str, b: str) -> dict:
        """Move from a unit standing at the entry end of track ``a`` to the entry end of track ``b`` via the lead.
        Both tracks are stubs off one lead, so the move reverses on the lead. Distances are along the track centrelines."""
        ta, tb = (self.track(a), self.track(b)) if a != "lead" else (None, self.track(b))
        if a == b:
            return dict(path=[a], distance=0.0, turnouts=0, reversals=0)
        if ta is None:
            return dict(path=["lead", b], distance=tb.x_turnout + tb.path_to_parallel, turnouts=1, reversals=0)
        d = ta.path_to_parallel + abs(ta.x_turnout - tb.x_turnout) + tb.path_to_parallel
        return dict(path=[a, "lead", b], distance=d, turnouts=2, reversals=1)


def build_yard(yid: str, groups: list[tuple[str, int]], frog_number: float, lead_radius: float, track_spacing: float,
               turnout_pitch: float, x_end: float, x_first_turnout: float = 40.0, track_length: float | None = None) -> Yard:
    """Lay out tracks for the role groups [(role, count), ...] in order outwards from the lead, alternating south/north
    (first track south, second north, ...). Track k on a side sits at offset k * track_spacing. If ``track_length`` is
    given every track has exactly that usable length (dead ends are staggered) and ``x_end`` is the furthest one."""
    for r, c in groups:
        if r not in ROLES or c < 0:
            raise ValueError(f"bad group {(r, c)}")
    seq = [r for r, c in groups for _ in range(c)]
    y = Yard(yid, frog_number, lead_radius, track_spacing, turnout_pitch, x_end, x_first_turnout, 0.0)
    count = {+1: 0, -1: 0}
    for i, role in enumerate(seq):
        side = -1 if i % 2 == 0 else +1
        count[side] += 1
        k = count[side]
        off = k * track_spacing
        g = branch_geometry(frog_number, lead_radius, off)
        x_t = x_first_turnout + i * turnout_pitch
        xp = x_t + g["dx"]
        if track_length is None and xp >= x_end:
            raise ValueError(f"track {i + 1} ({role}) has no length left: S-curve ends at {xp:.1f} m, yard ends at {x_end:.1f} m")
        ln = track_length if track_length is not None else x_end - xp
        y.tracks.append(YardTrack(f"{yid}.T{i + 1}", role, side, k, x_t, off, xp, ln, g["path"]))
    if track_length is not None:
        y.x_end = max((t.x_parallel + t.length for t in y.tracks), default=x_end)
    y.lead_length = x_first_turnout + max(0, len(seq) - 1) * turnout_pitch
    return y


@dataclass
class ServiceEvent:
    unit: str
    activity: str
    track: str
    start: float
    end: float


def fits(track_length: float, lengths: list[float], gap: float = 5.0) -> bool:
    """True if units of the given lengths fit on one track with ``gap`` between them and at the clearance point:
    gap + sum(length + gap) <= track_length. For identical units this is exactly ``Yard.capacity``."""
    return gap + sum(l + gap for l in lengths) <= track_length + 1e-9


def service_plan(yard: Yard, units: list[tuple[str, float, float]], dwell: dict[str, float], speed: float,
                 gap: float = 5.0) -> dict:
    """Greedy servicing plan. ``units`` = [(name, arrival_time_s, length_m)] in arrival order. Each unit goes through the
    yard's inspection, fuelling and wash tracks (when the yard has them; a missing facility is skipped) and ends on a
    stabling track. A track accepts a unit while the units on it at the same time fit by length (``fits``: the sum of
    their lengths and gaps, so mixed train lengths are handled); a unit occupies it for ``dwell[role]`` seconds; moves
    between tracks take distance / speed. A unit that cannot complete its plan (no room on some track) is listed in
    ``unserved`` and every reservation it took is released (``released``), so it does not block later units.
    Returns events, per-unit finish time, unserved units and released reservations. Deterministic; kinematic planning only."""
    busy: dict[str, list[tuple[float, float, float, str]]] = {t.id: [] for t in yard.tracks}
    events: list[ServiceEvent] = []
    finish, unserved, released = {}, [], {}

    def free_at(t: YardTrack, length: float, t0: float, hold: float):
        if not fits(t.length, [length], gap):
            return None
        stays = busy[t.id]
        times = sorted({t0} | {e for _, e, _, _ in stays if t0 < e < 1e8})
        for s in times:
            win = [a for a, _, _, _ in stays if s < a < s + hold]          # occupancy can only rise where another stay starts
            if all(fits(t.length, [l for a, b, l, _ in stays if a <= p < b] + [length], gap) for p in [s] + win):
                return s
        return None

    for name, arr, length in units:
        pos, clock, plan, taken = "lead", arr, [], []
        for role in ("inspection", "fuelling", "wash", "stabling"):
            cands = yard.of_role(role)
            if not cands:
                continue
            hold = dwell.get(role, 0.0) if role != "stabling" else float("inf")
            best = None
            for t in cands:
                move = yard.route(pos, t.id)["distance"] / speed
                s = free_at(t, length, clock + move, hold if hold != float("inf") else 1e9)
                if s is not None and (best is None or s < best[1]):
                    best = (t, s, move)
            if best is None:
                for tid, stay in taken:                                   # release this unit's earlier reservations
                    busy[tid].remove(stay)
                released[name] = [dict(track=tid, start=st[0], end=st[1]) for tid, st in taken]
                plan = None
                unserved.append(name)
                break
            t, s, move = best
            end = s + (dwell.get(role, 0.0) if role != "stabling" else 0.0)
            stay = (s, end if role != "stabling" else 1e9, length, name)
            busy[t.id].append(stay)
            taken.append((t.id, stay))
            plan.append(ServiceEvent(name, role, t.id, s, end))
            pos, clock = t.id, end
        if plan is not None:
            events += plan
            finish[name] = clock
    return dict(events=events, finish=finish, unserved=unserved, released=released)
