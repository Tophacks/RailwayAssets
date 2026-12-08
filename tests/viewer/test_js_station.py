# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Viewer terminal display (viewer/js/station.js): throat routes as tracks, stop position and door highlighting,
against geometry/train_position.py on the exported throat routes."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from generators.infrastructure.throat import alignment_from_export
from geometry import train_position as tp

REPO = Path(__file__).resolve().parents[2]
TERM = REPO / "assets/stations/terminal.generic-union-style"
CONSISTS = ["via-rail.venture-standard-6", "go-transit.mp40-bilevel-10"]

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not available")


def run(q, tmp_path):
    (tmp_path / "q.json").write_text(json.dumps(q))
    return json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_station.mjs"), str(tmp_path / "q.json")],
                                     check=True, capture_output=True, text=True).stdout)


@pytest.mark.parametrize("consist", CONSISTS)
def test_station_doors_match_python(consist, tmp_path):
    layout, throat = (json.loads((TERM / f).read_text()) for f in ("layout.n6.json", "throat.n6.json"))
    pos = tp.load_positioning(consist)
    cases = []
    for r in throat["routes"]:
        cases += [dict(route=r["id"], s_front=None, speed=0.0), dict(route=r["id"], s_front=None, speed=5.0)]
    # a stop with the train's rear end off the platform (doors at the platform start partly or not at all)
    cases.append(dict(route="R1", s_front=throat["routes"][0]["platform_track_chainage_offset"] + 120 + pos["length"] - 30,
                      speed=0.0))
    js = run(dict(layout=layout, throat=throat, pos=pos, cases=cases), tmp_path)
    routes = {r["id"]: r for r in throat["routes"]}
    for c, j in zip(cases, js):
        r = routes[c["route"]]
        al = alignment_from_export(r)
        faces = tp.faces_on_route(r, layout)
        assert [f[0] for f in j["route_faces"]] == [f["id"] for f in faces]
        s_front = c["s_front"]
        if s_front is None:
            face = max(faces, key=lambda f: f["s1"] - f["s0"])
            s_front = tp.s_front_centred_on(pos, face)
        assert j["s_front"] == pytest.approx(s_front, abs=1e-9)
        py = tp.door_positions(al, pos, s_front, faces)
        assert len(py) == len(j["doors"])
        for a, b in zip(py, j["doors"]):
            assert (b["leaf"], b["vehicle"], b["status"], b["face"]) == (a["leaf"], a["vehicle"], a["status"], a["face"])
            assert b["s_mid"] == pytest.approx(a["s_mid"], abs=1e-6)
            want = None if c["speed"] > 0.05 else {"at_platform": "board", "partly_at_platform": "partial"}.get(a["status"])
            assert b["highlight"] == want
        assert j["stopped"] == (c["speed"] <= 0.05)
        if c["s_front"] is None and c["speed"] == 0:
            # centred on a 315 m face: every door on a platform side boards
            assert j["board"] == sum(d["status"] == "at_platform" for d in py) > 0 and j["partial"] == 0
    last = js[-1]
    assert last["partial"] + sum(d["status"] == "no_platform" for d in last["doors"]) > 0   # rear doors not boarding
