# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Yard layout geometry, the planning-level functional model, spec sourcing rules and built assets."""
import json
import math
from pathlib import Path

import pytest

from generators.infrastructure import yard_layout as yl
from generators.infrastructure import yard_spec as ys

REPO = Path(__file__).resolve().parents[2]
IDS = ys.yard_ids()
SOURCES = json.loads((REPO / "references" / "sources.json").read_text())["sources"]


def params(d, path=()):
    if isinstance(d, dict) and "value" in d and "status" in d:
        yield path, d
    elif isinstance(d, dict):
        for k, v in d.items():
            yield from params(v, path + (k,))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from params(v, path + (i,))


def test_all_yards_present():
    assert len(IDS) == 19
    assert {"go.willowbrook-rmf", "go.whitby-rmf", "via.toronto-maintenance-centre"} <= set(IDS)


# ---- geometry ----
def test_frog_angle():
    assert yl.frog_angle(8) == pytest.approx(2 * math.atan(1 / 16))
    assert math.degrees(yl.frog_angle(8)) == pytest.approx(7.15, abs=0.01)
    with pytest.raises(ValueError):
        yl.frog_angle(0)


def test_branch_geometry_closes():
    g = yl.branch_geometry(8, 150.0, 4.5)
    a = g["alpha"]
    lateral = 2 * 150.0 * (1 - math.cos(a)) + g["straight"] * math.sin(a)
    assert lateral == pytest.approx(4.5, abs=1e-9)
    assert g["dx"] == pytest.approx(2 * 150 * math.sin(a) + g["straight"] * math.cos(a))
    with pytest.raises(ValueError):
        yl.branch_geometry(8, 150.0, 1.0)          # tracks too close for two arcs


def test_build_yard_alternates_and_orders():
    y = yl.build_yard("t", [("stabling", 4)], 8, 150.0, 7.35, 45.0, 1200.0)
    assert [t.side for t in y.tracks] == [-1, 1, -1, 1]
    assert [t.offset for t in y.tracks] == pytest.approx([7.35, 7.35, 14.7, 14.7])
    assert [t.x_turnout for t in y.tracks] == pytest.approx([40, 85, 130, 175])
    with pytest.raises(ValueError):
        yl.build_yard("t", [("stabling", 4)], 8, 150.0, 7.35, 45.0, 100.0)    # no length left
    with pytest.raises(ValueError):
        yl.build_yard("t", [("nonsense", 1)], 8, 150.0, 7.35, 45.0, 1200.0)


def test_fixed_track_length_staggers_ends():
    y = yl.build_yard("t", [("stabling", 3)], 8, 150.0, 7.35, 45.0, 0.0, track_length=500.0)
    assert all(t.length == 500.0 for t in y.tracks)
    assert y.x_end == pytest.approx(max(t.x_parallel + 500 for t in y.tracks))


# ---- functional model ----
def toy():
    return yl.build_yard("t", [("inspection", 1), ("fuelling", 1), ("wash", 1), ("stabling", 3)], 8, 150.0, 7.35, 45.0, 0.0, track_length=730.0)


def test_capacity():
    y = toy()
    assert y.capacity(y.of_role("stabling")[0].id, 353.321) == 2          # (730 - 5) // (353.321 + 5)
    assert y.capacity(y.of_role("stabling")[0].id, 400.0) == 1
    assert y.capacity(y.of_role("stabling")[0].id, 800.0) == 0
    assert y.total_capacity("stabling", 353.321) == 6


def test_route():
    y = toy()
    a, b = y.tracks[0], y.tracks[3]
    r = y.route(a.id, b.id)
    assert r["path"] == [a.id, "lead", b.id] and r["reversals"] == 1 and r["turnouts"] == 2
    assert r["distance"] == pytest.approx(a.path_to_parallel + (b.x_turnout - a.x_turnout) + b.path_to_parallel)
    assert y.route(a.id, a.id)["distance"] == 0
    assert y.route("lead", b.id)["distance"] == pytest.approx(b.x_turnout + b.path_to_parallel)
    assert y.route(a.id, b.id)["distance"] == pytest.approx(y.route(b.id, a.id)["distance"])


