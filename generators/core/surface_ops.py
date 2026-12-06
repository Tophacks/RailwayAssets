# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Operations that place features exactly on a parametric BodyProfile surface."""
from __future__ import annotations

import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

from .shapes import add_grid, merge_into, frame_matrix


def front_point(prof, y, z, offset=0.0):
    n = prof.front_normal(y, z)
    p = np.array([prof.front_x(y, z), y, z])
    return p + offset * n, n


def _rings(outline, k_rings):
    outline = np.asarray(outline, float)
    c = outline.mean(axis=0)
    return [c + (outline - c) * (1 - k / k_rings) for k in range(k_rings + 1)]


def front_patch_points(prof, outline_yz, offset=0.0, k_rings=6):
    """Rings of points on the front surface (offset along normal) filling ``outline_yz``."""
    rings = _rings(outline_yz, k_rings)
    P = np.zeros((len(rings), len(outline_yz), 3))
    for i, r in enumerate(rings):
        for j, (y, z) in enumerate(r):
            P[i, j] = front_point(prof, y, z, offset)[0]
    return P


def front_patch_solid(bm, prof, outline_yz, depth, out=0.25, k_rings=6, mat=0):
    """Closed solid between surface+out and surface-depth over the outline (boolean cutter)."""
    tmp = bmesh.new()
    A = front_patch_points(prof, outline_yz, +out, k_rings)
    B = front_patch_points(prof, outline_yz, -depth, k_rings)
    va = add_grid(tmp, A, closed_v=True)
    vb = add_grid(tmp, B, closed_v=True, flip=True)
    m = A.shape[1]
    for j in range(m):
        jn = (j + 1) % m
        try:
            tmp.faces.new((vb[j], vb[jn], va[jn], va[j]))
        except ValueError:
            pass
    bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    for f in tmp.faces:
        f.material_index = mat
    return merge_into(bm, tmp)


def front_patch_sheet(bm, prof, outline_yz, offset, k_rings=6, mat=0):
    tmp = bmesh.new()
    P = front_patch_points(prof, outline_yz, offset, k_rings)
    add_grid(tmp, P, closed_v=True)
    bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=1e-6)
    for f in tmp.faces:
        f.material_index = mat
        f.smooth = True
    return merge_into(bm, tmp)


def side_frame(prof, x, z, side: int, offset=0.0):
    """Matrix with local Z = outward side normal at (x, z) on side y = side*b(z)."""
    b = prof.side_y(z)
    return frame_matrix((x, side * (b + offset), z), (0, side, 0), up_hint=(0, 0, 1))


def side_prism(bm, prof, outline_xz, side, depth, out=0.2, mat=0):
    """Prism cutter through the side wall: outline in (x, z), extruded along y."""
    tmp = bmesh.new()
    zc = float(np.mean(np.asarray(outline_xz)[:, 1]))
    b = max(prof.side_y(z) for z in np.asarray(outline_xz)[:, 1])
    o = np.asarray(outline_xz, float)
    y0, y1 = side * (b - depth), side * (b + out)
    bot = [tmp.verts.new((x, y0, z)) for x, z in o]
    top = [tmp.verts.new((x, y1, z)) for x, z in o]
    n = len(o)
    tmp.faces.new(bot); tmp.faces.new(top[::-1])
    for i in range(n):
        j = (i + 1) % n
        tmp.faces.new((bot[i], top[i], top[j], bot[j]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    for f in tmp.faces:
        f.material_index = mat
    return merge_into(bm, tmp)


def side_ring_prism(bm, prof, outer_xz, inner_xz, side, depth, out=0.2, mat=0):
    """Ring-shaped prism (for panel seams) between two loops with equal vertex counts."""
    tmp = bmesh.new()
    zs = np.concatenate([np.asarray(outer_xz)[:, 1], np.asarray(inner_xz)[:, 1]])
    b = max(prof.side_y(z) for z in zs)
    y0, y1 = side * (b - depth), side * (b + out)
    n = len(outer_xz)
    ob = [tmp.verts.new((x, y0, z)) for x, z in outer_xz]
    ot = [tmp.verts.new((x, y1, z)) for x, z in outer_xz]
    ib = [tmp.verts.new((x, y0, z)) for x, z in inner_xz]
    it = [tmp.verts.new((x, y1, z)) for x, z in inner_xz]
    for i in range(n):
        j = (i + 1) % n
        tmp.faces.new((ob[i], ob[j], ib[j], ib[i]))
        tmp.faces.new((ot[i], it[i], it[j], ot[j]))
        tmp.faces.new((ob[i], ot[i], ot[j], ob[j]))
        tmp.faces.new((ib[i], ib[j], it[j], it[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    for f in tmp.faces:
        f.material_index = mat
    return merge_into(bm, tmp)


def side_slot(bm, prof, x0, x1, z0, z1, side, depth, mat=0):
    """Straight groove (rectangular prism) in the side wall."""
    return side_prism(bm, prof, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], side, depth, mat=mat)
