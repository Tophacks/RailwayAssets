# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""GLB export validity, LOD consistency, metadata completeness, reproducible generation."""
import json
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ASSET = "via-rail.siemens-scv42"
META = REPO / "assets" / "vehicles" / ASSET / "metadata.json"


def read_glb(p: Path) -> dict:
    b = p.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", b, 0)
    assert magic == b"glTF" and version == 2 and length == len(b)
    clen, ctype = struct.unpack_from("<I4s", b, 12)
    assert ctype == b"JSON"
    return json.loads(b[20:20 + clen])


@pytest.fixture(scope="module")
def meta():
    if not META.exists():
        pytest.skip("asset not built (run scripts/build_charger.py)")
    return json.loads(META.read_text())


def test_metadata_schema_and_status(meta):
    from railwayassets.registry import schema_validator
    errors = [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
    assert not errors
    # FOUNDER APPROVED is only legitimate when backed by approval.json whose hashes match the exports
    if meta["validation"]["visual"] == "FOUNDER APPROVED":
        appr = json.loads((META.parent / "approval.json").read_text())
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
    g = read_glb(REPO / "exports" / "glb" / f"{ASSET}.lod{lod}.glb")
    names = {n.get("name") for n in g["nodes"]}
    for required in ("SCV42", "SCV42_body", "SCV42_bogie_A", "SCV42_bogie_B",
                     "SCV42_bogie_A_axle1", "SCV42_bogie_A_axle2", "SCV42_bogie_B_axle1", "SCV42_bogie_B_axle2"):
        assert required in names
    mats = {m["name"] for m in g["materials"]}
    assert {"paint_primary", "paint_secondary", "accent", "mask", "glass", "wheel_tread"} <= mats
    nodes = {n["name"]: n for n in g["nodes"]}
    # bogie pivots at +-truck_centres/2 along glTF +X, on the track centreline
    spec = json.loads((REPO / "specifications/vehicles" / f"{ASSET}.json").read_text())
    tc = spec["geometry"]["truck_centres"]["value"]
    assert nodes["SCV42_bogie_A"]["translation"][0] == pytest.approx(tc / 2, abs=1e-4)
    assert nodes["SCV42_bogie_B"]["translation"][0] == pytest.approx(-tc / 2, abs=1e-4)
    # wheelset axis at wheel radius above rail (glTF Y up)
    r = spec["geometry"]["wheel_diameter_new"]["value"] / 2
    assert nodes["SCV42_bogie_A_axle1"]["translation"][1] == pytest.approx(r, abs=1e-4)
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


def test_generation_is_reproducible():
    pytest.importorskip("bpy")
    import hashlib
    import numpy as np
    import bpy
    from generators.core import bl
    from generators.vehicles import charger

    def digest():
        bl.reset_scene()
        charger.build(lod=2)
        h = hashlib.sha256()
        for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
            co = np.array([v.co[:] for v in o.data.vertices]).round(6)
            h.update(o.name.encode()); h.update(co.tobytes())
        return h.hexdigest()
    assert digest() == digest()
