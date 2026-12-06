# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""GLB export validity, LOD consistency, metadata completeness, reproducible generation."""
import json
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
#: asset id -> node-name prefix
ASSETS = {"via-rail.siemens-scv42": "SCV42", "via-rail.siemens-venture-coach": "VCOACH",
          "via-rail.siemens-venture-cab-car": "VCAB"}


def read_glb(p: Path) -> dict:
    b = p.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", b, 0)
    assert magic == b"glTF" and version == 2 and length == len(b)
    clen, ctype = struct.unpack_from("<I4s", b, 12)
    assert ctype == b"JSON"
    return json.loads(b[20:20 + clen])


@pytest.fixture(scope="module", params=list(ASSETS))
def asset(request):
    return request.param


@pytest.fixture(scope="module")
def meta(asset):
    p = REPO / "assets" / "vehicles" / asset / "metadata.json"
    if not p.exists():
        pytest.skip("asset not built (run scripts/build_charger.py / scripts/build_venture.py)")
    return json.loads(p.read_text())


def test_metadata_schema_and_status(meta):
    from railwayassets.registry import schema_validator
    errors = [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
    assert not errors
    # FOUNDER APPROVED is only legitimate when backed by approval.json whose hashes match the exports
    if meta["validation"]["visual"] == "FOUNDER APPROVED":
        appr = json.loads((REPO / "assets" / "vehicles" / meta["asset_id"] / "approval.json").read_text())
        from railwayassets.glb import content_digest
        actual = {str(l["level"]): content_digest((REPO / l["file"]).read_bytes()) for l in meta["lods"]}
        assert actual == appr["approved_content_digest"]
    assert all(c["passed"] for c in meta["dimension_checks"]), meta["dimension_checks"]


def test_licence_and_credit_embedded(meta):
    assert meta["licence"] == "CC-BY-NC-SA-4.0" and "Tophacks" in meta["copyright"]
    for l in meta["lods"]:
        g = read_glb(REPO / l["file"])
        assert "Tophacks" in g["asset"].get("copyright", "") and "CC BY-NC-SA 4.0" in g["asset"]["copyright"]


def test_lods_monotone_and_files_match(meta):
    lods = sorted(meta["lods"], key=lambda x: x["level"])
    tris = [l["triangles"] for l in lods]
    assert tris == sorted(tris, reverse=True) and tris[-1] < 0.2 * tris[0]
    import hashlib
    for l in lods:
        p = REPO / l["file"]
        assert p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == l["sha256"]


@pytest.mark.parametrize("lod", [0, 1, 2])
def test_glb_structure(meta, lod):
    ASSET = meta["asset_id"]
    P = ASSETS[ASSET]
    g = read_glb(REPO / "exports" / "glb" / f"{ASSET}.lod{lod}.glb")
    names = {n.get("name") for n in g["nodes"]}
    for required in ("", "_body", "_bogie_A", "_bogie_B", "_bogie_A_axle1", "_bogie_A_axle2", "_bogie_B_axle1", "_bogie_B_axle2"):
        assert P + required in names
    mats = {m["name"] for m in g["materials"]}
    assert {"paint_primary", "paint_secondary", "accent", "glass", "wheel_tread"} <= mats
    if P != "VCOACH":
        assert "mask" in mats
    nodes = {n["name"]: n for n in g["nodes"]}
    # bogie pivots at +-truck_centres/2 along glTF +X, on the track centreline
    spec = json.loads((REPO / "specifications/vehicles" / f"{ASSET}.json").read_text())
    tc = spec["geometry"]["truck_centres"]["value"]
    assert nodes[P + "_bogie_A"]["translation"][0] == pytest.approx(tc / 2, abs=1e-4)
    assert nodes[P + "_bogie_B"]["translation"][0] == pytest.approx(-tc / 2, abs=1e-4)
    # wheelset axis at wheel radius above rail (glTF Y up)
    r = spec["geometry"]["wheel_diameter_new"]["value"] / 2
    assert nodes[P + "_bogie_A_axle1"]["translation"][1] == pytest.approx(r, abs=1e-4)
    # every material carries a valid PBR block
    for m in g["materials"]:
        pbr = m.get("pbrMetallicRoughness", {})
        assert 0 <= pbr.get("metallicFactor", 1) <= 1 and 0 <= pbr.get("roughnessFactor", 1) <= 1


def test_track_generator_gauge():
    bpy = pytest.importorskip("bpy")  # noqa: F841
    from generators.infrastructure.track import GAUGE, RAIL_SECTION
    head = [y for y, z in RAIL_SECTION if z == 0.0]
    # inner running edges (gauge measured ~14 mm below top of rail is approximated at the head side)
    inner = (GAUGE / 2 + 0.0349) - 0.0349
    assert 2 * inner == pytest.approx(1.435, abs=1e-6) and len(head) == 2


@pytest.mark.parametrize("which", ["scv42", "coach", "cab_car"])
def test_generation_is_reproducible(which):
    pytest.importorskip("bpy")
    import hashlib
    import numpy as np
    import bpy
    from generators.core import bl
    from generators.vehicles import charger, venture

    def digest():
        bl.reset_scene()
        charger.build(lod=2) if which == "scv42" else venture.build(which, lod=2)
        h = hashlib.sha256()
        for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
            co = np.array([v.co[:] for v in o.data.vertices]).round(6)
            h.update(o.name.encode()); h.update(co.tobytes())
        return h.hexdigest()
    assert digest() == digest()


def test_venture_window_and_door_layout():
    """Generated side layout stays inside the body and inside the window band (photo-derived layout)."""
    pytest.importorskip("bpy")
    from generators.vehicles import venture
    spec = json.loads((REPO / "specifications/vehicles/via-rail.siemens-venture-coach.json").read_text())
    L = spec["geometry"]["length_over_couplers"]["value"]
    x_end = L / 2 - venture.VLAYOUT["body_end_gap"]
    xs = venture.window_xs("coach", 0.0)
    w = venture.VLAYOUT["window_w"]
    assert len(xs) >= 10 and all(-x_end < x and x + w < x_end for x in xs)
    d0, d1 = venture.door_x(spec)
    assert d1 - d0 == pytest.approx(spec["geometry"]["side_door_width"]["value"])
    assert d1 < xs[0]                                   # door ahead of the first window, no overlap
    b0, b1 = venture.VLAYOUT["band"]
    w0, w1 = venture.VLAYOUT["window"]
    assert b0 < w0 < w1 < b1
    assert venture.VLAYOUT["door_z"][0] == pytest.approx(spec["geometry"]["floor_height"]["value"], abs=0.01)
    # cab car windows end ahead of the cab swath
    cs = venture.cab_shift(spec)
    assert venture.window_xs("cab_car", cs)[-1] + w < 5.30 + cs


def test_consist_couples_at_coupler_faces():
    """Viewer consist layout: every vehicle has an exported GLB and vehicles touch at the coupler faces."""
    lens = {}
    for a in ASSETS:
        lens[a] = json.loads((REPO / "specifications/vehicles" / f"{a}.json").read_text())["geometry"]["length_over_couplers"]["value"]
    data = json.loads((REPO / "viewer" / "data" / "via-rail.venture-standard-6.json").read_text())
    assert data["vehicles"][0]["centre"] == pytest.approx(-lens[data["vehicles"][0]["spec"]] / 2)
    x_prev, L_prev = None, None
    for v in data["vehicles"]:
        L = lens[v["spec"]]
        assert (REPO / "exports" / "glb" / f"{v['spec']}.lod0.glb").exists()
        if x_prev is not None:
            assert x_prev - v["centre"] == pytest.approx(L_prev / 2 + L / 2, abs=1e-6)
        x_prev, L_prev = v["centre"], L
    assert data["vehicles"][-1]["reversed"] is True    # cab car faces outward at the B end
