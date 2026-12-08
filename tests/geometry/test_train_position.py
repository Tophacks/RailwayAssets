# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Train position system: vehicles and doors on the track and against platform faces (Python, and JS = Python)."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from generators.infrastructure.terminal_layout import alignment_elements, terminal_layout, track_alignment
from generators.infrastructure.throat import alignment_from_export, terminal_throat
from geometry import train_position as tp
from geometry.clearance import curve_alignment

REPO = Path(__file__).resolve().parents[2]
CID = "via-rail.venture-standard-6"


@pytest.fixture(scope="module")
def pos():
    return tp.load_positioning(CID)


@pytest.fixture(scope="module")
def t1():
    lay = terminal_layout(6)
    return lay, track_alignment(lay["tracks"][0]), [f for f in lay["faces"] if f["track"] == 1]


@pytest.mark.parametrize("cid", ["via-rail.venture-standard-6", "via-rail.venture-standard-6-cab-leading"])
def test_data_current_and_same_offsets_as_the_physics(cid):
    pos = tp.load_positioning(cid)
    assert pos == json.loads(json.dumps(tp.build_positioning(cid)))
    lab = json.loads((REPO / f"viewer/data/{cid}.json").read_text())
    for v, w in zip(pos["vehicles"], lab["vehicles"]):
        assert v["centre_offset"] == pytest.approx(w["centre"]) and v["length"] == pytest.approx(w["length"])
        assert v["reversed"] == w["reversed"]
    assert sum(len(v["doors"]["leaves"]) for v in pos["vehicles"] if v["doors"]) == 10      # 4 coaches + cab car, both sides


@pytest.mark.parametrize("orientation", [1, -1])
def test_vehicles_on_straight_track(pos, t1, orientation):
    _, al, _ = t1
    p = tp.place_train(al, pos, 300.0, orientation)
    lo, hi = p["extent"]
    assert hi - lo == pytest.approx(pos["length"]) and (hi if orientation > 0 else lo) == 300.0
    ends = sorted(e for v in p["vehicles"] for e in (v["no1_end_chainage"], v["no2_end_chainage"]))
    assert ends[0] == pytest.approx(lo) and ends[-1] == pytest.approx(hi)
    for v, d in zip(p["vehicles"], pos["vehicles"]):
        assert v["s_centre"] == pytest.approx(300.0 + orientation * d["centre_offset"])
        assert v["x"] == pytest.approx(v["s_centre"]) and v["y"] == pytest.approx(0.0, abs=1e-12)
        assert abs(v["yaw"]) == pytest.approx(math.pi if v["reversed_on_track"] else 0.0, abs=1e-12)
        assert v["reversed_on_track"] == (d["reversed"] != (orientation < 0))
        assert abs(v["no1_end_chainage"] - v["s_centre"]) == pytest.approx(d["length"] / 2)


@pytest.mark.parametrize("orientation", [1, -1])
def test_doors_on_straight_platform(pos, t1, orientation):
    _, al, faces = t1
    s_front = tp.s_front_centred_on(pos, faces[0], orientation)
    doors = tp.door_positions(al, pos, s_front, faces, orientation)
    assert len(doors) == 10 and all(d["status"] == "at_platform" for d in doors)
    for d in doors:
        v = pos["vehicles"][d["vehicle"]]
        lf = next(x for x in v["doors"]["leaves"] if x["node"] == d["leaf"])
        rev = v["reversed"] != (orientation < 0)
        xm = 0.5 * sum(lf["x_range"])
        assert d["s_mid"] == pytest.approx(tp.vehicle_centre(v, s_front, orientation) + (-xm if rev else xm), abs=1e-9)
        assert d["track_side"] == (lf["side"] if not rev else {"L": "R", "R": "L"}[lf["side"]])
        f = next(x for x in faces if x["id"] == d["face"])
        assert d["lateral_gap"] == pytest.approx(f["edge_offset"] - abs(lf["y_surface"]), abs=1e-9)
        assert d["step_height"] == pytest.approx(1.296 - 0.127)
    s = tp.platform_summary(al, pos, s_front, faces[0], orientation)
    assert s["fits"] and s["doors_at_platform"] == 5 and s["overhang_low"] == s["overhang_high"] == 0.0
    lo, hi = s["extent"]
    assert 0.5 * (lo + hi) == pytest.approx(0.5 * (faces[0]["s0"] + faces[0]["s1"]))


def test_door_status_at_the_platform_end(pos, t1):
    _, al, faces = t1
    f = faces[0]
    d0 = tp.door_positions(al, pos, 300.0, [f])
    last = max(d0, key=lambda d: d["s_mid"])                   # the door nearest the high end
    for shift, status in ((f["s1"] - last["s_mid"], "partly_at_platform"), (f["s1"] - last["s_mid"] + 2.0, "no_platform"),
                          (f["s1"] - last["s_range"][1] - 0.01, "at_platform")):
        d = tp.door_positions(al, pos, 300.0 + shift, [f])
        assert next(x for x in d if x["leaf"] == last["leaf"] and x["vehicle"] == last["vehicle"])["status"] == status
    s = tp.platform_summary(al, pos, f["s1"] + 10.0, f)
    assert not s["fits"] and s["overhang_high"] == pytest.approx(10.0)


