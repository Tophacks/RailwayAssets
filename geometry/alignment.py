# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Mathematical railway alignments.

Horizontal geometry is a chain of elements whose curvature varies linearly with arc
length (straights, circular arcs and clothoid transition spirals are all special cases).
Positions are evaluated analytically for straights/arcs and by composite Gauss-Legendre
quadrature for clothoids (absolute error < 1e-9 m for practical elements), so every query is
a pure function of chainage — independent of any sampling density.

Vertical geometry: grade is piecewise linear in chainage (constant on tangents, varying
linearly through parabolic vertical curves); elevation is its exact integral.
Cant (superelevation) is piecewise linear in chainage.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field

import numpy as np

from railwayassets.physics.core.constants import RAIL_CENTRE_DISTANCE

_GL_X, _GL_W = np.polynomial.legendre.leggauss(6)


@dataclass(frozen=True)
class HorizontalElement:
    kind: str          # "straight" | "arc" | "clothoid"
    length: float
    k0: float          # curvature at start [1/m], +ve = left
    k1: float          # curvature at end
    s0: float = 0.0    # start chainage
    x0: float = 0.0
    y0: float = 0.0
    h0: float = 0.0    # start heading [rad]

    def heading(self, u: float) -> float:
        return self.h0 + self.k0 * u + (self.k1 - self.k0) * u * u / (2.0 * self.length)

    def curvature(self, u: float) -> float:
        return self.k0 + (self.k1 - self.k0) * u / self.length

    def position(self, u: float) -> tuple[float, float]:
        if u == 0.0:
            return self.x0, self.y0
        if self.k0 == 0.0 and self.k1 == 0.0:
            return self.x0 + u * math.cos(self.h0), self.y0 + u * math.sin(self.h0)
        if self.k0 == self.k1:
            k = self.k0
            return (self.x0 + (math.sin(self.h0 + k * u) - math.sin(self.h0)) / k,
                    self.y0 - (math.cos(self.h0 + k * u) - math.cos(self.h0)) / k)
        # clothoid: composite Gauss-Legendre over panels of <= 10 m
        n = max(1, math.ceil(u / 10.0))
        edges = np.linspace(0.0, u, n + 1)
        a, b = edges[:-1, None], edges[1:, None]
        t = 0.5 * (b - a) * _GL_X[None, :] + 0.5 * (a + b)
        th = self.h0 + self.k0 * t + (self.k1 - self.k0) * t * t / (2.0 * self.length)
        w = 0.5 * (b - a) * _GL_W[None, :]
        return self.x0 + float(np.sum(w * np.cos(th))), self.y0 + float(np.sum(w * np.sin(th)))


@dataclass(frozen=True)
class TrackPoint:
    s: float
    x: float
    y: float
    z: float
    heading: float
    curvature: float
    grade: float
    cant: float
    speed_limit: float

    @property
    def radius(self) -> float:
        return math.inf if self.curvature == 0.0 else 1.0 / abs(self.curvature)

    @property
    def cant_angle(self) -> float:
        """Roll angle of the track plane [rad] (+ve banks left, i.e. into a left curve)."""
        return math.asin(max(-1.0, min(1.0, self.cant / RAIL_CENTRE_DISTANCE)))

    @property
    def pitch(self) -> float:
        return math.atan(self.grade)

    def direction(self) -> tuple[float, float, float]:
        c = math.cos(self.pitch)
        return (c * math.cos(self.heading), c * math.sin(self.heading), math.sin(self.pitch))


