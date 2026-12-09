# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Cross-system compatibility: every consist's vehicles against the door animation contracts (integration 2026-12-09).

A passenger vehicle must either carry a doors contract the viewer can animate (1.0.0 leaf nodes or 1.1.0 doorway nodes
with panels) or be reported MISSING explicitly; it must never silently have no doors."""
import json
from pathlib import Path

import pytest

from geometry import train_position as tp

REPO = Path(__file__).resolve().parents[2]
CONSISTS = sorted(p.stem for p in (REPO / "specifications" / "consists").glob("*.json"))
SUPPORTED = {"1.0.0", "1.1.0"}          # viewer/js/doors.js
KNOWN_MISSING = {"go-transit.bilevel-cab-car"}   # OPEN_ISSUES OI-I4: doors variant needs Blender


@pytest.mark.parametrize("cid", CONSISTS)
def test_every_passenger_vehicle_has_doors_or_explicit_status(cid):
    pos = tp.build_positioning(cid)
    for v in pos["vehicles"]:
        st = v["doors_status"]
        if v["doors"]:
            assert v["doors"]["contract_version"] in SUPPORTED and st.startswith("contract")
            assert v["doors"]["leaves"], (cid, v["spec"])
        elif st.startswith("MISSING"):
            assert v["spec"] in KNOWN_MISSING, f"{v['spec']} in {cid} has no doors contract and is not a known gap"
        else:
            assert st.startswith("none expected"), (cid, v["spec"], st)


@pytest.mark.parametrize("cid", CONSISTS)
def test_committed_positioning_matches_build(cid):
    p = REPO / "viewer" / "data" / f"{cid}.positioning.json"
    assert p.exists(), f"run scripts/export_train_positioning.py {cid}"
    assert json.loads(p.read_text()) == json.loads(json.dumps(tp.build_positioning(cid)))


def test_contract_versions_are_documented_in_metadata():
    for m in sorted((REPO / "assets" / "vehicles").glob("*/metadata.json")):
        d = json.loads(m.read_text()).get("doors")
        if d:
            assert d["contract_version"] in SUPPORTED, m
            nodes = [lf["node"] for lf in d["leaves"]]
            assert len(nodes) == len(set(nodes)), m