def test_service_plan_orders_and_is_deterministic():
    y = toy()
    units = [(f"U{i}", i * 600.0, 353.321) for i in range(4)]
    d = dict(inspection=1800, fuelling=900, wash=600)
    r1 = yl.service_plan(y, units, d, 4.0)
    r2 = yl.service_plan(y, units, d, 4.0)
    assert [(e.unit, e.activity, e.track, e.start, e.end) for e in r1["events"]] == [(e.unit, e.activity, e.track, e.start, e.end) for e in r2["events"]]
    assert r1["unserved"] == [] and set(r1["finish"]) == {"U0", "U1", "U2", "U3"}
    for u in r1["finish"]:
        ev = [e for e in r1["events"] if e.unit == u]
        assert [e.activity for e in ev] == ["inspection", "fuelling", "wash", "stabling"]
        assert all(a.end <= b.start + 1e-9 for a, b in zip(ev, ev[1:]))      # a unit is never in two places
        assert ev[0].start >= dict((n, a) for n, a, _ in units)[u]
    ins = sorted((e for e in r1["events"] if e.activity == "inspection"), key=lambda e: e.start)
    cap = y.capacity(y.of_role("inspection")[0].id, 353.321)                  # the single inspection track holds only this many units at once
    assert cap == 2
    for e in ins:
        assert sum(1 for o in ins if o.start <= e.start + 1e-9 < o.end) <= cap      # concurrency peaks at some stay's start


def test_service_plan_reports_unserved_when_full():
    y = yl.build_yard("t", [("stabling", 1)], 8, 150.0, 7.35, 45.0, 0.0, track_length=730.0)      # holds 2 units
    r = yl.service_plan(y, [(f"U{i}", 0.0, 353.321) for i in range(3)], {}, 4.0)
    assert len(r["finish"]) == 2 and r["unserved"] == ["U2"]


def test_service_plan_skips_missing_facility():
    y = yl.build_yard("t", [("stabling", 2)], 8, 150.0, 7.35, 45.0, 0.0, track_length=730.0)
    r = yl.service_plan(y, [("U0", 0.0, 353.321)], dict(wash=600), 4.0)
    assert [e.activity for e in r["events"]] == ["stabling"]


# ---- specs ----
@pytest.mark.parametrize("yid", IDS)
def test_sourcing_rules(yid):
    s = ys.load_yard_spec(yid)
    assert s["status"] != "FOUNDER APPROVED" and "NOT a survey" in s["status_note"]
    n = 0
    for path, p in params(s):
        n += 1
        assert p["status"] in s["status_values"] and "unit" in p, path
        if p["status"] == "sourced":
            assert p["sources"] and all(x in SOURCES for x in p["sources"]), path
        if p["status"] == "assumed":
            assert not p["sources"], path
    assert n > 10
    assert s["layout"]["frog_number"]["status"] == "assumed" and s["layout"]["lead_radius"]["status"] == "assumed"
    assert s["layout"]["groups"]["status"] == "assumed"
    assert "logos" in s["branding"]
    assert s["functions"] and all(f["track_role"] in yl.ROLES for f in s["functions"])


@pytest.mark.parametrize("yid", IDS)
def test_yard_from_spec_and_capacity(yid):
    s = ys.load_yard_spec(yid)
    y = ys.yard_from_spec(s)
    assert len(y.tracks) == sum(c for _, c in ys.v(s, "layout", "groups"))
    assert all(t.length == pytest.approx(ys.v(s, "layout", "track_length")) for t in y.tracks)
    rep = ys.capacity_report(s, y)
    assert rep["ok"]
    r = yl.service_plan(y, ys.units(s, min(3, rep["model"])), ys.dwell(s), ys.v(s, "service", "speed"), ys.v(s, "layout", "unit_gap"))
    assert r["unserved"] == []