class _PiecewiseLinear:
    """f(s) piecewise linear through breakpoints; held constant outside."""

    def __init__(self, s: list[float], v: list[float]):
        if len(s) != len(v) or len(s) == 0:
            raise ValueError("breakpoints mismatch")
        if any(b < a for a, b in zip(s, s[1:])):
            raise ValueError("breakpoints must be non-decreasing")
        self.s, self.v = list(s), list(v)
        # cumulative integral at breakpoints (trapezoid is exact for linear pieces)
        self.cum = [0.0]
        for i in range(1, len(s)):
            self.cum.append(self.cum[-1] + 0.5 * (v[i] + v[i - 1]) * (s[i] - s[i - 1]))

    def __call__(self, x: float) -> float:
        s, v = self.s, self.v
        if x <= s[0]:
            return v[0]
        if x >= s[-1]:
            return v[-1]
        i = bisect.bisect_right(s, x) - 1
        if s[i + 1] == s[i]:
            return v[i + 1]
        return v[i] + (v[i + 1] - v[i]) * (x - s[i]) / (s[i + 1] - s[i])

    def integral(self, x: float) -> float:
        """Exact integral from s[0] to x (linear extrapolation as constant outside)."""
        s, v = self.s, self.v
        if x <= s[0]:
            return v[0] * (x - s[0])
        if x >= s[-1]:
            return self.cum[-1] + v[-1] * (x - s[-1])
        i = bisect.bisect_right(s, x) - 1
        return self.cum[i] + 0.5 * (v[i] + self(x)) * (x - s[i])


@dataclass
class Alignment:
    elements: list[HorizontalElement]
    grade_fn: _PiecewiseLinear
    cant_fn: _PiecewiseLinear
    speed_limits: list[tuple[float, float]]  # (start chainage, limit m/s), sorted
    z0: float = 0.0
    name: str = "alignment"
    metadata: dict = field(default_factory=dict)

    @property
    def length(self) -> float:
        e = self.elements[-1]
        return e.s0 + e.length

    def _element(self, s: float) -> tuple[HorizontalElement, float]:
        starts = [e.s0 for e in self.elements]
        i = max(0, bisect.bisect_right(starts, s) - 1)
        e = self.elements[i]
        return e, s - e.s0

    def _xy_heading_curv(self, s: float) -> tuple[float, float, float, float]:
        if s <= 0.0:
            e = self.elements[0]
            return e.x0 + s * math.cos(e.h0), e.y0 + s * math.sin(e.h0), e.h0, 0.0
        if s > self.length:
            e = self.elements[-1]
            x, y = e.position(e.length)
            h = e.heading(e.length)
            d = s - self.length
            return x + d * math.cos(h), y + d * math.sin(h), h, 0.0
        e, u = self._element(s)
        x, y = e.position(u)
        return x, y, e.heading(u), e.curvature(u)

    def grade(self, s: float) -> float:
        return self.grade_fn(s)

    def elevation(self, s: float) -> float:
        return self.z0 + self.grade_fn.integral(s)

    def cant(self, s: float) -> float:
        return self.cant_fn(s)

    def curvature(self, s: float) -> float:
        return self._xy_heading_curv(s)[3]

    def speed_limit(self, s: float) -> float:
        starts = [a for a, _ in self.speed_limits]
        i = bisect.bisect_right(starts, s) - 1
        return self.speed_limits[max(i, 0)][1] if self.speed_limits else math.inf

    def at(self, s: float) -> TrackPoint:
        x, y, h, k = self._xy_heading_curv(s)
        return TrackPoint(s, x, y, self.elevation(s), h, k, self.grade(s), self.cant(s), self.speed_limit(s))

    def sample(self, step: float = 1.0) -> list[TrackPoint]:
        n = max(2, int(math.ceil(self.length / step)) + 1)
        return [self.at(float(s)) for s in np.linspace(0.0, self.length, n)]

    def to_dict(self, sample_step: float = 2.0) -> dict:
        """Serialisable description (elements + sampled polyline) for viewers/consumers."""
        return {
            "name": self.name,
            "length": self.length,
            "elements": [dict(kind=e.kind, s0=e.s0, length=e.length, k0=e.k0, k1=e.k1) for e in self.elements],
            "grade_breakpoints": list(zip(self.grade_fn.s, self.grade_fn.v)),
            "cant_breakpoints": list(zip(self.cant_fn.s, self.cant_fn.v)),
            "speed_limits": self.speed_limits,
            "samples": [dict(s=p.s, x=p.x, y=p.y, z=p.z, heading=p.heading, curvature=p.curvature,
                             grade=p.grade, cant=p.cant) for p in self.sample(sample_step)],
            "metadata": self.metadata,
        }

    @staticmethod
    def straight(length: float, gradient: float = 0.0, speed_limit: float = math.inf, name="straight") -> "Alignment":
        return AlignmentBuilder(name).straight(length).grade(0.0, gradient).speed_limit(0.0, speed_limit).build()


