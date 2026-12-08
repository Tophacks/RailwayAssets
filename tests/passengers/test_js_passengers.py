# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""viewer/js/passengers.js is a port of passengers/sim.py: same scenario and seed give the same events and positions."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from passengers import sim as S

REPO = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not available")


@pytest.mark.parametrize("sid,seed", [("gta.brampton", 7), ("gta.malton", 3), ("corridor.OTT", 7), ("corridor.SF", 11),
                                      ("terminal.generic-union-style", 5)])
def test_js_matches_python(sid, seed, tmp_path):
    nav = json.loads((REPO / f"passengers/data/stations/{sid}.nav.json").read_text())
    sc = S.example_scenario(nav, seed=seed)
    sim = S.Sim(nav, sc)
    py = sim.run()
    q = dict(nav=nav, scenario=sc, params=S.PARAMS)
    (tmp_path / "q.json").write_text(json.dumps(q))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_passengers.mjs"), str(tmp_path / "q.json")],
                                   check=True, capture_output=True, text=True).stdout)
    r = S.Rng(1)
    assert js["rng1"] == [r.next(), r.next(), r.next()]
    assert len(js["events"]) == len(py["events"])
    for a, b in zip(py["events"], js["events"]):
        assert a == b
    assert len(js["final"]) == len(sim.agents)
    for a, (i, st, x, y, z) in zip(sim.agents, js["final"]):
        assert (a["id"], a["state"]) == (i, st)
        assert (a["x"], a["y"], a["z"]) == (x, y, z)


def test_viewer_page_data_exists():
    """Every file the passengers page fetches exists (station networks, example scenarios, station models)."""
    idx = json.loads((REPO / "passengers/data/stations/index.json").read_text())
    for s in idx["stations"]:
        i = s["id"]
        assert (REPO / f"passengers/data/scenarios/{i}.example.json").exists()
        if i.startswith("gta."):
            assert (REPO / f"exports/glb/stations/{i}.lod1.glb").exists()
        elif i.startswith("corridor."):
            sm = json.loads((REPO / f"passengers/data/stations/{i}.nav.json").read_text())["station_model"]
            assert (REPO / sm["glb"].replace("{lod}", "1")).exists()
    assert (REPO / "exports/glb/stations/terminal.generic-union-style.n6.glb").exists()
    assert (REPO / "passengers/data/params.json").exists()
    src = (REPO / "viewer/js/passengers_view.js").read_text()
    assert "passengers/data/stations/" in src and "./passengers.js" in src


def test_corridor_station_model_placement_matches_corridor_contract():
    """station_model (nav frame) and corridor/transitops.py model_to_world agree within the known curve fit."""
    import math
    from corridor import transitops as T
    for cp, tol in (("SF", 0.8), ("FF", 0.05), ("OTT", 1.7)):
        nav = json.loads((REPO / f"passengers/data/stations/corridor.{cp}.nav.json").read_text())
        st = json.loads((REPO / f"corridor/data/transitops/{cp}.routes.json").read_text())["station"]
        sm, rs = nav["station_model"], nav["frame"]["ref_samples"]

        def n2w(x, y):
            i = min(len(rs) - 2, max(0, int((x - rs[0][0]) // (rs[1][0] - rs[0][0]))))
            a, b = rs[i], rs[i + 1]
            f = (x - a[0]) / (b[0] - a[0])
            X, Y, h = (a[k] + (b[k] - a[k]) * f for k in (1, 2, 3))
            return X - y * math.sin(h), Y + y * math.cos(h)
        for mx, my in ((0, 0), (60, 4), (-60, -4)):
            my_ = -my if sm["mirror"] else my
            x = sm["x"] + mx * math.cos(sm["yaw"]) - my_ * math.sin(sm["yaw"])
            y = sm["y"] + mx * math.sin(sm["yaw"]) + my_ * math.cos(sm["yaw"])
            assert math.dist(n2w(x, y), T.model_to_world(st, mx, my)) < tol