def test_sourced_capacities_are_reproduced():
    for yid, n in (("go.willowbrook-rmf", 21), ("go.whitby-rmf", 22)):
        s = ys.load_yard_spec(yid)
        assert s["facts"]["storage_capacity"]["value"] == n
        assert ys.capacity_report(s)["model"] >= n
    s = ys.load_yard_spec("go.whitby-rmf")
    assert ys.capacity_report(s)["model"] == 22


def test_standard_values_used():
    s = ys.load_yard_spec("go.willowbrook-rmf")
    assert ys.v(s, "layout", "unit_length") == 353.321 and s["layout"]["unit_length"]["status"] == "sourced"
    assert ys.v(s, "layout", "track_spacing") == 7.35 and "metrolinx-rmf-std-001" in s["layout"]["track_spacing"]["sources"]
    assert ys.v(s, "layout", "maintenance_bay_length") == 364.0


def test_layover_facts_not_overstated():
    h = ys.load_yard_spec("go.heritage-road-layover")
    assert "under construction" in ys.v(h, "facts", "status") and ys.v(h, "facts", "max_cars") == 12
    g = ys.load_yard_spec("go.georgetown-layover")
    assert g["layout"]["unit_length"]["status"] == "assumed" and ys.v(g, "facts", "twelve_car_storage") is False


# ---- built assets ----
# Only the geometry test below needs Blender. A module-level importorskip here used to skip the whole file
# (including the planner tests above) whenever bpy was missing, so the yard model never ran in plain Python.
try:
    import bpy  # noqa: F401
    HAVE_BPY = True
except ImportError:
    HAVE_BPY = False
needs_bpy = pytest.mark.skipif(not HAVE_BPY, reason="needs Blender (bpy)")


@pytest.mark.parametrize("yid", IDS)
def test_built_yard_metadata(yid):
    from railwayassets.registry import schema_validator
    m = json.loads((REPO / "assets" / "stations" / "yards" / yid / "metadata.json").read_text())
    assert not list(schema_validator("asset-metadata.schema.json").iter_errors(m))
    assert m["status"] in ("AWAITING VISUAL REVIEW", "FOUNDER APPROVED") and m["category"] == "yard"
    assert m["dimension_checks"] and all(c["passed"] for c in m["dimension_checks"])
    tris = [l["triangles"] for l in m["lods"]]
    assert tris[0] > tris[1] > tris[2] > 0
    for l in m["lods"]:
        f = REPO / l["file"]
        assert f.exists() and f.stat().st_size == l["bytes"]


@needs_bpy
@pytest.mark.parametrize("yid", ["go.heritage-road-layover", "via.toronto-maintenance-centre"])
def test_built_geometry_matches_spec(yid):
    import numpy as np
    from generators.core import bl
    from generators.infrastructure import yard_builder as yb
    bl.reset_scene()
    _, info = yb.build(yid, 0)
    y = info["yard"]
    ob = bpy.data.objects["yard_tracks"]
    co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    assert co[:, 2].max() <= 0.001 and co[:, 2].min() >= -0.76                    # top of rail is z = 0
    for t in y.tracks:                                                           # ballast reaches the end of every track at its lateral offset
        xe = t.x_parallel + t.length
        sel = co[(np.abs(co[:, 0] - xe) < 0.5) & (np.abs(co[:, 1] - t.side * t.offset) < 3.0)]
        assert len(sel) and abs(0.5 * (sel[:, 1].min() + sel[:, 1].max()) - t.side * t.offset) < 0.05
    assert co[:, 0].max() == pytest.approx(y.x_end, abs=1.0)


def test_layover_capacity_equals_sourced_trains():
    for yid in IDS:
        s = ys.load_yard_spec(yid)
        if s["yard_kind"] == "layover" and "trains_stored" in s["facts"]:
            assert ys.capacity_report(s)["model"] == s["facts"]["trains_stored"]["value"], yid
