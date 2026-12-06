# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Cross-check: browser physics port (viewer/js/physics_l1.js) vs Python TrainL1."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from railwayassets.geometry.alignment import Alignment  # noqa: E402
from railwayassets.physics import Environment, TrainL1  # noqa: E402
from railwayassets.registry import load_consist  # noqa: E402

SCENARIOS = [
    dict(name="accelerate_then_service_brake", gradient=0.004, rail="dry", dt=0.1, sample=5.0,
         phases=[dict(throttle=1.0, duration=200.0), dict(brake=0.8, duration=120.0)]),
    dict(name="leaves_then_emergency_downhill", gradient=-0.008, rail="leaves", dt=0.1, sample=5.0,
         phases=[dict(throttle=1.0, duration=120.0), dict(emergency=True, duration=90.0)]),
    dict(name="dynamic_brake", gradient=0.0, rail="wet", dt=0.1, sample=5.0, v0=30.0,
         phases=[dict(dynamic_brake=1.0, duration=60.0), dict(brake=0.5, dynamic_brake=1.0, duration=60.0)]),
]


def _python_trace(sc):
    c = load_consist("via-rail.venture-standard-6")
    tr = TrainL1(c, Alignment.straight(100000.0, gradient=sc["gradient"]), Environment(rail_condition=sc["rail"]),
                 dt=sc["dt"], integrator="rk4", v0=sc.get("v0", 0.0))
    out = []
    every = round(sc["sample"] / sc["dt"])
    for ph in sc["phases"]:
        tr.set_reverser(1); tr.set_throttle(ph.get("throttle", 0.0))
        if ph.get("emergency"):
            tr.emergency_brake(True)
        else:
            tr.set_train_brake(ph.get("brake", 0.0))
        tr.set_dynamic_brake(ph.get("dynamic_brake", 0.0))
        for _ in range(round(ph["duration"] / sc["dt"])):
            tr.step()
            if round(tr.t / sc["dt"]) % every == 0:
                out.append(dict(t=tr.t, s=tr.position, v=tr.velocity, fuel=tr.energy()["fuel_mass"]))
    return out


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["name"] for s in SCENARIOS])
def test_js_port_matches_python(sc, tmp_path):
    from export_lab_data import export
    data = tmp_path / "consist.json"
    data.write_text(json.dumps(export("via-rail.venture-standard-6")))
    scp = tmp_path / "scenario.json"
    scp.write_text(json.dumps(sc))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_scenario.mjs"), str(data), str(scp)],
                                   check=True, capture_output=True, text=True).stdout)
    py = _python_trace(sc)
    assert len(js) == len(py)
    for a, b in zip(js, py):
        assert a["t"] == pytest.approx(b["t"], abs=1e-9)
        assert a["v"] == pytest.approx(b["v"], abs=1e-6)
        assert a["s"] == pytest.approx(b["s"], abs=1e-5)
        assert a["fuel"] == pytest.approx(b["fuel"], rel=1e-7, abs=1e-6)
