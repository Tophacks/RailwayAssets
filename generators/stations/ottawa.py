# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Blender builder for the generic Ottawa (Tremblay Road) station: platforms, underground walkway with spiral ramp,
canopies, access cores and a generic massing of the International-style main building.  No signage or branding.

All dimensions come from ``ottawa_layout.layout()`` (spec JSON; sourced / ESTIMATED / BLOCKED).  Track is NOT part of the
station asset: use ``generators/infrastructure/track.py`` at the y positions in ``layout.track_y``.
"""
from __future__ import annotations

import math

import bpy  # noqa: F401  (must be imported before generators.core.bl)
from mathutils import Matrix

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box
from generators.materials.library import FINISHES, make_material

from . import ottawa_layout as L

PREFIX = "OTT"
GROUPS = ("platforms", "walkway", "ramp", "access", "canopy", "furniture", "building")
#: role -> finish key in generators/materials/library.FINISHES (all generic, no livery / no brand colours)
ROLE_FINISH = {"concrete": "concrete", "platform_yellow": "platform_yellow", "interior": "interior_dark", "glass": "glass_tinted",
               "steel_dark": "steel_dark", "steel_light": "steel_galvanised", "lamp": "lamp_white_off"}
SPEC_ID = "via-rail.ottawa-station-generic"


def materials(weathering: bool = False) -> dict:
    return {r: make_material(f"{PREFIX}_{r}", FINISHES[f], weathering=False) for r, f in ROLE_FINISH.items()}


def _rot(it: L.Item):
    return Matrix.Rotation(it.yaw, 3, "Z") @ Matrix.Rotation(it.pitch, 3, "Y")


def build(lod: int = 0, spec: dict | None = None):
    """Create the station in the active scene; returns (collection, layout, {group: object})."""
    lay = L.layout(spec)
    sc = bpy.context.scene
    col = bl.collection(f"{PREFIX}_station_lod{lod}")
    mats = materials()
    builders = {g: PartBuilder(f"{PREFIX}_{g}") for g in GROUPS}
    for it in L.items_for_lod(lay, lod):
        builders[it.group].add(it.role, add_box, it.size, center=it.centre, rot=_rot(it) if (it.yaw or it.pitch) else None)
    objs = {}
    for g, pb in builders.items():
        if not pb.roles:
            continue
        objs[g] = pb.to_object(col, mats)
    return col, lay, objs
