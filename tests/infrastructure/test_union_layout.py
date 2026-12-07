# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Terminal layout maths, platform-category baselines and the Union preliminary spec (no Blender)."""
import json
from pathlib import Path

import pytest

from generators.infrastructure import union_layout as ul

REPO = Path(__file__).resolve().parents[2]
SPECS = REPO / "specifications" / "stations"


def test_platform_numbering_rule():
    assert ul.platform_number(1, south_side=False) == 3          # exception: track 1 north
    assert ul.platform_number(2, south_side=True) == 4 and ul.platform_number(2, south_side=False) == 3
    assert ul.platform_number(12, True) == 24 and ul.platform_number(13, False) == 25      # island 24/25
    assert ul.platform_number(13, True) == 26 and ul.platform_number(14, False) == 27      # island 26/27
    with pytest.raises(ValueError):
        ul.platform_number(0, True)


def test_island_faces_get_their_own_number_height_and_offset():
    i = ul.make_island(3, 4, 7.8, 0.0, 315.0, "metrolinx_only", "mixed_use")
    assert (i.north_face.number, i.south_face.number) == (6, 7)
    assert (i.north_face.height, i.south_face.height) == (0.254, 0.127)
    assert i.required_spacing == pytest.approx(7.8 + 2 * 1.632)


def test_overrides_replace_category_defaults():
    assert ul.category("mixed_use", {"height": 0.2}) == (0.2, 1.632)
    assert ul.category("up_express_rubber") == (1.220, 1.730)


def test_ds04_island_minima_are_inconsistent_with_standard_edge_offsets():
    c = ul.dstandard_check(10.67, 7.8, 1.632, 1.632)
    assert c["implied_width"] == pytest.approx(7.406)           # the earlier 7.4 m figure
    assert c["shortfall_to_width"] == pytest.approx(0.394)
    assert c["required_spacing"] == pytest.approx(11.064)


def test_double_berthing():
    b = ul.berths(315.0, 150.0, 10.0)
    assert len(b) == 2 and b[0][1] - b[0][0] == 150.0 and b[1][0] - b[0][1] == pytest.approx(10.0)
    assert b[0][0] == pytest.approx(315.0 - (b[1][1])) and ul.berths(100.0, 150.0, 10.0) == []


def test_track_ys_run_north_to_south():
    assert ul.track_ys([11.0, 12.0]) == [0.0, -11.0, -23.0]


def test_baselines_evidence_classes_and_no_overclaim():
    b = json.loads((SPECS / "baselines.json").read_text())
    src = json.loads((REPO / "references" / "sources.json").read_text())["sources"]
    assert set(b["evidence_classes"]) == {str(i) for i in range(1, 8)}
    vals = [v for c in b["platform_categories"].values() for v in c.values()] + list(b["planning"].values())
    for v in vals:
        assert str(v["evidence_class"]) in b["evidence_classes"]
        if v["status"] == "sourced":
            assert v["evidence_class"] <= 5 and v["sources"] and all(s in src for s in v["sources"])
        else:
            assert v["evidence_class"] in (6, 7), "an unverified founder baseline must be class 6/7"
        if "founder-verification-2026-12-07" in v["sources"]:
            assert v["status"] == "sourced" and v["evidence_class"] == 2
    cats = b["platform_categories"]
    for name, (h, e) in {"mixed_use": (0.127, 1.632), "metrolinx_only": (0.254, 1.632), "up_express_concrete": (1.220, 1.791),
                         "up_express_rubber": (1.220, 1.730), "accessibility_mini_platform": (0.533, 1.988)}.items():
        assert cats[name]["height_atr"]["value"] == h and cats[name]["edge_offset"]["value"] == e
    assert "founder-verification-2026-12-07" in cats["metrolinx_only"]["height_atr"]["sources"]   # 254 mm: founder-verified, documents not re-read here
    assert b["planning"]["island_platform_width_min"]["value"] == 7.8 and b["planning"]["island_platform_width_min"]["status"] == "sourced"


def test_union_spec_is_not_a_survey():
    s = json.loads((SPECS / "gta.toronto-union.json").read_text())
    src = json.loads((REPO / "references" / "sources.json").read_text())["sources"]
    assert s["status"] == "IN PROGRESS" and "NOT a survey" in s["status_note"]
    for group in ("facts", "layout"):
        for k, v in s[group].items():
            assert v["status"] in ("sourced", "estimated", "assumed", "blocked"), k
            assert all(x in src for x in v["sources"]), k
            if v["status"] == "assumed":
                assert v["evidence_class"] in (6, 7)
    assert s["layout"]["default_track_spacing"]["status"] == "assumed"
