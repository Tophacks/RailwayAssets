# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Exported people, station equipment and surroundings GLBs: node contracts, animation, metadata digests."""
import json
from pathlib import Path

import pytest

from railwayassets.glb import content_digest, read_glb_bytes

REPO = Path(__file__).resolve().parents[2]
PEOPLE = ["person.generic", "person.generic-suitcase", "person.generic-backpack", "person.staff"]
EQUIP = ["equipment.departure-board", "equipment.platform-display", "equipment.pa-speaker", "equipment.staff-post",
         "equipment.wayfinding-sign"]
SUR = json.loads((REPO / "passengers/data/surroundings.json").read_text())


def glb(path):
    b = (REPO / path).read_bytes()
    js, _ = read_glb_bytes(b)
    return b, js


@pytest.mark.parametrize("vid", PEOPLE)
def test_person_contract_and_walk_clip(vid):
    meta = json.loads((REPO / f"assets/people/{vid}/metadata.json").read_text())
    b, js = glb(meta["glb"]["file"])
    assert content_digest(b) == meta["glb"]["content_digest"]
    names = {n["name"] for n in js["nodes"]}
    assert {"P_root", "P_torso", "P_head", "P_leg_L", "P_leg_R", "P_arm_L", "P_arm_R"} <= names
    assert ("P_case" in names) == (vid == "person.generic-suitcase")
    assert [a["name"] for a in js["animations"]] == ["walk"]
    a = js["animations"][0]
    targets = sorted(js["nodes"][c["target"]["node"]]["name"] for c in a["channels"])
    assert targets == ["P_arm_L", "P_arm_R", "P_leg_L", "P_leg_R"]
    t_max = js["accessors"][a["samplers"][0]["input"]]["max"][0]
    assert abs(t_max - meta["walk_cycle_s"]) < 0.05
    assert meta["status"] == "AWAITING VISUAL REVIEW"
    mats = {m["name"] for m in js["materials"]}
    assert {"person_top", "person_bottom", "person_skin"} <= mats


@pytest.mark.parametrize("aid", EQUIP)
def test_equipment_screens_have_uvs(aid):
    meta = json.loads((REPO / f"assets/equipment/{aid}/metadata.json").read_text())
    b, js = glb(meta["glb"]["file"])
    assert content_digest(b) == meta["glb"]["content_digest"]
    for n in js["nodes"]:
        if n["name"].startswith(("EQ_screen", "EQ_panel")):
            prim = js["meshes"][n["mesh"]]["primitives"][0]
            assert "TEXCOORD_0" in prim["attributes"], n["name"]
    assert meta["status"] == "AWAITING VISUAL REVIEW"


def test_surroundings_cover_every_station_and_device():
    idx = json.loads((REPO / "passengers/data/stations/index.json").read_text())
    rows = {r["station"]: r for r in SUR["stations"]}
    ids = {s["id"] for s in idx["stations"]}
    assert set(rows) <= ids and len(rows) >= 20
    # Surroundings GLBs need Blender to build; the 46 GTA stations merged on 2026-12-09 have walking networks but no
    # surroundings yet (OPEN_ISSUES OI-I3). Only GTA stations may be missing; corridor stations and the terminal may not.
    missing = ids - set(rows)
    assert all(m.startswith("gta.") for m in missing), missing
    kinds = {"departure_board", "platform_display", "pa_speaker", "staff_post", "wayfinding_sign"}
    for s in idx["stations"]:
        if s["id"] not in rows:
            continue
        r = rows[s["id"]]
        b, js = glb(r["glb"]["file"])
        assert content_digest(b) == r["glb"]["content_digest"]
        names = {n["name"] for n in js["nodes"]}
        nav = json.loads((REPO / s["file"]).read_text())
        for d in nav["devices"]:
            if d["kind"] in kinds:
                assert d["id"] in names, (s["id"], d["id"])
        assert r["status"] == "AWAITING VISUAL REVIEW"
    assert "ASSUMED" in SUR["not_real"]
