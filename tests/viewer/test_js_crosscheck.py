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


CURVED = [
    dict(name="oval190_curve_resistance", track="oval190", s0=150.0, gradient=0.0, rail="dry", dt=0.1, sample=2.0, v0=15.0,
         phases=[dict(throttle=0.6, duration=100.0), dict(brake=0.3, duration=40.0)]),
    dict(name="oval600_arema_with_grade", track="oval600", s0=700.0, gradient=0.003, rail="wet", dt=0.1, sample=5.0, v0=25.0,
         curve_model="arema", phases=[dict(throttle=1.0, duration=150.0)]),
    dict(name="oval190_scaled_low_bound", track="oval190", s0=200.0, gradient=0.0, rail="dry", dt=0.1, sample=2.0, v0=10.0,
         curve_scale=0.5, phases=[dict(throttle=1.0, duration=90.0)]),
    dict(name="oval190_no_curve_resistance", track="oval190", s0=200.0, gradient=0.0, rail="dry", dt=0.1, sample=2.0, v0=10.0,
         curve_model="none", phases=[dict(throttle=1.0, duration=90.0)]),
]


def _python_trace(sc):
    c = load_consist("via-rail.venture-standard-6")
    if sc.get("track"):
        from export_tracks import tracks
        al = tracks()[sc["track"]][0]
        # gradient is a vertical-profile property; apply it as the alignment's constant grade (as the JS port does)
        al.grade_fn.v = [sc["gradient"]] * len(al.grade_fn.v)
    else:
        al = Alignment.straight(100000.0, gradient=sc["gradient"])
    tr = TrainL1(c, al, Environment(rail_condition=sc["rail"]), s0=sc.get("s0", 0.0),
                 curve_model=sc.get("curve_model", "rockl"), curve_scale=sc.get("curve_scale", 1.0),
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
                out.append(dict(t=tr.t, s=tr.position, v=tr.velocity, fuel=tr.energy()["fuel_mass"],
                                curve_energy=tr.energy()["curve_resistance"], curve=tr.last.curve))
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


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
@pytest.mark.parametrize("sc", CURVED, ids=[s["name"] for s in CURVED])
def test_js_port_matches_python_on_curved_track(sc, tmp_path):
    """Curve resistance on the viewer's own track data (viewer/data/tracks.json elements), per vehicle."""
    from export_lab_data import export
    from export_tracks import export as export_tracks
    data = tmp_path / "consist.json"
    data.write_text(json.dumps(export("via-rail.venture-standard-6")))
    tj = tmp_path / "tracks.json"
    tj.write_text(json.dumps(export_tracks()))
    scp = tmp_path / "scenario.json"
    scp.write_text(json.dumps(sc))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_scenario.mjs"), str(data), str(scp), str(tj)],
                                   check=True, capture_output=True, text=True).stdout)
    py = _python_trace(sc)
    assert len(js) == len(py)
    assert max(p["curve"] for p in py) > 0 or sc.get("curve_model") == "none"       # the scenario really is in a curve
    for a, b in zip(js, py):
        assert a["t"] == pytest.approx(b["t"], abs=1e-9)
        assert a["v"] == pytest.approx(b["v"], abs=1e-6)
        assert a["s"] == pytest.approx(b["s"], abs=1e-5)
        assert a["fuel"] == pytest.approx(b["fuel"], rel=1e-7, abs=1e-6)
        assert a["curve"] == pytest.approx(b["curve"], rel=1e-9, abs=1e-6)
        assert a["curve_energy"] == pytest.approx(b["curve_energy"], rel=1e-7, abs=1e-3)
