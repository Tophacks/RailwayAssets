# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("pyproj")
from geospatial import crs, layers, pipeline as P  # noqa: E402
from geospatial.segments import SEGMENTS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CORRIDOR = [(-75.69, 45.42), (-76.0, 44.9), (-77.5, 44.1), (-79.38, 43.64), (-80.5, 43.45), (-82.39, 42.96)]


def test_frame_round_trip_and_scale():
    for lon, lat in CORRIDOR:
        f = crs.SegmentFrame(lon + 0.3, lat)
        x, y = f.fwd(lon, lat)
        lo, la = f.inv(x, y)
        assert crs.geodesic_m((lon, lat), (lo, la)) < 1e-6
        assert abs(f.scale_factor(lon, lat) - 1.0) < 1e-4


def test_length_matches_geodesic_where_a_tangent_plane_does_not():
    a, b = (-75.69, 45.42), (-76.0173536, 44.9057842)
    f = crs.SegmentFrame.around([a, b])
    (x0, y0), (x1, y1) = f.fwd(*a), f.fwd(*b)
    assert abs(math.hypot(x1 - x0, y1 - y0) - crs.geodesic_m(a, b)) / crs.geodesic_m(a, b) < 5e-5


def test_corridor_crosses_two_utm_zones_and_network_frame_is_continuous():
    assert {crs.utm_zone(lo) for lo, _ in CORRIDOR} == {17, 18}
    for lon, lat in CORRIDOR:
        x, y = crs.to_network(lon, lat)
        lo, la = crs.from_network(x, y)
        assert crs.geodesic_m((lon, lat), (lo, la)) < 1e-3
    with pytest.raises(ValueError):
        crs.utm_epsg(-100.0)


def test_cleaning_removes_invalid_and_duplicate_geometry_without_editing_coordinates():
    f = lambda c, **p: {"type": "Feature", "properties": p, "geometry": {"type": "LineString", "coordinates": c}}  # noqa: E731
    feats = [f([[-76, 45], [-76, 45], [-76.001, 45.001], [float("nan"), 45]], nid="a"),
             f([[-76.001, 45.001], [-76, 45]], nid="dup-reversed"), f([[-76, 45]], nid="degenerate")]
    segs, rep = P.clean_segments(feats)
    assert len(segs) == 1 and segs[0].coords == [(-76, 45), (-76.001, 45.001)]
    assert rep["consecutive_duplicate_points"] == 1 and rep["invalid_coordinates"] == 1
    assert rep["duplicate_segments"] == 1 and rep["degenerate_segments"] == 1


@pytest.fixture(scope="module")
def sfb():
    spec = next(s for s in SEGMENTS if s["id"] == "smiths-falls-brockville")
    return P.build_nrwn(spec, terrain=None)


def test_nrwn_segment_is_continuous_connected_and_within_source_accuracy(sfb):
    q = sfb["quality"]
    assert q["ambiguity"]["route_endpoints_connected"]
    assert q["fit"]["max_dev_m"] <= 10.0 and q["fit"]["end_gap_m"] < 0.5
    rows = sfb["samples"]["rows"]
    assert all(b[0] > a[0] for a, b in zip(rows, rows[1:]))
    assert all(r[6] is not None for r in rows)
    assert sfb["geometry_class"] == "nrwn-centreline-fitted" and "NOT surveyed" in sfb["track_model"]
    assert {j["kind"] for j in sfb["junctions"]} & {"siding-connection", "junction"}
    assert sfb["samples"]["z_terrain_m"] == [None] * len(rows)         # terrain was not requested: never invented


def test_length_is_geodesic_length(sfb):
    rows = sfb["samples"]["rows"]
    from pyproj import Geod
    g = Geod(ellps="GRS80").line_length([r[1] for r in rows], [r[2] for r in rows])
    assert abs(g - sfb["length_m"]) / g < 5e-4


def test_fallback_is_labelled_and_claims_no_curvature_or_elevation():
    spec = next(s for s in SEGMENTS if s["id"] == "georgetown-kitchener")
    st = {"Georgetown": (-79.91889, 43.65528), "Guelph": (-80.24694, 43.54417), "Kitchener": (-80.49306, 43.45556)}
    r = P.build_fallback(spec, st, None, 54.37)
    assert r["geometry_class"] == "fallback-station-polyline" and r["track_model"].startswith("NONE")
    assert all(x[6] is None for x in r["samples"]["rows"]) and all(z is None for z in r["samples"]["z_terrain_m"])
    assert r["quality"]["sourced_over_geometry_ratio"] > 1.0          # chords can never exceed the track


def test_osm_converter_extracts_the_layers():
    xml = """<osm><node id="1" lon="-76.0" lat="45.0"/><node id="2" lon="-76.001" lat="45.0"/><node id="3" lon="-76.001" lat="45.001"/>
    <node id="4" lon="-76.0" lat="45.001"/><node id="5" lon="-76.0005" lat="45.0005"><tag k="railway" v="level_crossing"/></node>
    <way id="10"><nd ref="1"/><nd ref="2"/><tag k="highway" v="residential"/></way>
    <way id="11"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/><tag k="building" v="yes"/></way>
    <way id="12"><nd ref="1"/><nd ref="4"/><tag k="waterway" v="stream"/></way>
    <way id="13"><nd ref="1"/><nd ref="3"/><tag k="railway" v="rail"/><tag k="bridge" v="yes"/></way></osm>"""
    L = layers.osm_xml_to_layers(xml)
    assert [len(L[k]["features"]) for k in ("roads", "buildings", "waterways", "level_crossings", "bridges", "rail")] == [1, 1, 1, 1, 1, 1]
    for k in layers.LAYERS:
        assert layers.validate_layer(L[k], k) == []
    assert "OpenStreetMap" in L["roads"]["attribution"]


def test_committed_export_passes_independent_verification():
    export = ROOT / "exports" / "geospatial" / "1.0.0"
    if not (export / "manifest.json").exists():
        pytest.skip("export not built")
    r = subprocess.run([sys.executable, str(ROOT / "scripts/verify_geospatial.py"), str(export)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-3000:]


def test_geo_export_1_1_0_never_exposes_fallback_as_track_geometry():
    import json
    d = ROOT / "exports" / "geospatial" / "1.1.0"
    man = json.loads((d / "manifest.json").read_text())
    assert man["schema"] == "railwayassets.geo-export/1.1.0"
    for m in man["segments"]:
        seg = json.loads((d / m["file"]).read_text())
        if seg["geometry_class"].startswith("nrwn"):
            assert seg["usable_as_track_geometry"] is True and seg["samples"]
        else:
            assert seg["usable_as_track_geometry"] is False and seg["samples"] is None
            assert seg["schematic_connector"]["usable_as_track_geometry"] is False
            assert all(len(r) == 3 for r in seg["schematic_connector"]["rows"])      # no x/y, heading or curvature to misuse


def test_geo_d1_migration_is_a_scale_not_a_displacement():
    from geospatial import migrate
    t = migrate.chainage_table("corridor/data/smiths_falls_ottawa.alignment.json")
    assert abs(t["scale_geodesic_over_plane"] - 1.000846) < 2e-5
    assert t["plane_round_trip_max_m"] < 1e-6
    ch = [r[1] for r in t["rows"]]
    assert ch == sorted(ch)
    from geospatial import export as E
    from geospatial import pipeline as P
    from geospatial.segments import SEGMENTS
    v = E._vs_validated(P.build_nrwn(SEGMENTS[0], None), SEGMENTS[0])
    assert v["max_distance_m"] < 1.5                       # positions agree; the earlier "~12 m" was a sampling artefact
