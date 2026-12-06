# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Provenance-aware specification parameters and vehicle specification loading.

Every engineering number used by the physics engine originates from a
specification JSON file (``specifications/``) where it is stored as::

    {"value": 21.793, "unit": "m", "status": "manufacturer_verified",
     "sources": ["siemens-alc42-datasheet-2024"], "uncertainty": {...}, ...}

Values are stored in SI. ``status`` is one of :data:`STATUSES`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .units import SI_UNITS

STATUSES = (
    "manufacturer_verified",
    "independently_documented",
    "experimentally_calibrated",
    "literature_derived",
    "estimated",
    "unknown",
)


class SpecificationError(ValueError):
    """Raised when a specification is malformed or a required parameter is unknown."""


@dataclass(frozen=True)
class Parameter:
    name: str
    value: float | None
    unit: str
    status: str
    sources: tuple[str, ...] = ()
    uncertainty: Mapping[str, Any] | None = None
    applicability: str | None = None
    notes: str | None = None

    @classmethod
    def from_json(cls, name: str, d: Mapping[str, Any]) -> "Parameter":
        if d.get("unit") not in SI_UNITS:
            raise SpecificationError(f"{name}: unit {d.get('unit')!r} is not a recognised SI unit")
        if d.get("status") not in STATUSES:
            raise SpecificationError(f"{name}: invalid status {d.get('status')!r}")
        v = d.get("value")
        if v is None and d["status"] != "unknown":
            raise SpecificationError(f"{name}: null value requires status 'unknown'")
        return cls(name, None if v is None else float(v), d["unit"], d["status"],
                   tuple(d.get("sources", ())), d.get("uncertainty"), d.get("applicability"), d.get("notes"))

    def bounds(self) -> tuple[float, float] | None:
        """Return (low, high) implied by the uncertainty record, if any."""
        u, v = self.uncertainty, self.value
        if not u or v is None:
            return None
        kind = u.get("kind")
        if kind == "absolute":
            return v - u["value"], v + u["value"]
        if kind == "relative":
            return v * (1 - u["value"]), v * (1 + u["value"])
        if kind == "range":
            return u["low"], u["high"]
        return None


@dataclass
class VehicleSpec:
    """A rolling-stock physical specification loaded from JSON."""

    id: str
    name: str
    category: str
    raw: dict
    params: dict[str, Parameter] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path) -> "VehicleSpec":
        path = Path(path)
        with path.open() as f:
            raw = json.load(f)
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict) -> "VehicleSpec":
        params: dict[str, Parameter] = {}
        for group in ("geometry", "mass", "propulsion", "braking", "resistance",
                      "adhesion", "couplers", "energy", "suspension"):
            for key, d in raw.get(group, {}).items():
                name = f"{group}.{key}"
                params[name] = Parameter.from_json(name, d)
        return cls(raw["id"], raw["name"], raw["category"], raw, params)

    # -- access --------------------------------------------------------------------
    def has(self, name: str) -> bool:
        p = self.params.get(name)
        return p is not None and p.value is not None

    def get(self, name: str, default: float | None = None) -> float:
        p = self.params.get(name)
        if p is None or p.value is None:
            if default is not None:
                return default
            raise SpecificationError(f"{self.id}: parameter {name} is unknown or missing")
        return p.value

    def param(self, name: str) -> Parameter:
        return self.params[name]

    def with_overrides(self, **overrides: float) -> "VehicleSpec":
        """Return a copy with some values replaced (marked 'estimated' scenario overrides).

        Keys use double-underscore for the dot: ``mass__empty=60000``.
        """
        new = dict(self.params)
        for k, v in overrides.items():
            name = k.replace("__", ".")
            old = new.get(name)
            unit = old.unit if old else "1"
            new[name] = Parameter(name, float(v), unit, "estimated", (), None, "scenario override", None)
        return VehicleSpec(self.id, self.name, self.category, self.raw, new)
