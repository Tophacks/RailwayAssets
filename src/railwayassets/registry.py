# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Programmatic discovery of assets and specifications.

External applications load ``assets/manifest.json`` (machine-readable registry) and
``specifications/vehicles/<id>.json`` without needing Blender.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import REPO_ROOT

SPEC_ROOT = REPO_ROOT / "specifications"
MANIFEST = REPO_ROOT / "assets" / "manifest.json"


def load_manifest(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or MANIFEST).read_text())


def vehicle_spec_path(spec_id: str, spec_root: str | Path | None = None) -> Path:
    p = Path(spec_id)
    if p.suffix == ".json" and p.exists():
        return p
    return Path(spec_root or SPEC_ROOT) / "vehicles" / f"{spec_id}.json"


def load_vehicle_spec(spec_id: str, spec_root: str | Path | None = None):
    from railwayassets.physics.core.parameters import VehicleSpec
    return VehicleSpec.load(vehicle_spec_path(spec_id, spec_root))


def load_consist(consist_id: str, spec_root: str | Path | None = None):
    from railwayassets.physics.core.consist import Consist
    root = Path(spec_root or SPEC_ROOT)
    p = Path(consist_id)
    if not (p.suffix == ".json" and p.exists()):
        p = root / "consists" / f"{consist_id}.json"
    return Consist.from_file(p, root)


def list_vehicle_specs(spec_root: str | Path | None = None) -> list[str]:
    return sorted(p.stem for p in (Path(spec_root or SPEC_ROOT) / "vehicles").glob("*.json"))


SCHEMA_ROOT = REPO_ROOT / "schemas"


def schema_validator(name: str):
    """Return a jsonschema validator for ``schemas/<name>`` with cross-file $refs resolved."""
    import jsonschema
    from referencing import Registry, Resource

    resources = []
    for p in SCHEMA_ROOT.glob("*.json"):
        s = json.loads(p.read_text())
        resources.append((s["$id"], Resource.from_contents(s)))
    registry = Registry().with_resources(resources)
    schema = json.loads((SCHEMA_ROOT / name).read_text())
    cls = jsonschema.validators.validator_for(schema)
    return cls(schema, registry=registry)
