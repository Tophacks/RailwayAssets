# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps item 3: turnout alignments and the terminal throat routes, in the viewer/js/track.js format.

Usage: .venv/bin/python scripts/export_transitops_track.py [--tracks 6] [--turnout up.no8-136lb]
Writes assets/track/turnout_alignments.json and assets/stations/terminal.generic-union-style/throat.n<N>.json.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from generators.infrastructure.terminal_layout import terminal_layout  # noqa: E402
from generators.infrastructure.throat import terminal_throat, turnout_alignments  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", type=int, nargs="*", default=[6])
    ap.add_argument("--turnout", default="up.no8-136lb")
    a = ap.parse_args(argv)
    p = REPO / "assets/track/turnout_alignments.json"
    p.write_text(json.dumps(turnout_alignments(), indent=1) + "\n")
    print("wrote", p.relative_to(REPO))
    for n in a.tracks:
        d = terminal_throat(terminal_layout(n), a.turnout)
        p = REPO / f"assets/stations/terminal.generic-union-style/throat.n{n}.json"
        p.write_text(json.dumps(d, indent=1) + "\n")
        print("wrote", p.relative_to(REPO), [round(r["length"], 1) for r in d["routes"]])


if __name__ == "__main__":
    main(sys.argv[1:])
