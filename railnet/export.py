# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Versioned network export for RailOps: ``railwayassets.rail-network/1.1.0`` (docs/RAILNET.md, docs/INTERFACE.md section 9; 1.1.0 adds traversable yard graphs, variants,
engineering audit and an id migration map, all additive).

One JSON document with the connected Ottawa - Toronto Union - Sarnia network: lines, nodes, edges (with lon/lat display
geometry and geometry status), switches, windows (control points), stations and platforms, yards, signals, interlocking
routes, blocks, control areas, boundaries, speed data and evidence. Deterministic for a given repository state.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from geometry.network import END, START

from . import build as B
from . import variants as VR
from . import yards as YD
from .operation import cap_ranges

OUT = B.REPO / "railnet" / "data" / "export" / "network.json"

YARDS = [
    ("go.georgetown-layover", "SAR.georgetown", "sourced", "yard spec names Georgetown and the Kitchener line"),
    ("go.heritage-road-layover", "S.SAR.brampton~SAR.georgetown", "estimated", "yard spec names the Kitchener line; position between Brampton and Georgetown ESTIMATED from the name"),
    ("go.kitchener-park-street-layover", "SAR.kitchener", "sourced", "yard spec names Kitchener"),
    ("go.kitchener-shirley-layover", "SAR.kitchener", "sourced", "yard spec names Kitchener"),
    ("go.whitby-layover-yard", "KGS.xo-298.5", "estimated", "yard spec names Whitby (GO Lakeshore East); attached to the nearest modelled interlocking, ESTIMATED"),
    ("go.whitby-rmf", "KGS.xo-298.5", "estimated", "yard spec names Whitby; attached to the nearest modelled interlocking, ESTIMATED"),
    ("go.lakeshore-east-layover-planned", "KGS.oshawa", "estimated", "planned facility on the Lakeshore East line; attachment ESTIMATED"),
    ("go.don-yard", "UNI.union", "estimated", "Don Yard is east of Union (name only; the spec has no line); attachment ESTIMATED"),
    ("go.bathurst-north-yard", "UNI.union", "estimated", "west of Union (name only); attachment ESTIMATED"),
    ("via.toronto-maintenance-centre", "BND.usrc-west-oakville", "sourced", "south half of the former Mimico Yard on the Oakville Sub, reached from the Union west boundary"),
    ("go.willowbrook-rmf", "BND.usrc-west-oakville", "sourced", "Mimico area, reached from the Union west boundary"),
]

CONTROL_AREAS = [
    # id, name, owner/status note, axis range (absolute x) or "existing"
    ("ottawa-brockville", "Ottawa - Brockville (existing corridor model)", "VIA Smiths Falls Sub and CPKC Brockville Sub (corridor docs); signalling per corridor engine", None),
    ("kingston-sub-east", "Kingston Sub: Brockville - Pickering Jct (stand-in: interlocking km 298.5)", "CN (sourced)", (-1e9, 298500.0)),
    ("kingston-sub-metrolinx", "Kingston Sub: Pickering Jct stand-in - Union", "Metrolinx (sourced: bought Union - Pickering Jct 2011)", (298500.0, 334000.0)),
    ("union", "Toronto Union (shared station)", "Metrolinx owns shed, platforms and tracks (station spec, sourced)", (334000.0, 336500.0)),
    ("weston-halton", "Union - Silver (Weston and Halton subs)", "owners not modelled", (336500.0, 335000.0 + 48740.0)),
    ("guelph-sub", "Silver - London (Guelph Sub)", "owners not modelled", (335000.0 + 48740.0, 335000.0 + 194000.0)),
    ("london", "London", "not modelled", (335000.0 + 194000.0, 335000.0 + 196500.0)),
    ("strathroy-sub", "London - Sarnia (Strathroy Sub)", "CN (sourced: London is Strathroy Sub mile 0.0)", (335000.0 + 196500.0, 1e9)),
]


def _r(v, n=3):
    return None if v is None else round(v, n)


