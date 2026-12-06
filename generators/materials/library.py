# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Physically based material library and role-based liveries.

Geometry faces carry *material roles* (e.g. ``paint_primary``, ``accent``); a livery
maps each role to a finish. Swapping liveries = swapping role materials, both in Blender
and at runtime in glTF consumers (materials are exported under their role names).

Finishes use Principled BSDF parameters only (export to glTF 2.0 metallic-roughness,
KHR_materials_clearcoat / transmission / emissive_strength). Render-only weathering
(procedural dirt toward the underframe) is added with ``weathering=True`` and is NOT
exported (glTF receives the clean base values).
"""
from __future__ import annotations

import json
from pathlib import Path

import bpy

REPO = Path(__file__).resolve().parents[2]

#: Finish presets: base colour (linear RGB), metallic, roughness, coat, extra.
FINISHES = {
    # paints (automotive-style 2K PU over primer, satin clear) — dielectric base + clearcoat
    "paint_silver":       dict(color=(0.40, 0.41, 0.42), metallic=0.45, roughness=0.34, coat=0.25, coat_roughness=0.15),
    "paint_charcoal":     dict(color=(0.030, 0.032, 0.036), metallic=0.10, roughness=0.42, coat=0.20, coat_roughness=0.18),
    "paint_dark_grey":    dict(color=(0.046, 0.049, 0.055), metallic=0.10, roughness=0.45, coat=0.15, coat_roughness=0.2),
    "paint_yellow":       dict(color=(0.78, 0.48, 0.010), metallic=0.0, roughness=0.38, coat=0.20, coat_roughness=0.15),
    "paint_light_grey":   dict(color=(0.55, 0.56, 0.57), metallic=0.10, roughness=0.40, coat=0.25, coat_roughness=0.15),
    "paint_black_satin":  dict(color=(0.018, 0.018, 0.019), metallic=0.0, roughness=0.55),
    "paint_neutral_white": dict(color=(0.70, 0.71, 0.72), metallic=0.0, roughness=0.38, coat=0.3, coat_roughness=0.12),
    "paint_neutral_blue": dict(color=(0.035, 0.065, 0.14), metallic=0.2, roughness=0.36, coat=0.35, coat_roughness=0.12),
    # structural metals
    "steel_painted_black": dict(color=(0.025, 0.025, 0.026), metallic=0.0, roughness=0.62),
    "steel_dark":         dict(color=(0.06, 0.06, 0.06), metallic=0.85, roughness=0.55),
    "steel_machined":     dict(color=(0.56, 0.56, 0.55), metallic=1.0, roughness=0.28),
    "wheel_tread":        dict(color=(0.60, 0.59, 0.57), metallic=1.0, roughness=0.18),
    "steel_galvanised":   dict(color=(0.30, 0.30, 0.30), metallic=0.8, roughness=0.55),
    "steel_rusty":        dict(color=(0.16, 0.085, 0.05), metallic=0.3, roughness=0.8),
    "stainless_brushed":  dict(color=(0.62, 0.62, 0.62), metallic=1.0, roughness=0.32),
    "aluminium":          dict(color=(0.80, 0.80, 0.81), metallic=1.0, roughness=0.35),
    "rubber":             dict(color=(0.012, 0.012, 0.012), metallic=0.0, roughness=0.85),
    "plastic_black":      dict(color=(0.02, 0.02, 0.022), metallic=0.0, roughness=0.45),
    "grille_dark":        dict(color=(0.03, 0.03, 0.032), metallic=0.6, roughness=0.5),
    "interior_dark":      dict(color=(0.012, 0.012, 0.014), metallic=0.0, roughness=0.7),
    # glazing / lamps
    "glass_tinted":       dict(color=(0.20, 0.23, 0.24), metallic=0.0, roughness=0.02, transmission=1.0, ior=1.52),
    "lamp_lens":          dict(color=(0.9, 0.9, 0.9), metallic=0.0, roughness=0.05, transmission=0.6, ior=1.49),
    "lamp_white_on":      dict(color=(1.0, 1.0, 1.0), metallic=0.0, roughness=0.2, emission=(1.0, 0.96, 0.9), emission_strength=25.0),
    "lamp_white_off":     dict(color=(0.75, 0.75, 0.75), metallic=0.6, roughness=0.15),
    "lamp_red_on":        dict(color=(0.6, 0.02, 0.01), metallic=0.0, roughness=0.2, emission=(1.0, 0.02, 0.01), emission_strength=15.0),
    "lamp_red_off":       dict(color=(0.25, 0.01, 0.01), metallic=0.0, roughness=0.15),
    # infrastructure
    "rail_steel":         dict(color=(0.20, 0.13, 0.09), metallic=0.6, roughness=0.75),
    "rail_head":          dict(color=(0.55, 0.55, 0.54), metallic=1.0, roughness=0.22),
    "concrete":           dict(color=(0.36, 0.35, 0.33), metallic=0.0, roughness=0.9),
    "concrete_sleeper":   dict(color=(0.42, 0.41, 0.39), metallic=0.0, roughness=0.88),
    "timber_creosote":    dict(color=(0.07, 0.045, 0.03), metallic=0.0, roughness=0.9),
    "ballast":            dict(color=(0.22, 0.21, 0.20), metallic=0.0, roughness=0.95),
    "asphalt":            dict(color=(0.04, 0.04, 0.042), metallic=0.0, roughness=0.92),
    "ground_grass":       dict(color=(0.08, 0.11, 0.04), metallic=0.0, roughness=0.95),
    "platform_yellow":    dict(color=(0.75, 0.55, 0.02), metallic=0.0, roughness=0.6),
}


def make_material(name: str, finish: dict, weathering: bool = False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    if p is None:
        nt.nodes.clear()
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(p.outputs[0], out.inputs[0])
    c = finish["color"]
    p.inputs["Base Color"].default_value = (*c, 1.0)
    p.inputs["Metallic"].default_value = finish.get("metallic", 0.0)
    p.inputs["Roughness"].default_value = finish.get("roughness", 0.5)
    if "coat" in finish:
        p.inputs["Coat Weight"].default_value = finish["coat"]
        p.inputs["Coat Roughness"].default_value = finish.get("coat_roughness", 0.1)
    if "transmission" in finish:
        p.inputs["Transmission Weight"].default_value = finish["transmission"]
        p.inputs["IOR"].default_value = finish.get("ior", 1.5)
    if "emission" in finish:
        p.inputs["Emission Color"].default_value = (*finish["emission"], 1.0)
        p.inputs["Emission Strength"].default_value = finish.get("emission_strength", 1.0)
    m.diffuse_color = (*c, 1.0)
    m["finish"] = json.dumps(finish)
    if weathering:
        add_weathering(m)
    return m


def add_weathering(m, strength: float = 1.0):
    """Render-only grime: noise-modulated darkening/roughening, increasing toward rail level."""
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    if p.inputs["Base Color"].is_linked:
        return
    base = tuple(p.inputs["Base Color"].default_value)
    rough = p.inputs["Roughness"].default_value
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    # height falloff: 1 at z=0.3 m -> 0 at z=2.2 m
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 2.2
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.08
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(mr.outputs[0], mul.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul.inputs[1])
    mul2 = nt.nodes.new("ShaderNodeMath"); mul2.operation = "MULTIPLY"
    mul2.inputs[1].default_value = 0.55 * strength
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = base
    mix.inputs["B"].default_value = (0.045, 0.036, 0.028, 1.0)
    nt.links.new(mul2.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    rmix = nt.nodes.new("ShaderNodeMapRange")
    rmix.inputs["To Min"].default_value = rough
    rmix.inputs["To Max"].default_value = min(1.0, rough + 0.45)
    nt.links.new(mul2.outputs[0], rmix.inputs["Value"])
    nt.links.new(rmix.outputs[0], p.inputs["Roughness"])


def load_livery(livery_id: str) -> dict:
    return json.loads((REPO / "specifications" / "liveries" / f"{livery_id}.json").read_text())


def role_materials(livery: dict, roles: list[str], weathering: bool = False, prefix: str = "") -> dict:
    """Create one material per role named ``<prefix><role>`` using the livery's finish mapping."""
    out = {}
    for r in roles:
        fin_name = livery["roles"].get(r) or livery.get("defaults", {}).get(r) or DEFAULT_ROLE_FINISH.get(r, "paint_light_grey")
        out[r] = make_material(prefix + r, FINISHES[fin_name], weathering=weathering and fin_name.startswith(("paint", "steel")))
        out[r]["finish_name"] = fin_name
    return out


#: Non-livery roles always mapped to the same finish
DEFAULT_ROLE_FINISH = {
    "glass": "glass_tinted", "interior": "interior_dark", "rubber": "rubber", "underframe": "steel_painted_black",
    "bogie_frame": "steel_painted_black", "wheel": "steel_dark", "wheel_tread": "wheel_tread", "axle": "steel_machined",
    "spring": "steel_painted_black", "damper": "steel_painted_black", "brake": "steel_dark", "grille": "grille_dark",
    "lamp_white": "lamp_white_on", "lamp_red": "lamp_red_off", "lamp_lens": "lamp_lens", "coupler": "steel_dark",
    "handrail": "stainless_brushed", "hose": "rubber", "chrome": "steel_machined", "pilot": "steel_galvanised",
    "roof_equipment": "steel_dark", "lamp_housing": "plastic_black", "seam": "interior_dark", "plastic": "plastic_black", "fuel_tank": "paint_black_satin",
}
