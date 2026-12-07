# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Blender builder for turnout models (rails, switch points, frog, guard rail, rods, ties, ballast), LOD0-2.

Geometry comes from ``layout.build_layout`` (itself derived from the published turnout spec). Frame: x along the straight
route, y left, z up, origin at the point of switch on the straight centre line at top of rail (docs/COORDINATES.md style).
Simplifications (stated in the asset metadata): no planing of switch points, no heel blocks, no switch machine, frog as a
solid wedge, constant rail section, no cant.
"""
from __future__ import annotations

import math

import bmesh
import numpy as np
from mathutils import Matrix

from generators.core import bl
from generators.core.builder import PartBuilder
from generators.core.shapes import add_box, add_grid, merge_into
from generators.infrastructure.track.layout import FT, IN, TurnoutLayout, build_layout
from generators.materials.library import FINISHES, make_material

# same 115RE-class section as generators/infrastructure/track.py (y, z), top of rail z = 0
RAIL_SECTION = [(-0.06985, -0.1683), (0.06985, -0.1683), (0.06985, -0.1580), (0.0170, -0.1420), (0.0085, -0.1250),
                (0.0085, -0.0480), (0.0349, -0.0380), (0.0349, -0.0060), (0.0300, 0.0), (-0.0300, 0.0),
                (-0.0349, -0.0060), (-0.0349, -0.0380), (-0.0085, -0.0480), (-0.0085, -0.1250), (-0.0170, -0.1420),
                (-0.06985, -0.1580)]
RAIL_SECTION_LOD1 = [(-0.06985, -0.1683), (0.06985, -0.1683), (0.0085, -0.1250), (0.0085, -0.0480), (0.0349, -0.0380),
                     (0.0300, 0.0), (-0.0300, 0.0), (-0.0349, -0.0380), (-0.0085, -0.0480), (-0.0085, -0.1250)]
RAIL_SECTION_LOD2 = [(-0.05, -0.1683), (0.05, -0.1683), (0.03, 0.0), (-0.03, 0.0)]

TIE_THICK, TIE_WIDTH = 7 * IN, 9 * IN           # 7 in x 9 in (UP 5008 bill of ties)
TIE_TOP = -0.1683 - 0.02
BALLAST_TOP = -0.25
ROLES = ["rail_head", "rail_steel", "switch_point", "frog_steel", "timber_creosote", "steel_dark", "ballast", "tie_plate"]
FINISH_FOR = dict(rail_head="rail_head", rail_steel="rail_steel", switch_point="steel_machined", frog_steel="steel_galvanised",
                  timber_creosote="timber_creosote", steel_dark="steel_dark", ballast="ballast", tie_plate="steel_dark")


def materials(prefix="trk_"):
    return {r: make_material(prefix + r, FINISHES[FINISH_FOR[r]]) for r in ROLES}


def _sweep(pb: PartBuilder, pts: np.ndarray, section, head_role="rail_head", web_role="rail_steel", z0=0.0, split_z=-0.01):
    """Sweep a rail section along a plan polyline (centre line). Head faces get ``head_role``."""
    pts = np.asarray(pts, float)
    if len(pts) < 2:
        return
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.stack([-t[:, 1], t[:, 0]], axis=1)
    P = np.array([[[p[0] + nn[0] * y, p[1] + nn[1] * y, z0 + z] for y, z in section] for p, nn in zip(pts, n)])
    tmp = bmesh.new()
    add_grid(tmp, P, closed_v=True)
    hi, wi = pb.role_index(head_role), pb.role_index(web_role)
    for f in tmp.faces:
        f.material_index = hi if all(v.co.z > split_z - z0 - 0.04 for v in f.verts) else wi
    merge_into(pb.bm, tmp)


def _resample(pts, step):
    pts = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    u = np.linspace(0, d[-1], max(2, int(d[-1] / step) + 1))
    return np.stack([np.interp(u, d, pts[:, 0]), np.interp(u, d, pts[:, 1])], axis=1)


def _cut_x(pts, x0, x1):
    """Remove the part of a polyline whose x lies in (x0, x1); returns the pieces."""
    pts = np.asarray(pts, float)
    out = []
    a = pts[pts[:, 0] <= x0]
    b = pts[pts[:, 0] >= x1]
    if len(a) >= 2:
        out.append(np.vstack([a, [x0, np.interp(x0, pts[:, 0], pts[:, 1])]]))
    if len(b) >= 2:
        out.append(np.vstack([[x1, np.interp(x1, pts[:, 0], pts[:, 1])], b]))
    return out


def build(spec_id: str, left: bool = True, lod: int = 0, name: str | None = None, mats: dict | None = None):
    """Build one turnout. Returns (object, layout)."""
    lo = build_layout(spec_id, left, run_before=3.0)
    mats = mats or materials()
    pb = PartBuilder(name or f"TURNOUT_{spec_id}")
    section = (RAIL_SECTION, RAIL_SECTION_LOD1, RAIL_SECTION_LOD2)[lod]
    step = (0.25, 0.6, 1.5)[lod]
    fx = lo.frog_point[0]
    gap0, gap1 = fx - 0.42 * (8 * FT + 11 * IN) * lo.spec.number / 8 - 0.2, fx + 0.58 * (8 * FT + 11 * IN) * lo.spec.number / 8 + 0.2
    for nm, line in lo.rails.items():
        base = _resample(line, step) if nm.endswith("_d") else line
        if nm in ("L_s", "R_d"):                        # these two cross at the frog: the frog casting replaces them there
            pieces = _cut_x(base if nm == "L_s" else _resample(line, step), gap0, gap1) if nm == "L_s" else _cut_x(_resample(line, step), gap0, gap1)
            if nm == "L_s":
                pieces = [_resample(p, step) for p in pieces]
        else:
            pieces = [_resample(base, step)]
        for p in pieces:
            _sweep(pb, p, section)
    # the switch points (blade proxies) and the guard rail
    for nm, line in lo.switch_points.items():
        _sweep(pb, _resample(line, step), section, "switch_point", "switch_point")
    for nm, line in lo.guard_rails.items():
        _sweep(pb, _resample(line, step), section)
    # frog: extruded V polygon from the web up to the running surface
    poly = lo.frog_polygon
    ring_lo = np.c_[poly, np.full(len(poly), -0.1683)]
    ring_hi = np.c_[poly, np.full(len(poly), -0.004)]
    tmp = bmesh.new()
    lo_v = [tmp.verts.new(tuple(p)) for p in ring_lo]
    hi_v = [tmp.verts.new(tuple(p)) for p in ring_hi]
    n = len(poly)
    for i in range(n):
        try:
            tmp.faces.new([lo_v[i], lo_v[(i + 1) % n], hi_v[(i + 1) % n], hi_v[i]])
        except ValueError:
            pass
    for ring in (lo_v, hi_v):
        try:
            tmp.faces.new(ring)
        except ValueError:
            pass
    pb.add_bm("rail_steel", tmp)
    # switch rods
    if lod <= 1:
        for x, y0, y1 in lo.rods:
            lo_y, hi_y = (min(y0, y1), max(y0, y1))
            pb.add("steel_dark", add_box, (0.05, hi_y - lo_y, 0.02), center=(x, 0.5 * (lo_y + hi_y), -0.16), bevel=0.004 if lod == 0 else 0.0)
    # ties
    ys = [lo.rails[k][:, 1] for k in lo.rails]
    for x, yc, ln, ang in lo.ties:
        pb.add("timber_creosote", add_box, (TIE_WIDTH, ln, TIE_THICK), center=(x, yc, TIE_TOP - TIE_THICK / 2),
               bevel=0.012 if lod == 0 else 0.0)
        if lod == 0:                                      # tie plates under each rail that crosses this tie
            for nm in ("R_s", "L_s", "L_d", "R_d"):
                line = lo.rails[nm]
                if not (line[0, 0] <= x <= line[-1, 0]) or (nm in ("L_s", "R_d") and gap0 < x < gap1):
                    continue
                yr = float(np.interp(x, line[:, 0], line[:, 1])) if nm != "R_d" or True else 0.0
                if abs(yr) > abs(yc) + ln / 2 - 0.1:
                    continue
                pb.add("tie_plate", add_box, (0.2, 0.34, 0.02), center=(x, yr, TIE_TOP + 0.01))
    # ballast: a prism under the whole turnout
    xs = np.arange(lo.x_start - 1.0, lo.x_end + 1.0, (1.0, 2.0, 4.0)[lod])
    ylo = -(lo.spec.gauge / 2 + 0.0349) - 0.45 - 0.9
    ymax = {x: max([yc + ln / 2 for x2, yc, ln, _ in lo.ties if abs(x2 - x) < 1.0] + [lo.spec.gauge / 2 + 1.5]) for x in xs}
    if not lo.left:
        pass
    prof = lambda x: [(ylo, -0.76), (ylo + 0.7, BALLAST_TOP), (ymax[x] + 0.2 if lo.left else ymax[x], BALLAST_TOP), (ymax[x] + 0.9, -0.76)]
    if lo.left:
        P = np.array([[(x, y, z) for y, z in prof(x)] for x in xs])
        pb.add("ballast", lambda bm: add_grid(bm, P), smooth=False)
    else:
        P = np.array([[(x, -y, z) for y, z in prof(x)][::-1] for x in xs])
        pb.add("ballast", lambda bm: add_grid(bm, P, flip=True), smooth=False)
    ob = pb.to_object(bpy_scene_collection(), mats)
    return ob, lo


def bpy_scene_collection():
    import bpy
    return bpy.context.scene.collection
