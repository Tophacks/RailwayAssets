# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Export the corridor geometry and a recorded run to JSON for the browser demo and for TransitOps (schemas in docs/CORRIDOR_INTEGRATION.md)."""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import network as N

GEOM_SCHEMA = "railwayassets.corridor-geometry/0.1.0"
RUN_SCHEMA = "railwayassets.corridor-run/0.1.0"


def _polyline(al, step_curve=10.0, step_straight=100.0):
    pts = []
    for e in al.elements:
        step = step_straight if e.k0 == 0 and e.k1 == 0 else step_curve
        n = max(1, math.ceil(e.length / step))
        for i in range(n):
            x, y = e.position(e.length * i / n)
            pts.append((x, y))
    x, y = al._xy_heading_curv(al.length)[:2]
    pts.append((x, y))
    out = []
    for x, y in pts:
        out += [round(x, 2), round(y, 2)]
    return out


def geometry(cor: N.Corridor) -> dict:
    from generators.infrastructure import station_generic as sg
    from generators.infrastructure.station_layout import load_station_spec
    from generators.stations import ottawa_layout as OL
    edges = {}
    for eid, e in cor.net.edges.items():
        kind = "section" if eid.startswith("SEC.") else ("crossover" if "diag" in eid else "track")
        edges[eid] = {"kind": kind, "cp": None if kind == "section" else eid.split(".")[0], "length": round(e.alignment.length, 2),
                      "pts": _polyline(e.alignment, 10.0 if kind != "section" else 10.0, 100.0 if kind == "section" else 25.0)}
    ospec = OL.load_spec(N.OTT_SPEC)
    ol = OL.layout(ospec)
    cps = {}
    for cid in cor.order:
        cp = cor.cps[cid]
        x, y, h = cor.to_world(cp, 0.0, 0.0)
        d = {"name": cp.name, "kind": cp.kind, "s0": round(cp.s0, 2), "length": round(cp.length, 2), "origin": [round(x, 2), round(y, 2)], "heading": round(h, 5),
             "lateral": cp.lateral, "status": cp.status, "tracks": len(cp.lateral)}
        if cid in ("SF", "FF"):
            sid = {"SF": "via-rail.smiths-falls-station-generic", "FF": "via-rail.fallowfield-station-generic"}[cid]
            spec = load_station_spec(sid)
            ys, pl = sg.plan(spec)
            v0 = cp.lateral[0] - ys[0]
            u_c = (cp.platforms[0].u0 + cp.platforms[0].u1) / 2
            if cp.ref is not None:          # curved window: export the frame at the platform centre (u = 0 there)
                x, y, h = cor.to_world(cp, u_c, 0.0)
                d["origin"], d["heading"], d["frame_u0"] = [round(x, 2), round(y, 2)], round(h, 5), round(u_c, 2)
                u_c = 0.0
            d["station"] = {"asset": sid, "glb": f"exports/glb/stations/{sid}.lod{{lod}}.glb", "u": u_c, "v": round(v0, 3), "mirror": False}
            du = d.get("frame_u0", 0.0)
            d["platform_rects"] = [{"kind": p["kind"], "u0": cp.platforms[0].u0 - du, "u1": cp.platforms[0].u1 - du, "v0": round(v0 + p["y_s"], 2), "v1": round(v0 + p["y_n"], 2)} for p in pl]
        if cid == "OTT":
            # curved window: the exported frame (origin, heading) is the straight platform area, centred on the platforms (u = 0).
            # Tracks are numbered from the building side, so the station model is mirrored: v = c - y_model (track 1 -> lateral[0]).
            u_c = (cp.platforms[0].u0 + cp.platforms[0].u1) / 2
            x, y, h = cor.to_world(cp, u_c, 0.0)
            d["origin"], d["heading"] = [round(x, 2), round(y, 2)], round(h, 5)
            c = cp.lateral[0] + ol.track_y[0]
            d["station"] = {"asset": "via-rail.ottawa-station-generic-rev2", "glb": "exports/glb/via-rail.ottawa-station-generic-rev2.lod{lod}.glb", "u": 0.0, "v": round(c, 3), "mirror": True}
            d["platform_rects"] = [{"kind": p["kind"], "level": p["level"], "u0": cp.platforms[0].u0 - u_c, "u1": cp.platforms[0].u1 - u_c,
                                    "v0": round(c - p["y1"], 2), "v1": round(c - p["y0"], 2)} for p in ol.platforms]
            d["yard_tracks"] = cp.yard
            d["building_chainage"] = round(cp.building_s, 1)
            from . import ottawa_signalling as OSIG
            rt = OSIG.route_table(cor)
            d["signalling"] = {"status": rt["status"], "signals": rt["signals"], "switches": rt["switches"],
                               "routes": [{k: r[k] for k in ("id", "entry", "exit", "diverging", "switches")} for r in rt["routes"]],
                               "ladder": [{"from": a, "to": b, "u0": round(u0, 1), "u1": round(u1, 1)} for a, b, u0, u1, _ in cp.ladder]}
            from . import ottawa_equipment as OEQ
            inv = OEQ.inventory(cor)
            d["equipment"] = {"status": inv["status"], "items": inv["items"], "point_machines": inv["point_machines"]}
        d["platforms"] = [{"id": p.id, "kind": p.kind, "level": p.level, "serves": p.serves, "u0": p.u0, "u1": p.u1} for p in cp.platforms]
        cps[cid] = d
    main = [round(v, 2) for v in _polyline(cor.al, 10.0, 100.0)]
    return {"schema": GEOM_SCHEMA, "units": "m", "frame": "x east, y north (local tangent plane about Smiths Falls station point); chainage from the line start (" + cor.order[0] + ")",
            "origin_lonlat": cor.doc["source"]["origin_lonlat"], "length_m": round(cor.al.length, 1), "order": cor.order, "edges": edges, "cps": cps,
            "sections": {k: [v[0], v[1]] for k, v in cor.sections.items()}, "main": main,
            "status": cor.doc["status"], "quality": cor.doc["quality"], "sources": ["nrcan-nrwn-ontario-2.0"],
            "note": "Geometry ESTIMATED from NRWN centre-lines; control-point layouts are ASSUMED; no elevation, no speed restrictions (BLOCKED)."}


