# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Export demonstration alignments for the browser viewer (viewer/data/tracks.json).

Each track lists its horizontal elements exactly (kind, start chainage, length, start/end curvature,
start point and heading), so viewer/js/track.js evaluates the same closed forms as
railwayassets.geometry.alignment (cross-checked in tests/viewer/test_track_crosscheck.py).
The ovals are two identical halves each turning 180 deg (clothoid - arc - clothoid), so they close exactly.
"""
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src")]

from railwayassets.geometry.alignment import AlignmentBuilder  # noqa: E402


def oval(name, R, transition, straight):
    arc = math.pi * R - transition          # 2 * transition/(2R) + arc/R = pi per half
    b = AlignmentBuilder(name)
    for _ in range(2):
        b.straight(straight).clothoid(transition, to_radius=R, left=True).arc(arc).clothoid(transition, to_radius=math.inf)
    return b.build()


def tracks():
    return {
        "straight": (AlignmentBuilder("Straight (20 km)").straight(20000.0).build(), False),
        "oval600": (oval("Oval, R 600 m, 120 m transitions", 600.0, 120.0, 800.0), True),
        "oval190": (oval("Oval, R 190 m, 60 m transitions", 190.0, 60.0, 300.0), True),
    }


def export():
    out = {"schema": "railwayassets.viewer-tracks/0.1.0", "generated_by": "scripts/export_tracks.py",
           "frame": "world x east, y north, heading CCW from +x (docs/COORDINATES.md)", "tracks": {}}
    for key, (al, closed) in tracks().items():
        out["tracks"][key] = dict(name=al.name, length=al.length, closed=closed,
                                  elements=[dict(kind=e.kind, s0=e.s0, length=e.length, k0=e.k0, k1=e.k1,
                                                 x0=e.x0, y0=e.y0, h0=e.h0) for e in al.elements])
    return out


if __name__ == "__main__":
    p = REPO / "viewer" / "data" / "tracks.json"
    p.write_text(json.dumps(export(), indent=1))
    for k, (al, closed) in tracks().items():
        e = al.at(al.length)
        print(k, f"{al.length:.3f} m", "closure error" if closed else "end", f"{math.hypot(e.x, e.y) if closed else e.x:.2e}")
    print("wrote", p.relative_to(REPO))
