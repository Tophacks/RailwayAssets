# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Clearance geometry: closed-form checks on box vehicles, then the approved assets."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from railwayassets.geometry.clearance import (ConsistVehicle, VehicleGeometry, consist_clearance, curve_alignment,
                                              densify, lateral_offset, place_body, polygon_gap, throw_on_radius)

REPO = Path(__file__).resolve().parents[2]


def box(L, W, spacing=0.05):
    return densify(np.array([[L / 2, W / 2], [-L / 2, W / 2], [-L / 2, -W / 2], [L / 2, -W / 2]]), spacing)


@pytest.mark.parametrize("R", [1000.0, 300.0, 150.0, 90.0])
def test_box_throws_match_closed_form(R):
    L, W, tc = 25.0, 3.0, 17.0
    t = throw_on_radius(box(L, W), tc, R)
    d = math.sqrt(R * R - (tc / 2) ** 2)
    assert t["centre_throw"] == pytest.approx(R - d)
    assert t["inside"] == pytest.approx(R - (d - W / 2), abs=1e-9)            # mid-side point on the inside
    assert t["outside"] == pytest.approx(math.hypot(L / 2, d + W / 2) - R, abs=1e-9)  # outer end corner


@pytest.mark.parametrize("R", [300.0, 120.0])
def test_placed_box_on_arc_agrees_with_closed_form(R):
    L, W, tc = 25.0, 3.0, 17.0
    al = curve_alignment(R, arc_length=200.0, tangent=100.0)
    s = 200.0                                                # well inside the arc
    pts = place_body(box(L, W), al, s, tc)
    offs = np.array([lateral_offset(al, p, s)[0] for p in pts])
    # vehicle_pose spaces the pivots tc apart in ARC length, so their chord is 2R sin(tc/2R) (<1 mm shorter here)
    t = throw_on_radius(box(L, W), 2 * R * math.sin(tc / (2 * R)), R)
    assert offs.max() == pytest.approx(t["inside"], abs=1e-6)
    assert -offs.min() == pytest.approx(t["outside"], abs=1e-6)


def test_lateral_offset_on_arc_and_tangent():
    R = 200.0
    al = curve_alignment(R, arc_length=300.0, tangent=100.0)
    tp = al.at(250.0)
    n = np.array([-math.sin(tp.heading), math.cos(tp.heading)])
    for off in (-2.0, 0.0, 1.5):
        o, s = lateral_offset(al, np.array([tp.x, tp.y]) + off * n, 240.0)
        assert o == pytest.approx(off, abs=1e-8) and s == pytest.approx(250.0, abs=1e-6)
    o, s = lateral_offset(al, np.array([50.0, -0.7]), 40.0)
    assert o == pytest.approx(-0.7) and s == pytest.approx(50.0)


def test_polygon_gap_separation_and_overlap():
    a = box(2.0, 2.0, spacing=math.inf)
    assert polygon_gap(a, a + [3.0, 0.0]) == pytest.approx(1.0)
    assert polygon_gap(a, a + [3.0, 3.0]) == pytest.approx(math.sqrt(2.0))
    assert polygon_gap(a, a + [1.5, 0.0]) == pytest.approx(-0.5)


# ----------------------------------------------------------------------------- approved assets
@pytest.fixture(scope="module")
def consist():
    data = json.loads((REPO / "viewer/data/via-rail.venture-standard-6.json").read_text())
    geoms, out = {}, []
    for v in data["vehicles"]:
        a = v["spec"]
        if a not in geoms:
            geoms[a] = VehicleGeometry.from_glb(REPO / f"exports/glb/{a}.lod0.glb")
        g = json.loads((REPO / f"specifications/vehicles/{a}.json").read_text())["geometry"]
        out.append(ConsistVehicle(a, g["length_over_couplers"]["value"], g["truck_centres"]["value"], geoms[a], v["reversed"]))
    return out


def test_consist_gaps_on_tangent_equal_end_geometry(consist):
    r = consist_clearance(consist, curve_alignment(math.inf, 300.0, 200.0), [300.0])
    assert r["min_gap"][0] == pytest.approx(0.565, abs=0.01)                 # locomotive - coach
    assert r["min_gap"][1:] == pytest.approx([0.75] * 4, abs=0.01)          # Venture - Venture
    assert max(r["max_coupler_face_offset"]) < 1e-9 and max(r["max_relative_yaw_deg"]) < 1e-9


@pytest.mark.parametrize("R", [300.0, 150.0, 90.0])
def test_consist_rigid_outlines_stay_apart_on_curves(consist, R):
    al = curve_alignment(R, arc_length=250.0, tangent=200.0)
    r = consist_clearance(consist, al, np.arange(200.0, al.length - 40.0, 10.0))
    assert min(r["min_gap"]) > 0.3
    # the swept envelope widens as the radius drops, but stays below half a car width + centre throw + 0.2 m
    for v, left in zip(consist, r["envelope_left"]):
        assert left < 1.65 + (R - math.sqrt(R * R - (v.truck_centres / 2) ** 2)) + 0.2
