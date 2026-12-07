# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Platform-edge gap report: Brampton platforms against the approved SCV-42, Venture coach and cab car.

Usage: .venv/bin/python scripts/build_station_gaps.py [--station gta.brampton]
Writes assets/stations/<id>/platform_gaps.json and renders/stations/<id>/PLATFORM_GAPS.md.
KINEMATIC ONLY: no suspension, wheel/rail play, cant lean, sway or construction tolerance (see module docs
of generators/infrastructure/platform_gap.py).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from generators.infrastructure.platform_gap import VEHICLES, gap_by_placement, gap_closed_form, load_vehicle  # noqa: E402
from generators.infrastructure.station_layout import load_station_spec, val  # noqa: E402
from geometry.alignment import AlignmentBuilder  # noqa: E402
from geometry.clearance import curve_alignment  # noqa: E402

R_LIST = (300.0, 150.0)


def run(station_id):
    spec = load_station_spec(station_id)
    cases = {
        "127 mm ATR (Metrolinx GO standard, as modelled)": (val(spec, "platform", "height_atr"), val(spec, "platform", "edge_offset_tangent")),
        "610 mm ATR (Metrolinx future level boarding)": (val(spec, "platform", "level_boarding_height_atr"), val(spec, "platform", "level_boarding_edge_offset")),
        # founder-directed provisional baselines (2026-12-07), unverified against any document read here
        "254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED)": (0.254, 1.632),
        "533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED)": (0.533, 1.988),
    }
    straight = AlignmentBuilder("straight").straight(400.0).build()
    out = {"station": station_id, "method": "gap_by_placement (outline placed on the alignment) with closed-form cross-check",
           "kinematic_only": True, "straight": [], "curved": [], "level_boarding_sensitivity": []}
    geoms = {n: load_vehicle(n) for n in VEHICLES}
    for label, (h, off) in cases.items():
        for plat, side, track in (("north platform", +1, "track 1 (north)"), ("south platform", -1, "track 2 (south)")):
            for n, (g, tc) in geoms.items():
                gp = gap_by_placement(straight, g, tc, h, off, 200.0, side)
                cf = gap_closed_form(g, tc, h, off)
                out["straight"].append(dict(case=label, platform=plat, track=track, vehicle=n, height=h, offset=off,
                                            gap=round(gp, 4), gap_closed_form=round(cf.gap, 4)))
        for R in R_LIST:
            al = curve_alignment(R, arc_length=400.0, tangent=160.0, left=True)    # left curve: left = inside
            for n, (g, tc) in geoms.items():
                for where, side in (("inside", +1), ("outside", -1)):
                    gp = gap_by_placement(al, g, tc, h, off, 360.0, side)
                    cf = gap_closed_form(g, tc, h, off, R, where)
                    out["curved"].append(dict(case=label, radius=R, platform=where + " of curve", vehicle=n, height=h, offset=off,
                                              gap=round(gp, 4), gap_closed_form=round(cf.gap, 4)))
    # sensitivity: the Venture body-side lower edge is at z = 0.610 m in the approved model
    h6, o6 = cases["610 mm ATR (Metrolinx future level boarding)"]
    for n, (g, tc) in geoms.items():
        for hh, note in ((h6, "parts at or below 0.610 m (includes the lower skirt edge)"), (0.60, "parts below 0.600 m (skirt edge excluded)")):
            out["level_boarding_sensitivity"].append(dict(vehicle=n, parts_up_to_z=hh, offset=o6, gap=round(gap_closed_form(g, tc, hh, o6).gap, 4), note=note))
    return out


def markdown(r):
    L = ["# Platform-edge gaps: Brampton platforms against the approved vehicles", "",
         "Status: **GENERATED**. KINEMATIC ONLY: suspension travel, wheel/rail play, cant lean, dynamic sway and platform "
         "construction tolerance are **not** included. gap = platform edge offset from the track centreline minus the furthest "
         "lateral reach of any rigid vehicle part lower than the platform top (outline of the founder-approved LOD0 GLBs, "
         "`geometry/clearance.py`). A negative gap means the standard offset would be struck.", "",
         "Platform values: height 127 mm ATR and edge offset 1632 mm are Metrolinx standards (sources in "
         "`specifications/stations/gta.brampton.json`); the as-built Brampton values are not known. The 610 mm / 1753 mm rows are the "
         "Metrolinx future level-boarding values, shown for comparison. The VIA/Venture floor is 1.296 m above rail, so neither height is "
         "level boarding for these cars.", "",
         "Method: the vehicle outline is placed on the alignment (body on the chord between its pivots, bogies at the pivots with the track "
         "heading) and measured with `lateral_offset`; `gap_closed_form` is the existing closed form in `geometry.clearance.platform_extent` "
         "(which keeps bogies rigid with the body, so it is conservative where bogie parts set the reach). The two agree within 1 mm where "
         "body parts set the reach (checked in tests).", ""]
    for part, key, cols in (("Straight track, per track and per platform", "straight", ("case", "track", "platform", "vehicle", "gap", "gap_closed_form")),
                            ("Curved platforms (left curve; inside = platform on the inside of the curve)", "curved", ("case", "radius", "platform", "vehicle", "gap", "gap_closed_form"))):
        L += [f"## {part}", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for row in r[key]:
            L.append("| " + " | ".join(f"{row[c]:.3f}" if isinstance(row[c], float) and c.startswith("gap") else str(row[c]) for c in cols) + " |")
        L.append("")
    L += ["## 610 mm sensitivity", "",
          "The Venture body-side lower edge sits at exactly z = 0.610 m in the approved model, so a platform of exactly 0.610 m "
          "reaches it with no vertical clearance. Gap with and without those parts:", "",
          "| vehicle | parts up to z [m] | offset [m] | gap [m] | note |", "|---|---|---|---|---|"]
    for row in r["level_boarding_sensitivity"]:
        L.append(f"| {row['vehicle']} | {row['parts_up_to_z']:.3f} | {row['offset']:.3f} | {row['gap']:.3f} | {row['note']} |")
    return "\n".join(L) + "\n"


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", default="gta.brampton")
    a = ap.parse_args(argv)
    r = run(a.station)
    p = REPO / "assets" / "stations" / a.station / "platform_gaps.json"
    p.write_text(json.dumps(r, indent=2))
    q = REPO / "renders" / "stations" / a.station
    q.mkdir(parents=True, exist_ok=True)
    (q / "PLATFORM_GAPS.md").write_text(markdown(r))
    print((q / "PLATFORM_GAPS.md").read_text())


if __name__ == "__main__":
    main(sys.argv[1:])
