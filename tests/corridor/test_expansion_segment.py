# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Expansion phase 1: Smiths Falls - Brockville alignment from the committed NRWN extract (no network yet)."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "src")]
from corridor import nrwn_segment, smiths_falls_ottawa  # noqa: E402

SAVED = REPO / "corridor/data/smiths_falls_brockville.alignment.json"


@pytest.fixture(scope="module")
def built():
    return nrwn_segment.build("smiths-falls-brockville")


def test_rebuild_matches_saved_document(built):
    saved = json.loads(SAVED.read_text())
    assert built["quality"] == saved["quality"]
    assert built["stations"] == saved["stations"]


def test_fit_quality_and_endpoints(built):
    q = built["quality"]
    assert 40000 < q["length_m"] < 50000
    assert q["p95_dev_m"] < 3.0 and q["max_dev_m"] < 10.0       # NRWN itself is +-10 m
    assert q["max_heading_jump_deg"] < 1.0
    names = [s["name"] for s in built["stations"]]
    assert names == ["Smiths Falls", "Brockville"]
    assert all(s["offset_from_centreline_m"] < 10.0 for s in built["stations"])
    assert all(s["status"] == "estimated" for s in built["stations"])


def test_status_is_honest(built):
    st = built["status"]
    assert st["speed_restrictions"] == "blocked" and st["elevation"] == "blocked"
    assert "NOT verified" in st["tracks_sidings_turnouts"]
    assert sum(built["path_by_owner_m"].values()) == pytest.approx(built["quality"]["length_m"], rel=1e-3)


def test_alignment_reloads(built):
    al = smiths_falls_ottawa.load_alignment(json.loads(SAVED.read_text()))
    assert al.length == pytest.approx(built["quality"]["length_m"], abs=0.5)


def test_brockville_ottawa_alignment_rebuilds_and_matches_old_line():
    import math
    from corridor import brockville_ottawa as bo
    built = bo.build()
    saved = json.loads(bo.OUT.read_text())
    assert built["quality"] == saved["quality"] and built["stations"] == saved["stations"]
    assert [s["name"] for s in saved["stations"]] == ["Brockville", "Smiths Falls", "Fallowfield", "Ottawa"]
    assert saved["quality"]["max_heading_jump_deg"] < 1.0                     # through route at Smiths Falls: no reversal
    old, new = smiths_falls_ottawa.load_alignment(), smiths_falls_ottawa.load_alignment(saved)
    off = saved["source"]["smiths_falls_ottawa_offset_m"]
    worst = 0.0
    for s in range(300, int(old.length) - 1, 100):
        a, b = old.at(float(s)), new.at(s + off)
        worst = max(worst, abs(-(b.x - a.x) * math.sin(a.heading) + (b.y - a.y) * math.cos(a.heading)))
    assert worst < 1.5                                                          # same Smiths Falls - Ottawa geometry
