# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Crisp, planar-bounded material regions on dense meshes.

A *region* is a union of convex polytopes; each polytope is a list of half-spaces
``(normal, d)`` meaning ``normal . p <= d``. ``apply_regions`` first bisects the mesh along
every bounding plane (restricted to faces near the polytope, so unrelated parts are not
cut) and then assigns each face the material of the highest-priority region containing
its centroid. Because every face lies entirely on one side of every relevant plane, the
resulting material boundaries are exact plane/surface intersection curves: crisp in
renders and in glTF (no texture needed), and liveries swap by re-mapping roles.
"""
from __future__ import annotations

import bmesh
import numpy as np


def halfspace(normal, point):
    """Half-space {p : n.(p - point) <= 0}."""
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    return (n, float(n @ np.asarray(point, float)))


def line_yz(p0, p1, keep_side_point, x_free=True):
    """Half-space bounded by the plane containing the front-view line p0-p1 (y,z) and the x axis."""
    (y0, z0), (y1, z1) = p0, p1
    n = np.array([0.0, -(z1 - z0), (y1 - y0)])
    pt = np.array([0.0, y0, z0])
    q = np.array([0.0, keep_side_point[0], keep_side_point[1]])
    if n @ (q - pt) > 0:
        n = -n
    return halfspace(n, pt)


def line_xz(p0, p1, keep_side_point):
    """Half-space bounded by the plane containing the side-view line p0-p1 (x,z) and the y axis."""
    (x0, z0), (x1, z1) = p0, p1
    n = np.array([-(z1 - z0), 0.0, (x1 - x0)])
    pt = np.array([x0, 0.0, z0])
    q = np.array([keep_side_point[0], 0.0, keep_side_point[1]])
    if n @ (q - pt) > 0:
        n = -n
    return halfspace(n, pt)


def mirror_y(poly):
    return [(n * np.array([1, -1, 1]), d) for n, d in poly]


def inside(poly, p, tol=1e-7):
    return all(n @ p <= d + tol for n, d in poly)


def apply_regions(bm, regions, margin=0.15):
    """regions: list of (material_index, [polytope, ...]) in increasing priority."""
    for _, polys in regions:
        for poly in polys:
            for k, (n, d) in enumerate(poly):
                others = [h for j, h in enumerate(poly) if j != k]
                geom = []
                for f in bm.faces:
                    c = np.array(f.calc_center_median())
                    if all(nn @ c <= dd + margin for nn, dd in others) and abs(n @ c - d) < margin + 0.5:
                        geom.append(f)
                if not geom:
                    continue
                es = {e for f in geom for e in f.edges}
                vs = {v for f in geom for v in f.verts}
                bmesh.ops.bisect_plane(bm, geom=list(vs) + list(es) + geom, dist=1e-6,
                                       plane_co=tuple(n * d), plane_no=tuple(n))
    for f in bm.faces:
        c = np.array(f.calc_center_median())
        for mi, polys in regions:
            if any(inside(p, c) for p in polys):
                f.material_index = mi
    return bm
