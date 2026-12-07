# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic colour-light signal models: a three-lamp mast and a two-lamp dwarf, LOD0-2. All dimensions are ESTIMATED design
values for a generic signal (no operator drawing was used); they are listed in ``DIMENSIONS`` and the asset metadata.

Frame: x along the track in the direction of travel the signal governs, y left of the track centre line, z = 0 at top of rail (docs/COORDINATES.md); the signal stands at y = +offset.
+x is the direction of travel the signal governs, signal face towards -x (towards approaching trains), y left.
Lamps are separate objects/materials (``lamp_red``, ``lamp_yellow``, ``lamp_green``) so viewers can set emission per aspect.
"""
from __future__ import annotations

import math

import bmesh
import numpy as np
from mathutils import Matrix

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box, add_cylinder
from generators.materials.library import FINISHES, make_material

#: ESTIMATED generic dimensions [m] (not from a standard)
DIMENSIONS = dict(
    lamp_diameter=0.20, lamp_pitch=0.30, head_width=0.40, head_depth=0.30, hood_length=0.22,
    mast_radius=0.075, mast_head_centre_height=4.50, dwarf_head_centre_height=0.95, base_size=0.60, base_height=0.45,
    default_offset=3.20,
)
#: material finishes for the lamp states used by renders (emission); exports carry the 'off' finish
LAMP_ON = dict(
    lamp_red=dict(color=(0.6, 0.02, 0.01), metallic=0.0, roughness=0.2, emission=(1.0, 0.03, 0.01), emission_strength=30.0),
    lamp_yellow=dict(color=(0.7, 0.45, 0.02), metallic=0.0, roughness=0.2, emission=(1.0, 0.55, 0.02), emission_strength=30.0),
    lamp_green=dict(color=(0.02, 0.5, 0.15), metallic=0.0, roughness=0.2, emission=(0.02, 1.0, 0.25), emission_strength=30.0),
)
LAMP_OFF = dict(
    lamp_red=dict(color=(0.20, 0.01, 0.01), metallic=0.0, roughness=0.15),
    lamp_yellow=dict(color=(0.22, 0.14, 0.01), metallic=0.0, roughness=0.15),
    lamp_green=dict(color=(0.01, 0.16, 0.05), metallic=0.0, roughness=0.15),
)
IDS = {"signal.generic-mast-3": ("mast", ["lamp_red", "lamp_yellow", "lamp_green"]),
       "signal.generic-dwarf-2": ("dwarf", ["lamp_red", "lamp_yellow"])}
ASPECT_LAMP = {"stop": "lamp_red", "approach": "lamp_yellow", "clear": "lamp_green"}


def materials(aspect: str | None = None, prefix="sig_"):
    m = {r: make_material(prefix + r, FINISHES[f]) for r, f in dict(
        mast="steel_galvanised", head="paint_black_satin", hood="paint_black_satin", plate="paint_neutral_white",
        base="concrete", ladder="steel_galvanised").items()}
    lit = ASPECT_LAMP.get(aspect or "")
    for lamp in LAMP_ON:
        m[lamp] = make_material(prefix + lamp, (LAMP_ON if lamp == lit else LAMP_OFF)[lamp])
    return m


def build(signal_id: str, lod: int = 0, aspect: str | None = None, offset: float | None = None, name: str | None = None):
    kind, lamps = IDS[signal_id]
    D = DIMENSIONS
    mats = materials(aspect)
    import bpy
    col = bpy.context.scene.collection
    y0 = D["default_offset"] if offset is None else offset
    P = PartBuilder(name or signal_id.replace(".", "_"))
    hc = D["mast_head_centre_height"] if kind == "mast" else D["dwarf_head_centre_height"]
    n = len(lamps)
    head_h = n * D["lamp_pitch"] + 0.12
    seg = (24, 12, 6)[lod]
    # foundation, post
    P.add("base", add_box, (D["base_size"], D["base_size"], D["base_height"]), center=(0, y0, -0.2 + D["base_height"] / 2 - 0.0))
    top = hc - head_h / 2
    if kind == "mast":
        P.add("mast", add_cylinder, D["mast_radius"], top - 0.25, center=(0.0, y0, 0.25 + (top - 0.25) / 2), segments=seg)
        if lod <= 1:                       # ladder (two rails + rungs) on the back
            for sy in (-0.18, 0.18):
                P.add("ladder", add_box, (0.03, 0.03, hc - 0.9), center=(0.13, y0 + sy, 0.25 + (hc - 0.9) / 2))
            for k in range(int((hc - 1.2) / 0.3)):
                P.add("ladder", add_box, (0.025, 0.36, 0.025), center=(0.13, y0, 0.6 + 0.3 * k))
    else:
        P.add("mast", add_box, (0.28, 0.28, hc - head_h / 2 - 0.25), center=(0.0, y0, 0.25 + (hc - head_h / 2 - 0.25) / 2))
    # head: housing, lamp discs, hoods, background plate
    P.add("head", add_box, (D["head_depth"], D["head_width"], head_h), center=(0.0, y0, hc), bevel=0.02 if lod == 0 else 0.0)
    P.add("plate", add_box, (0.012, D["head_width"] + 0.14, head_h + 0.14), center=(-D["head_depth"] / 2 - 0.01, y0, hc))
    for i, lamp in enumerate(lamps):
        z = hc + (n - 1) / 2 * D["lamp_pitch"] - i * D["lamp_pitch"]
        face_x = -D["head_depth"] / 2 - 0.03
        P.add(lamp, add_cylinder, D["lamp_diameter"] / 2, 0.03, center=(face_x, y0, z), axis="x", segments=seg)
        if lod <= 1:
            P.add("hood", add_cylinder, D["lamp_diameter"] / 2 + 0.02, D["hood_length"], center=(face_x - D["hood_length"] / 2 - 0.005, y0, z + 0.02),
                  axis="x", segments=seg, cap=False)
    ob = P.to_object(col, mats)
    ob["signal_kind"] = kind
    ob["lamps"] = ",".join(lamps)
    return ob


def shots(signal_id: str):
    kind, lamps = IDS[signal_id]
    hc = DIMENSIONS["mast_head_centre_height"] if kind == "mast" else DIMENSIONS["dwarf_head_centre_height"]
    y = DIMENSIONS["default_offset"]
    return dict(
        front=dict(loc=(-9.0, y - 0.8, hc), tgt=(0, y, hc), lens=70, res=(1400, 1400)),
        three_quarter=dict(loc=(-9.0, y - 5.0, hc * 0.6 + 0.8), tgt=(0, y, hc * 0.55), lens=50, res=(1800, 1200), env=True),
        with_track=dict(loc=(-18.0, -3.5, 2.6), tgt=(0, y - 0.5, hc * 0.5), lens=35, res=(1920, 1080), env=True),
    )
