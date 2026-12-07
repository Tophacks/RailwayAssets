# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""GO Transit rolling stock: specification provenance, GLB export validity, reproducibility, photo register."""
import hashlib
import json
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
#: asset id -> node-name prefix (add the BiLevel cars here as they are built)
ASSETS = {"go-transit.mp40ph-3c": "MP40", "go-transit.bilevel-coach": "BLC", "go-transit.bilevel-cab-car": "BLCAB"}
LBF, LB, FT, IN, HP, MPH = 4.4482216, 0.45359237, 0.3048, 0.0254, 745.69987, 0.44704


def read_glb(p: Path) -> dict:
    b = p.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", b, 0)
    assert magic == b"glTF" and version == 2 and length == len(b)
    clen, ctype = struct.unpack_from("<I4s", b, 12)
    assert ctype == b"JSON"
    return json.loads(b[20:20 + clen])


def spec(asset):
    return json.loads((REPO / "specifications/vehicles" / f"{asset}.json").read_text())


# ----------------------------------------------------------------------------- specification
def test_mp40_spec_values_trace_to_sources():
    s = spec("go-transit.mp40ph-3c")
    g = lambda grp, k: s[grp][k]["value"]          # noqa: E731
    assert g("geometry", "length_over_couplers") == pytest.approx(68 * FT, abs=1e-3)
    assert g("geometry", "width") == pytest.approx((10 * 12 + 7.5) * IN, abs=1e-3)
    assert g("geometry", "height") == pytest.approx((15 * 12 + 6) * IN, abs=1e-3)
    assert g("geometry", "wheel_diameter_new") == pytest.approx(40 * IN, abs=1e-3)
    assert g("geometry", "truck_centres") == pytest.approx((42 * 12 + 10) * IN, abs=1e-3)
    assert g("geometry", "bogie_wheelbase") == pytest.approx((9 * 12 + 4) * IN, abs=1e-3)
    assert g("propulsion", "engine_rated_power") == pytest.approx(4000 * HP, rel=1e-4)
    assert g("propulsion", "tractive_effort_max") == pytest.approx(85000 * LBF, rel=1e-4)
    assert g("propulsion", "max_operating_speed") == pytest.approx(93 * MPH, rel=1e-4)
    # truck centres + truck wheelbase = the data sheet's own locomotive wheelbase (52 ft 2 in)
    assert g("geometry", "truck_centres") + g("geometry", "bogie_wheelbase") == pytest.approx((52 * 12 + 2) * IN, abs=1e-3)
    # the mass reference lies inside every figure found (they disagree: discrepancy GO-1)
    lo, hi = s["mass"]["reference"]["uncertainty"]["low"], s["mass"]["reference"]["uncertainty"]["high"]
    assert lo <= g("mass", "reference") <= hi
    assert lo == pytest.approx(285000 * LB, rel=1e-3) and hi == pytest.approx(295000 * LB, rel=1e-3)


def test_bilevel_spec_values_trace_to_sources():
    s = spec("go-transit.bilevel-coach")
    g = lambda grp, k: s[grp][k]["value"]          # noqa: E731
    assert g("geometry", "length_over_couplers") == pytest.approx(25.908, abs=1e-3)       # 85 ft
    assert g("geometry", "height") == pytest.approx((15 * 12 + 11) * IN, abs=2e-3)        # 15 ft 11 in = 4,851 mm
    assert g("geometry", "floor_height") == pytest.approx(18 * IN, abs=1e-3)
    assert g("geometry", "bogie_wheelbase") == pytest.approx(2.59, abs=1e-3)
    assert g("mass", "reference") == pytest.approx(49450.0)
    lo, hi = s["mass"]["reference"]["uncertainty"]["low"], s["mass"]["reference"]["uncertainty"]["high"]
    assert (lo, hi) == (49450.0, 61000.0)                                                  # GO-2 conflict recorded
    # the photo-estimated truck centres must say so
    tc = s["geometry"]["truck_centres"]
    assert tc["status"] == "estimated" and tc["sources"] == ["commons-go-bilevel-photos"]
    assert s["energy"]["hep_demand"]["status"] == "estimated"


