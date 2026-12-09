# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write the Smiths Falls, Fallowfield and Brockville station specs (generic-station spec format, sourced/estimated/assumed/blocked)."""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
VENT = "siemens-via-venture-datasheet-2024"


def P(v, unit, status, sources=(), method=None, note=None):
    d = {"value": v, "unit": unit, "status": status, "sources": list(sources)}
    if method: d["method"] = method
    if note: d["note"] = note
    return d


def spec(sid, name, muni, wiki, arrangement, counts, ntrk, geo):
    est_len = ("Covers one six-unit VIA set: 21.793 m Charger + 5 x 25.908 m coaches = 151.3 m over couplers (sourced, Siemens data sheets), "
               "rounded up to 160 m. NOT the real platform length (blocked).")
    return {
        "schema_version": 1, "id": sid, "name": name, "kind": "station", "operators": ["VIA Rail Canada"], "municipality": muni,
        "status": "AWAITING VISUAL REVIEW", "status_values": ["sourced", "estimated", "assumed", "blocked"],
        "status_note": "Generic model from platform/track counts stated in one encyclopedia article. 'sourced' = read in the cited document; 'estimated' = method stated; 'assumed' = placeholder; 'blocked' = unknown.",
        "recency_caveat": "Station layouts change; only counts and topology are sourced. Nothing was measured from imagery.",
        "geo": geo,
        "layout": {
            "arrangement": P(arrangement, "1", "assumed", [], note="Order north->south of tracks (T) and platforms. Count and platform type are sourced; their sides/order are assumed."),
            "platform_counts": P(counts, "1", "sourced", [wiki]),
            "track_count": P(ntrk, "1", "sourced", [wiki]),
            "track_spacing": P(4.5, "m", "assumed", [], note="No source or measurement."),
            "platform_length": P(160.0, "m", "estimated", [VENT, "siemens-marc-charger-datasheet-2024"], method=est_len),
            "side_platform_width": P(4.0, "m", "assumed", [], note="Placeholder for a generic model."),
            "island_platform_width": P(6.0, "m", "assumed", [], note="Placeholder for a generic model."),
            "actual_platform_length": {"status": "blocked", "sources": [wiki], "notes": "Real platform length not stated by the source found."},
        },
        "platform": {
            "height_atr": P(0.127, "m above top of rail", "estimated", [], method="Generic low-level placeholder equal to the kit default used by the existing island-platform builder (generators/infrastructure/union_layout.py), so side and island platforms agree. It is NOT a VIA value; no measurement or source. Real height BLOCKED."),
            "edge_offset_tangent": P(1.76, "m", "estimated", [VENT], method="Venture coach half-width 3.201/2 = 1.6005 m (sourced) + 0.15 m assumed margin, rounded up to 0.01 m."),
            "edge_strip_width": P(0.6, "m", "assumed", [], note="Generic edge band, no markings."),
        },
        "furniture": {
            "shelter_spacing": P(40.0, "m", "assumed", []),
            "light_pole_spacing": P(25.0, "m", "assumed", []),
        },
        "features": {},
        "not_modelled": ["station building, parking, level crossings, signage, sidings and any track not stated by the source",
                         "real platform length/height (blocked); the layout is generic, not a copy of the real station"],
        "branding": "No VIA logos or wordmarks; unbranded by construction.",
    }


out = [
    spec("via-rail.smiths-falls-station-generic", "Smiths Falls station (VIA Rail) - generic parametric model, unbranded", "Smiths Falls, Ontario",
         "wikipedia-smiths-falls-station", ["T", "P:side"], {"side": 1}, 1,
         {"lat": 44.9057842, "lon": -76.0173536, "position_source": "nrcan-nrwn-ontario-2.0 (NRWN station point, ~10 m accuracy)"}),
    spec("via-rail.fallowfield-station-generic", "Fallowfield station (VIA Rail) - generic parametric model, unbranded", "Ottawa (Barrhaven), Ontario",
         "wikipedia-fallowfield-station", ["P:side", "T", "P:island", "T"], {"side": 1, "island": 1}, 2,
         {"lat": 45.2992756, "lon": -75.7367625, "position_source": "nrcan-nrwn-ontario-2.0 (NRWN station point, ~10 m accuracy)"}),
]
brk = spec("via-rail.brockville-station-generic", "Brockville station (VIA Rail) - generic parametric model, unbranded", "Brockville, Ontario",
           "wikipedia-brockville-station", ["P:side", "T", "T", "T"], {"side": 1}, 3,
           {"lat": 44.59222, "lon": -75.69278, "position_source": "wikipedia-brockville-station (article coordinates)"})
BRKF = "founder-brockville-photos-2026-12-09"
brk["layout"]["track_count"] = P(3, "1", "estimated", [BRKF], method=(
    "Founder statement (2026-12): Brockville has 3 tracks and trains wait there to pass. The article gives no track count; the founder's photo "
    "shows at least two tracks at the platform. Not sourced."))
brk["layout"]["platform_counts"]["note"] = "Article infobox: Platforms 1. Its type (side) is from the founder's photo."
brk["layout"]["arrangement"]["note"] = ("Side platform on the building side next to track 1 (founder's photo: platform between the brick building and the "
                                        "track); order and spacing of the other two tracks assumed.")
brk["recency_caveat"] = "Station layouts change; the platform count is sourced, the platform type and track count come from the founder. Nothing was measured from imagery."
brk["not_modelled"] = ["the 1872 brick station building (seen in the founder's photo), parking, signals, level crossings, sidings",
                       "real platform length/height (blocked); the layout is generic, not a copy of the real station"]
out.append(brk)
for s in out:
    p = REPO / "specifications/stations" / f"{s['id']}.json"
    p.write_text(json.dumps(s, indent=2) + "\n"); print(p)
