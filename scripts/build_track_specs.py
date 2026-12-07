# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write specifications/track/turnouts.json from values transcribed from the published plan sheets.

Every number below was read from the cited Union Pacific Railroad standard drawing (sheet and table named
in ``where``); the source string is kept verbatim in ``source_value`` and converted to SI here.
Usage: python scripts/build_track_specs.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FT, IN = 0.3048, 0.0254


def ftin(f=0, i=0, n=0, d=1):
    """feet, inches and a fraction n/d of an inch -> metres"""
    return f * FT + (i + n / d) * IN


def dms(d=0, m=0, s=0):
    return math.radians(d + m / 60 + s / 3600)


def P(value, unit, src, where, source_value, status="independently_documented", notes=None):
    p = dict(value=value, unit=unit, status=status, sources=[src], source_value=source_value, applicability=where)
    if notes:
        p["notes"] = notes
    return p


def spread(rows):
    return [dict(distance_from_heel=dict(value=round(ftin(f, i, n, d), 6), unit="m", source_value=sv),
                 offset=dict(value=round(ftin(0, io, no, do), 6), unit="m", source_value=so))
            for (f, sv, io, no, do, so) in rows]


UP = "up-std-5008", "up-std-5015a", "up-std-5020a"


def turnout_8():
    s, w = "up-std-5008", "UP std dwg 5008, 'No. 8 Turnout 136 lb rail', sheet 4 'Theoretical turnout design data'"
    rows = [dict(distance_from_heel=dict(value=round(d * FT, 6), unit="m", source_value=sv),
                 offset=dict(value=round(ftin(0, i, n, dd), 6), unit="m", source_value=so))
            for d, sv, i, n, dd, so in [(10, "10'-0\"", 11, 3, 32, "11 3/32\""), (20, "20'-0\"", 18, 7, 32, "18 7/32\""),
                                        (30, "30'-0\"", 27, 9, 16, "2'-3 9/16\""), (40, "40'-0\"", 39, 3, 16, "3'-3 3/16\"")]]
    return dict(
        id="up.no8-136lb", number=P(8, "count", s, w, "8"), rail="136 lb",
        frog_angle=P(dms(7, 9, 10), "rad", s, w, "7°-09'-10\""),
        switch_length=P(ftin(16, 6), "m", s, w, "16'-6\" (26'-10\" rail)", notes="straight switch point"),
        heel_spread=P(ftin(0, 6, 1, 4), "m", s, w, "6 1/4\""),
        switch_angle=P(dms(1, 46, 19), "rad", s, w, "1°-46'-19\""),
        lead=P(ftin(69, 0, 1, 2), "m", s, w, "69'-0 1/2\" (actual lead, P.S. to 1/2\" point of frog)"),
        switch_construction="straight",
        curve_segments=[dict(
            radius_centre_line=P(530.925 * FT, "m", s, w, "530.925'"),
            central_angle=P(dms(5, 22, 51), "rad", s, w, "5°-22'-51\""))],
        spread_table=rows)


def turnout_15():
    s, w = "up-std-5015a", "UP std dwg 5015A, 'No. 15 Turnout 136/141 lb', sheet 5 (general layout, spread layout, switch/frog/turnout data)"
    pts = [(10, "9 13/16\"", 9, 13, 16), (20, "1'-2 1/32\"", 14, 1, 32), (30, "1'-6 29/32\"", 18, 29, 32),
           (40, "2'-0 13/32\"", 24, 13, 32), (50, "2'-6 9/16\"", 30, 9, 16), (60, "3'-1 3/8\"", 37, 3, 8),
           (70, "3'-8 27/32\"", 44, 27, 32), (80, "4'-4 13/16\"", 52, 13, 16), (90, "5'-13/16\"", 60, 13, 16),
           (100, "5'-8 13/16\"", 68, 13, 16), (110, "6'-4 27/32\"", 76, 27, 32), (120, "7'-27/32\"", 84, 27, 32),
           (130, "7'-8 27/32\"", 92, 27, 32), (140, "8'-4 7/8\"", 100, 7, 8)]
    rows = [dict(distance_from_heel=dict(value=0.0, unit="m", source_value="0"),
                 offset=dict(value=round(ftin(0, 6, 1, 4), 6), unit="m", source_value="6 1/4\""))]
    rows += [dict(distance_from_heel=dict(value=round(d * FT, 6), unit="m", source_value=f"{d}'-0\""),
                  offset=dict(value=round(ftin(0, i, n, dd), 6), unit="m", source_value=so)) for d, so, i, n, dd in pts]
    return dict(
        id="up.no15-136-141lb", number=P(15, "count", s, w, "15"), rail="136/141 lb",
        frog_angle=P(dms(3, 49, 6), "rad", s, w, "3°-49'-06\""),
        switch_length=P(ftin(26), "m", s, w, "26'-0\" (curved switch)"),
        heel_spread=P(ftin(0, 6, 1, 4), "m", s, w, "6 1/4\""),
        switch_angle=P(dms(0, 44, 47), "rad", s, w, "0°-44'-47\""),
        lead=P(ftin(111, 2, 3, 4), "m", s, w, "111'-2 3/4\" (actual lead, P.S. to 1/2\" point of frog)"),
        switch_construction="curved_from_point",
        curve_segments=[dict(
            radius_centre_line=P(1853.42 * FT, "m", s, w, "1853.42' (turnout data: radius of centre line)"),
            central_angle=P(dms(3, 4, 16), "rad", s, w, "3°-04'-16\"",
                            notes="'Central angle - closure curve'; circular from the point of switch (checked against the spread table)"))],
        spread_table=rows)