def _lonlat_edge(rn, e, existing_plane):
    """Display polyline of an edge: exact plane inverse on the existing corridor and the link (NRWN-derived), ESTIMATED
    interpolation between sourced station points on the new lines."""
    a = e.alignment
    m = rn.meta.get(e.id, {})
    n = max(2, int(a.length / 25.0) + 1) if (m.get("kind") in ("existing", "link") or any(el.k0 or el.k1 for el in a.elements)) else 2
    pts = []
    c, s = math.cos(rn.frame["heading"]), math.sin(rn.frame["heading"])
    for i in range(n):
        p = a.at(a.length * i / (n - 1))
        if m.get("kind") in ("existing", "link"):
            lon, lat = existing_plane.inv(p.x, p.y)
        else:
            X = (p.x - rn.frame["x0"]) * c + (p.y - rn.frame["y0"]) * s
            Y = -(p.x - rn.frame["x0"]) * s + (p.y - rn.frame["y0"]) * c
            lon, lat = rn.lonlat(X, Y)
        pts.append([round(lon, 7), round(lat, 7)])
    return pts


def build_document(rn: B.RailNet | None = None) -> dict:
    from corridor import georef as g
    if rn is None:
        rn = B.build()
        YD.attach_yards(rn)                                   # 1.1.0: yards are traversable graph, not records
    yard_graphs = {r["yard"]: r for r in getattr(rn, "yards", [])}
    plane = g.LocalPlane(*rn.frame["plane_origin_lonlat"])
    x_union = rn.data["_x_union"]
    net = rn.net

    def line_x(X):
        if X is None:
            return None
        return (X if X <= x_union else X - x_union)

    edges = []
    for eid in sorted(net.edges):
        e = net.edges[eid]
        m = rn.meta.get(eid, {})
        a = e.alignment
        kind = m.get("kind", "existing")
        geo = "nrwn-fitted" if kind in ("existing", "link") else "schematic-straight"
        radii = [abs(1 / el.k0) for el in a.elements if el.k0] + [abs(1 / el.k1) for el in a.elements if el.k1]
        edges.append(dict(
            id=eid, start=e.start_node, end=e.end_node, length_m=_r(a.length), kind=kind, line=m.get("line"), track=m.get("track"),
            window=m.get("window"), section=m.get("section"),
            x0=_r(m.get("x0"), 1), x1=_r(m.get("x1"), 1),
            speed_limits_ms=[[_r(s0, 1), (None if math.isinf(v) else _r(v, 3))] for s0, v in a.speed_limits],
            min_radius_m=_r(min(radii), 1) if radii else None,
            geometry=_lonlat_edge(rn, e, plane), geometry_status=geo))
    nodes = sorted(net.nodes())
    switches = []
    for node in sorted(net.switches):
        sw = net.switches[node]
        d = [x for x in (sw.normal, sw.reverse) if ".diag" in x[0] or ".div" in x[0]]
        lim = net.edges[d[0][0]].alignment.speed_limits[0][1] if d else None
        switches.append(dict(node=node, toe=list(sw.toe), normal=list(sw.normal), reverse=list(sw.reverse), turnout=sw.turnout,
                             position=sw.position, diverging_speed_ms=_r(lim, 3) if lim and not math.isinf(lim) else None,
                             owner="railnet" if rn.meta.get(sw.toe[0], {}).get("kind") not in ("existing", None) else "corridor"))
    windows = [dict(id=w.id, name=w.name, line=w.line, kind=w.kind, tracks=w.tracks, mains_lo=w.mains_lo, mains_hi=w.mains_hi,
                    x0=_r(w.x0, 1), x1=_r(w.x1, 1), x_centre=_r(w.xc, 1), line_x_centre=_r(line_x(w.xc), 1),
                    lonlat=[round(v, 7) for v in rn.lonlat(w.xc)], status=w.status, sources=w.sources, note=w.note)
               for w in rn.windows.values()]
    stations = []
    for sid, s in rn.stations.items():
        stations.append(dict(id=sid, name=s["name"], window=s["window"], line=s["line"], x=_r(s["x"], 1), line_x=_r(line_x(s["x"]), 1),
                             x_status=s["x_status"], lonlat_sourced=s["lonlat"], via_stop=s["via_stop"], spec=s["spec"], sources=s["sources"],
                             platforms=[dict(id=p["id"], kind=p["kind"], serves=p["serves"], x0=_r(p["x0"], 1), x1=_r(p["x1"], 1),
                                             edges={str(k): v for k, v in p["edges"].items()}, status=p["status"], note=p["note"]) for p in s["platforms"]]))
    cor = rn.corridor
    for cid, nm in (("OTT", "ottawa"), ("FF", "fallowfield"), ("SF", "smiths-falls")):
        cp = cor.cps[cid]
        stations.append(dict(id=nm, name=cp.name, window=cid, line="ottawa-brockville", x=None, line_x=None, x_status="existing corridor",
                             lonlat_sourced=None, via_stop=True, spec=None, sources=["corridor/data/transitops"],
                             platforms=[dict(id=p.id, kind=p.kind, serves=p.serves, edges={str(t): cor.edge_at(cp, t, 0.5 * (p.u0 + p.u1))[0] for t in p.serves},
                                             status="see corridor/data/transitops/" + cid + ".routes.json") for p in cp.platforms]))
    signals = [dict(id=s.id, edge=s.edge, s=_r(s.s, 2), direction=s.direction, controlled=s.controlled, protects=list(s.protects),
                    next_signal=s.next_signal) for s in sorted(rn.signals.values(), key=lambda s: s.id)]
    routes = [dict(id=r.id, entry_signal=r.entry_signal, exit_signal=r.exit_signal, path=[list(x) for x in r.path],
                   switch_positions=dict(sorted(r.positions.items())), diverging=r.diverging,
                   speed_limit_ms=_r(r.speed_limit, 3) if r.speed_limit else None) for r in sorted(rn.il.routes.values(), key=lambda r: r.id)]
    blocks = [dict(id=b, section=s["id"], line=s["line"], track=s["track"]) for s in rn.sections for b in s["blocks"]]
    areas = []
    for aid, nm, owner, rng in CONTROL_AREAS:
        if rng is None:
            mem = sorted(e for e, m in rn.meta.items() if m.get("kind") in ("existing", "link"))
        else:
            def where(m):   # whole windows go by their centre, so area boundaries fall at window ends
                return rn.windows[m["window"]].xc if m.get("window") else 0.5 * (m["x0"] + m["x1"])
            mem = sorted(e for e, m in rn.meta.items() if m.get("x0") is not None and m.get("kind") not in ("existing", "link")
                         and rng[0] <= where(m) < rng[1])
        areas.append(dict(id=aid, name=nm, owner=owner, edges=mem, status="assumed boundaries" if rng else "existing"))
    member = {}
    for a in areas:
        for e in a["edges"]:
            member[e] = a["id"]
    bnodes = {}
    for e in net.edges.values():
        for nd in (e.start_node, e.end_node):
            bnodes.setdefault(nd, set()).add(member.get(e.id))
    for a in areas:
        a["boundary_nodes"] = sorted(n for n, s in bnodes.items() if a["id"] in s and len(s - {None}) > 1)
    yards = []
    for yid, at, status, why in YARDS:
        g = yard_graphs.get(yid)
        yards.append(dict(id=yid, spec=f"specifications/stations/yards/{yid}.json", attaches_to=at, status=status, basis=why,
                          connection=("traversable graph: lead turnout on the boundary stub, S-curved lead, ladder of No. 8 turnouts, one edge chain per yard track "
                                      "(see graph)" if g else "record only: yard track is in the yard planning model, not in this network"),
                          graph=g))
    doc = dict(
        schema=B.SCHEMA,
        generated_by="railnet/export.py",
        disclaimer=rn.data["disclaimer"],
        frame=dict(rn.frame, note=rn.frame["note"]),
        geometry_status={"nrwn-fitted": "fitted to NRCan NRWN centre-lines (existing corridor and Brockville link)",
                         "schematic-straight": "chainage-true straight track; curvature and gradient BLOCKED (no surveyed geometry reachable); "
                                               "lon/lat interpolated between sourced station points, ESTIMATED, for display only"},
        lines=[dict(id=l["id"], code=l["code"], name=l["name"], chainage_basis=l["chainage_basis"], ownership=l["ownership"],
                    signalling=l["signalling"], main_tracks=l["main_tracks"]) for l in rn.data["lines"]]
              + [dict(id="ottawa-brockville", code="OB", name="Ottawa - Brockville (existing corridor, unchanged)",
                      chainage_basis={"status": "nrwn", "note": "corridor/data/brockville_ottawa.alignment.json"})],
        union=dict(rn.data["union"]),
        nodes=nodes, edges=edges, switches=switches, windows=windows, stations=stations, yards=yards,
        signals=signals, routes=routes, blocks=blocks, control_areas=areas, boundaries=rn.boundaries,
        speed=dict(line_speed_kmh=rn.data["defaults"]["line_speed_kmh"], crossovers=dict(main=rn.data["defaults"]["mainline_crossover"], loop=rn.data["defaults"]["loop_crossover"]),
                   link=rn.data["existing_link"]["speed_kmh"], section_caps=cap_ranges(),
                   gradients={"status": "blocked", "note": "no elevation data (NRWN Z = 0); all grades are 0"}),
        quality=dict(rn.quality, nodes=len(nodes), edges=len(edges), switches=len(switches)),
        blocked=rn.data["blocked"],
        reference_trains=rn.data["reference_trains"],
        engineering=_engineering(rn),
        variants=[dict(id=v["id"], name=v["name"], **{"class": v["class"]}, scope=v.get("scope", "railnet"), notes=v.get("notes", ""),
                       evidence=v.get("evidence", [])) for v in VR.load()["variants"]],
        migration=_migration(rn),
    )
    return doc


