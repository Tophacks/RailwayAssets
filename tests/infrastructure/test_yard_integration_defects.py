# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Regression tests for yard planner defects found during the v0.2 integration (docs/INTEGRATION_REPORT.md).

D-Y1 mixed-length capacity: a track's occupancy must be counted in metres (sum of unit lengths and gaps), not as a
     count of units of the arriving unit's length.
D-Y2 stale reservations: when a unit cannot complete its service plan, the reservations it took on earlier tracks
     must be released so they do not block later units.
"""
from generators.infrastructure import yard_layout as yl

GAP = 5.0


def _yard(groups, track_length):
    return yl.build_yard("t", groups, frog_number=8, lead_radius=200.0, track_spacing=4.5, turnout_pitch=30.0,
                         x_end=0.0, x_first_turnout=40.0, track_length=track_length)


def _occupied_length(stays):
    return GAP + sum(length + GAP for length in stays)


def test_mixed_lengths_never_overfill_a_track():
    # one 370 m stabling track: a 12-car GO unit (353.321 m + 2 gaps = 363.3 m) fills it; a 156 m unit must not also
    # be stabled there (before the fix it was: 2 units of 156 m "fit", and only the count of units was compared)
    y = _yard([("stabling", 1)], 370.0)
    plan = yl.service_plan(y, [("long", 0.0, 353.321), ("short", 60.0, 156.0)], dwell={}, speed=5.0, gap=GAP)
    assert plan["unserved"] == ["short"]
    on = [e for e in plan["events"] if e.track == y.tracks[0].id]
    assert len(on) == 1


def test_mixed_lengths_short_first_then_long_rejected():
    y = _yard([("stabling", 1)], 370.0)
    plan = yl.service_plan(y, [("short", 0.0, 156.0), ("long", 60.0, 353.321)], dwell={}, speed=5.0, gap=GAP)
    assert plan["unserved"] == ["long"]


def test_mixed_lengths_fill_exactly_by_metres():
    # 2 x 150 m + gaps = 5 + 2 * 155 = 315 m fits on 320 m; a third 150 m unit does not
    y = _yard([("stabling", 1)], 320.0)
    plan = yl.service_plan(y, [("a", 0.0, 150.0), ("b", 10.0, 150.0), ("c", 20.0, 150.0)], dwell={}, speed=5.0, gap=GAP)
    assert plan["unserved"] == ["c"]
    for t in y.tracks:
        stays = [150.0 for e in plan["events"] if e.track == t.id]
        assert _occupied_length(stays) <= t.length + 1e-9


def test_identical_lengths_unchanged_from_capacity():
    # for identical units the metre rule must agree with Yard.capacity (no behaviour change for existing yards)
    y = _yard([("stabling", 2)], 400.0)
    cap = y.total_capacity("stabling", 120.0, GAP)
    plan = yl.service_plan(y, [(f"u{i}", 10.0 * i, 120.0) for i in range(cap + 2)], dwell={}, speed=5.0, gap=GAP)
    assert len(plan["finish"]) == cap and len(plan["unserved"]) == 2


def test_failed_unit_releases_earlier_reservations():
    # inspection track is long enough for the long unit, the stabling track is not. The long unit is inspected
    # (reservation taken), then fails at stabling. Its inspection reservation must not delay the next unit.
    y = _yard([("inspection", 1), ("stabling", 1)], 300.0)
    y.tracks[0].length = 400.0                                         # inspection track longer than stabling
    dwell = {"inspection": 3600.0}
    plan = yl.service_plan(y, [("long", 0.0, 350.0), ("short", 10.0, 150.0)], dwell=dwell, speed=5.0, gap=GAP)
    assert plan["unserved"] == ["long"]
    short_insp = [e for e in plan["events"] if e.unit == "short" and e.activity == "inspection"][0]
    # without the stale reservation the short unit starts inspection as soon as it reaches the track
    move = y.route("lead", y.tracks[0].id)["distance"] / 5.0
    assert short_insp.start == 10.0 + move
    assert not [e for e in plan["events"] if e.unit == "long"]


def test_unserved_units_hold_no_reservation_afterwards():
    y = _yard([("inspection", 1), ("stabling", 1)], 160.0)
    y.tracks[0].length = 400.0
    units = [("big", 0.0, 300.0)] + [(f"s{i}", 100.0 + i, 150.0) for i in range(2)]
    plan = yl.service_plan(y, units, dwell={"inspection": 600.0}, speed=5.0, gap=GAP)
    assert "big" in plan["unserved"]
    assert "s0" in plan["finish"]
    assert plan.get("released", {}).get("big") is not None