def turnout_20():
    s, w = "up-std-5020a", "UP std dwg 5020A, 'No. 20 Turnout 136/141 lb', sheet 6 (general layout, spread layout, switch/frog/turnout data)"
    fr = [(10, "8 11/16\"", 8, 11, 16), (20, "11 15/32\"", 11, 15, 32), (30, "14 5/8\"", 14, 5, 8), (40, "18 5/32\"", 18, 5, 32),
          (50, "22 1/32\"", 22, 1, 32), (60, "2'-2 1/4\"", 26, 1, 4), (70, "2'-6 7/8\"", 30, 7, 8), (80, "2'-11 13/16\"", 35, 13, 16),
          (90, "3'-5 5/32\"", 41, 5, 32), (100, "3'-10 13/16\"", 46, 13, 16), (110, "4'-4 13/16\"", 52, 13, 16),
          (120, "4'-10 13/16\"", 58, 13, 16), (130, "5'-4 13/16\"", 64, 13, 16), (140, "5'-10 13/16\"", 70, 13, 16),
          (150, "6'-4 13/16\"", 76, 13, 16), (160, "6'-10 13/16\"", 82, 13, 16), (170, "7'-4 13/16\"", 88, 13, 16),
          (180, "7'-10 13/16\"", 94, 13, 16), (190, "8'-4 27/32\"", 100, 27, 32)]
    rows = [dict(distance_from_heel=dict(value=0.0, unit="m", source_value="0"),
                 offset=dict(value=round(ftin(0, 6, 1, 4), 6), unit="m", source_value="6 1/4\""))]
    rows += [dict(distance_from_heel=dict(value=round(d * FT, 6), unit="m", source_value=f"{d}'-0\""),
                  offset=dict(value=round(ftin(0, i, n, dd), 6), unit="m", source_value=so)) for d, so, i, n, dd in fr]
    return dict(
        id="up.no20-136-141lb", number=P(20, "count", s, w, "20"), rail="136/141 lb",
        frog_angle=P(dms(2, 51, 51), "rad", s, w, "2°-51'-51\""),
        switch_length=P(ftin(39), "m", s, w, "39'-0\" (curved switch)"),
        heel_spread=P(ftin(0, 6, 1, 4), "m", s, w, "6 1/4\""),
        switch_angle=P(dms(0, 32, 45), "rad", s, w, "0°-32'-45\""),
        lead=P(ftin(156, 0, 11, 16), "m", s, w, "156'-0 11/16\" (actual lead, P.S. to 1/2\" point of frog)"),
        switch_construction="curved_from_point",
        curve_segments=[
            dict(radius_centre_line=P(5103.26 * FT, "m", s, w, "5103.26' (switch data: radius of centre line)"),
                 central_angle=P(dms(0, 26, 16), "rad", s, w, "0°-26'-16\" (switch data: central angle)")),
            dict(radius_centre_line=P(3329.66 * FT, "m", s, w, "3329.66' (turnout data: radius of centre line)"),
                 central_angle=P(dms(1, 47, 21), "rad", s, w, "1°-47'-21\" (turnout data: central angle - closure curve)"))],
        spread_table=rows,
        source_discrepancy="Switch angle 0-32-45 + switch-curve angle 0-26-16 + closure angle 1-47-21 = 2-46-22 on the sheet, "
                           "5'29\" short of the published frog angle 2-51-51; the spread table beyond the frog follows the frog angle. "
                           "The model keeps the published central angles; residuals against the spread table are reported by the tests.")


def main():
    doc = dict(
        schema_version="0.1.0", kind="turnout-set",
        description="Turnout geometry from published railroad standard plan sheets. Values are as printed; no AREMA table was available "
                    "to the project (AREMA manual is not openly published), so these are Union Pacific standards, not AREMA.",
        gauge=dict(value=1.435, unit="m", status="independently_documented", sources=["standard-gauge"], source_value="4 ft 8 1/2 in"),
        gauge_line_note="Spread-table offsets are gauge-line offsets of the outer diverging rail from the straight stock rail; the "
                        "published 'radius of centre line' is that rail's radius minus half the gauge (checked: 1855.77' - 1853.42' = 2.35' = gauge/2 for No. 15).",
        turnouts=[turnout_8(), turnout_15(), turnout_20()])
    out = REPO / "specifications" / "track" / "turnouts.json"
    out.write_text(json.dumps(doc, indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
