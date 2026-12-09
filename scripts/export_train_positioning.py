# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write viewer/data/<consist>.positioning.json (schema railwayassets.train-positioning/1.0.0) for the train
position system (geometry/train_position.py, viewer/js/train_position.js), and an example stopping report for the
generic terminal (assets/stations/terminal.generic-union-style/stops.n6.json).

Usage: .venv/bin/python scripts/export_train_positioning.py [consist ids]
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from generators.infrastructure.terminal_layout import track_alignment  # noqa: E402
from geometry import train_position as tp  # noqa: E402

CONSISTS = ["via-rail.venture-standard-6", "via-rail.venture-standard-6-cab-leading", "go-transit.mp40-bilevel-10",
            "go-transit.mp40-10-bilevel", "go-transit.mp40-12-bilevel"]


def stops_report(n=6):
    """Example: each consist stopped on T1 centred on the platform, and with its leading end 5 m short of the
    platform end (arriving from the throat, travel +s). Illustrative stopping rules, not an operator's."""
    lay = json.loads((REPO / f"assets/stations/terminal.generic-union-style/layout.n{n}.json").read_text())
    t = lay["tracks"][0]
    al = track_alignment(t)
    faces = [f for f in lay["faces"] if f["track"] == t["number"]]
    out = dict(schema="railwayassets.train-stops-example/1.0.0", layout=lay["id"], track=t["id"],
               note="Illustrative stopping rules (centred; leading end 5 m before the platform end). Not an operator's stopping marks.",
               cases=[])
    for cid in CONSISTS:
        pos = tp.load_positioning(cid)
        for orientation in (1, -1):
            for rule, s_front in (("centred", tp.s_front_centred_on(pos, faces[0], orientation)),
                                  ("lead_end_5m_before_platform_end", tp.s_front_for_leading_end(pos, faces[0]["s1"] - 5.0, 1, orientation))):
                doors = tp.door_positions(al, pos, s_front, faces, orientation)
                out["cases"].append(dict(consist=cid, orientation=orientation, rule=rule, s_front=round(s_front, 6),
                                         summary={f["id"]: tp.platform_summary(al, pos, s_front, f, orientation) for f in faces},
                                         doors=doors))
    return out


def main(argv):
    for cid in argv or CONSISTS:
        p = REPO / "viewer/data" / f"{cid}.positioning.json"
        p.write_text(json.dumps(tp.build_positioning(cid), indent=1) + "\n")
        print("wrote", p.relative_to(REPO))
    p = REPO / "assets/stations/terminal.generic-union-style/stops.n6.json"
    p.write_text(json.dumps(stops_report(), indent=1) + "\n")
    print("wrote", p.relative_to(REPO))


if __name__ == "__main__":
    main(sys.argv[1:])
