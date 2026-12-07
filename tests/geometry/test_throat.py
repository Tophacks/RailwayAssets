# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps item 3: turnout alignments and terminal throat routes for track.js, diverging speed, and the JS
Track/vehiclePose port evaluated through turnouts."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from generators.infrastructure.terminal_layout import terminal_layout, track_alignment
from generators.infrastructure.throat import alignment_from_export, diverging_speed, terminal_throat, turnout_alignments
from geometry.kinematics import vehicle_pose
from geometry.turnouts import TurnoutSpec

REPO = Path(__file__).resolve().parents[2]


def test_exports_are_current():
    f = json.loads((REPO / "assets/track/turnout_alignments.json").read_text())
    assert f == json.loads(json.dumps(turnout_alignments()))
    f = json.loads((REPO / "assets/stations/terminal.generic-union-style/throat.n6.json").read_text())
    assert f == json.loads(json.dumps(terminal_throat(terminal_layout(6))))


@pytest.mark.parametrize("tid", TurnoutSpec.available())
def test_diverging_speed_formula_and_turnout_alignments(tid):
    sp = TurnoutSpec.load(tid)
    v = diverging_speed(sp)
    r = min(s.radius for s in sp.segments)
    assert v["computed_m_s"] == pytest.approx(math.sqrt(9.80665 * 0.076 * r / 1.5))
    assert v["limit_km_h"] == math.floor(v["computed_m_s"] * 3.6) and "ASSUMED" in v["status"]
    t = turnout_alignments()["turnouts"][tid]
    for hand, sign in (("left", 1), ("right", -1)):
        al = alignment_from_export(t[hand]["diverging"])
        end = al.at(al.length)
        assert end.heading == pytest.approx(sign * sp.curve_end_heading, abs=1e-12)
        assert t[hand]["centre_separation_at_frog"] > 0
    l, r_ = (alignment_from_export(t[h]["diverging"]) for h in ("left", "right"))
    for s in np.linspace(0, l.length, 23):                           # right hand is the mirror of left hand
        a, b = l.at(s), r_.at(s)
        assert (a.x, a.y) == pytest.approx((b.x, -b.y), abs=1e-9)


@pytest.mark.parametrize("n,tid", [(6, "up.no8-136lb"), (2, "up.no8-136lb"), (10, "up.no8-136lb"), (6, "up.no15-136-141lb"),
                                   (1, "up.no8-136lb")])
def test_routes_reach_their_platform_track(n, tid):
    lay = terminal_layout(n)
    th = terminal_throat(lay, tid)
    sp = TurnoutSpec.load(tid)
    assert len(th["routes"]) == n
    for r, t in zip(th["routes"], lay["tracks"]):
        al, T = alignment_from_export(r), track_alignment(t)
        off = r["platform_track_chainage_offset"]
        assert r["edges"][-1] == t["id"] and r["length"] == pytest.approx(off + T.length)
        for s in (0.0, 120.0, 300.0, T.length):                       # on the platform track the route IS the track
            a, b = al.at(off + s), T.at(s)
            assert (a.x, a.y, a.heading) == pytest.approx((b.x, b.y, b.heading), abs=1e-9)
        # the diverging tail meets the platform track exactly (position and heading)
        if r["joint_gaps"]:
            s_j, gap, dh = r["joint_gaps"][-1]
            assert s_j == pytest.approx(off) and gap < 1e-6 and abs(dh) < 1e-12
        # other joints: the switch toe offset of the turnout model only (centre line starts at centre_start())
        x0, y0 = sp.centre_start()
        for s_j, gap, dh in r["joint_gaps"][:-1]:
            assert gap < math.hypot(x0, y0) + 1e-9
        # one diverging speed section per reverse switch passed
        n_rev = sum(1 for p in r["switch_positions"].values() if p == "reverse")
        limited = [a for a, v in r["speed_limits"] if v is not None]
        assert len(limited) == n_rev
        for a, v in r["speed_limits"]:
            if v is not None:
                assert v == pytest.approx(th["diverging_speed"]["limit_m_s"])
                nxt = next(b for b, w in r["speed_limits"] if b > a)
                assert nxt - a == pytest.approx(sp.curve_length)


def test_route_elements_equal_the_network_edges():
    th = json.loads((REPO / "assets/stations/terminal.generic-union-style/throat.n6.json").read_text())
    for r in th["routes"]:
        al, off = alignment_from_export(r), 0.0
        for eid in r["edges"]:
            e = alignment_from_export(th["edges"][eid])
            for u in np.linspace(0, e.length, 9)[1:-1]:
                a, b = al.at(off + u), e.at(u)
                assert (a.x, a.y, a.heading, a.curvature) == pytest.approx((b.x, b.y, b.heading, b.curvature), abs=1e-9)
            off += e.length
        assert off == pytest.approx(r["length"])


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_track_and_vehicle_pose_through_turnouts(tmp_path):
    th = json.loads((REPO / "assets/stations/terminal.generic-union-style/throat.n6.json").read_text())
    tj = {"tracks": {r["id"]: dict(name=r["id"], length=r["length"], closed=False, elements=r["elements"]) for r in th["routes"]}}
    (tmp_path / "t.json").write_text(json.dumps(tj))
    q = []
    for r in th["routes"]:
        # dense through the throat (where the switches and the ladder are), coarse on the platform track
        for s in list(np.arange(150.0, r["platform_track_chainage_offset"] + 30.0, 1.7)) + [r["length"] - 50.0]:
            q.append(dict(track=r["id"], s=float(s), tc=19.0))
    (tmp_path / "q.json").write_text(json.dumps(q))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_track.mjs"), str(tmp_path / "t.json"), str(tmp_path / "q.json")],
                                   check=True, capture_output=True, text=True).stdout)
    als = {r["id"]: alignment_from_export(r) for r in th["routes"]}
    for qq, o in zip(q, js):
        al = als[qq["track"]]
        p, vp = al.at(qq["s"]), vehicle_pose(al, qq["s"], qq["tc"], 1.0)
        assert (o["point"]["x"], o["point"]["y"], o["point"]["heading"]) == pytest.approx((p.x, p.y, p.heading), abs=1e-7)
        assert o["point"]["curvature"] == pytest.approx(p.curvature, abs=1e-12)
        assert (o["pose"]["x"], o["pose"]["y"], o["pose"]["yaw"]) == pytest.approx((vp.centre[0], vp.centre[1], vp.yaw), abs=1e-7)
        assert o["pose"]["bogieYaw"] == pytest.approx(list(vp.bogie_yaw_relative), abs=1e-10)