def test_stopping_rules(pos, t1):
    _, al, faces = t1
    for o in (1, -1):
        s = tp.s_front_for_leading_end(pos, 430.0, 1, o)
        assert tp.train_extent(pos, s, o)[1] == pytest.approx(430.0)
        s = tp.s_front_for_leading_end(pos, 150.0, -1, o)
        assert tp.train_extent(pos, s, o)[0] == pytest.approx(150.0)
    al_c = curve_alignment(300.0, arc_length=500.0, tangent=160.0, left=True)
    for al_, target in ((al, 250.0), (al_c, 400.0)):
        for o in (1, -1):
            s = tp.s_front_for_door(al_, pos, 3, "VCOACH_door_L_1", target, o)
            d = next(x for x in tp.door_positions(al_, pos, s, [], o) if x["vehicle"] == 3 and x["leaf"] == "VCOACH_door_L_1")
            assert d["s_mid"] == pytest.approx(target, abs=1e-8)


def test_route_through_throat_equals_platform_track(pos):
    lay = terminal_layout(6)
    th = terminal_throat(lay)
    r = th["routes"][2]
    al_r, al_t = alignment_from_export(r), track_alignment(lay["tracks"][2])
    fr, ft = tp.faces_on_route(r, lay), [f for f in lay["faces"] if f["track"] == 3]
    s_t = tp.s_front_centred_on(pos, ft[0])
    a = tp.door_positions(al_r, pos, s_t + r["platform_track_chainage_offset"], fr)
    b = tp.door_positions(al_t, pos, s_t, ft)
    for x, y in zip(a, b):
        assert (x["status"], x["face"], x["track_side"]) == (y["status"], y["face"], y["track_side"])
        assert x["s_mid"] - r["platform_track_chainage_offset"] == pytest.approx(y["s_mid"], abs=1e-9)
        assert x["lateral_gap"] == pytest.approx(y["lateral_gap"], abs=1e-9)
    # still in the throat: the train is on the ladder, no door at a platform
    assert all(d["status"] == "no_platform" for d in tp.door_positions(al_r, pos, 300.0, fr))


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_matches_python(pos, tmp_path):
    lay = terminal_layout(6)
    th = terminal_throat(lay)
    curved = curve_alignment(300.0, arc_length=500.0, tangent=160.0, left=True)
    face_c = [dict(id="C", side="L", s0=200.0, s1=520.0, edge_offset=1.632, height_above_rail=0.127),
              dict(id="D", side="R", s0=200.0, s1=420.0, edge_offset=1.753, height_above_rail=0.61)]
    cases = [(curved, face_c, s) for s in (300.0, 420.0, 520.0)]
    al1, f1 = track_alignment(lay["tracks"][0]), [f for f in lay["faces"] if f["track"] == 1]
    last = max(tp.door_positions(al1, pos, 300.0, f1), key=lambda d: d["s_mid"])
    cases.append((al1, f1, 300.0 + f1[0]["s1"] - last["s_mid"]))       # a door straddling the platform end
    r = th["routes"][4]
    cases += [(alignment_from_export(r), tp.faces_on_route(r, lay), s) for s in (500.0, 700.0, 900.0)]
    q, py = [], []
    for al, faces, s in cases:
        td = dict(name="t", length=al.length, closed=False, elements=alignment_elements(al))
        for o in (1, -1):
            q.append(dict(track=td, pos=pos, s_front=s, orientation=o, faces=faces, door=[4, "VCOACH_door_R_1", s - 40.0]))
            py.append(dict(place=tp.place_train(al, pos, s, o), doors=tp.door_positions(al, pos, s, faces, o),
                           summary=[tp.platform_summary(al, pos, s, f, o) for f in faces],
                           lead=tp.s_front_for_leading_end(pos, 400, 1, o), centred=tp.s_front_centred_on(pos, faces[0], o),
                           door=tp.s_front_for_door(al, pos, 4, "VCOACH_door_R_1", s - 40.0, o)))
    (tmp_path / "q.json").write_text(json.dumps(q))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_train_position.mjs"), str(tmp_path / "q.json")],
                                   check=True, capture_output=True, text=True).stdout)
    statuses = set()
    for a, b in zip(js, py):
        for va, vb in zip(a["place"]["vehicles"], b["place"]["vehicles"]):
            for k in ("s_centre", "x", "y", "yaw", "no1_end_chainage"):
                assert va[k] == pytest.approx(vb[k], abs=1e-7), k
        assert len(a["doors"]) == len(b["doors"])
        for da, db in zip(a["doors"], b["doors"]):
            assert (da["leaf"], da["track_side"], da["face"], da["status"]) == (db["leaf"], db["track_side"], db["face"], db["status"])
            assert da["s_mid"] == pytest.approx(db["s_mid"], abs=1e-6)
            if db["lateral_gap"] is not None:
                assert da["lateral_gap"] == pytest.approx(db["lateral_gap"], abs=1e-6)
            statuses.add(db["status"])
        for sa, sb in zip(a["summary"], b["summary"]):
            assert {k: sa[k] for k in sb if k != "extent"} == pytest.approx({k: sb[k] for k in sb if k != "extent"})
        assert (a["lead"], a["centred"]) == pytest.approx((b["lead"], b["centred"]))
        assert a["door"] == pytest.approx(b["door"], abs=1e-6)
    assert statuses == {"at_platform", "partly_at_platform", "no_platform"}           # every case was exercised


def test_example_stops_report_is_current():
    import importlib.util
    spec = importlib.util.spec_from_file_location("etp", REPO / "scripts/export_train_positioning.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    f = json.loads((REPO / "assets/stations/terminal.generic-union-style/stops.n6.json").read_text())
    assert f == json.loads(json.dumps(m.stops_report()))
