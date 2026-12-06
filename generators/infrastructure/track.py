# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Procedural ballasted track (straight or following a geometry.Alignment).

Rail: simplified 115RE-class flat-bottom section (head 69.85 mm, height 168.3 mm, base
139.7 mm; AREMA 115RE nominal). Concrete ties 2.59 m (8 ft 6 in) at 0.61 m (24 in)
centres — typical North American main-line values, used here as generic defaults.
Top of rail is z = 0 (vehicle coordinate convention).
"""
from __future__ import annotations

import numpy as np
import bmesh

from generators.core import bl
from generators.core.builder import PartBuilder
from mathutils import Matrix

from generators.core.shapes import add_box, add_grid, merge_into

GAUGE = 1.435
RAIL_SECTION = [  # (y, z) half-section outline, centred on rail centreline, top of rail z=0
    (-0.06985, -0.1683), (0.06985, -0.1683), (0.06985, -0.1580), (0.0170, -0.1420), (0.0085, -0.1250),
    (0.0085, -0.0480), (0.0349, -0.0380), (0.0349, -0.0060), (0.0300, 0.0), (-0.0300, 0.0),
    (-0.0349, -0.0060), (-0.0349, -0.0380), (-0.0085, -0.0480), (-0.0085, -0.1250), (-0.0170, -0.1420),
    (-0.06985, -0.1580)]


def _frames(alignment, s0, s1, ds):
    ss = np.arange(s0, s1 + 1e-9, ds)
    if alignment is None:
        return [(np.array([s, 0, 0.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.0) for s in ss]
    out = []
    for s in ss:
        p = alignment.at(s)
        t = np.array([np.cos(p.heading), np.sin(p.heading), 0.0])
        n = np.array([-np.sin(p.heading), np.cos(p.heading), 0.0])
        out.append((np.array([p.x, p.y, p.z]), t, n, p.cant_angle))
    return out


def build_track(col, mats, length=60.0, x0=-30.0, alignment=None, ds=1.0, tie_spacing=0.61, ground=True,
                name="track"):
    pb = PartBuilder(name)
    fr = _frames(alignment, 0.0, length, ds)
    if alignment is None:
        fr = [(p + np.array([x0, 0, 0]), t, n, c) for p, t, n, c in fr]
    for side in (1, -1):
        yc = side * (GAUGE / 2 + 0.0349)
        P = np.array([[p + n * (yc + y) + np.array([0, 0, z]) for y, z in RAIL_SECTION] for p, t, n, c in fr])
        tmp = bmesh.new()
        add_grid(tmp, P, closed_v=True)
        head = pb.role_index("rail_head"); web = pb.role_index("rail_steel")
        for f in tmp.faces:
            f.material_index = head if all(v.co.z > -0.01 for v in f.verts) else web
        merge_into(pb.bm, tmp)
    # ties
    L = length
    n_t = int(L / tie_spacing)
    for i in range(n_t):
        s = (i + 0.5) * tie_spacing
        k = min(int(s / ds), len(fr) - 1)
        p, t, n, c = fr[k]
        rot = Matrix(((t[0], n[0], 0), (t[1], n[1], 0), (0, 0, 1)))
        pb.add("concrete_sleeper", add_box, (0.28, 2.59, 0.23), center=tuple(p + t * (s - k * ds) + np.array([0, 0, -0.1683 - 0.02 - 0.115])), bevel=0.02, rot=rot)
        for side in (1, -1):
            pb.add("steel_dark", add_box, (0.18, 0.36, 0.02), center=tuple(p + t * (s - k * ds) + n * side * (GAUGE / 2 + 0.0349) + np.array([0, 0, -0.1683 - 0.01])), rot=rot)
    # ballast prism
    prof = [(-2.9, -0.75), (-1.75, -0.30), (-1.45, -0.25), (1.45, -0.25), (1.75, -0.30), (2.9, -0.75)]
    P = np.array([[p + n * y + np.array([0, 0, z]) for y, z in prof] for p, t, n, c in fr])
    pb.add("ballast", lambda bm: add_grid(bm, P), smooth=False)
    if ground:
        g = [(-60, -0.76), (-2.85, -0.76)], [(2.85, -0.76), (60, -0.76)]
        for prof_g in g:
            Pg = np.array([[p + n * y + np.array([0, 0, z]) for y, z in prof_g] for p, t, n, c in fr])
            pb.add("ground_grass", lambda bm, Pg=Pg: add_grid(bm, Pg), smooth=False)
    return pb.to_object(col, mats)
