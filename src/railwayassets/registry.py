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


INTERFACE_VERSION = "1.2.0"     # docs/INTERFACE.md (1.1.0: connected network export, railnet)


def list_assets(kind: str | None = None, visual: str | None = None, manifest: dict | None = None) -> list[dict]:
    """Manifest rows, optionally filtered by ``kind`` (e.g. "station", "coach", "yard") and visual status
    (e.g. "FOUNDER APPROVED"). Each row has id, kind, glb (list of repo-relative paths), status and classification."""
    rows = (manifest or load_manifest())["assets"]
    return [r for r in rows if (kind is None or r["kind"] == kind)
            and (visual is None or r.get("classification", {}).get("visual", r.get("status")) == visual)]


def get_asset(asset_id: str, manifest: dict | None = None) -> dict:
    for r in (manifest or load_manifest())["assets"]:
        if r["id"] == asset_id:
            return r
    raise KeyError(asset_id)


def asset_glb(asset_id: str, lod: int = 0, variant: str | None = None, manifest: dict | None = None) -> Path:
    """Absolute path of an asset's GLB (LOD index into its glb list, or a variant's list)."""
    r = get_asset(asset_id, manifest)
    files = r["variants"][variant]["glb"] if variant else r["glb"]
    return REPO_ROOT / files[min(lod, len(files) - 1)]


def list_consists(manifest: dict | None = None) -> list[dict]:
    return list((manifest or load_manifest()).get("consists", []))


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