class AlignmentBuilder:
    """Fluent construction of an alignment.

    >>> a = (AlignmentBuilder("demo").straight(200).clothoid(80, to_radius=600, left=True)
    ...      .arc(300).clothoid(80, to_radius=math.inf).straight(200).build())
    """

    def __init__(self, name: str = "alignment", x0=0.0, y0=0.0, heading0=0.0, z0=0.0):
        self.name = name
        self._els: list[HorizontalElement] = []
        self._s = 0.0
        self._x, self._y, self._h = x0, y0, heading0
        self._k = 0.0
        self._grade_pts: list[tuple[float, float]] = []
        self._cant_pts: list[tuple[float, float]] = []
        self._limits: list[tuple[float, float]] = []
        self._z0 = z0
        self.metadata: dict = {}

    def _add(self, kind, length, k0, k1):
        if length <= 0:
            raise ValueError("element length must be positive")
        e = HorizontalElement(kind, float(length), k0, k1, self._s, self._x, self._y, self._h)
        self._els.append(e)
        self._x, self._y = e.position(e.length)
        self._h = e.heading(e.length)
        self._s += e.length
        self._k = k1
        return self

    def straight(self, length):
        if self._k != 0.0:
            raise ValueError("curvature discontinuity: add a clothoid to zero curvature first, or use force_straight")
        return self._add("straight", length, 0.0, 0.0)

    def force_straight(self, length):
        self._k = 0.0
        return self._add("straight", length, 0.0, 0.0)

    def arc(self, length, radius: float | None = None, left: bool | None = None):
        if radius is not None:
            k = (1.0 if (left is None or left) else -1.0) / radius
            self._k = k
        if self._k == 0.0:
            raise ValueError("arc needs a radius")
        return self._add("arc", length, self._k, self._k)

    def clothoid(self, length, to_radius: float, left: bool = True):
        k1 = 0.0 if not math.isfinite(to_radius) else (1.0 if left else -1.0) / to_radius
        return self._add("clothoid", length, self._k, k1)

    def grade(self, s: float, gradient: float):
        """Set grade breakpoint (use pairs to form tangents and vertical curves)."""
        self._grade_pts.append((s, gradient)); return self

    def vertical_curve(self, s_pvi: float, g_in: float, g_out: float, length: float):
        """Parabolic vertical curve centred on PVI chainage (grade varies linearly)."""
        self._grade_pts += [(s_pvi - length / 2, g_in), (s_pvi + length / 2, g_out)]
        return self

    def cant(self, s: float, cant_m: float):
        self._cant_pts.append((s, cant_m)); return self

    def speed_limit(self, s: float, limit_ms: float):
        self._limits.append((s, limit_ms)); return self

    def build(self) -> Alignment:
        g = sorted(self._grade_pts) or [(0.0, 0.0)]
        c = sorted(self._cant_pts) or [(0.0, 0.0)]
        return Alignment(self._els, _PiecewiseLinear([a for a, _ in g], [b for _, b in g]),
                         _PiecewiseLinear([a for a, _ in c], [b for _, b in c]),
                         sorted(self._limits) or [(0.0, math.inf)], self._z0, self.name, self.metadata)
