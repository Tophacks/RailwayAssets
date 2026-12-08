# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Ottawa station equipment inventory, derived from the modelled layout plus stated rules.

No equipment list for the real Ottawa station is available (BLOCKED). Each line here says where its count comes from:
* ``layout``  - counted from the corridor's ASSUMED track layout (switches, signals, sections, buffer stops);
* ``model``   - counted in the generic station model (``generators.stations.ottawa_layout``; kit parts, not real furniture);
* ``sourced`` - stated by the station's source (``wikipedia-ottawa-station``), e.g. that elevators exist;
* ``rule``    - an ASSUMED rule applied to a counted quantity (e.g. one point machine per switch). The rule is printed with it.
"""
from __future__ import annotations

import math

STATUS = "GENERATED from the assumed layout and stated rules; the real Ottawa equipment list is BLOCKED"

# ASSUMED rules (generic practice used for a first inventory; none is a VIA/CN standard)
RULES = {
    "point_machine_per_switch": 1,
    "switch_heater_per_switch": 1,          # cold climate: switches are heated so they can move in snow and ice
    "pids_per_platform_face": 1,            # passenger information display
    "boarding_aid_per_low_level_face": 1,   # portable step or lift: the Venture floor (1.296 m, sourced) is 1.146 m above the placeholder 0.15 m low platform
    "cctv_per_platform_face": 2,            # one at each end of the face (dispatch view along the train)
}


def switch_points(cor) -> list[dict]:
    """Every Ottawa switch with its world position (at the switch toe) and the heading of the track there."""
    out = []
    for n, sw in sorted(cor.net.switches.items()):
        if not n.startswith("OTT."):
            continue
        eid, end = sw.toe
        a = cor.net.edges[eid].alignment
        p = a.at(a.length if end == "end" else 0.0)
        out.append({"id": n, "xy": [round(p.x, 2), round(p.y, 2)], "heading": round(p.heading, 5), "turnout": sw.turnout})
    return out


def inventory(cor) -> dict:
    from generators.stations import ottawa_layout as OL
    from . import network as N
    from . import ottawa_signalling as OS

    cp = cor.cps["OTT"]
    sws = switch_points(cor)
    sigs = OS.signals(cor)
    edges = [e for e in cor.net.edges if e.startswith("OTT.")]
    faces = [(p.id, t, p.level) for p in cp.platforms for t in p.serves]
    low_faces = [f for f in faces if f[2] != "standard"]
    lay = OL.layout(OL.load_spec(N.OTT_SPEC))
    tags = {}
    for it in lay.items:
        tags[it.tag] = tags.get(it.tag, 0) + 1
    R = RULES
    items = [
        # signalling and track
        ("Signalling & track", "Switches (turnouts)", len(sws), "layout", f"{len(cp.ladder)} crossovers in the west ladder, two switches each"),
        ("Signalling & track", "Point machines", len(sws) * R["point_machine_per_switch"], "rule", "one per switch"),
        ("Signalling & track", "Switch heaters", len(sws) * R["switch_heater_per_switch"], "rule", "one set per switch (winter operation)"),
        ("Signalling & track", "Signals", len(sigs), "layout", "home H + departure D1-D8 (generic plan)"),
        ("Signalling & track", "Train-detection sections", len(edges), "layout", "one per modelled track piece in the station (track circuits or axle-counter sections)"),
        ("Signalling & track", "Buffer stops", len(cp.lateral), "layout", "east end of every track (Ottawa is a terminal in the model)"),
        ("Signalling & track", "Interlocking routes", 2 * len(cp.lateral), "layout", "see experiments/results/ottawa_route_table.md"),
        # platforms and access
        ("Platforms & access", "Platforms", len(cp.platforms), "sourced", "one side platform and three islands (Wikipedia)"),
        ("Platforms & access", "Platform faces", len(faces), "layout", "faces that serve a track"),
        ("Platforms & access", "Level-boarding faces", len(faces) - len(low_faces), "sourced", "the side platform is standard level"),
        ("Platforms & access", "Stair heads", tags.get("stair-head", 0), "model", "one per platform in the station model"),
        ("Platforms & access", "Elevators", sum(1 for c in getattr(lay, "cores", []) if c.get("kind") == "elevator") or tags.get("elevator-roof", 0), "model",
         "the source says elevators exist at the ramp and at tracks 3 and 4; the model places them on the islands"),
        ("Platforms & access", "Canopy columns", tags.get("canopy-column", 0), "model", "generic kit canopies (whether the real platforms have canopies is BLOCKED)"),
        ("Platforms & access", "Lamp posts", tags.get("lamp-post", 0), "model", "kit lamp posts (LOD0)"),
        ("Platforms & access", "Benches", tags.get("bench-seat", 0), "model", "kit benches (LOD0)"),
        # operating equipment
        ("Operating equipment", "Passenger information displays", len(faces) * R["pids_per_platform_face"], "rule", "one per platform face"),
        ("Operating equipment", "Portable boarding aids (step / lift)", len(low_faces) * R["boarding_aid_per_low_level_face"], "rule",
         "one per low-level face: 1.146 m step-up from the placeholder 0.15 m platform top to the Venture floor"),
        ("Operating equipment", "Platform CCTV cameras", len(faces) * R["cctv_per_platform_face"], "rule", "two per face (both ends)"),
    ]
    return {"status": STATUS, "rules": RULES,
            "items": [{"category": c, "item": i, "count": n, "basis": b, "note": note} for c, i, n, b, note in items],
            "point_machines": sws}


def switch_usage(runs: dict) -> dict:
    """Switch moves per switch for each run that has an Ottawa recorder block: {run: {switch: moves}}."""
    return {name: dict(doc["ottawa"]["switch_moves"]) for name, doc in runs.items() if doc.get("ottawa")}