def pack_run(result: dict, samples: list, rec_dt: float) -> dict:
    trains = {}
    for row in samples:
        for tid, v in row["trains"].items():
            tr = trains.setdefault(tid, {"t": [], "v": [], "ch": [], "ph": [], "cars": []})
            tr["t"].append(row["t"]); tr["v"].append(v["v"]); tr["ch"].append(v["ch"]); tr["ph"].append(v["ph"])
            tr["cars"].append([c for car in v["cars"] for c in car])
    out = {"schema": RUN_SCHEMA, "scenario": result["scenario"], "description": result["description"], "sample_dt_s": rec_dt,
           "end_time_s": result["end_time_s"], "completed": result["completed"], "params": result["params"], "events": result["events"],
           "rows": result["rows"], "metrics": {k: result[k] for k in ("max_stop_error_m", "total_delay_s", "overlaps", "refusals")},
           # optional (2026-12, train control): signal mode, aspects each train passed, protection interventions
           **{k: result[k] for k in ("signal_mode", "aspects_seen", "protection") if k in result},
           "consist": {"id": "via-rail.venture-standard-6", "cars": [
               {"spec": "via-rail.siemens-scv42", "reversed": False}, {"spec": "via-rail.siemens-venture-coach", "reversed": False},
               {"spec": "via-rail.siemens-venture-coach", "reversed": False}, {"spec": "via-rail.siemens-venture-coach", "reversed": False},
               {"spec": "via-rail.siemens-venture-coach", "reversed": False}, {"spec": "via-rail.siemens-venture-cab-car", "reversed": True}]},
           "trains": trains}
    return out


def write(path: Path, doc: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, separators=(",", ":")))
    return path
