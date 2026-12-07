# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps item 5/6: browser physics with a chainage-dependent gradient (per vehicle), curvature, speed limits and
per-vehicle payload, and the cab-car-leading consist, against Python TrainL1."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from generators.infrastructure.terminal_layout import alignment_elements  # noqa: E402
from railwayassets.geometry.alignment import AlignmentBuilder  # noqa: E402
from railwayassets.physics import Environment, TrainL1  # noqa: E402
from railwayassets.registry import load_consist  # noqa: E402

NODE = shutil.which("node") is None


def hilly():
    """Grade steps, a vertical curve and a reverse grade, an R 400 curve with transitions, and speed limits."""
    b = (AlignmentBuilder("hilly").straight(1500.0).clothoid(80.0, to_radius=400.0, left=True).arc(300.0)
         .clothoid(80.0, to_radius=math.inf).straight(8000.0))
    b.grade(0.0, 0.0).grade(400.0, 0.0).grade(400.0, 0.012).vertical_curve(1600.0, 0.012, -0.006, 300.0).grade(3200.0, -0.006)
    b.grade(3200.0, 0.0)
    b.speed_limit(0.0, 33.3).speed_limit(1200.0, 22.2).speed_limit(2300.0, math.inf).speed_limit(5000.0, 27.8)
    return b.build()


SCEN = [
    dict(name="profile_payload_forward", consist="via-rail.venture-standard-6", reverser=1, s0=200.0, v0=5.0,
         payload=[0.0, 6000.0, 7500.0, 7500.0, 9000.0, 4000.0], rail="dry", dt=0.1, sample=2.0,
         phases=[dict(throttle=1.0, duration=180.0), dict(brake=0.5, duration=60.0), dict(throttle=0.7, duration=60.0)]),
    dict(name="profile_no_payload_curve_resistance", consist="via-rail.venture-standard-6", reverser=1, s0=900.0, v0=15.0,
         payload=None, rail="wet", dt=0.1, sample=2.0, phases=[dict(throttle=0.8, duration=150.0)]),
    dict(name="cab_car_leading_reverse", consist="via-rail.venture-standard-6-cab-leading", reverser=-1, s0=3500.0, v0=0.0,
         payload=[0.0, 5000.0, 5000.0, 5000.0, 5000.0, 3000.0], rail="dry", dt=0.1, sample=2.0,
         phases=[dict(throttle=1.0, duration=150.0), dict(brake=0.8, duration=80.0)]),
]


def python_trace(sc, al):
    c = load_consist(sc["consist"])
    for v, p in zip(c.vehicles, sc["payload"] or [0.0] * c.n):
        v.payload = p
    tr = TrainL1(c, al, Environment(rail_condition=sc["rail"]), s0=sc["s0"], dt=sc["dt"], integrator="rk4", v0=sc["v0"])
    out, every = [], round(sc["sample"] / sc["dt"])
    for ph in sc["phases"]:
        tr.set_reverser(sc["reverser"]); tr.set_throttle(ph.get("throttle", 0.0)); tr.set_train_brake(ph.get("brake", 0.0))
        for _ in range(round(ph["duration"] / sc["dt"])):
            tr.step()
            if round(tr.t / sc["dt"]) % every == 0:
                lim = al.speed_limit(tr.position)
                out.append(dict(t=tr.t, s=tr.position, v=tr.velocity, fuel=tr.energy()["fuel_mass"], gravity=tr.last.gravity,
                                curve=tr.last.curve, speed_limit=None if math.isinf(lim) else lim))
    return out


@pytest.mark.skipif(NODE, reason="node not available")
@pytest.mark.parametrize("sc", SCEN, ids=[s["name"] for s in SCEN])
def test_js_matches_python_with_profiles_payload_and_direction(sc, tmp_path):
    from export_lab_data import export
    al = hilly()
    (tmp_path / "c.json").write_text(json.dumps(export(sc["consist"])))
    tj = {"tracks": {"hilly": dict(name="hilly", length=al.length, closed=False, elements=alignment_elements(al))}}
    (tmp_path / "t.json").write_text(json.dumps(tj))
    js_sc = dict(sc, track="hilly", grade_profile=[[a, b] for a, b in zip(al.grade_fn.s, al.grade_fn.v)],
                 speed_limits=[[a, None if math.isinf(b) else b] for a, b in al.speed_limits])
    (tmp_path / "s.json").write_text(json.dumps(js_sc))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_scenario.mjs"), str(tmp_path / "c.json"),
                                    str(tmp_path / "s.json"), str(tmp_path / "t.json")], check=True, capture_output=True, text=True).stdout)
    py = python_trace(sc, al)
    assert len(js) == len(py)
    assert len({round(p["gravity"]) for p in py}) > 5                      # the grade really varies along the run
    if sc["reverser"] > 0:
        assert max(p["curve"] for p in py) > 0                               # and the run passes the R 400 curve
    if sc["reverser"] < 0:
        assert py[-1]["s"] < sc["s0"] - 500.0                               # moved cab car first, towards decreasing s
    for a, b in zip(js, py):
        assert a["t"] == pytest.approx(b["t"], abs=1e-9)
        assert a["v"] == pytest.approx(b["v"], abs=1e-6)
        assert a["s"] == pytest.approx(b["s"], abs=1e-5)
        assert a["fuel"] == pytest.approx(b["fuel"], rel=1e-7, abs=1e-6)
        assert a["gravity"] == pytest.approx(b["gravity"], rel=1e-9, abs=1e-6)
        assert a["curve"] == pytest.approx(b["curve"], rel=1e-9, abs=1e-6)
        assert a["speed_limit"] == b["speed_limit"]


def test_payload_changes_exported_parameters_as_python():
    """withPayload (JS) and Consist (Python) give the same per-vehicle parameters; checked through the export."""
    from export_lab_data import export
    if NODE:
        pytest.skip("node not available")
    base = export("via-rail.venture-standard-6")
    pay = [0.0, 6000.0, 7500.0, 7500.0, 9000.0, 4000.0]
    c = load_consist("via-rail.venture-standard-6")
    for v, p in zip(c.vehicles, pay):
        v.payload = p
    import export_lab_data as eld
    orig = eld.load_consist
    eld.load_consist = lambda cid: c
    try:
        ref = export("via-rail.venture-standard-6")
    finally:
        eld.load_consist = orig
    script = (REPO / "viewer/tools/run_payload.mjs")
    out = json.loads(subprocess.run(["node", str(script), json.dumps(base), json.dumps(pay)], check=True, capture_output=True, text=True).stdout)
    for a, b in zip(out["vehicles"], ref["vehicles"]):
        for k in ("mass", "meq", "davis_a", "davis_b", "braked_N", "emergency_force", "holding_force", "payload"):
            assert a[k] == pytest.approx(b[k], rel=1e-12), k
    for a, b in zip(out["units"], ref["units"]):
        assert a["driven_N"] == pytest.approx(b["driven_N"], rel=1e-12)
    assert out["mass"] == pytest.approx(ref["mass"], rel=1e-12)
