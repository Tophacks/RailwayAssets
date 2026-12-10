# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Central manifest integrity, GLB availability (no Git LFS pointer files) and approved-asset digests."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from railwayassets import registry as R
from railwayassets.glb import content_digest

REPO = Path(__file__).resolve().parents[2]
MAN = json.loads((REPO / "assets/manifest.json").read_text())
AXES = {"visual", "approval_digest", "mathematical_verification", "software_tests", "engineering", "empirical_validation"}


def test_manifest_is_current_and_consistent():
    r = subprocess.run([sys.executable, str(REPO / "scripts/build_manifest.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_ids_unique_and_every_asset_classified():
    ids = [a["id"] for a in MAN["assets"]]
    assert len(ids) == len(set(ids))
    for a in MAN["assets"]:
        assert set(a["classification"]) == AXES, a["id"]
        assert a["classification"]["engineering"].startswith("PROVISIONAL")
        assert a["classification"]["empirical_validation"].startswith("NOT VALIDATED")   # nothing is validated yet


def test_expected_inventory():
    kinds = {}
    for a in MAN["assets"]:
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    assert kinds["yard"] == 19
    gta = [a for a in MAN["assets"] if a["id"].startswith("gta.") and a["kind"] == "station" and not a["id"].endswith(".schematic")]
    assert len(gta) == 62                                       # + Union schematic = 63 GTA station specs
    assert len(list((REPO / "specifications/stations").glob("gta.*.json"))) == 63
    for aid in ("via-rail.siemens-venture-coach", "via-rail.siemens-venture-cab-car", "go-transit.mp40ph-3c",
                "go-transit.bilevel-coach", "go-transit.bilevel-cab-car", "via-rail.ottawa-station-generic",
                "via-rail.smiths-falls-station-generic", "via-rail.fallowfield-station-generic"):
        R.get_asset(aid, MAN)
    assert {"go-transit.mp40-10-bilevel", "go-transit.mp40-12-bilevel"} <= {c["id"] for c in MAN["consists"]}
    assert MAN["unregistered_glb"] == []


@pytest.mark.parametrize("a", MAN["assets"], ids=[a["id"] for a in MAN["assets"]])
def test_glb_files_exist_are_real_glb_and_match_digest(a):
    for f in a["glb"]:
        b = (REPO / f).read_bytes()
        assert b[:4] == b"glTF", f"{f} is not a GLB (Git LFS pointer or missing content?)"
        assert content_digest(b) == a["glb_content_digest"][f], f"{f} changed: rebuild the manifest"


def test_approved_assets_match_their_approval():
    approved = R.list_assets(visual="FOUNDER APPROVED", manifest=MAN)
    assert len(approved) >= 13
    for a in approved:
        assert a["classification"]["approval_digest"] == "MATCH", a["id"]


def test_glb_not_tracked_by_lfs():
    # .gitattributes stores GLBs as regular binaries so the repository works without an LFS endpoint
    attrs = (REPO / ".gitattributes").read_text()
    assert "*.glb binary" in attrs and "*.glb filter=lfs" not in attrs


def test_registry_api():
    assert R.asset_glb("go-transit.bilevel-coach", 1).name == "go-transit.bilevel-coach.lod1.glb"
    assert R.asset_glb("go-transit.bilevel-coach", 0, variant="doors").name.endswith(".doors.lod0.glb")
    assert len(R.list_assets(kind="yard")) == 19
