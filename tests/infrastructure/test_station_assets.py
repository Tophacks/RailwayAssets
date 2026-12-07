# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Built station assets: GLB exports, metadata, status/approval rule, vehicle exports untouched."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from railwayassets.glb import content_digest, read_glb_bytes

REPO = Path(__file__).resolve().parents[2]
SID = "gta.brampton"
META = REPO / "assets" / "stations" / SID / "metadata.json"
SPEC = json.loads((REPO / "specifications" / "stations" / f"{SID}.json").read_text())


@pytest.fixture(scope="module")
def meta():
    if not META.exists():
        pytest.skip("station not built (scripts/build_station.py)")
    return json.loads(META.read_text())


def test_metadata_schema_checks_and_status_rule(meta):
    from railwayassets.registry import schema_validator
    assert not [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
    assert all(c["passed"] for c in meta["dimension_checks"]), meta["dimension_checks"]
    appr = META.parent / "approval.json"
    if meta["validation"]["visual"] == "FOUNDER APPROVED":
        digests = {str(l["level"]): content_digest((REPO / l["file"]).read_bytes()) for l in meta["lods"]}
        assert digests == json.loads(appr.read_text())["approved_content_digest"]
    else:
        assert meta["status"] == "AWAITING VISUAL REVIEW" and not appr.exists()


def test_lods_and_licence(meta):
    tris = [l["triangles"] for l in sorted(meta["lods"], key=lambda x: x["level"])]
    assert tris[0] > tris[1] > tris[2] > 0
    for l in meta["lods"]:
        g, _ = read_glb_bytes((REPO / l["file"]).read_bytes())
        assert "Tophacks" in g["asset"]["copyright"] and "CC BY-NC-SA 4.0" in g["asset"]["copyright"]
        assert not g.get("images"), "no textures expected"


def _platform_vertices(path):
    """Vertices of the node 'station_platforms' in the Blender frame (x along track, y left, z up)."""
    from geometry.clearance import _positions, _trs
    g, binc = read_glb_bytes(path.read_bytes())
    parents = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", [])}
    for i, n in enumerate(g["nodes"]):
        if n.get("name", "").startswith("station_platforms") and "mesh" in n:
            M = _trs(n)
            j = i
            while j in parents:
                j = parents[j]
                M = _trs(g["nodes"][j]) @ M
            out = []
            for p in g["meshes"][n["mesh"]]["primitives"]:
                v = _positions(g, binc, p["attributes"]["POSITION"])
                v = (M[:3, :3] @ v.T).T + M[:3, 3]
                out.append(np.c_[v[:, 0], -v[:, 2], v[:, 1]])
            return np.vstack(out)
    raise AssertionError("station_platforms not in GLB")


@pytest.mark.parametrize("lod", [0, 1, 2])
def test_glb_platform_height_and_edge_offset_against_spec(meta, lod):
    sp = SPEC["layout"]["tracks"]["centre_spacing"]["value"]
    h = SPEC["platform"]["height_atr"]["value"]
    e = SPEC["platform"]["edge_offset_tangent"]["value"]
    v = _platform_vertices(REPO / meta["lods"][lod]["file"])
    for sgn in (1, -1):
        d = v[(sgn * v[:, 1] > sp / 2 + 0.5) & (v[:, 2] > 0.05) & (v[:, 2] < 0.5)]
        assert d[:, 2].min() == pytest.approx(h, abs=1e-4)
        assert (np.abs(d[:, 1]).min() - sp / 2) == pytest.approx(e, abs=1e-4)


def test_approved_vehicle_exports_are_untouched():
    for vid in ("via-rail.siemens-scv42", "via-rail.siemens-venture-coach", "via-rail.siemens-venture-cab-car"):
        appr = json.loads((REPO / "assets" / "vehicles" / vid / "approval.json").read_text())
        for lod, dig in appr["approved_content_digest"].items():
            assert content_digest((REPO / "exports" / "glb" / f"{vid}.lod{lod}.glb").read_bytes()) == dig, vid


def test_no_branding_in_materials_or_names(meta):
    for l in meta["lods"]:
        g, _ = read_glb_bytes((REPO / l["file"]).read_bytes())
        names = " ".join([m.get("name", "") for m in g.get("materials", [])] + [n.get("name", "") for n in g["nodes"]]).lower()
        for bad in ("logo", "wordmark", "metrolinx", "via_rail", "via-rail", "go_transit", "go-transit"):
            assert bad not in names
