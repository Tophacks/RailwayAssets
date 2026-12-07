# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps item 2: standalone platform GLBs, the N-track terminal layout (data + GLB) and the
vehicle-door-to-platform positioning convention (Python vs viewer/js/platform.js)."""
import json
import math
import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest

from generators.infrastructure import terminal_layout as tl
from geometry.clearance import curve_alignment
from railwayassets.glb import content_digest

REPO = Path(__file__).resolve().parents[2]
VARIANTS = {"metrolinx-127": (0.127, 1.632), "level-610": (0.61, 1.753)}


def gltf(path):
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n])


def node_bounds(g, name):
    """World AABB in the Blender frame (x, y, z) of a node (translation only, as exported here)."""
    nd = next(n for n in g["nodes"] if n.get("name") == name)
    assert "rotation" not in nd and "scale" not in nd
    t = np.array(nd.get("translation", [0, 0, 0]))
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for p in g["meshes"][nd["mesh"]]["primitives"]:
        a = g["accessors"][p["attributes"]["POSITION"]]
        lo, hi = np.minimum(lo, np.array(a["min"]) + t), np.maximum(hi, np.array(a["max"]) + t)
    # glTF (x, z, -y) -> Blender (x, y, z)
    return np.array([lo[0], -hi[2], lo[1]]), np.array([hi[0], -lo[2], hi[1]])


# ----------------------------------------------------------------------------- standalone platform
@pytest.mark.parametrize("variant", VARIANTS)
def test_platform_asset_dimensions(variant):
    h, e = VARIANTS[variant]
    d = json.loads((REPO / f"assets/stations/platform.generic-side/{variant}.json").read_text())
    assert (d["height_above_rail"], d["edge_offset"], d["width"], d["length"]) == (h, e, 4.9, 315.0)
    path = REPO / d["glb"]["file"]
    assert content_digest(path.read_bytes()) == d["glb"]["content_digest"]
    g = gltf(path)
    assert {"platform_body", "platform_tactile_strip", "platform_canopy"} <= {n["name"] for n in g["nodes"]}
    lo, hi = node_bounds(g, "platform_body")
    assert lo == pytest.approx([0.0, e, -0.75], abs=1e-4) and hi == pytest.approx([315.0, e + 4.9, h], abs=1e-4)
    lo, hi = node_bounds(g, "platform_tactile_strip")
    assert lo[1] == pytest.approx(e, abs=1e-4) and hi[1] == pytest.approx(e + 0.61, abs=1e-4)
    assert hi[2] == pytest.approx(h + 0.004, abs=1e-4)
    lo, hi = node_bounds(g, "platform_canopy")
    assert lo[2] == pytest.approx(h, abs=1e-4)                       # columns stand on the deck
    # columns on the line 2.44 m behind the edge; the roof overhangs 0.4 m in front of it (station_kit.canopy)
    assert lo[1] == pytest.approx(e + 2.44 - 0.4, abs=1e-4) == pytest.approx(d["canopy"]["roof_front_offset"], abs=1e-4)
    roof_underside = d["canopy"]["roof_centre_z"] - 0.09
    assert roof_underside == pytest.approx(h + 3.483, abs=1e-6) and hi[2] == pytest.approx(h + 3.483 + 0.18, abs=1e-4)


# ----------------------------------------------------------------------------- terminal layout data
@pytest.mark.parametrize("n", [1, 2, 6, 14])
def test_terminal_layout_structure(n):
    d = tl.terminal_layout(n)
    assert d["schema"] == "railwayassets.terminal-layout/1.0.0" and len(d["tracks"]) == n
    faces = {f["id"]: f for f in d["faces"]}
    for t in range(1, n + 1):
        assert {f"T{t}L", f"T{t}R"} <= set(faces)                    # every track has a face on both sides
    ys = [t["y"] for t in d["tracks"]]
    for i in range(1, n):
        a, b = faces[f"T{i}R"], faces[f"T{i + 1}L"]
        # track spacing = island width + both edge offsets, so the island deck is exactly the spec width
        assert ys[i - 1] - ys[i] == pytest.approx(7.8 + a["edge_offset"] + b["edge_offset"], abs=1e-12)
    for f in d["faces"]:
        assert f["edge_lateral"] == pytest.approx(tl.SIDE[f["side"]] * f["edge_offset"])
        assert (f["height_above_rail"], f["edge_offset"], f["evidence"]["edge_offset"]) == (0.127, 1.632, "sourced")
        assert f["s1"] - f["s0"] == 315.0
        assert all(f["s0"] <= b["s0"] < b["s1"] <= f["s1"] for b in f["berths"])


def test_exported_layout_matches_generator():
    f = json.loads((REPO / "assets/stations/terminal.generic-union-style/layout.n6.json").read_text())
    d = tl.terminal_layout(6)
    assert f["tracks"] == json.loads(json.dumps(d["tracks"])) and f["faces"] == json.loads(json.dumps(d["faces"]))
    g = gltf(REPO / f["glb"]["file"])
    assert content_digest((REPO / f["glb"]["file"]).read_bytes()) == f["glb"]["content_digest"]
    names = {n["name"] for n in g["nodes"]}
    for face in f["faces"]:
        assert {f"platform_{face['id']}", f"tactile_{face['id']}"} <= names
        lo, hi = node_bounds(g, f"platform_{face['id']}")
        y_t = f["tracks"][face["track"] - 1]["y"]
        edge = y_t + face["edge_lateral"]
        inner = lo[1] if face["side"] == "L" else hi[1]               # the deck side nearest the track
        assert inner == pytest.approx(edge, abs=1e-4) and hi[2] == pytest.approx(face["height_above_rail"], abs=1e-4)
        assert (lo[0], hi[0]) == pytest.approx((face["s0"], face["s1"]), abs=1e-4)
    for p in f["platforms"]:
        assert p["canopy"]["node"] in names


# ----------------------------------------------------------------------------- positioning convention
def cab_leaf():
    m = json.loads((REPO / "assets/vehicles/via-rail.siemens-venture-cab-car/metadata.json").read_text())
    spec = json.loads((REPO / "specifications/vehicles/via-rail.siemens-venture-cab-car.json").read_text())
    return m["doors"], spec["geometry"]["truck_centres"]["value"]


def test_door_position_on_straight_platform_is_exact():
    doors, tc = cab_leaf()
    d = tl.terminal_layout(2)
    al = tl.track_alignment(d["tracks"][0])
    face = next(f for f in d["faces"] if f["id"] == "T1R")
    for lf in doors["leaves"]:
        for rev in (False, True):
            r = tl.door_at_platform(al, face, 250.0, rev, tc, lf, doors["sill_height_above_rail"])
            xm = 0.5 * sum(lf["x_range"])
            assert r["s_mid"] == pytest.approx(250.0 + (-xm if rev else xm), abs=1e-9)
            vehicle_left = lf["side"] == "L"
            assert r["track_side"] == ("L" if vehicle_left != rev else "R")
            assert r["faces_platform"] == (r["track_side"] == "R")
            assert r["lateral_gap"] == pytest.approx(1.632 - abs(lf["rest_translation_blender"][1]), abs=1e-9)
            assert r["step_height"] == pytest.approx(1.296 - 0.127)
            assert r["within_platform"]
    r = tl.door_at_platform(al, face, 110.0, False, tc, doors["leaves"][0], 1.296)
    assert not r["within_platform"]                                     # platform starts at s = 120


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_door_position_matches_python(tmp_path):
    doors, tc = cab_leaf()
    curved = curve_alignment(300.0, arc_length=400.0, tangent=160.0, left=True)
    tracks = [(curved, "curve"), (tl.track_alignment(tl.terminal_layout(1)["tracks"][0]), "straight")]
    face = dict(side="L", s0=100.0, s1=600.0, edge_offset=1.632, height_above_rail=0.127)
    q, py = [], []
    for al, _ in tracks:
        td = dict(name="t", length=al.length, closed=False, elements=tl.alignment_elements(al))
        for s in (150.0, 260.0, 330.0, 420.0):
            for rev in (False, True):
                for lf in doors["leaves"]:
                    q.append(dict(track=td, face=face, s=s, reversed=rev, tc=tc, leaf=lf, sill=1.296))
                    py.append(tl.door_at_platform(al, face, s, rev, tc, lf, 1.296))
    (tmp_path / "q.json").write_text(json.dumps(q))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_platform.mjs"), str(tmp_path / "q.json")],
                                   check=True, capture_output=True, text=True).stdout)
    for a, b in zip(py, js):
        assert b["s_mid"] == pytest.approx(a["s_mid"], abs=1e-6)
        assert b["s_range"] == pytest.approx(a["s_range"], abs=1e-6)
        assert b["lateral_gap"] == pytest.approx(a["lateral_gap"], abs=1e-6)
        assert (b["track_side"], b["faces_platform"], b["within_platform"]) == (a["track_side"], a["faces_platform"], a["within_platform"])


def test_door_gap_on_curve_matches_chord_geometry():
    """Door at the body centre (x = 0) on a radius R: pivots tc apart in chainage, so the chord midpoint sits
    R (1 - cos(tc / 2R)) inside the arc and a left-side door is that much closer to a left (inside) platform."""
    doors, tc = cab_leaf()
    R = 300.0
    al = curve_alignment(R, arc_length=400.0, tangent=160.0, left=True)
    lf = dict(next(x for x in doors["leaves"] if x["side"] == "L"), x_range=[-0.432, 0.432])   # synthetic leaf at the body centre
    y = abs(lf["rest_translation_blender"][1])
    face = dict(side="L", s0=0.0, s1=al.length, edge_offset=1.632, height_above_rail=0.127)
    r = tl.door_at_platform(al, face, 360.0, False, tc, lf, 1.296)
    throw = R * (1 - math.cos(tc / (2 * R)))
    assert r["lateral_gap"] == pytest.approx(1.632 - (throw + y), abs=1e-6)