@pytest.mark.parametrize("asset", ["go-transit.mp40ph-3c", "go-transit.bilevel-coach", "go-transit.bilevel-cab-car"])
def test_no_value_claims_a_primary_source_it_does_not_have(asset):
    """No manufacturer or operator document was reachable: nothing may be marked manufacturer_verified,
    and every sourced value must cite only registered sources."""
    src = json.loads((REPO / "references/sources.json").read_text())["sources"]
    s = spec(asset)
    for grp, params in s.items():
        if not isinstance(params, dict) or grp == "prototype":
            continue
        for name, p in params.items():
            if not isinstance(p, dict) or "status" not in p:
                continue
            assert p["status"] != "manufacturer_verified", f"{grp}.{name}"
            assert all(x in src for x in p["sources"]), f"{grp}.{name}"
            if p["value"] is None:
                assert p["status"] == "unknown"
            if p["status"] == "estimated" and not p["sources"]:
                assert p.get("uncertainty") or p.get("notes") or p.get("applicability"), f"{grp}.{name} unexplained estimate"


def test_mp40_loads_in_the_physics_model():
    from railwayassets.physics.traction.diesel_electric import DieselElectricParams
    from railwayassets.registry import load_vehicle_spec
    sp = load_vehicle_spec("go-transit.mp40ph-3c")
    p = DieselElectricParams.from_spec(sp)
    assert p.hep_demand == 0.0                      # separate HEP engine: traction power is not derated
    assert p.wheel_power_max == pytest.approx((4000 * HP - 150000.0) * 0.82, rel=1e-3)
    assert p.te_max == pytest.approx(85000 * LBF, rel=1e-4)
    assert sp.get("mass.reference") > 120000


@pytest.mark.parametrize("cid,n_coach", [("go-transit.mp40-10-bilevel", 9), ("go-transit.mp40-12-bilevel", 11)])
def test_go_consists_load_and_run(cid, n_coach):
    from railwayassets.geometry import Alignment
    from railwayassets.physics import Simulation
    from railwayassets.registry import load_consist
    c = load_consist(cid)
    raw = json.loads((REPO / "specifications/consists" / f"{cid}.json").read_text())
    assert raw["hep_demand"] == 0.0 and raw["status"] == "estimated"          # separate HEP engine (GO-3); composition not documented
    assert [v["spec"] for v in raw["vehicles"]] == ["go-transit.mp40ph-3c", "go-transit.bilevel-coach", "go-transit.bilevel-cab-car"]
    assert raw["vehicles"][1]["count"] == n_coach
    sim = Simulation.from_ids(cid, track=Alignment.straight(8000))
    sim.set_throttle(1.0)
    sim.advance(60.0)
    st = sim.state()
    assert 20 < st["v_kmh"] < 100 and st["s"] > 100          # smoke test only: parameters are uncalibrated
    assert c is not None


# ----------------------------------------------------------------------------- photo register
def test_photo_register_has_attribution_and_stores_no_photographs():
    d = json.loads((REPO / "references/go-transit/photos.json").read_text())
    assert d["photos"]
    for p in d["photos"]:
        assert p["author"] and p["licence"].startswith(("CC BY", "CC0")) and p["page"].startswith("https://commons.wikimedia.org/wiki/File:")
    assert not list((REPO / "references/go-transit").glob("*.jp*g"))
    assert not list((REPO / "references/go-transit").glob("*.png"))


# ----------------------------------------------------------------------------- built assets
@pytest.fixture(scope="module", params=list(ASSETS))
def asset(request):
    return request.param


@pytest.fixture(scope="module")
def meta(asset):
    p = REPO / "assets" / "vehicles" / asset / "metadata.json"
    if not p.exists():
        pytest.skip("asset not built (run scripts/build_go_mp40.py)")
    return json.loads(p.read_text())


