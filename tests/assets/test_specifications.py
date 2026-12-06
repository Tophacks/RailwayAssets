# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json
from pathlib import Path

import jsonschema
import pytest

from railwayassets.registry import list_vehicle_specs, load_vehicle_spec, load_consist, SPEC_ROOT

ROOT = Path(__file__).resolve().parents[2]


from railwayassets.registry import schema_validator


@pytest.mark.parametrize("spec_id", list_vehicle_specs())
def test_vehicle_specs_validate_and_have_provenance(spec_id):
    raw = json.loads((SPEC_ROOT / "vehicles" / f"{spec_id}.json").read_text())
    schema_validator("vehicle-spec.schema.json").validate(raw)
    sources = json.loads((ROOT / "references" / "sources.json").read_text())["sources"]
    spec = load_vehicle_spec(spec_id)
    for name, p in spec.params.items():
        for src in p.sources:
            assert src in sources, f"{spec_id}:{name} cites unknown source {src}"
        if p.status in ("manufacturer_verified", "independently_documented"):
            assert p.sources, f"{name} claims {p.status} without a source"


@pytest.mark.parametrize("path", sorted((ROOT / "specifications" / "consists").glob("*.json")))
def test_consists_validate_and_load(path):
    schema_validator("consist.schema.json").validate(json.loads(path.read_text()))
    c = load_consist(str(path))
    assert c.n >= 2


def test_charger_key_figures_match_primary_sources():
    s = load_vehicle_spec("via-rail.siemens-scv42")
    assert s.get("geometry.length_over_couplers") == 21.793
    assert s.get("geometry.truck_centres") == 12.44
    assert s.get("propulsion.tractive_effort_max") == 290000.0
    assert s.param("propulsion.engine_rated_power").status == "manufacturer_verified"
    assert s.param("propulsion.transmission_efficiency").status == "estimated"
