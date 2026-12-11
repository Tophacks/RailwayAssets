# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Traversable yard track for the connected network (phase 5.2).

Until v0.2 a yard was a registry record (``export.YARDS``) with no track. ``attach_yards`` builds the yard as real graph
geometry hanging off the network: a lead turnout on the boundary stub, an S-curved lead to a parallel offset, a ladder of
UP No. 8 turnouts (one per yard track, alternating sides, as in ``generators/infrastructure/yard_layout.py``), and for every
yard track its diverging path, a reverse arc back to parallel, and a straight to the dead end. Track counts, frog number,
lead radius, track spacing, turnout pitch and track length come from the yard specs (``specifications/stations/yards``), so the
yard graph agrees with the yard planning model; their evidence status (mostly ASSUMED, spacing sourced) is inherited.

Not modelled: yard signalling and interlocking (yards work under shunting rules), the turntable and wye, the real ladder
(the real track plan is not public), switch machines. Geometry is schematic (laid on the same straight axis frame as the line).
"""
from __future__ import annotations

import json
import math

from geometry.alignment import AlignmentBuilder
from geometry.network import END, START
from geometry.turnouts import TurnoutSpec, branch_turnout

from . import build as B

YARD_SPECS = B.REPO / "specifications" / "stations" / "yards"
LEAD_SPEC = "up.no15-136-141lb"
YARD_SPEC = "up.no8-136lb"
LEAD_CLEAR_M = 25.0                  # clearance between the main stub and the nearest yard track (ASSUMED)

# yard id, boundary stub, distance along the stub (m), side (left of travel away from Union), basis
YARD_SITES = [
    ("go.willowbrook-rmf", "BND.usrc-west-oakville", 1400.0, True,
     "north half of the former Mimico Yard (sourced, wikipedia-willowbrook-rmf); side in the schematic frame ASSUMED"),
    ("via.toronto-maintenance-centre", "BND.usrc-west-oakville", 700.0, False,
     "south half of the former Mimico Yard (sourced, wikipedia-via-tmc); side in the schematic frame ASSUMED"),
]


def _yard_params(yid: str) -> dict:
    d = json.loads((YARD_SPECS / f"{yid}.json").read_text())
    L = d["layout"]
    groups = [(r, c) for r, c in L["groups"]["value"]]
    return dict(groups=groups, frog=L["frog_number"]["value"], radius=L["lead_radius"]["value"], spacing=L["track_spacing"]["value"],
                pitch=L["turnout_pitch"]["value"], x_first=L["x_first_turnout"]["value"], track_length=L["track_length"]["value"],
                status={k: L[k]["status"] for k in ("groups", "frog_number", "lead_radius", "track_spacing", "turnout_pitch", "track_length")})


def _lateral(parent_al, s_ps: float, al, s_at: float) -> tuple[float, float]:
    """Signed lateral offset (left +) and heading difference of ``al`` at ``s_at`` relative to the straight parent at ``s_ps``."""
    t = parent_al.at(s_ps)
    p = al.at(s_at)
    lat = -(p.x - t.x) * math.sin(t.heading) + (p.y - t.y) * math.cos(t.heading)
    dh = (p.heading - t.heading + math.pi) % (2 * math.pi) - math.pi
    return lat, dh


def _add(rn, eid, alignment, a, b, **meta):
    rn.net.add_edge(eid, alignment, a, b)
    rn.meta[eid] = dict(kind="yard", line="union", track=None, x0=None, x1=None, **meta)


def _tail_for_offset(parent_al, s_ps: float, spec_id: str, left: bool, offset: float, radius: float) -> tuple[float, float, float]:
    """Straight tail length after a turnout so that a reverse arc of ``radius`` returns to parallel exactly ``offset`` away."""
    div = branch_turnout(parent_al, s_ps, spec_id, left, tail=0.0).diverging
    lat, dh = _lateral(parent_al, s_ps, div, div.length)
    lat, alpha = abs(lat), abs(dh)
    gain = radius * (1.0 - math.cos(alpha))
    tail = (offset - lat - gain) / math.sin(alpha)
    if tail < 0:
        raise ValueError(f"offset {offset:.2f} m is too small for {spec_id} with R={radius}: tail {tail:.1f} m")
    return tail, alpha, lat


def attach_yard(rn, yid: str, stub: str, s_ps: float, left: bool, basis: str = "") -> dict:
    net = rn.net
    P = _yard_params(yid)
    n = sum(c for _, c in P["groups"])
    roles = [r for r, c in P["groups"] for _ in range(c)]
    n_side = math.ceil(n / 2)
    offset_lead = n_side * P["spacing"] + LEAD_CLEAR_M
    parent = net.edges[stub].alignment
    # --- lead: No. 15 turnout off the stub, straight tail, reverse arc to parallel at ``offset_lead``
    tail, alpha, _ = _tail_for_offset(parent, s_ps, LEAD_SPEC, left, offset_lead, P["radius"])
    node = f"YARD.{yid}.lead.sw"
    sw = net.insert_turnout(stub, s_ps, LEAD_SPEC, left=left, node=node, tail=tail, diverging_id=f"YARD.{yid}.lead.div")
    for half in ("a", "b"):
        rn.meta[f"{stub}.{half}"] = dict(rn.meta[stub])
    rn.meta.pop(stub)
    rn.meta[f"YARD.{yid}.lead.div"] = dict(kind="yard", line="union", track=None, x0=None, x1=None, yard=yid, role="lead turnout")
    net.edges[f"YARD.{yid}.lead.div"].alignment.speed_limits = [(0.0, TurnoutSpec.load(LEAD_SPEC).diverging_speed if hasattr(TurnoutSpec.load(LEAD_SPEC), "diverging_speed") else 30 / 3.6)]
    da = net.edges[f"YARD.{yid}.lead.div"].alignment
    pe = da.at(da.length)
    arc_len = P["radius"] * alpha
    b = AlignmentBuilder(f"YARD.{yid}.lead.curve", pe.x, pe.y, pe.heading)
    ab = b.arc(arc_len, P["radius"], left=not left).build()
    _add(rn, f"YARD.{yid}.lead.curve", ab, f"{node}.end", f"YARD.{yid}.lead.n1", yard=yid, role="lead curve")
    pe = ab.at(ab.length)
    lead_len = P["x_first"] + max(0, n - 1) * P["pitch"] + 80.0
    lead = AlignmentBuilder(f"YARD.{yid}.lead", pe.x, pe.y, pe.heading).force_straight(lead_len).build()
    _add(rn, f"YARD.{yid}.lead", lead, f"YARD.{yid}.lead.n1", f"YARD.{yid}.lead.end", yard=yid, role="lead")
    # --- ladder
    cur, consumed = f"YARD.{yid}.lead", 0.0
    side_count = {True: 0, False: 0}
    tracks = []
    for i, role in enumerate(roles):
        lft = (i % 2 == 1)
        side_count[lft] += 1
        off = side_count[lft] * P["spacing"]
        x_t = P["x_first"] + i * P["pitch"]
        s_rel = x_t - consumed
        al_cur = net.edges[cur].alignment
        tl, a_i, _ = _tail_for_offset(al_cur, s_rel, YARD_SPEC, lft, off, P["radius"])
        tid = f"YARD.{yid}.T{i + 1}"
        net.insert_turnout(cur, s_rel, YARD_SPEC, left=lft, node=f"{tid}.sw", tail=tl, diverging_id=tid)
        for half in ("a", "b"):
            rn.meta[f"{cur}.{half}"] = dict(rn.meta[cur])
        rn.meta.pop(cur)
        rn.meta[tid] = dict(kind="yard", line="union", track=None, x0=None, x1=None, yard=yid, role=role, yard_track=i + 1)
        d = net.edges[tid].alignment
        pe = d.at(d.length)
        arc = AlignmentBuilder(f"{tid}.c", pe.x, pe.y, pe.heading).arc(P["radius"] * a_i, P["radius"], left=not lft).build()
        _add(rn, f"{tid}.c", arc, f"{tid}.sw.end", f"{tid}.n", yard=yid, role=role, yard_track=i + 1)
        pe = arc.at(arc.length)
        stab = AlignmentBuilder(f"{tid}.s", pe.x, pe.y, pe.heading).force_straight(P["track_length"]).build()
        _add(rn, f"{tid}.s", stab, f"{tid}.n", f"{tid}.dead", yard=yid, role=role, yard_track=i + 1)
        tracks.append(dict(id=tid, role=role, edges=[tid, f"{tid}.c", f"{tid}.s"], side="left" if lft else "right", offset_m=round(off, 3),
                           usable_length_m=P["track_length"]))
        cur, consumed = f"{cur}.b", x_t
    rec = dict(yard=yid, stub=stub, stub_s_m=s_ps, side="left" if left else "right", basis=basis, lead_turnout=LEAD_SPEC, track_turnout=YARD_SPEC,
               lead_offset_m=round(offset_lead, 2), tracks=tracks, entry_node=node, status=P["status"],
               note="Traversable yard graph from the yard spec; track plan ASSUMED (generic ladder). No yard signalling modelled.")
    return rec


def _far_edge(rn, node: str) -> str:
    return next(e for e, _ in rn.net.ends_at(node))


def attach_yards(rn) -> list[dict]:
    """Attach every site in ``YARD_SITES`` (later sites on a shared stub first, so stub chainages stay valid)."""
    recs, cur = [], {}
    cur0 = {site[1] for site in YARD_SITES}
    for yid, stub, s, left, basis in sorted(YARD_SITES, key=lambda t: -t[2]):
        edge = cur.get(stub, stub)
        recs.append(attach_yard(rn, yid, edge, s, left, basis))
        cur[stub] = f"{edge}.a"                               # the toe side keeps the stub's start, so shorter chainages stay valid
    for b in rn.boundaries:                                  # the stub was split: the boundary stays at its far end
        if b["edge"] in cur0:
            b["edge"] = _far_edge(rn, b["node"])
    rn._ends = {}                                            # RailNet caches its end index: the graph changed
    rn.yards = recs
    return recs
