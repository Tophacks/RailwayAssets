# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Corridor data for TransitOps (corridor/transitops.py, corridor/data/transitops/): per-track geometry, routes,
platform faces, station placement and block signals; JS (track.js, train_position.js) against Python."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from corridor import network as N
from corridor import transitops as T
from geometry import train_position as tp
from geometry.clearance import lateral_offset

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "corridor/data/transitops"
GEOM = json.loads((REPO / "corridor_demo/data/geometry.json").read_text())
PLACES = ["BRK", "L0", "SF", "L1", "L2", "FF", "OTT"]
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not available")


def load(cp):
    return json.loads((DATA / f"{cp}.routes.json").read_text())


@pytest.fixture(scope="module")
def cor():
    return N.build()


def test_files_are_current(tmp_path):
    T.export(tmp_path)
    for f in sorted(DATA.glob("*.json")):
        assert json.loads((tmp_path / f.name).read_text()) == json.loads(f.read_text()), f.name


def test_index_lists_every_multi_track_place(cor):
    idx = json.loads((DATA / "index.json").read_text())
    assert sorted(idx["places"]) == sorted(T.multi_track_cps(cor)) == sorted(PLACES)
    assert idx["places"]["OTT"]["tracks"] == 8 and idx["places"]["BRK"]["tracks"] == 3


@pytest.mark.parametrize("cp", PLACES)
def test_edges_match_geometry_json(cp):
    d = load(cp)
    assert d["schema"] == "railwayassets.track-routes/1.0.0"
    gedges = {k: v for k, v in GEOM["edges"].items() if v["cp"] == cp}
    assert set(d["edges"]) == set(gedges)                                   # same network, same edge ids
    for eid, e in d["edges"].items():
        assert e["length"] == pytest.approx(gedges[eid]["length"], abs=0.006)
    pieces = [x["edge"] for t in d["tracks"].values() for x in t["edges"]]
    diags = [k for k, e in d["edges"].items() if e["kind"] == "crossover"]
    assert sorted(pieces + diags) == sorted(d["edges"])                     # every edge is a track piece or a crossover


@pytest.mark.parametrize("cp", PLACES)
def test_tracks_follow_geometry_json_polylines(cp):
    d = load(cp)
    for t in d["tracks"].values():
        al = T.alignment_from_elements(t["elements"], t["id"])
        assert al.length == pytest.approx(t["length"])
        for x in t["edges"]:
            pts = GEOM["edges"][x["edge"]]["pts"]
            for k in range(0, len(pts), 2):                                 # geometry.json points lie on the track
                p = (pts[k], pts[k + 1])
                dd, s = lateral_offset(al, p, x["s0"] + (x["s1"] - x["s0"]) * k / max(1, len(pts) - 2))
                # tolerance: 2 cm plus the track's largest element step (inherited from the fitted line, recorded per track)
                assert abs(dd) < 0.02 + t["max_element_gap_m"] and x["s0"] - 0.05 <= s <= x["s1"] + 0.05


@pytest.mark.parametrize("cp", PLACES)
def test_routes_set_switches_and_reach_the_track(cp, cor):
    d = load(cp)
    net = cor.net
    sec_end = {}
    for r in d["routes"]:
        assert r["to_track"] in d["tracks"]
        # setting switch_positions and tracing from the route's first edge follows exactly its edges, no run-through
        for n, p in r["switch_positions"].items():
            net.switches[n].set(p)
        first = r["edges"][0]
        tr = net.trace(first, r["direction_in_window"], max_length=r["length"] - 1e-6)
        assert tr.edge_ids[:len(r["edges"])] == r["edges"] and not tr.warnings
        al = T.alignment_from_elements(r["elements"], r["id"])
        assert al.length == pytest.approx(r["length"], abs=1e-6)
        assert max(g for _, g, _ in r["joint_gaps"]) < 0.03
        # route starts where the main-line section joins the window
        sec = GEOM["edges"][r["from_section"]]["pts"]
        jx, jy = (sec[-2], sec[-1]) if r["entry"] == "west" else (sec[0], sec[1])
        p0 = al.at(0.0)
        assert math.hypot(p0.x - jx, p0.y - jy) < 0.05
        # track_chainage maps route chainage onto the target track
        tdef = d["tracks"][r["to_track"]]
        tal = T.alignment_from_elements(tdef["elements"], tdef["id"])
        m = r["track_chainage"]
        for s_r in (m["route_s"] + 1.0, 0.5 * (m["route_s"] + r["length"]), r["length"] - 1.0):
            s_t = m["track_s"] + m["direction"] * (s_r - m["route_s"])
            a, b = al.at(s_r), tal.at(s_t)
            assert math.hypot(a.x - b.x, a.y - b.y) < 1e-6
        if r["entry"] == "west":
            assert r["platform_track_chainage_offset"] == pytest.approx(m["route_s"] - m["track_s"])
        # the diverging limit is on the crossover spans only
        assert all(v is None or v == pytest.approx(25 / 3.6) for _, v in r["speed_limits"])
        n_rev = sum(p == "reverse" for p in r["switch_positions"].values())
        assert (n_rev > 0) == any(v for _, v in r["speed_limits"])
        sec_end.setdefault(r["entry"], set()).add(r["edges"][0])
    for side in sec_end.values():
        assert len(side) == 1                                               # one entry edge per side
    n_tracks = len(d["tracks"])
    assert len(d["routes"]) == n_tracks * len(sec_end)


