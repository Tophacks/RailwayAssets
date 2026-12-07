# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic Ottawa station: spec provenance, layout invariants, clearance against the approved Venture coach, built assets."""
import json
import math
import struct
from pathlib import Path

import pytest

from railwayassets.registry import schema_validator

REPO = Path(__file__).resolve().parents[2]
ASSET = "via-rail.ottawa-station-generic"
SPEC_P = REPO / "specifications" / "stations" / f"{ASSET}.json"


@pytest.fixture(scope="module")
def spec():
    return json.loads(SPEC_P.read_text())


@pytest.fixture(scope="module")
def lay(spec):
    from generators.stations.ottawa_layout import layout
    return layout(spec)


def test_spec_validates_and_cites_known_sources(spec):
    assert not list(schema_validator("station-spec.schema.json").iter_errors(spec))
    known = json.loads((REPO / "references" / "sources.json").read_text())["sources"]
    for g, params in spec["groups"].items():
        for n, p in params.items():
            for s in p["sources"]:
                assert s in known, f"{g}.{n}: unknown source {s}"
            if p["status"] == "sourced":
                assert p["sources"]
    for s in spec["prototype"]["sources"]:
        assert s in known


def test_sourced_facts_match_article_and_unknowns_are_blocked(spec):
    L = spec["groups"]
    assert (L["layout"]["track_count"]["value"], L["layout"]["side_platform_count"]["value"],
            L["layout"]["island_platform_count"]["value"]) == (5, 1, 3)
    for g, n in (("platforms", "actual_length"), ("platforms", "actual_heights"), ("building", "actual_dimensions"),
                 ("layout", "platform_to_track_assignment"), ("walkway", "actual_ramp_dimensions")):
        assert L[g][n]["status"] == "blocked" and "value" not in L[g][n]
    # nothing numeric that describes the real station is marked sourced
    for g, params in L.items():
        for n, p in params.items():
            if p["status"] == "sourced":
                assert not isinstance(p["value"], float), f"{g}.{n}"


def test_blocked_values_cannot_be_used_as_inputs(spec):
    from generators.stations.ottawa_layout import val
    with pytest.raises(KeyError):
        val(spec, "platforms", "actual_length")


def test_layout_counts_and_levels(lay):
    assert len(lay.track_y) == 5 and lay.track_y[2] == pytest.approx(0.0)
    assert [p["kind"] for p in lay.platforms].count("side") == 1
    assert [p["kind"] for p in lay.platforms].count("island") == 3
    side = [p for p in lay.platforms if p["kind"] == "side"][0]
    assert side["level"] == "standard" and all(p["top"] < side["top"] for p in lay.platforms if p["kind"] == "island")
    assert all(p["level"] == "low" for p in lay.platforms if p["kind"] == "island")
    served = {t for p in lay.platforms for t in p["serves"]}
    assert served == {1, 2, 3, 4, 5}


def test_platform_edges_clear_the_approved_venture_coach(lay, spec):
    from geometry.clearance import VehicleGeometry, platform_extent
    g = VehicleGeometry.from_glb(REPO / "exports/glb/via-rail.siemens-venture-coach.lod0.glb")
    vspec = json.loads((REPO / "specifications/vehicles/via-rail.siemens-venture-coach.json").read_text())
    tc = vspec["geometry"]["truck_centres"]["value"]
    edge = spec["groups"]["platforms"]["edge_offset_from_track_centre"]["value"]
    for p in lay.platforms:
        for R, side in ((math.inf, "inside"), (300.0, "inside")):
            assert platform_extent(g, tc, p["top"], R, side) + 0.05 <= edge, (p["id"], R)
    # and the model's actual edge-to-track distances equal the spec value
    for p in lay.platforms:
        faces = [p["y1"]] if p["kind"] == "side" else [p["y0"], p["y1"]]
        for fy in faces:
            assert min(abs(fy - y) for y in lay.track_y) == pytest.approx(edge, abs=1e-9)


def test_adjacent_tracks_without_platform_leave_room_between_vehicles(lay):
    width = 3.201
    gaps = [b - a for a, b in zip(lay.track_y, lay.track_y[1:])]
    assert all(g - width > 1.0 for g in gaps)


