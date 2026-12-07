# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Every founder approval (assets/**/approval.json) must still match the exported GLBs it was given for,
and the asset's metadata and manifest row must say FOUNDER APPROVED. A changed export fails here until re-approved."""
import json
from pathlib import Path

import pytest

from railwayassets.glb import content_digest

REPO = Path(__file__).resolve().parents[2]
APPROVALS = sorted(REPO.glob("assets/**/approval.json"))
MANIFEST = {(a.get("id") or a.get("asset_id")): a for a in json.loads((REPO / "assets/manifest.json").read_text())["assets"]}


def _glbs(asset_dir: Path, meta: dict) -> dict:
    files = {str(l["level"]): l["file"] for l in meta.get("lods", []) if "file" in l}
    if not files:                                   # fall back to the manifest
        files = {str(i): g for i, g in enumerate(MANIFEST[asset_dir.name]["glb"])}
    return files


def test_there_are_approvals():
    assert len(APPROVALS) >= 10


@pytest.mark.parametrize("path", APPROVALS, ids=[p.parent.name for p in APPROVALS])
def test_approval_matches_exports(path):
    appr = json.loads(path.read_text())
    meta = json.loads((path.parent / "metadata.json").read_text())
    assert appr["status"] == "FOUNDER APPROVED" and appr["approved_by"] == "founder"
    for lvl, f in _glbs(path.parent, meta).items():
        assert content_digest((REPO / f).read_bytes()) == appr["approved_content_digest"][lvl], f"{f} changed since approval"
    assert meta["status"] == "FOUNDER APPROVED"
    row = MANIFEST.get(path.parent.name) or MANIFEST.get(meta.get("asset_id"))
    assert row is not None and row.get("status", row.get("visual_status")) == "FOUNDER APPROVED"
