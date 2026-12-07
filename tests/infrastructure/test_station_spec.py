# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Sourcing rules for specifications/stations/*.json and references/stations/photos.json."""
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / "specifications" / "stations" / "gta.brampton.json"


def params(d, path=()):
    if isinstance(d, dict) and "value" in d and "status" in d:
        yield path, d
    elif isinstance(d, dict):
        for k, v in d.items():
            yield from params(v, path + (k,))


@pytest.fixture(scope="module")
def spec():
    return json.loads(SPEC.read_text())


@pytest.fixture(scope="module")
def sources():
    return json.loads((REPO / "references" / "sources.json").read_text())["sources"]


def test_every_parameter_has_a_status_and_the_rule_for_it(spec, sources):
    found = list(params(spec))
    assert len(found) > 25
    for path, p in found:
        assert p["status"] in spec["status_values"], path
        assert "unit" in p, path
        if p["status"] == "sourced":
            assert p["sources"], f"{path}: sourced value without a source"
            for s in p["sources"]:
                assert s in sources, f"{path}: unknown source {s}"
        if p["status"] == "estimated":
            assert p.get("method") or p.get("sources"), f"{path}: ESTIMATED value needs a method"
        if p["status"] == "assumed":
            assert not p["sources"], f"{path}: an assumed value cannot cite a source"


def test_platform_values_match_metrolinx_documents(spec):
    pl = spec["platform"]
    assert pl["height_atr"]["value"] == 0.127 and pl["height_atr"]["status"] == "sourced"
    assert pl["edge_offset_tangent"]["value"] == 1.632 and pl["edge_offset_tangent"]["status"] == "sourced"
    assert pl["level_boarding_height_atr"]["value"] == 0.610
    assert pl["level_boarding_edge_offset"]["value"] == 1.753
    assert pl["edge_strip_width"]["value"] == 0.610
    assert pl["width"]["value"] == 4.9
    # the edge offset moves 121 mm outward for the 483 mm height increase: documented figures, not derived
    assert pytest.approx(pl["level_boarding_edge_offset"]["value"] - pl["edge_offset_tangent"]["value"], abs=1e-9) == 0.121


def test_unknown_as_built_values_are_not_presented_as_sourced(spec):
    assert spec["layout"]["tracks"]["centre_spacing"]["status"] == "assumed"
    assert spec["platform"]["length"]["status"] != "sourced"
    for k in ("stair_riser", "stair_tread", "tunnel_clear_height"):
        assert spec["access"][k]["status"] == "assumed"


def test_sources_registered_and_licence_noted(sources):
    for s in ("metrolinx-gts-3004-sheet2", "metrolinx-level-boarding-part1-rev01", "metrolinx-ds04-v2-2025",
              "wikipedia-brampton-go-station", "via-station-brampton", "commons-brampton-station-map"):
        assert s in sources and sources[s]["url"].startswith("https://") and sources[s]["accessed"]
    assert "copyrighted" in sources["metrolinx-ds04-v2-2025"]["notes"]


def test_photos_are_linked_with_author_and_licence_not_bundled():
    ph = json.loads((REPO / "references" / "stations" / "photos.json").read_text())
    assert ph["photos"]
    for p in ph["photos"]:
        assert p["author"] and p["licence"].startswith("CC") and p["page"].startswith("https://commons.wikimedia.org/")
    stray = [f for f in (REPO / "references" / "stations").iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")]
    assert not stray, "photographs must be linked, not bundled"


def test_no_operator_branding_in_spec(spec):
    assert "No GO, VIA or Metrolinx logos" in spec["branding"]