def test_canopy_and_platform_lengths(lay, spec):
    soffit = spec["groups"]["canopy"]["canopy_soffit_height"]["value"]
    assert soffit >= 4.268 + 0.3                                 # Venture height (sourced) + margin
    L = spec["groups"]["platforms"]["modelled_length"]["value"]
    assert L >= 21.793 + 5 * 25.908                              # six-unit set (sourced lengths)
    for c in lay.canopies:
        assert c["x1"] - c["x0"] <= L


def test_walkway_ramp_geometry(lay, spec):
    r, w = lay.ramp, lay.walkway
    drop = r["z_top"] - r["z_bottom"]
    assert r["path_length"] * r["gradient"] == pytest.approx(drop)
    assert w["roof_top"] < -0.76                                  # below grade
    assert r["z_bottom"] == pytest.approx(w["floor_top"])
    # helix exits on the walkway axis with +y tangent
    cx, cy = r["centre"]
    assert cx + r["radius"] * math.cos(r["theta1"]) == pytest.approx(w["x_centre"])
    assert cy + r["radius"] * math.sin(r["theta1"]) == pytest.approx(w["y0"])
    assert r["turns"] > 1.0                                        # a circular ramp, more than one turn here


def test_elevators_serve_tracks_3_and_4(lay):
    served = {t for c in lay.cores if c["kind"] == "elevator" for p in lay.platforms if p["id"] == c["platform"] for t in p["serves"]}
    assert {3, 4} <= served                                        # sourced: elevators at tracks 3 and 4


def test_building_is_vierendeel_without_diagonals(lay):
    tags = {i.tag for i in lay.items if i.group == "building"}
    assert {"truss-top-chord", "truss-bottom-chord", "truss-vertical", "pier", "glass-long"} <= tags
    assert not any("diagonal" in t for t in tags)
    b = lay.building
    assert len(b["truss_x"]) == b["n_trusses"] and len(b["pier_positions"]) == 2 * b["n_trusses"]


def test_no_branding_in_layout_roles_or_tags(lay):
    banned = ("via", "logo", "sign", "wordmark", "text")
    for i in lay.items:
        assert not any(b in (i.tag + i.role).lower() for b in banned), i


def test_items_per_lod_are_nested_by_detail(lay):
    from generators.stations.ottawa_layout import items_for_lod
    n = [len(items_for_lod(lay, k)) for k in (0, 1, 2)]
    assert n[0] > n[1] > n[2] > 50


# ---------------- built assets (skip if not built) ----------------
def _glb(p: Path) -> dict:
    b = p.read_bytes()
    assert b[:4] == b"glTF" and struct.unpack_from("<I", b, 8)[0] == len(b)
    n, t = struct.unpack_from("<I4s", b, 12)
    assert t == b"JSON"
    return json.loads(b[20:20 + n])


@pytest.fixture(scope="module")
def meta():
    p = REPO / "assets" / "stations" / ASSET / "metadata.json"
    if not p.exists():
        pytest.skip("station not built (scripts/build_station_ottawa.py)")
    return json.loads(p.read_text())


def test_metadata_schema_status_and_checks(meta):
    assert not list(schema_validator("asset-metadata.schema.json").iter_errors(meta))
    if meta["validation"]["visual"] == "FOUNDER APPROVED":      # only legitimate with matching digests
        from railwayassets.glb import content_digest
        appr = json.loads((REPO / "assets" / "stations" / ASSET / "approval.json").read_text())
        assert {str(l["level"]): content_digest((REPO / l["file"]).read_bytes()) for l in meta["lods"]} == appr["approved_content_digest"]
    assert meta["dimension_checks"] and all(c["passed"] for c in meta["dimension_checks"])
    assert "unbranded" in meta["branding"].lower()
    assert meta["physical_spec"] == f"specifications/stations/{ASSET}.json"


def test_glbs_valid_licensed_and_lod_monotone(meta):
    tris = []
    for l in sorted(meta["lods"], key=lambda x: x["level"]):
        g = _glb(REPO / l["file"])
        assert "Tophacks" in g["asset"]["copyright"] and "CC BY-NC-SA 4.0" in g["asset"]["copyright"]
        tris.append(l["triangles"])
    assert tris[0] > tris[1] > tris[2] > 0
    assert tris[0] <= 250_000 and tris[1] <= 60_000 and tris[2] <= 15_000      # VISUAL_STANDARDS budgets


def test_exported_digests_match_metadata(meta):
    from railwayassets.glb import content_digest
    for l in meta["lods"]:
        assert content_digest((REPO / l["file"]).read_bytes()) == l["content_digest"]
