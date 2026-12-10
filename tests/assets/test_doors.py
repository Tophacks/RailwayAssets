# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Venture doors variant: stable node names, leaf geometry against the spec, the 0..1 contract (Python vs JS)."""
import json
import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
CARS = {"via-rail.siemens-venture-coach": "VCOACH", "via-rail.siemens-venture-cab-car": "VCAB"}


def gltf(path):
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n])


def meta(aid):
    return json.loads((REPO / f"assets/vehicles/{aid}/metadata.json").read_text())


@pytest.mark.parametrize("aid", CARS)
@pytest.mark.parametrize("lod", [0, 1, 2])
def test_door_nodes_present_with_stable_names(aid, lod):
    g = gltf(REPO / f"exports/glb/{aid}.doors.lod{lod}.glb")
    names = {n.get("name"): n for n in g["nodes"]}
    P = CARS[aid]
    for side in "LR":
        nd = names[f"{P}_door_{side}_1"]
        assert "mesh" in nd and nd.get("rotation") is None
        lf = next(l for l in meta(aid)["doors"]["leaves"] if l["node"] == f"{P}_door_{side}_1")
        assert nd["translation"] == pytest.approx(lf["rest_translation_gltf"], abs=1e-3)
    # every node name of the approved export still exists in the variant (same hierarchy plus door nodes)
    base = {n.get("name") for n in gltf(REPO / f"exports/glb/{aid}.lod{lod}.glb")["nodes"]}
    assert base <= set(names)


@pytest.mark.parametrize("aid", CARS)
def test_door_metadata_matches_spec(aid):
    m, spec = meta(aid), json.loads((REPO / f"specifications/vehicles/{aid}.json").read_text())
    d, sd = m["doors"], spec["doors"]
    assert d["contract_version"] == "1.0.0" and d["passenger_door_sides"] == ["L", "R"]
    assert d["clear_width"] == sd["clear_width"]["value"] == spec["geometry"]["side_door_width"]["value"]
    assert d["sill_height_above_rail"] == spec["geometry"]["floor_height"]["value"]
    for lf in d["leaves"]:
        assert lf["x_range"][1] - lf["x_range"][0] == pytest.approx(sd["clear_width"]["value"], abs=1e-4)
        s = 1 if lf["side"] == "L" else -1
        # fully open: slid by the clear width along +X, out by the plug travel on its own side (glTF z = -y)
        assert lf["open_delta_gltf"] == pytest.approx([sd["slide_travel"]["value"], 0.0, -s * sd["plug_out_travel"]["value"]], abs=1e-6)
        assert lf["plug_delta_gltf"] == pytest.approx([0.0, 0.0, -s * sd["plug_out_travel"]["value"]], abs=1e-6)
        assert np.sign(lf["rest_translation_gltf"][2]) == -s
    comp = {c["id"] for c in m["components"] if c["kind"] == "door_leaf"}
    assert comp == {lf["node"] for lf in d["leaves"]}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
@pytest.mark.parametrize("aid", CARS)
def test_js_door_contract_matches_python(aid):
    import sys
    sys.path.insert(0, str(REPO))
    pytest.importorskip("bpy")  # makes bmesh importable for the generator module; skip without Blender
    from generators.vehicles.venture import door_open_offset
    m = meta(aid)
    d = m["doors"]
    spec = json.loads((REPO / f"specifications/vehicles/{aid}.json").read_text())["doors"]
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_doors.mjs"), str(REPO / f"assets/vehicles/{aid}/metadata.json")],
                                   check=True, capture_output=True, text=True).stdout)
    for lf, traj in zip(d["leaves"], js["leaves"]):
        s = 1 if lf["side"] == "L" else -1
        for p, t in zip(js["ps"], traj):
            dx, dy, dz = door_open_offset(p, s, spec["slide_travel"]["value"], spec["plug_out_travel"]["value"], spec["plug_phase_fraction"]["value"])
            r = lf["rest_translation_gltf"]
            assert t == pytest.approx([r[0] + dx, r[1] + dz, r[2] - dy], abs=1e-9)
    assert js["t_open"] == pytest.approx(d["nominal_open_time_s"], abs=0.11)
    assert js["t_close"] == pytest.approx(d["nominal_close_time_s"], abs=0.11)
