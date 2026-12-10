# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""docs/INTERFACE.md must describe the code as it is: every schema id it names is produced somewhere, every file and
function it names exists, and the interface version matches railwayassets.registry.INTERFACE_VERSION."""
import importlib
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DOC = (REPO / "docs" / "INTERFACE.md").read_text()
SCHEMA_IDS = sorted(set(re.findall(r"railwayassets\.[a-z0-9-]+/\d+\.\d+\.\d+", DOC)))
SEARCH = [p for g in ("corridor/*.py", "geometry/*.py", "passengers/*.py", "viewer/js/*.js", "scripts/*.py", "railnet/*.py", "railnet/data/lines.json",
                      "corridor/data/transitops/index.json", "passengers/data/*.json", "passengers/data/stations/index.json")
          for p in REPO.glob(g)]
CORPUS = "\n".join(p.read_text(errors="ignore") for p in SEARCH)


def test_interface_version():
    from railwayassets import registry
    assert f"version {registry.INTERFACE_VERSION}" in DOC.splitlines()[0]
    assert json.loads((REPO / "assets/manifest.json").read_text())["data_products"]["interface"]["version"] == registry.INTERFACE_VERSION


@pytest.mark.parametrize("sid", SCHEMA_IDS)
def test_schema_ids_are_produced(sid):
    assert sid in CORPUS, f"{sid} named in docs/INTERFACE.md but not produced by any module or data file"


@pytest.mark.parametrize("path", sorted(set(re.findall(r"`((?:assets|specifications|corridor|corridor_demo|passengers|viewer|geometry|signalling|generators|physics|schemas|experiments|docs|railnet)/[A-Za-z0-9_./-]+\.(?:json|py|js|md))`", DOC))))
def test_named_files_exist(path):
    assert (REPO / path).exists(), path


@pytest.mark.parametrize("mod,names", [
    ("railwayassets.registry", ["load_manifest", "list_assets", "get_asset", "asset_glb", "list_consists", "load_vehicle_spec", "load_consist"]),
    ("geometry.train_position", ["build_positioning", "place_train", "door_positions", "platform_summary",
                                 "s_front_for_leading_end", "s_front_centred_on", "doors_status"]),
    ("generators.infrastructure.yard_layout", ["service_plan", "fits", "build_yard"]),
    ("generators.infrastructure.yard_spec", ["yard_from_spec", "capacity_report"]),
    ("signalling.aspects", ["Aspect", "cascade"]),
    ("signalling.interlocking", ["Interlocking"]),
    ("signalling.system", ["SignalSystem", "occupied_edges", "edges_covered"]),
    ("railwayassets.physics", ["Simulation"]),
    ("railwayassets.glb", ["content_digest"]),
    ("railnet.build", ["build", "RailNet"]),
    ("railnet.operation", ["plan_path", "routes_on_path", "set_routes", "signals_on_path", "movement_authority", "run"]),
    ("railnet.export", ["build_document", "write"]),
])
def test_python_api_exists(mod, names):
    m = importlib.import_module(mod)
    for n in names:
        assert hasattr(m, n), f"{mod}.{n}"


@pytest.mark.parametrize("js,names", [
    ("viewer/js/train_position.js", ["placeTrain", "doorPositions", "platformSummary", "sFrontForLeadingEnd", "sFrontCentredOn", "sFrontForDoor", "facesOnRoute"]),
    ("viewer/js/doors.js", ["doorTranslation", "stepDoor", "animatedNodes"]),
])
def test_js_api_exists(js, names):
    src = (REPO / js).read_text()
    for n in names:
        assert re.search(rf"export (?:const|function) {n}\b", src), f"{js}: {n}"


def test_interlocking_methods():
    from signalling.interlocking import Interlocking
    from signalling.system import SignalSystem
    for n in ("define_route", "request", "release", "can_move_switch", "move_switch", "conflicts", "locked_switches"):
        assert hasattr(Interlocking, n)
    for n in ("aspect", "aspects"):
        assert hasattr(SignalSystem, n)