def test_main_routes_go_straight(cor):
    for cp in PLACES:
        d = load(cp)
        appr = cor.cps[cp].approach
        for r in d["routes"]:
            if r["to_track"] == f"{cp}.T{appr}":
                assert all(p == "normal" for p in r["switch_positions"].values()), r["id"]


# --------------------------------------------------------------------------- faces and stations
def test_faces_per_station():
    want = {"OTT": {("S1", 1, "L", 1.22, "standard")} | {(p, t, s, 0.15, "low") for p, t, s in
                                                         [("I1", 2, "R"), ("I1", 3, "L"), ("I2", 3, "R"), ("I2", 4, "L"), ("I3", 4, "R"), ("I3", 5, "L")]},
            "FF": {("P1", 1, "L", 0.127, "low"), ("P2", 1, "R", 0.127, "low"), ("P2", 2, "L", 0.127, "low")},
            "SF": {("P1", 1, "R", 0.127, "low"), ("P2", 2, "L", 0.127, "low")},
            "BRK": {("P1", 1, "R", 0.127, "low"), ("P2", 2, "L", 0.127, "low"), ("P2", 3, "R", 0.127, "low")}}
    for cp, w in want.items():
        fs = load(cp)["faces"]
        assert {(f["platform"], f["track"], f["side"], f["height_above_rail"], f["level"]) for f in fs} == w
        for f in fs:
            assert f["edge_offset"] == pytest.approx(1.76, abs=1e-6)
            assert set(f["evidence"]) >= {"height_above_rail", "edge_offset", "side", "s_range", "level"}
    brk = load("BRK")["faces"]
    assert all(any("GEOMETRY CONFLICT" in n for n in f["notes"]) for f in brk if f["platform"] == "P2")
    for cp in ("L0", "L1", "L2"):
        assert load(cp)["faces"] == []


