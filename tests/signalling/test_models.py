# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Structure checks on the committed turnout and signal GLBs and their metadata (no Blender needed)."""
import json
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GLB = ROOT / "exports" / "glb" / "track"
ASSETS = ROOT / "assets" / "track"
IDS = sorted(p.name for p in ASSETS.iterdir() if p.is_dir())


def gltf_json(path):
    b = path.read_bytes()
    magic, ver, _ = struct.unpack("<4sII", b[:12])
    assert magic == b"glTF" and ver == 2
    n, kind = struct.unpack("<I4s", b[12:20])
    assert kind == b"JSON"
    return json.loads(b[20:20 + n])


def tri_count(g):
    t = 0
    for m in g["meshes"]:
        for p in m["primitives"]:
            t += g["accessors"][p["indices"]]["count"] // 3
    return t


def test_assets_present():
    assert len(IDS) == 5 and sum(i.startswith("track.turnout") for i in IDS) == 3


@pytest.mark.parametrize("aid", IDS)
def test_lods_valid_and_decreasing(aid):
    counts = []
    for lod in range(3):
        g = gltf_json(GLB / f"{aid}.lod{lod}.glb")
        assert g["asset"]["version"] == "2.0" and g["meshes"]
        counts.append(tri_count(g))
    assert counts[0] > counts[1] > counts[2] > 0


@pytest.mark.parametrize("aid", IDS)
def test_metadata_honest_status(aid):
    md = json.loads((ASSETS / aid / "metadata.json").read_text())
    # only the founder sets FOUNDER APPROVED: allowed only with a digest-bound approval.json (tests/assets/test_approvals.py)
    if (ASSETS / aid / "approval.json").exists():
        assert md["status"] == "FOUNDER APPROVED"
    else:
        assert md["status"] in ("AWAITING VISUAL REVIEW", "GENERATED")
    assert md["branding"] and md["known_limitations"]
    assert [l["triangles"] for l in md["lods"]] == sorted((l["triangles"] for l in md["lods"]), reverse=True)
    for l in md["lods"]:
        assert (ROOT / l["file"]).exists()


@pytest.mark.parametrize("aid", [i for i in IDS if i.startswith("track.turnout")])
def test_turnout_footprint_and_gauge(aid):
    md = json.loads((ASSETS / aid / "metadata.json").read_text())
    assert md["track_gauge"] == pytest.approx(1.435)
    lo = md["lods"][0]
    # the model must extend past the frog and be wider than a plain track bed on the diverging side
    assert lo["bbox_max"][0] - lo["bbox_min"][0] > 30
    assert lo["bbox_max"][1] > 2.5 and lo["bbox_min"][2] < -0.5
    assert all(c["passed"] for c in md["dimension_checks"] if "passed" in c)