def _engineering(rn) -> dict:
    """Geometry audit of the exported graph (geometry/validate.py) and the status of every engineering approximation."""
    from geometry import validate as V
    j = V.joint_audit(rn.net)
    return dict(
        joint_audit=dict(joints=j["joints"], switches=j["switches"], open_ends=j["open_ends"], max_gap_m=round(j["max_gap_m"], 4),
                         max_heading_deg=round(j["max_heading_deg"], 8), curvature_steps_over_1e4=j["curvature_steps_over_1e4"], defects=len(j["defects"])),
        spacing=V.parallel_spacing_audit(rn), traversal=V.traversal_audit(rn),
        approximations=[
            dict(id="schematic-axis", status="ESTIMATED", note="New lines lie on a chainage-true straight axis; it leaves Brockville tangent to the existing alignment (heading kink of %.2f deg removed in 1.1.0)." % rn.frame.get("heading_kink_removed_deg", 0.0)),
            dict(id="transition-curves", status="ESTIMATED", note="The NRWN-fitted corridor alignment has curvature steps and heading kinks at element joints. geometry/engineering.py can derive an engineered alignment (clothoids, ESTIMATED cant); the export keeps the sourced geometry and reports the retrofit in experiments/results/geometry_engineering.json."),
            dict(id="cant-gradient", status="BLOCKED/ESTIMATED", note="No sourced cant or gradient; the retrofit estimates cant from the equilibrium relation only on request."),
            dict(id="yard-ladders", status="ASSUMED", note="Yard track plans are generic ladders from the yard specs; no yard signalling."),
        ])


def _migration(rn) -> dict:
    """Identifier changes since rail-network/1.0.0. Everything not listed keeps its id."""
    stub = "BND.usrc-west-oakville"
    split = sorted(e for e in rn.net.edges if e == stub or e.startswith(stub + "."))
    return dict(
        from_schema="railwayassets.rail-network/1.0.0",
        edge_split={stub: split},
        edge_split_note="The Union west boundary stub is split by the yard lead turnouts; consumers that referenced the old id should use the listed edges (ordered from Union).",
        added_prefixes=["YARD."],
        changed_values=[dict(path="windows[SAR.breslau]", change="passing track length 1000 m -> 2600 m, status hypothetical -> sourced (secondary source)"),
                        dict(path="frame.heading", change="axis heading now tangent to the existing alignment at Brockville (was towards Gananoque); schematic xy of all new-line geometry rotates by frame.heading_kink_removed_deg about the Brockville station point; lon/lat display positions are unchanged")],
        unchanged="all existing corridor ids, all window ids, station ids, signal ids and route ids")


def write(path: Path = OUT) -> dict:
    doc = build_document()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, separators=(",", ":"), sort_keys=False) + "\n")
    return doc
