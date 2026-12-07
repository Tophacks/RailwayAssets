# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
IDS = ["via-rail.smiths-falls-station-generic", "via-rail.fallowfield-station-generic"]
SRC = json.loads((REPO / "references/sources.json").read_text())["sources"]


def params(d, path=()):
    if isinstance(d, dict) and "status" in d and ("value" in d or d["status"] == "blocked"):
        yield path, d
    elif isinstance(d, dict):
        for k, v in d.items():
            yield from params(v, path + (k,))


@pytest.mark.parametrize("sid", IDS)
def test_spec_status_rules(sid):
    spec = json.loads((REPO / f"specifications/stations/{sid}.json").read_text())
    n = 0
    for path, p in params({k: spec[k] for k in ("layout", "platform", "furniture")}):
        n += 1
        assert p["status"] in spec["status_values"], path
        for s in p["sources"]:
            assert s in SRC, (path, s)
        if p["status"] == "sourced":
            assert p["sources"], path
        if p["status"] == "estimated":
            assert p.get("method"), path
        if p["status"] == "assumed":
            assert not p["sources"], path
        if p["status"] == "blocked":
            assert "value" not in p, path
    assert n >= 8
    assert spec["layout"]["actual_platform_length"]["status"] == "blocked"
    assert spec["layout"]["platform_length"]["status"] == "estimated" and spec["layout"]["platform_length"]["value"] == 160.0


@pytest.mark.parametrize("sid,counts,ntr", [(IDS[0], {"side": 1}, 1), (IDS[1], {"side": 1, "island": 1}, 2)])
def test_built_assets_match_sourced_counts(sid, counts, ntr):
    m = json.loads((REPO / f"assets/stations/{sid}/metadata.json").read_text())
    assert m["status"] == "AWAITING VISUAL REVIEW"
    assert all(c["passed"] for c in m["dimension_checks"])
    by = {c["name"]: c for c in m["dimension_checks"]}
    for k, v in counts.items():
        assert by[f"{k}_platform_count"]["model"] == v
    assert by["track_count"]["model"] == ntr
    assert not any("metrolinx" in s for s in m["sources"])
    for lod in (0, 1, 2):
        assert (REPO / f"exports/glb/stations/{sid}.lod{lod}.glb").exists()
