# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import pytest

from corridor import network, ottawa_equipment as OE, ottawa_staff as S


@pytest.fixture(scope="module")
def cor():
    return network.build()


def test_inventory_counts_follow_layout(cor):
    inv = OE.inventory(cor)
    by = {i["item"]: i for i in inv["items"]}
    cp = cor.cps["OTT"]
    assert by["Switches (turnouts)"]["count"] == 2 * len(cp.ladder) == len(inv["point_machines"])
    assert by["Point machines"]["count"] == by["Switches (turnouts)"]["count"]
    assert by["Signals"]["count"] == 1 + len(cp.lateral)
    faces = sum(len(p.serves) for p in cp.platforms)
    assert by["Platform faces"]["count"] == faces
    assert by["Portable boarding steps"]["count"] == 0 and by["Portable boarding steps"]["basis"] == "founder"   # Venture has its own steps
    assert all(i["basis"] in ("layout", "model", "sourced", "founder", "rule") for i in inv["items"])
    assert "BLOCKED" in inv["status"]


def _doc():
    # a train arrives at low-level T4, is serviced and ends; another departs from level T1 with one route set
    ev = [
        {"t": 0.0, "train": "D1", "type": "spawn", "cp": "OTT", "track": 1, "facing": -1},
        {"t": 1000.0, "train": "D1", "type": "depart", "cp": "OTT"},
        {"t": 2000.0, "train": "U1", "type": "arrive", "cp": "OTT", "track": 4},
        {"t": 2600.0, "train": "U1", "type": "despawn", "cp": "OTT"},
    ]
    cars = [{"spec": "via-rail.siemens-scv42"}] + [{"spec": "via-rail.siemens-venture-coach"}] * 4 + [{"spec": "via-rail.siemens-venture-cab-car"}]
    return {"events": ev, "end_time_s": 4000.0, "consist": {"cars": cars}, "ottawa": {"log": [[995.0, "proceed", "D1-L", "D1"], [1010.0, "stop", "D1-L", "D1"]]}}


def test_staff_tasks_and_roster(cor):
    a = S.analyse(_doc(), cor)
    roles = [x["role"] for x in a["tasks"]]
    assert roles.count("dispatcher") == 1 and roles.count("signaller") == 1
    assert roles.count("car_cleaner") == S.CLEAN_CREW
    assert S.passenger_cars(_doc()) == 5
    assert roles.count("platform_aid") == 5                  # one aid per passenger car at low-level T4; none at level T1
    ro = a["roster"]
    assert ro["car_cleaner"]["posts"] == S.CLEAN_CREW and ro["dispatcher"]["posts"] == 1 and ro["signaller"]["posts"] == 1
    assert ro["platform_aid"]["posts"] == 5
    # every task has a person, and one person never does two overlapping tasks
    for p in {x["person"] for x in a["tasks"]}:
        ts = sorted((x for x in a["tasks"] if x["person"] == p), key=lambda x: x["start"])
        assert all(b["start"] >= c["end"] for c, b in zip(ts, ts[1:]))
    assert max(a["demand"]["profile"]["car_cleaner"]) == S.CLEAN_CREW