@pytest.mark.parametrize("cp", ["SF", "FF", "OTT"])
def test_station_placement(cp):
    d = load(cp)
    st, g = d["station"], GEOM["cps"][cp]["station"]
    assert (st["asset"], st["u"], st["v"], st["mirror"]) == (g["asset"], g["u"], g["v"], g["mirror"])
    # the gltf matrix and the Blender rule agree (model point -> world)
    M = st["gltf_matrix"]
    for x, y, z in ((10.0, 3.0, 1.0), (-40.0, -7.5, 0.0)):
        X, Y, Z = x, z, -y                                                   # Blender -> glTF model
        gx = M[0] * X + M[4] * Y + M[8] * Z + M[12]
        gy = M[1] * X + M[5] * Y + M[9] * Z + M[13]
        gz = M[2] * X + M[6] * Y + M[10] * Z + M[14]
        wx, wy = T.model_to_world(st, x, y)
        assert (gx, gy, gz) == pytest.approx((wx, z, -wy), abs=1e-6)
    # at the platform centre every track drawn in the model lies on the exported track
    for k, f in st["fit"]["tracks"].items():
        mid = f["misfit"][len(f["misfit"]) // 2]
        assert abs(mid) < 0.01, (cp, k)
    if cp == "OTT":                                                          # model tracks = rev2 sockets
        m = json.loads((REPO / "assets/stations/via-rail.ottawa-station-generic-rev2/metadata.json").read_text())
        sock = {f"T{s['id'].split('_')[1]}": s["position"][1] for s in m["sockets"] if s["id"].startswith("track_")}
        assert {k: v["model_y"] for k, v in st["fit"]["tracks"].items()} == pytest.approx(sock)
    if cp == "FF":
        assert max(f["max_abs"] for f in st["fit"]["tracks"].values()) < 0.01   # straight window: exact fit


def venture():
    return tp.load_positioning("via-rail.venture-standard-6")


@pytest.mark.parametrize("cp", ["SF", "FF", "OTT", "BRK"])
def test_venture_doors_at_every_face(cp):
    d = load(cp)
    pos = venture()
    for f in d["faces"]:
        t = d["tracks"][f["track_id"]]
        al = T.alignment_from_elements(t["elements"], t["id"])
        faces = [x for x in d["faces"] if x["track"] == f["track"]]
        s_front = tp.s_front_centred_on(pos, f)
        doors = [x for x in tp.door_positions(al, pos, s_front, faces) if x["track_side"] == f["side"]]
        assert doors and all(x["status"] == "at_platform" and x["face"] == f["id"] for x in doors), (cp, f["id"])
        assert all(x["lateral_gap"] > 0.0 for x in doors)                   # closed doors clear of the edge (the faces are curved with the track)


@node
def test_js_tracks_routes_and_doors_match_python(tmp_path):
    pos = venture()
    q_tracks, q_pts, py_pts, q_doors, py_doors = {}, [], [], [], []
    for cp in PLACES:
        d = load(cp)
        defs = list(d["tracks"].values()) + [dict(r, name=r["id"]) for r in d["routes"]]
        for t in defs:
            key = f"{cp}:{t['id']}"
            q_tracks[key] = dict(name=t["id"], length=t["length"], closed=False, elements=t["elements"])
            al = T.alignment_from_elements(t["elements"], t["id"])
            for s in (0.0, 0.37 * t["length"], 0.81 * t["length"], t["length"]):
                q_pts.append(dict(track=key, s=s))
                p = al.at(s)
                py_pts.append((p.x, p.y, p.heading))
        for r in d["routes"]:
            if not r["faces"]:
                continue
            al = T.alignment_from_elements(r["elements"], r["id"])
            s_front = tp.s_front_centred_on(pos, r["faces"][0])
            q_doors.append(dict(track=q_tracks[f"{cp}:{r['id']}"], pos=pos, s_front=s_front, orientation=1, faces=r["faces"]))
            py_doors.append(tp.door_positions(al, pos, s_front, r["faces"]))
    (tmp_path / "tracks.json").write_text(json.dumps(dict(tracks=q_tracks)))
    (tmp_path / "q.json").write_text(json.dumps(q_pts))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_track.mjs"), str(tmp_path / "tracks.json"), str(tmp_path / "q.json")],
                                   check=True, capture_output=True, text=True).stdout)
    for a, b in zip(py_pts, js):
        assert (b["point"]["x"], b["point"]["y"]) == pytest.approx(a[:2], abs=1e-6)
        assert math.remainder(b["point"]["heading"] - a[2], 2 * math.pi) == pytest.approx(0.0, abs=1e-9)
    (tmp_path / "d.json").write_text(json.dumps(q_doors))
    jd = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_train_position.mjs"), str(tmp_path / "d.json")],
                                   check=True, capture_output=True, text=True).stdout)
    assert len(jd) == len(py_doors) == 16      # BRK 3, SF 4, FF 4, OTT 5 routes with faces
    for a, b in zip(py_doors, jd):
        assert [(x["leaf"], x["status"], x["face"]) for x in a] == [(x["leaf"], x["status"], x["face"]) for x in b["doors"]]
        assert [x["s_mid"] for x in b["doors"]] == pytest.approx([x["s_mid"] for x in a], abs=1e-6)
        assert sum(x["status"] == "at_platform" for x in a) > 0


# --------------------------------------------------------------------------- block signals
def test_block_signals(cor):
    b = json.loads((DATA / "block_signals.json").read_text())
    blocks = [c for c in cor.order if cor.cps[c].kind == "block"]
    assert [c for c in blocks] == [f"B{k:02d}" for k in range(1, 33)]
    assert len(b["signals"]) == 2 * len(blocks)
    meta = json.loads((REPO / "assets/track/signal.generic-mast-3/metadata.json").read_text())
    assert b["asset"]["status"] == meta["status"] == "FOUNDER APPROVED"
    assert set(b["asset"]["lamp_materials"].values()) == {"lamp_red", "lamp_yellow", "lamp_green"}
    for s in b["signals"]:
        cp = cor.cps[s["cp"]]
        tx, ty, h = cor.to_world(cp, s["edge_s"], 0.0)
        assert s["track_point"] == pytest.approx([tx, ty])
        dx, dy = s["position"][0] - tx, s["position"][1] - ty
        assert math.hypot(dx, dy) == pytest.approx(3.2)
        fwd = h if s["direction"] > 0 else h + math.pi
        assert math.remainder(s["yaw"] - fwd, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)
        # right of the direction of travel: cross(forward, offset) < 0
        assert math.cos(fwd) * dy - math.sin(fwd) * dx < 0
        assert abs(cp.hold[(1, s["direction"])] - s["edge_s"]) == pytest.approx(2.0)
