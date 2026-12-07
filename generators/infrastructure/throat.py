# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Turnout and throat alignments for consumers (TransitOps item 3), built on geometry.turnouts and geometry.network.

* ``diverging_speed(spec)``: computed limit (specifications/track/diverging_speed.json; ASSUMED cant deficiency).
* ``turnout_alignments()``: each published turnout, left and right hand, as through and diverging alignments in the
  viewer/js/track.js element format (P.S. at the origin, facing +x).
* ``terminal_throat(layout)``: a ladder from one approach track to the N platform tracks of a terminal layout
  (generators.infrastructure.terminal_layout): a right-hand turnout off the approach starts a ladder at the turnout's
  curve-end angle and a left-hand turnout of the same type on the ladder turns each route back parallel (exactly: both
  turn by the same curve-end heading) at the platform track's y. Every route runs from the approach start to the stub
  end of its platform track and is exported with its elements, switch positions and speed-limit breakpoints.
"""
from __future__ import annotations

import json
import math
from dataclasses import replace

from geometry.alignment import AlignmentBuilder
from geometry.network import END, START, TrackNetwork
from geometry.turnouts import TurnoutSpec, branch_turnout

from .station_layout import REPO
from .terminal_layout import alignment_elements, track_alignment

ROUTES_SCHEMA = "railwayassets.track-routes/1.0.0"
TURNOUTS_SCHEMA = "railwayassets.turnout-alignments/1.0.0"


def speed_spec() -> dict:
    return json.loads((REPO / "specifications/track/diverging_speed.json").read_text())


def diverging_speed(spec: TurnoutSpec) -> dict:
    p = speed_spec()
    r = min(s.radius for s in spec.segments)
    v = math.sqrt(p["g"]["value"] * p["cant_deficiency"]["value"] * r / p["rail_centre_distance"]["value"])
    kmh = math.floor(v * 3.6)
    return dict(min_radius=r, computed_m_s=v, limit_km_h=kmh, limit_m_s=kmh / 3.6, status="ASSUMED (computed, not published)",
                basis="specifications/track/diverging_speed.json")


def turnout_alignments(tail: float = 50.0) -> dict:
    out = dict(schema=TURNOUTS_SCHEMA, frame="x along the straight route (facing direction), y left, P.S. at the origin; "
               "elements in the viewer/data/tracks.json format", turnouts={})
    for tid in TurnoutSpec.available():
        sp = TurnoutSpec.load(tid)
        through = AlignmentBuilder(f"{tid}.through").straight(sp.lead + tail).build()
        hands = {}
        for hand, left in (("left", True), ("right", False)):
            t = branch_turnout(through, 0.0, sp, left=left, tail=tail, name=f"{tid}.{hand}.diverging")
            hands[hand] = dict(diverging=dict(name=t.diverging.name, length=t.diverging.length, closed=False,
                                              elements=alignment_elements(t.diverging)),
                               frog_chainage_diverging=t.s_frog_diverging(), frog_point=list(t.frog_point()),
                               centre_separation_at_frog=t.centre_separation_at_frog())
        out["turnouts"][tid] = dict(number=sp.number, frog_angle_rad=sp.frog_angle, switch_angle_rad=sp.switch_angle,
                                    lead=sp.lead, curve_length=sp.curve_length, curve_end_heading_rad=sp.curve_end_heading,
                                    heading_residual_rad=sp.heading_residual, sources=list(sp.sources),
                                    source_discrepancy=sp.source_discrepancy, diverging_speed=diverging_speed(sp),
                                    through=dict(name=through.name, length=through.length, closed=False,
                                                 elements=alignment_elements(through)),
                                    **hands)
    return out


def _div_end(parent, s, spec, left):
    d = branch_turnout(parent, s, spec, left=left, tail=0.0).diverging
    return d.at(d.length)


def terminal_throat(layout: dict, turnout: str = "up.no8-136lb", approach: float = 200.0, min_tail: float = 10.0) -> dict:
    """Approach track A along the T1 line (y = y_T1) ending at x = 0 where the platform tracks start."""
    sp = TurnoutSpec.load(turnout)
    tracks = layout["tracks"]
    n = len(tracks)
    y1 = tracks[0]["y"]
    if n > 1 and any(t["y"] >= y1 for t in tracks[1:]):
        raise ValueError("platform tracks must lie south (-y) of T1")
    # plan the ladder with P.S. 1 at x = 0, then shift so the furthest route keeps min_tail of straight before x = 0
    base = AlignmentBuilder("plan", x0=0.0, y0=y1).straight(5000.0).build()
    ladder = branch_turnout(base, 1000.0, sp, left=False, tail=4000.0).diverging
    s_k = []
    for t in tracks[1:]:
        a, b = 200.0, 400.0
        ya, yb = _div_end(ladder, a, sp, True).y, _div_end(ladder, b, sp, True).y
        s = a + (t["y"] - ya) * (b - a) / (yb - ya)           # y of the parallel tail is linear in the ladder chainage
        s_k.append(s)
    if any(s2 - s1 < sp.lead for s1, s2 in zip(s_k, s_k[1:])) or (s_k and s_k[0] < sp.curve_length):
        raise ValueError("track spacing too small for this turnout on a ladder")
    x_ends = [_div_end(ladder, s, sp, True).x - 1000.0 for s in s_k] or [sp.curve_length]
    d = max(x_ends) + min_tail                                    # P.S. 1 sits d before x = 0
    L_a = approach + d
    net = TrackNetwork("throat")
    A = AlignmentBuilder("A", x0=-L_a, y0=y1).straight(L_a).build()
    net.add_edge("A", A, "A0", "T1.0")
    for t in tracks:
        net.add_edge(t["id"], track_alignment(t), f"{t['id']}.0", f"{t['id']}.stub")
    switches = []
    if n > 1:
        last = s_k[-1] + 20.0
        sw = net.insert_turnout("A", approach, sp, left=False, node="SW1", tail=last - sp.curve_length,
                                diverging_id="LADDER")
        switches.append(dict(id="SW1", parent="A", hand="right", s_ps_parent=approach, turnout=turnout))
        cur, consumed = "LADDER", 0.0                # the ladder edge is split at each switch; track where it starts
        for k, (t, s) in enumerate(zip(tracks[1:], s_k), start=2):
            lad = net.edges[cur].alignment
            s_loc = s - consumed
            tmp = branch_turnout(lad, s_loc, sp, left=True, tail=0.0).diverging
            tail = -tmp.at(tmp.length).x
            net.insert_turnout(cur, s_loc, sp, left=True, node=f"SW{k}", tail=tail, diverging_id=f"D{k}")
            # attach the diverging end to the platform track start
            e = net.edges[f"D{k}"]
            net.edges[f"D{k}"] = replace(e, end_node=f"{t['id']}.0")
            switches.append(dict(id=f"SW{k}", parent="LADDER", hand="left", s_ps_ladder=s, turnout=turnout))
            cur, consumed = f"{cur}.b", s
    v = diverging_speed(sp)
    routes = []
    for k, t in enumerate(tracks, start=1):
        paths = net.find_paths(("A.a" if n > 1 else "A", +1), goal_edge=t["id"], max_edges=4 * n + 4)
        if len(paths) != 1:
            raise RuntimeError(f"expected one path to {t['id']}, found {len(paths)}")
        pos = net.set_path(paths[0])
        r = net.trace(paths[0][0][0], +1, name=f"R{k}")
        if r.edge_ids[-1] != t["id"]:
            raise RuntimeError("trace did not reach the platform track")
        rev = {(sw.reverse[0]) for sw in net.switches.values() if sw.reverse[1] == START}
        lim, off = [], 0.0
        for st in r.steps:
            if st.edge.id in rev:
                lim.append((off, v["limit_m_s"]))
                lim.append((off + sp.curve_length, math.inf))
            off += st.edge.alignment.length
        lims = _merge([(0.0, math.inf)] + lim)
        al = replace(r.to_alignment(), speed_limits=lims)
        routes.append(dict(id=f"R{k}", to_track=t["id"], name=f"Approach A to platform track {t['number']}",
                           edges=r.edge_ids, switch_positions=pos, length=al.length, closed=False,
                           platform_track_chainage_offset=r.offsets[-2],
                           elements=alignment_elements(al),
                           speed_limits=[[a, None if math.isinf(b) else b] for a, b in lims],
                           joint_gaps=[[a, g, h] for a, g, h in r.joint_gaps()]))
    return dict(schema=ROUTES_SCHEMA, id=layout["id"] + ".throat", layout=layout["id"], status="GENERATED",
                frame=layout["frame"], turnout=turnout, diverging_speed=v,
                chainage="route chainage s = 0 at the approach start; on the platform track, s_track = s_route - platform_track_chainage_offset",
                speed_limits_format="[[start chainage m, limit m/s or null = no limit from this geometry], ...], piecewise constant",
                switches=switches,
                edges={eid: dict(start_node=e.start_node, end_node=e.end_node, length=e.alignment.length,
                                 elements=alignment_elements(e.alignment)) for eid, e in net.edges.items()},
                routes=routes,
                not_modelled=["switch machines, signals and interlocking (TransitOps)", "vertical geometry (flat)",
                              "cant (none)", "crossovers between platform tracks"])


def _merge(lims):
    out = []
    for a, v in sorted(lims, key=lambda p: p[0]):
        if out and abs(out[-1][0] - a) < 1e-12:
            out[-1] = (a, v)
        elif not out or out[-1][1] != v:
            out.append((a, v))
    return out


def alignment_from_export(d: dict, speed_limits=None):
    """Rebuild a geometry Alignment from exported elements (flat, no cant), e.g. a route of ``terminal_throat``."""
    from geometry.alignment import Alignment, HorizontalElement, _PiecewiseLinear
    els = [HorizontalElement(e["kind"], e["length"], e["k0"], e["k1"], e["s0"], e["x0"], e["y0"], e["h0"]) for e in d["elements"]]
    lim = [(a, math.inf if v is None else v) for a, v in (speed_limits or d.get("speed_limits") or [[0.0, None]])]
    return Alignment(els, _PiecewiseLinear([0.0], [0.0]), _PiecewiseLinear([0.0], [0.0]), lim, 0.0, d.get("name", d.get("id", "")))
