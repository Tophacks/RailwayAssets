# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Parametric primitive builders returning bmesh geometry (all metres)."""
from __future__ import annotations

import math
from typing import Sequence

import bmesh
import numpy as np
from mathutils import Matrix, Vector


def grid_faces(nu: int, nv: int, closed_u: bool = False, closed_v: bool = False, offset: int = 0):
    """Quad faces for a (nu x nv) vertex grid indexed i*nv + j."""
    faces = []
    iu = nu if closed_u else nu - 1
    iv = nv if closed_v else nv - 1
    for i in range(iu):
        for j in range(iv):
            a = offset + i * nv + j
            b = offset + ((i + 1) % nu) * nv + j
            c = offset + ((i + 1) % nu) * nv + (j + 1) % nv
            d = offset + i * nv + (j + 1) % nv
            faces.append((a, b, c, d))
    return faces


def add_grid(bm, P: np.ndarray, closed_u=False, closed_v=False, flip=False):
    """Add a quad grid of points P[nu, nv, 3] to bm; returns vertex array."""
    nu, nv = P.shape[:2]
    vs = [bm.verts.new(tuple(p)) for p in P.reshape(-1, 3)]
    for f in grid_faces(nu, nv, closed_u, closed_v):
        q = [vs[k] for k in f]
        if flip:
            q.reverse()
        try:
            bm.faces.new(q)
        except ValueError:
            pass
    return vs


def add_box(bm, size, center=(0, 0, 0), bevel=0.0, segments=2, rot: Matrix | None = None):
    """Create a (optionally bevelled) box and transform it; returns its verts."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=size, verts=tmp.verts)
    if bevel > 0:
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=min(bevel, 0.45 * min(size)), segments=segments,
                        affect="EDGES", profile=0.5, clamp_overlap=True)
    m = Matrix.Translation(Vector(center)) @ (rot.to_4x4() if rot is not None else Matrix.Identity(4))
    bmesh.ops.transform(tmp, matrix=m, verts=tmp.verts)
    return merge_into(bm, tmp)


def merge_into(bm, src):
    """Copy all geometry of bmesh ``src`` into ``bm`` (frees src); returns new verts."""
    mapping = {}
    for v in src.verts:
        mapping[v] = bm.verts.new(v.co)
    for f in src.faces:
        try:
            nf = bm.faces.new([mapping[v] for v in f.verts])
            nf.material_index = f.material_index
            nf.smooth = f.smooth
        except ValueError:
            pass
    src.free()
    return list(mapping.values())


def add_cylinder(bm, radius, depth, center=(0, 0, 0), axis="z", segments=24, cap=True, bevel=0.0, radius2=None):
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=cap, cap_tris=False, segments=segments, radius1=radius,
                          radius2=radius if radius2 is None else radius2, depth=depth)
    if bevel > 0:
        rim = [e for e in tmp.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.8]
        bmesh.ops.bevel(tmp, geom=rim, offset=bevel, segments=2, affect="EDGES", profile=0.5, clamp_overlap=True)
    rot = {"z": Matrix.Identity(4), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rot, verts=tmp.verts)
    return merge_into(bm, tmp)


def add_lathe(bm, profile: Sequence[tuple[float, float]], center=(0, 0, 0), axis="y", segments=48, close=True):
    """Revolve a (radius, axial) profile around an axis. Profile ordered along the surface."""
    th = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    pr = np.asarray(profile, float)
    P = np.zeros((segments, len(pr), 3))
    for i, t in enumerate(th):
        c, s = math.cos(t), math.sin(t)
        if axis == "y":
            P[i, :, 0] = pr[:, 0] * c; P[i, :, 2] = pr[:, 0] * s; P[i, :, 1] = pr[:, 1]
        elif axis == "x":
            P[i, :, 1] = pr[:, 0] * c; P[i, :, 2] = pr[:, 0] * s; P[i, :, 0] = pr[:, 1]
        else:
            P[i, :, 0] = pr[:, 0] * c; P[i, :, 1] = pr[:, 0] * s; P[i, :, 2] = pr[:, 1]
    P += np.asarray(center)
    vs = add_grid(bm, P, closed_u=True)
    if close:
        # cap ends where radius > 0
        for j in (0, len(pr) - 1):
            if pr[j, 0] > 1e-6:
                ring = [vs[i * len(pr) + j] for i in range(segments)]
                try:
                    bm.faces.new(ring if j else ring[::-1])
                except ValueError:
                    pass
    return vs


def tube_along(bm, path: np.ndarray, radius: float, segments: int = 10, cap=True):
    """Sweep a circle along a polyline (parallel-transport frames)."""
    path = np.asarray(path, float)
    n = len(path)
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    up = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T[0], up); N /= np.linalg.norm(N)
    rings = []
    th = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    for i in range(n):
        if i > 0:
            N = N - np.dot(N, T[i]) * T[i]
            N /= np.linalg.norm(N)
        B = np.cross(T[i], N)
        rings.append(path[i] + radius * (np.outer(np.cos(th), N) + np.outer(np.sin(th), B)))
    P = np.stack(rings)
    vs = add_grid(bm, P, closed_v=True)
    if cap:
        for i in (0, n - 1):
            ring = vs[i * segments:(i + 1) * segments]
            try:
                bm.faces.new(ring[::-1] if i == 0 else ring)
            except ValueError:
                pass
    return vs


def helix_spring(bm, radius, wire, height, turns, center=(0, 0, 0), segments_per_turn=16, wire_segments=8):
    t = np.linspace(0, turns * 2 * np.pi, int(turns * segments_per_turn) + 1)
    path = np.stack([radius * np.cos(t), radius * np.sin(t), np.linspace(0, height, len(t))], axis=1)
    path += np.asarray(center)
    return tube_along(bm, path, wire, wire_segments)


def rounded_rect(w, h, r, n_corner=6):
    """2D rounded rectangle outline (counter-clockwise) centred at origin."""
    r = min(r, 0.5 * min(w, h) - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n_corner + 1):
            a = math.radians(a0 + 90 * k / n_corner)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(pts)


def prism(bm, outline2d: np.ndarray, depth: float, matrix: Matrix):
    """Extrude a 2D outline (local XY) by depth along local +Z, then transform."""
    tmp = bmesh.new()
    bot = [tmp.verts.new((p[0], p[1], 0.0)) for p in outline2d]
    top = [tmp.verts.new((p[0], p[1], depth)) for p in outline2d]
    tmp.faces.new(bot[::-1])
    tmp.faces.new(top)
    n = len(outline2d)
    for i in range(n):
        j = (i + 1) % n
        tmp.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.transform(tmp, matrix=matrix, verts=tmp.verts)
    return merge_into(bm, tmp)


def frame_matrix(origin, normal, up_hint=(0, 0, 1)) -> Matrix:
    """4x4 with local Z = normal, local Y ~ up_hint projected, at origin."""
    z = Vector(normal).normalized()
    up = Vector(up_hint)
    if abs(z.dot(up)) > 0.98:
        up = Vector((1, 0, 0))
    x = up.cross(z).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m