def test_metadata_schema_status_and_checks(meta):
    from railwayassets.registry import schema_validator
    assert not [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
    if meta["validation"]["visual"] == "FOUNDER APPROVED":
        from railwayassets.glb import content_digest
        appr = json.loads((REPO / "assets" / "vehicles" / meta["asset_id"] / "approval.json").read_text())
        assert {str(l["level"]): content_digest((REPO / l["file"]).read_bytes()) for l in meta["lods"]} == appr["approved_content_digest"]
    else:
        assert meta["status"] in ("AWAITING VISUAL REVIEW", "GENERATED")
        assert not (REPO / "assets" / "vehicles" / meta["asset_id"] / "approval.json").exists() or "re-review" in meta["status_note"]
    assert all(c["passed"] for c in meta["dimension_checks"]), meta["dimension_checks"]


def test_licence_credit_and_no_branding_embedded(meta):
    assert meta["licence"] == "CC-BY-NC-SA-4.0" and "Tophacks" in meta["copyright"]
    assert "generic-unbranded" in meta["liveries"]
    for l in meta["lods"]:
        g = read_glb(REPO / l["file"])
        assert "Tophacks" in g["asset"].get("copyright", "") and "CC BY-NC-SA 4.0" in g["asset"]["copyright"]


def test_lods_monotone_and_files_match(meta):
    lods = sorted(meta["lods"], key=lambda x: x["level"])
    tris = [l["triangles"] for l in lods]
    assert tris == sorted(tris, reverse=True) and tris[-1] < 0.2 * tris[0]
    assert tris[0] <= 250_000 and tris[1] <= 60_000 and tris[2] <= 15_000      # VISUAL_STANDARDS budgets (locomotive)
    for l in lods:
        p = REPO / l["file"]
        assert p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == l["sha256"]


@pytest.mark.parametrize("lod", [0, 1, 2])
def test_glb_structure(meta, lod):
    asset = meta["asset_id"]
    P = ASSETS[asset]
    g = read_glb(REPO / "exports" / "glb" / f"{asset}.lod{lod}.glb")
    names = {n.get("name") for n in g["nodes"]}
    for required in ("", "_body", "_bogie_A", "_bogie_B", "_bogie_A_axle1", "_bogie_A_axle2", "_bogie_B_axle1", "_bogie_B_axle2"):
        assert P + required in names
    mats = {m["name"] for m in g["materials"]}
    assert {"paint_primary", "paint_secondary", "glass", "wheel_tread"} <= mats
    nodes = {n["name"]: n for n in g["nodes"]}
    sp = spec(asset)
    tc = sp["geometry"]["truck_centres"]["value"]
    assert nodes[P + "_bogie_A"]["translation"][0] == pytest.approx(tc / 2, abs=1e-4)
    assert nodes[P + "_bogie_B"]["translation"][0] == pytest.approx(-tc / 2, abs=1e-4)
    assert nodes[P + "_bogie_A_axle1"]["translation"][1] == pytest.approx(sp["geometry"]["wheel_diameter_new"]["value"] / 2, abs=1e-4)
    for m in g["materials"]:
        pbr = m.get("pbrMetallicRoughness", {})
        assert 0 <= pbr.get("metallicFactor", 1) <= 1 and 0 <= pbr.get("roughnessFactor", 1) <= 1


def test_mp40_generation_is_reproducible():
    pytest.importorskip("bpy")
    import bpy
    import numpy as np
    from generators.core import bl
    from generators.vehicles import mp40
    _reproducible(mp40.build, bl, bpy, np)


def test_bilevel_generation_is_reproducible():
    pytest.importorskip("bpy")
    import bpy
    import numpy as np
    from generators.core import bl
    from generators.vehicles import bilevel
    _reproducible(bilevel.build, bl, bpy, np)
    _reproducible(lambda lod: bilevel.build("cab_car", lod=lod), bl, bpy, np)


def _reproducible(build, bl, bpy, np):

    def digest():
        bl.reset_scene()
        build(lod=2)
        h = hashlib.sha256()
        for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
            h.update(o.name.encode()); h.update(np.array([v.co[:] for v in o.data.vertices]).round(6).tobytes())
        return h.hexdigest()
    assert digest() == digest()


def test_bilevel_cab_car_spec_and_layout():
    pytest.importorskip("bpy")
    from generators.vehicles import bilevel
    from railwayassets.registry import load_vehicle_spec
    s = spec("go-transit.bilevel-cab-car")
    c = spec("go-transit.bilevel-coach")
    load_vehicle_spec("go-transit.bilevel-cab-car")
    assert s["prototype"]["has_cab"] is True and s["prototype"]["cab_ends"] == 1
    assert s["mass"]["reference"]["value"] == pytest.approx(50910.0)                  # infobox cab-car figure
    assert s["mass"]["reference"]["value"] > c["mass"]["reference"]["value"]
    for k in ("length_over_couplers", "width", "height", "bogie_wheelbase", "truck_centres"):
        assert s["geometry"][k]["value"] == c["geometry"][k]["value"]
    cab = bilevel.CAB
    assert cab["windshield"][0] < cab["windshield"][1] < cab["board_z"][0] < cab["board_z"][1] < c["geometry"]["height"]["value"]
    assert 0 < cab["door_p"][0] < cab["door_p"][1] < cab["mid_from_p"]
    # every window kept on the cab car lies behind the cab block
    assert all(w[0] >= cab["door_p"][1] for w in bilevel.upper_windows("cab_car") + bilevel.mid_windows("cab_car"))


def test_bilevel_loads_and_layout_is_consistent():
    pytest.importorskip("bpy")
    from generators.vehicles import bilevel
    from railwayassets.registry import load_vehicle_spec
    sp = spec("go-transit.bilevel-coach")
    load_vehicle_spec("go-transit.bilevel-coach")
    _, _, Lb = bilevel.lengths(sp)
    lay = bilevel.LAYOUT
    spans = [(w[0], w[1]) for w in lay["upper"]] + lay["lower"] + lay["mid"] + lay["doors"]
    for a, b in spans:
        assert 0.3 < a < b < Lb - 0.3
    for grp in ("upper", "lower", "mid"):          # windows do not overlap within a row
        row = sorted((w[0], w[1]) for w in lay[grp])
        assert all(row[i][1] < row[i + 1][0] for i in range(len(row) - 1))
    for a, b in lay["doors"]:                      # doors are clear of the lower windows
        assert all(not (a < wb and wa < b) for wa, wb in lay["lower"])
    assert lay["z_top"] + 0.03 < sp["geometry"]["height"]["value"]


def test_mp40_layout_inside_the_body():
    pytest.importorskip("bpy")
    from generators.vehicles import mp40
    sp = spec("go-transit.mp40ph-3c")
    xn, xr = mp40.x_ends(sp)
    Lb = xn - xr
    lay = mp40.LAYOUT
    assert lay["door"]["n0"] > lay["door"]["n1"] >= lay["cab_window"]["n0"] > lay["cab_window"]["n1"] > 0   # door behind the cab window
    for a, c in lay["pods"] + lay["engine_doors"]:
        assert 0 < a < c < Lb - lay["door"]["n0"]
    assert lay["band"][0] < lay["band"][1] < lay["side_vertical_to"]
    assert lay["z_top"] + 0.03 < sp["geometry"]["height"]["value"]


def test_approved_vehicle_exports_are_unchanged():
    """GO work must not alter the founder-approved SCV-42 / Venture exports (digest-bound approvals)."""
    from railwayassets.glb import content_digest
    for asset in ("via-rail.siemens-scv42", "via-rail.siemens-venture-coach", "via-rail.siemens-venture-cab-car"):
        appr = json.loads((REPO / "assets/vehicles" / asset / "approval.json").read_text())
        for lod, dig in appr["approved_content_digest"].items():
            assert content_digest((REPO / "exports/glb" / f"{asset}.lod{lod}.glb").read_bytes()) == dig
