# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Spec-driven GTA stations (Kitchener line): sourcing rules, plan consistency with the sourced counts, built assets."""
import json
from pathlib import Path

import pytest

pytest.importorskip("bpy")

from generators.infrastructure import station_generic as sg  # noqa: E402
from generators.infrastructure.station_layout import val  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
IDS = ["gta.bloor", "gta.weston", "gta.etobicoke-north", "gta.malton", "gta.bramalea", "gta.mount-pleasant", "gta.georgetown",
       "gta.guelph-central", "gta.kitchener", "gta.guildwood", "gta.oakville", "gta.aldershot", "gta.oshawa", "gta.burlington", "gta.pickering"]
SOURCES = json.loads((REPO / "references" / "sources.json").read_text())["sources"]


def spec_of(sid):
    return json.loads((REPO / "specifications" / "stations" / f"{sid}.json").read_text())


def params(d, path=()):
    if isinstance(d, dict) and "value" in d and "status" in d:
        yield path, d
    elif isinstance(d, dict):
        for k, v in d.items():
            yield from params(v, path + (k,))


@pytest.mark.parametrize("sid", IDS)
def test_sourcing_rules(sid):
    s = spec_of(sid)
    assert s["status"] != "FOUNDER APPROVED" and "NOT a survey" in s["status_note"]
    for path, p in params(s):
        assert p["status"] in s["status_values"] and "unit" in p, path
        if p["status"] == "sourced":
            assert p["sources"] and all(x in SOURCES for x in p["sources"]), path
        if p["status"] == "assumed":
            assert not p["sources"], path
    assert s["layout"]["arrangement"]["status"] == "assumed"          # order is not in the sources
    assert s["layout"]["track_spacing"]["status"] == "assumed"
    assert s["layout"]["platform_counts"]["status"] == "sourced"
    assert "branding" in s and "logos" in s["branding"]


@pytest.mark.parametrize("sid", IDS)
def test_plan_matches_sourced_counts(sid):
    s = spec_of(sid)
    ys, pl = sg.plan(s)
    arr = s["layout"]["arrangement"]["value"]
    assert len(ys) == arr.count("T") == s["layout"]["track_count"]["value"]
    counts = s["layout"]["platform_counts"]["value"]
    for kind in ("side", "island"):
        assert sum(p["kind"] == kind for p in pl) == counts.get(kind, 0)
    assert all(a > b for a, b in zip(ys, ys[1:]))
    e = val(s, "platform", "edge_offset_tangent")
    for p in pl:                                                   # every platform sits an edge offset from a track
        if p["kind"] == "island":
            assert ys[p["north"]] - p["y_n"] == pytest.approx(e) and p["y_s"] - ys[p["south"]] == pytest.approx(e)
            assert p["y_n"] - p["y_s"] == pytest.approx(val(s, "layout", "island_platform_width"))
        else:
            assert p["y_n"] - p["y_s"] == pytest.approx(val(s, "layout", "side_platform_width"))


@pytest.mark.parametrize("sid", IDS)
def test_built_assets(sid):
    meta_p = REPO / "assets" / "stations" / sid / "metadata.json"
    if not meta_p.exists():
        pytest.skip("not built (scripts/build_station_generic.py)")
    from railwayassets.glb import content_digest
    from railwayassets.registry import schema_validator
    meta = json.loads(meta_p.read_text())
    assert not [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
    assert meta["category"] == "station" and meta["status"] == "AWAITING VISUAL REVIEW"
    assert meta["dimension_checks"] and all(c["passed"] for c in meta["dimension_checks"])
    tris = [l["triangles"] for l in sorted(meta["lods"], key=lambda x: x["level"])]
    assert tris[0] > tris[1] > tris[2] > 0
    for l in meta["lods"]:
        assert content_digest((REPO / l["file"]).read_bytes()) == l["content_digest"], "export differs from its metadata: rebuild"
    assert not (meta_p.parent / "approval.json").exists()
    assert "No trademarks" in meta["branding"]


def test_union_features_flag_unverified_values():
    for sid in ("gta.bloor", "gta.weston"):
        s = spec_of(sid)
        assert s["platform"]["up_express_height_atr"]["status"] == "assumed" and s["platform"]["up_express_height_atr"]["value"] == 1.22


def test_island_needs_tracks_either_side():
    with pytest.raises(ValueError):
        sg.plan({"layout": {"arrangement": {"value": ["P:island", "T"]}, "track_spacing": {"value": 4.5}, "side_platform_width": {"value": 4.9},
                            "island_platform_width": {"value": 7.8}}, "platform": {"edge_offset_tangent": {"value": 1.632}}})
