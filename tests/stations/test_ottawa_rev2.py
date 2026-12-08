# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json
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


def test_rev2_roofs_span_the_tracks_and_v1_canopies_do_not():
    from generators.stations import ottawa_layout as OL
    s2 = OL.load_spec(V2)
    lay2 = OL.layout(s2)
    ov = s2["groups"]["canopy"]["roof_overhang_beyond_track_centre"]["value"]
    assert s2["groups"]["canopy"]["roof_form"]["status"] == "estimated"
    for c in lay2.canopies:                                  # every served track is under its platform's roof
        assert c["covers_tracks"]
        for t in c["covers_tracks"]:
            y = lay2.track_y[t - 1]
            assert c["y0"] <= y - ov + 1e-9 and y + ov <= c["y1"] + 1e-9
    roofs = [i for i in lay2.items if i.tag == "canopy-roof"]
    assert len(roofs) == 2                                   # islands merge into one roof; the side roof is separate
    soffit = s2["groups"]["canopy"]["canopy_soffit_height"]["value"]
    assert min(i.centre[2] - i.size[2] / 2 for i in lay2.items if i.group == "canopy" and i.tag != "canopy-column") >= 4.268 + 0.3
    assert all(abs(x) > 3.0 for c in lay2.canopies for x in c["columns_x"])  # no column through the stair head at x = 0
    lay1 = OL.layout(OL.load_spec())
    assert all(c["covers_tracks"] == [] for c in lay1.canopies)
    assert soffit == OL.load_spec()["groups"]["canopy"]["canopy_soffit_height"]["value"]
