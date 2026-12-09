# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Yard specs -> Yard model (no Blender)."""
from __future__ import annotations

import json
from pathlib import Path

from generators.infrastructure import yard_layout as yl

REPO = Path(__file__).resolve().parents[2]
YARD_DIR = REPO / "specifications" / "stations" / "yards"


def yard_ids() -> list[str]:
    return sorted(p.stem for p in YARD_DIR.glob("*.json"))


def load_yard_spec(yid: str) -> dict:
    return json.loads((YARD_DIR / f"{yid}.json").read_text())


def v(spec, *path):
    d = spec
    for k in path:
        d = d[k]
    return d["value"]


def yard_from_spec(spec: dict) -> yl.Yard:
    """Lay out the yard: x_end follows from the last turnout, its S-curve and the spec's track length."""
    L = spec["layout"]
    groups = [(r, c) for r, c in v(spec, "layout", "groups")]
    n = sum(c for _, c in groups)
    fn, R, sp, pitch, x0 = (v(spec, "layout", k) for k in ("frog_number", "lead_radius", "track_spacing", "turnout_pitch", "x_first_turnout"))
    worst = 0.0
    for i in range(n):
        k = (i // 2) + 1 if i % 2 == 0 else (i + 1) // 2
        worst = max(worst, i * pitch + yl.branch_geometry(fn, R, k * sp)["dx"])
    x_end = x0 + worst + v(spec, "layout", "track_length")
    return yl.build_yard(spec["id"], groups, fn, R, sp, pitch, x_end, x0, track_length=v(spec, "layout", "track_length"))


def units(spec, n: int, spacing_s: float = 600.0, t0: float = 0.0):
    """n identical units arriving every ``spacing_s`` seconds."""
    return [(f"U{i + 1}", t0 + i * spacing_s, v(spec, "layout", "unit_length")) for i in range(n)]


def dwell(spec) -> dict:
    return {k: p["value"] for k, p in spec["service"]["dwell"].items()}


def capacity_report(spec, y: yl.Yard | None = None) -> dict:
    """Modelled stabling capacity vs the sourced storage capacity (if the spec has one)."""
    y = y or yard_from_spec(spec)
    u, g = v(spec, "layout", "unit_length"), v(spec, "layout", "unit_gap")
    model = y.total_capacity("stabling", u, g)
    src = spec["facts"].get("storage_capacity") or spec["facts"].get("trains_stored") or spec["facts"].get("trains_planned")
    return dict(model=model, sourced=src["value"] if src else None, ok=(src is None) or model >= src["value"])
