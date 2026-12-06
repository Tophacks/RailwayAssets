# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Parametric locomotive / passenger carbody surface.

The carbody is described by *horizontal plan contours* stacked in height and lofted into a
single closed, smooth quad mesh. At height z the plan contour consists of

  * two straight sides at y = +/- b(z) (tumblehome / roof shoulder via b(z)),
  * a front end  x = Xs(z) + D(z) * (1 - |y/b|^n(z))^(1/n(z))   (superellipse),
  * a rear end   x = Xr(z) - Dr(z) * (1 - |y/b|^nr(z))^(1/nr(z)).

Front tip x_tip(z) = Xs + D defines the side-view nose profile (windshield rake, mask,
bumper bulge); D(z) and n(z) define the plan-view rounding. All functions are monotone
cubic (PCHIP) interpolants of reference-derived control points, so the surface is C1 and the
same analytic functions are reused to place recesses, lamps and glazing exactly on it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import PchipInterpolator


def _f(points):
    z, v = zip(*points)
    return PchipInterpolator(np.array(z, float), np.array(v, float), extrapolate=True)


@dataclass
class BodyProfile:
    z_bottom: float
    z_top: float
    half_width: list            # [(z, b)]
    front_tip: list             # [(z, x_tip)]
    front_depth: list           # [(z, D)]
    front_exp: list             # [(z, n)]
    rear_tip: list              # [(z, x_rear_tip)]  (most negative x)
    rear_depth: list = field(default_factory=lambda: [(0.0, 0.15), (10.0, 0.15)])
    rear_exp: list = field(default_factory=lambda: [(0.0, 6.0), (10.0, 6.0)])
    roof_crown: float = 0.0     # extra dome height at roof centre [m]
    #: callables (y, z) -> dx added to the front surface (smooth sculpt features)
    front_sculpt: list = field(default_factory=list)

    def __post_init__(self):
        self.b = _f(self.half_width)
        self.xt = _f(self.front_tip)
        self.D = _f(self.front_depth)
        self.n = _f(self.front_exp)
        self.xr = _f(self.rear_tip)
        self.Dr = _f(self.rear_depth)
        self.nr = _f(self.rear_exp)

    # ---------------------------------------------------------------- analytic surface
    def front_x(self, y, z):
        """x of the front surface at (y, z) for |y| < b(z)."""
        b = float(self.b(z)); n = float(self.n(z)); D = float(self.D(z))
        t = np.clip(np.abs(y) / b, 0, 1)
        return float(self.xt(z)) - D + D * (1 - t ** n) ** (1 / n) + self.sculpt(y, z)

    def sculpt(self, y, z):
        return sum(f(y, z) for f in self.front_sculpt) if self.front_sculpt else 0.0

    def rear_x(self, y, z):
        b = float(self.b(z)); n = float(self.nr(z)); D = float(self.Dr(z))
        t = np.clip(np.abs(y) / b, 0, 1)
        return float(self.xr(z)) + D - D * (1 - t ** n) ** (1 / n)

    def front_normal(self, y, z, h=1e-3):
        """Outward unit normal of the front surface at (y, z)."""
        dxdy = (self.front_x(y + h, z) - self.front_x(y - h, z)) / (2 * h)
        dxdz = (self.front_x(y, z + h) - self.front_x(y, z - h)) / (2 * h)
        nrm = np.array([1.0, -dxdy, -dxdz])
        return nrm / np.linalg.norm(nrm)

    def side_y(self, z):
        return float(self.b(z))

    # ---------------------------------------------------------------- mesh
    def contour(self, z, n_rear=20, n_side=110, n_front=72):
        b = float(self.b(z))
        xs_f = float(self.xt(z)) - float(self.D(z))
        xs_r = float(self.xr(z)) + float(self.Dr(z))
        pts = []
        # rear end: y from -b to +b
        phi = np.linspace(-np.pi / 2, np.pi / 2, n_rear, endpoint=False)
        nr, Dr = float(self.nr(z)), float(self.Dr(z))
        for p in phi:
            s, c = np.sin(p), np.cos(p)
            y = b * np.sign(s) * abs(s) ** (2 / nr)
            x = xs_r - Dr * abs(c) ** (2 / nr)
            pts.append((x, y))
        # left side (y=+b) rear->front, clustered near the ends
        u = np.linspace(0, 1, n_side, endpoint=False)
        for t in u:
            pts.append((xs_r + (xs_f - xs_r) * t, b))
        # front end: y from +b to -b
        nf, D = float(self.n(z)), float(self.D(z))
        phi = np.linspace(np.pi / 2, -np.pi / 2, n_front, endpoint=False)
        for p in phi:
            s, c = np.sin(p), np.cos(p)
            y = b * np.sign(s) * abs(s) ** (2 / nf)
            x = xs_f + D * abs(c) ** (2 / nf) + self.sculpt(y, z)
            pts.append((x, y))
        # right side front->rear
        for t in u:
            pts.append((xs_f + (xs_r - xs_f) * t, -b))
        return np.array(pts)

    def levels(self, n=90):
        # cluster levels towards the roof shoulder and the bottom edge
        u = np.linspace(0, 1, n)
        w = u + 0.12 * np.sin(2 * np.pi * u) / (2 * np.pi)
        return self.z_bottom + (self.z_top - self.z_bottom) * (1 - (1 - w) ** 1.6)

    def build(self, n_levels=90, cap_rings=10, **contour_kw):
        """Return (verts[N,3], faces) of a closed body mesh."""
        zs = self.levels(n_levels)
        rings = []
        for z in zs:
            c = self.contour(z, **contour_kw)
            rings.append(np.column_stack([c, np.full(len(c), z)]))
        P = np.stack(rings)            # [levels, m, 3]
        L, M = P.shape[:2]
        verts = [p for p in P.reshape(-1, 3)]
        faces = []
        for i in range(L - 1):
            for j in range(M):
                a = i * M + j; b_ = i * M + (j + 1) % M
                faces.append((a, b_, b_ + M, a + M))
        # roof cap: shrink top ring towards its centre line (y -> 0) with a crown
        top = P[-1]
        prev = [(L - 1) * M + j for j in range(M)]
        xc = top[:, 0]
        for k in range(1, cap_rings + 1):
            s = 1 - k / cap_rings
            ring = top.copy()
            ring[:, 1] *= s
            # pull x of end points inward proportionally so the cap stays inside the contour
            ring[:, 2] = top[:, 2] + self.roof_crown * (1 - s ** 2)
            idx = []
            for p in ring:
                verts.append(p); idx.append(len(verts) - 1)
            for j in range(M):
                a, b_ = prev[j], prev[(j + 1) % M]
                c_, d = idx[(j + 1) % M], idx[j]
                faces.append((a, b_, c_, d))
            prev = idx
        # bottom cap (flat)
        bot = [j for j in range(M)]
        cb = len(verts); verts.append(np.array([P[0][:, 0].mean(), 0.0, zs[0]]))
        for j in range(M):
            faces.append((bot[(j + 1) % M], bot[j], cb))
        return np.array(verts), faces


# ------------------------------------------------------------------ sculpt helpers
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def polygon_sdf(px, py, poly):
    """Signed distance from point to a closed polygon (negative inside)."""
    poly = np.asarray(poly, float)
    d = np.inf
    inside = False
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]; bx, by = poly[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        wx, wy = px - ax, py - ay
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        dx, dy = wx - ex * t, wy - ey * t
        d = min(d, (dx * dx + dy * dy) ** 0.5)
        if (ay > py) != (by > py) and px < ax + (py - ay) * ex / ey:
            inside = not inside
    return -d if inside else d


def recess_field(poly, depth, blend):
    """dx(y,z) = -depth inside polygon, smoothly blended over ``blend`` metres outside."""
    def f(y, z):
        d = polygon_sdf(y, z, poly)
        return -depth * (1.0 - smoothstep(-blend * 0.5, blend * 0.5, d))
    return f


def bulge_field(center, radii, height):
    """Smooth elliptical bump (+x) at (y,z) centre with radii (ry, rz)."""
    cy, cz = center; ry, rz = radii
    def f(y, z):
        r2 = ((y - cy) / ry) ** 2 + ((z - cz) / rz) ** 2
        return height * (1 - smoothstep(0.0, 1.0, r2))
    return f
