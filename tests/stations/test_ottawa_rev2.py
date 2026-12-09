# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json

import pytest
from pathlib import Path

from generators.stations import ottawa_layout as L
from railwayassets.glb import content_digest

REPO = Path(__file__).resolve().parents[2]
V1 = REPO / "specifications/stations/via-rail.ottawa-station-generic.json"
V2 = REPO / "specifications/stations/via-rail.ottawa-station-generic-rev2.json"


def test_v1_approved_exports_unchanged():
    ap = json.loads((REPO / "assets/stations/via-rail.ottawa-station-generic/approval.json").read_text())
    for lod in (0, 1, 2):
        glb = REPO / f"exports/glb/via-rail.ottawa-station-generic.lod{lod}.glb"
        assert content_digest(glb.read_bytes()) == ap["approved_content_digest"][str(lod)]
    assert L.val(L.load_spec(V1), "platforms", "modelled_length") == 160.0


def test_rev2_length_is_provisional_founder_estimate_with_caveats():
    s = L.load_spec(V2)
    p = s["groups"]["platforms"]["modelled_length"]
    assert p["value"] == 500.0 and p["status"] == "estimated" and p["confidence"] == "low"
    assert p["sources"] == ["founder-ottawa-platform-length-estimate"]
    for word in ("visual", "not surveyed", "renovations", "differ"):
        assert word in p["method"].lower()
    assert s["groups"]["platforms"]["actual_length"]["status"] == "blocked"
    b = s["groups"]["platforms"]["boarding_assumption"]
    assert b["status"] == "estimated" and "level-boarding" in b["notes"] and "other three" in b["notes"]
    assert "via-ottawa-accessible-milestone-2019" in b["sources"] and "NOT stated" in b["notes"]
    assert "does not claim level boarding" in s["groups"]["platforms"]["standard_level_top_height"]["method"].lower()


def test_rev2_platform_geometry_follows_founder_description():
    lay = L.layout(L.load_spec(V2))
    pls = {p["id"]: p for p in lay.platforms}
    assert all(abs((p["x1"] - p["x0"]) - 500.0) < 1e-9 for p in pls.values())
    s1 = pls["S1"]
    assert s1["level"] == "standard" and s1["serves"] == [1] and s1["kind"] == "side"
    assert all(p["level"] == "low" for k, p in pls.items() if k != "S1")
    assert s1["y1"] <= min(p["y0"] for k, p in pls.items() if k != "S1")      # nearest the building side
    assert lay.platforms[0]["id"] == "S1" and lay.track_y[0] < lay.track_y[1]


def test_rev2_assets_exist_and_are_not_approved():
    m = json.loads((REPO / "assets/stations/via-rail.ottawa-station-generic-rev2/metadata.json").read_text())
    assert m["status"] == "AWAITING VISUAL REVIEW" and m["dimensions"]["length"] == 500.0
    assert not (REPO / "assets/stations/via-rail.ottawa-station-generic-rev2/approval.json").exists()


def test_rev2_one_roof_covers_tracks_1_and_2_islands_have_separate_roofs():
    from generators.stations import ottawa_layout as OL
    s2 = OL.load_spec(V2)
    lay2 = OL.layout(s2)
    ov = s2["groups"]["canopy"]["roof_overhang_beyond_track_centre"]["value"]
    by = {c["platform"]: c for c in lay2.canopies}
    assert by["S1"]["covers_tracks"] == [1, 2]
    for t in (1, 2):                                         # tracks 1 and 2 under the building-side roof
        y = lay2.track_y[t - 1]
        assert by["S1"]["y0"] <= y - ov + 1e-9 and y + ov <= by["S1"]["y1"] + 1e-9
    plat = {p["id"]: p for p in lay2.platforms}
    for pid in ("I1", "I2", "I3"):                           # island roofs stay over their own platform
        c = by[pid]
        assert c["covers_tracks"] == []
        assert plat[pid]["y0"] <= c["y0"] < c["y1"] <= plat[pid]["y1"]
    spans = sorted((c["y0"], c["y1"]) for c in lay2.canopies)
    assert all(a[1] < b[0] for a, b in zip(spans, spans[1:]))  # four separate roofs, no overlap
    assert len([i for i in lay2.items if i.tag == "canopy-roof"]) == 3     # islands; the side roof is the building's trusses
    assert by["S1"]["carried_by"] == "building trusses"
    assert min(i.centre[2] - i.size[2] / 2 for i in lay2.items if i.group == "canopy" and i.tag != "canopy-column") >= 4.268 + 0.3
    assert all(abs(x) > 3.0 for c in lay2.canopies for x in c["columns_x"])  # no column through the stair head at x = 0
    lay1 = OL.layout(OL.load_spec())
    assert all(c["covers_tracks"] == [] for c in lay1.canopies)


def test_rev2_building_fronts_side_platform_with_ramp_inside_and_trusses_over_tracks_1_2():
    from generators.stations import ottawa_layout as OL
    from generators.stations import ottawa_function as F
    s2 = OL.load_spec(V2)
    lay = OL.layout(s2)
    b, s1, r = lay.building, lay.platforms[0], lay.ramp
    assert s2["groups"]["building"]["plan_form"]["status"] == "estimated"
    # apron + steps between the glass and the side platform, floor below the platform top by the counted risers
    g = s2["groups"]["building"]
    assert b["floor_z"] == pytest.approx(s1["top"] - g["apron_steps"]["value"] * g["step_rise"]["value"])
    assert b["glass_y"] < b["apron"]["y0"] + 1e-9 < s1["y0"]
    assert s1["y0"] - b["glass_y"] < 12.0                      # right at the platform, not 40 m back as in v1
    # the circular ramp is inside the main hall and starts at its floor
    cx, cy = r["centre"]
    main = b["blocks"][0]
    ro = r["radius"] + r["width"] / 2
    assert main["x0"] < cx - ro and cx + ro < main["x1"] and main["y0"] < cy - ro and cy + ro < main["y1"]
    assert r["z_top"] == pytest.approx(b["floor_z"])
    # trusses reach over tracks 1 and 2 and clear a Venture
    y_back, y_front = b["truss_span"]
    for t in (1, 2):
        assert y_back < lay.track_y[t - 1] < y_front
    assert y_front < lay.track_y[2] - 1.6                      # not over track 3
    assert b["floor_z"] + b["glass_height"] >= 4.268 + 0.3
    assert any(i.tag == "truss-diagonal" for i in lay.items)
    # the hall opens onto the side platform by the steps
    route = F.shortest(F.build_graph(s2, lay), "entrance", "stair_S1")
    assert route["path"] == ["entrance", "apron", "stair_S1"]
