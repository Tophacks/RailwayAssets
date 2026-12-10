# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json

import pytest

from corridor import smiths_falls_ottawa as m


def test_saved_alignment_matches_rebuild_from_committed_extract():
    # Compared to 1e-9 relative, not bit-for-bit: the least-squares fit differs in the last floating-point digit
    # between numpy/scipy builds (observed 40.000061491642214 vs ...223), which is not an engineering change.
    doc, _ = m.build()
    saved = json.loads(m.OUT.read_text())
    assert saved["quality"] == pytest.approx(doc["quality"], rel=1e-9, abs=1e-12)
    assert len(saved["elements"]) == len(doc["elements"])
    for a, b in zip(saved["elements"], doc["elements"]):
        assert a[0] == b[0] and a[1:] == pytest.approx(b[1:], rel=1e-9, abs=1e-12)


def test_corridor_facts_and_honesty_flags():
    d = json.loads(m.OUT.read_text())
    assert 64_000 < d["quality"]["length_m"] < 67_000                       # ~65 km corridor
    assert d["quality"]["p95_dev_m"] < 3.0 and d["quality"]["max_heading_jump_deg"] < 1.0
    st = {s["name"]: s for s in d["stations"]}
    assert st["Smiths Falls"]["chainage_m"] < 100 and st["Ottawa"]["chainage_m"] > d["quality"]["length_m"] - 100
    assert 40_000 < st["Fallowfield"]["chainage_m"] < 55_000 and st["Fallowfield"]["offset_from_centreline_m"] < 20
    assert d["status"]["elevation"] == "blocked" and d["status"]["speed_restrictions"] == "blocked"
    assert "NOT verified" in d["status"]["tracks_sidings_turnouts"]
    assert d["source"]["data_limits"]["num_tracks_values"] == [1]


def test_alignment_loads_into_geometry_alignment():
    al = m.load_alignment()
    p = al.at(1000.0)
    assert al.length > 64_000 and abs(al.elevation(al.length)) == 0
    assert abs(al.at(0).x - al.at(0.01).x) < 0.1 and p is not None
