# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""BiLevel doors variant (contract v1.1.0): doorway and panel nodes, contract vs spec, JS animation = Python."""
import json
import shutil
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
AID = "go-transit.bilevel-coach"


def gltf(path):
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n])


@pytest.fixture(scope="module")
def meta():
    return json.loads((REPO / f"assets/vehicles/{AID}/metadata.json").read_text())


@pytest.fixture(scope="module")
def spec():
    return json.loads((REPO / f"specifications/vehicles/{AID}.json").read_text())


@pytest.mark.parametrize("lod", [0, 1, 2])
def test_nodes_and_hierarchy(meta, lod):
    g = gltf(REPO / f"exports/glb/{AID}.doors.lod{lod}.glb")
    nodes = {n["name"]: n for n in g["nodes"]}
    for lf in meta["doors"]["leaves"]:
        d = nodes[lf["node"]]
        assert d["translation"] == pytest.approx(lf["rest_translation_gltf"], abs=1e-3)
        kids = {g["nodes"][i]["name"] for i in d.get("children", [])}
        assert kids == {p["node"] for p in lf["panels"]}
        for p in lf["panels"]:
            assert nodes[p["node"]]["translation"] == pytest.approx(p["rest_translation_gltf"], abs=1e-3)
            assert "mesh" in nodes[p["node"]]
    base = {n["name"] for n in gltf(REPO / f"exports/glb/{AID}.lod{lod}.glb")["nodes"]}
    assert base <= set(nodes)                                    # every node of the base model is still there


def test_contract_against_spec(meta, spec):
    d, dg = meta["doors"], spec["doors"]
    assert d["contract_version"] == "1.1.0"
    assert len(d["leaves"]) == 2 * dg["passenger_doors_per_side"]["value"]
    assert d["sill_height_above_rail"] == dg["sill_height"]["value"] == spec["geometry"]["floor_height"]["value"]
    assert d["clear_width"] == pytest.approx(min(lf["clear_width"] for lf in d["leaves"]), abs=0.005)
    for lf in d["leaves"]:
        s = 1 if lf["side"] == "L" else -1
        assert np.sign(lf["rest_translation_blender"][1]) == s
        a, b = lf["panels"]
        assert a["width"] + b["width"] == pytest.approx(lf["clear_width"], abs=1e-3)
        # fully open: each panel has slid its own width away from the centre and stands out by the plug travel
        assert a["open_delta_blender"] == pytest.approx([-a["width"], s * 0.05, 0.0], abs=1e-4)
        assert b["open_delta_blender"] == pytest.approx([b["width"], s * 0.05, 0.0], abs=1e-4)
        assert a["plug_delta_blender"] == pytest.approx([0.0, s * 0.05, 0.0], abs=1e-4)
        assert lf["x_range"][0] < lf["x_range"][1] and lf["z_range"] == [0.62, 2.78]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_animation_of_panels(meta, tmp_path):
    pytest.importorskip("bpy")  # bmesh for the generator import; skip without Blender
    from generators.vehicles import bilevel
    d = meta["doors"]
    ps = [0.0, 0.1, 0.2, 0.5, 1.0]
    (tmp_path / "d.json").write_text(json.dumps(d))
    code = ("import { readFileSync } from 'node:fs'; import { doorTranslation, animatedNodes } from '%s';"
            "const d = JSON.parse(readFileSync(process.argv[2], 'utf8'));"
            "process.stdout.write(JSON.stringify(animatedNodes(d).map(n => [n.node, [%s].map(p => doorTranslation(d, n, p))])));"
            % ((REPO / "viewer/js/doors.js").as_uri(), ",".join(map(str, ps))))
    (tmp_path / "r.mjs").write_text(code)
    js = dict(json.loads(subprocess.run(["node", str(tmp_path / "r.mjs"), str(tmp_path / "d.json")], check=True,
                                        capture_output=True, text=True).stdout))
    assert len(js) == 2 * len(d["leaves"])                         # panels, not doorways, are animated
    spec = json.loads((REPO / f"specifications/vehicles/{AID}.json").read_text())
    for o in bilevel.door_openings(spec):
        lf = next(x for x in d["leaves"] if x["node"] == o["id"])
        for pn, pm in zip(o["panels"], lf["panels"]):
            for p, t in zip(ps, js[pn["id"]]):
                dx, dy, dz = bilevel.panel_open_offset(p, o["sign"], pn["dir"], pn["x1"] - pn["x0"], 0.05, 0.2)
                r = pm["rest_translation_blender"]
                assert t == pytest.approx([r[0] + dx, r[2] + dz, -(r[1] + dy)], abs=2e-4)
