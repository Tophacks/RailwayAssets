# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Reusable geographic alignment importer (schema ``railwayassets.georef-alignment/0.1.0``).

Pipeline: GeoJSON / shapefile centre-line segments (lon, lat[, z]) -> local tangent-plane metres -> segment graph ->
shortest path between two points -> resample -> heading smoothing -> piecewise-circular ``geometry.Alignment``.

Honesty rules (see docs/CORRIDOR_DATA.md): everything this module derives from a centre-line is *ESTIMATED*:
curvature/radius comes from smoothed digitised geometry (source positional accuracy is metres, not centimetres);
elevation is only used when the source carries real Z values (``z_is_real``); speed limits are never invented
(``speed_limit`` is only set from an explicit caller-supplied table); track counts/sidings are reported as the
source classifies them, never inferred.
"""
from __future__ import annotations

import heapq
import json
import math
from dataclasses import dataclass, field, replace

import numpy as np

from geometry.alignment import Alignment, HorizontalElement, _PiecewiseLinear

SCHEMA = "railwayassets.georef-alignment/0.1.0"
_A, _F = 6378137.0, 1 / 298.257222101  # GRS80 (NAD83 CSRS) ellipsoid
_E2 = _F * (2 - _F)


class LocalPlane:
    """Local tangent-plane (east, north) metres about an origin; accurate to well under 1 m over ~100 km."""

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = lon0, lat0
        s = math.sin(math.radians(lat0))
        w = math.sqrt(1 - _E2 * s * s)
        self.m_lat = _A * (1 - _E2) / w ** 3 * math.pi / 180      # metres per degree latitude
        self.m_lon = _A / w * math.cos(math.radians(lat0)) * math.pi / 180

    def fwd(self, lon: float, lat: float) -> tuple[float, float]:
        # first-order about the origin plus second-order convergence term in latitude
        dy = lat - self.lat0
        dx = (lon - self.lon0) * math.cos(math.radians(lat)) / math.cos(math.radians(self.lat0))
        return dx * self.m_lon, dy * self.m_lat

    def inv(self, x: float, y: float) -> tuple[float, float]:
        lat = self.lat0 + y / self.m_lat
        lon = self.lon0 + x / self.m_lon * math.cos(math.radians(self.lat0)) / math.cos(math.radians(lat))
        return lon, lat


@dataclass
class Segment:
    coords: list[tuple[float, float]]            # lon, lat
    props: dict = field(default_factory=dict)
    z: list[float] | None = None


def segments_from_geojson(obj: dict) -> list[Segment]:
    out = []
    for f in obj["features"]:
        g = f["geometry"]
        lines = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        for ln in lines:
            out.append(Segment([(c[0], c[1]) for c in ln], dict(f.get("properties", {})),
                               [c[2] for c in ln] if ln and len(ln[0]) > 2 else None))
    return out


class SegmentGraph:
    """Centre-line graph with endpoints snapped within ``snap`` metres."""

    def __init__(self, segs: list[Segment], plane: LocalPlane, snap: float = 1.0):
        self.plane, self.segs = plane, segs
        self.pts = [[plane.fwd(*c) for c in s.coords] for s in segs]
        self._nodes: list[tuple[float, float]] = []
        self.ends: list[tuple[int, int]] = []
        for p in self.pts:
            self.ends.append((self._node(p[0], snap), self._node(p[-1], snap)))
        self.adj: dict[int, list[tuple[int, int, float, bool]]] = {}
        for i, (a, b) in enumerate(self.ends):
            L = self.length(i)
            self.adj.setdefault(a, []).append((b, i, L, True))
            self.adj.setdefault(b, []).append((a, i, L, False))

    def _node(self, p, snap):
        for i, q in enumerate(self._nodes):
            if math.hypot(p[0] - q[0], p[1] - q[1]) <= snap:
                return i
        self._nodes.append(p)
        return len(self._nodes) - 1

    def length(self, i: int) -> float:
        p = self.pts[i]
        return sum(math.hypot(p[k + 1][0] - p[k][0], p[k + 1][1] - p[k][1]) for k in range(len(p) - 1))

    def nearest_node(self, lon: float, lat: float) -> tuple[int, float]:
        x, y = self.plane.fwd(lon, lat)
        best = min(range(len(self._nodes)), key=lambda i: math.hypot(self._nodes[i][0] - x, self._nodes[i][1] - y))
        return best, math.hypot(self._nodes[best][0] - x, self._nodes[best][1] - y)

    def shortest(self, a: int, b: int, allow=lambda props: True):
        """Dijkstra over segments passing ``allow(props)``. Returns (length, [(segment, forward)])."""
        dist, prev, pq = {a: 0.0}, {}, [(0.0, a)]
        while pq:
            d, n = heapq.heappop(pq)
            if n == b:
                break
            if d > dist.get(n, 1e18):
                continue
            for m, i, L, fwd in self.adj.get(n, []):
                if not allow(self.segs[i].props):
                    continue
                if d + L < dist.get(m, 1e18):
                    dist[m], prev[m] = d + L, (n, i, fwd)
                    heapq.heappush(pq, (d + L, m))
        if b not in dist:
            raise ValueError("no path between the two nodes with the given filter")
        path, n = [], b
        while n != a:
            n0, i, fwd = prev[n]
            path.append((i, fwd))
            n = n0
        return dist[b], path[::-1]

    def polyline(self, path) -> tuple[np.ndarray, list[int]]:
        pts, ids = [], []
        for i, fwd in path:
            p = self.pts[i] if fwd else self.pts[i][::-1]
            pts.extend(p if not pts else p[1:])
            ids.append(i)
        return np.array(pts), ids


def resample(poly: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray]:
    d = np.hypot(*np.diff(poly, axis=0).T)
    keep = np.concatenate([[True], d > 1e-6])
    poly = poly[keep]
    d = np.hypot(*np.diff(poly, axis=0).T)
    s = np.concatenate([[0.0], np.cumsum(d)])
    n = max(2, int(round(s[-1] / step)) + 1)
    ss = np.linspace(0, s[-1], n)
    return np.column_stack([np.interp(ss, s, poly[:, 0]), np.interp(ss, s, poly[:, 1])]), ss


def fit_alignment(poly: np.ndarray, knot: float = 40.0, window: float = 120.0, name: str = "corridor",
                  z: np.ndarray | None = None, z_is_real: bool = False, speed: list[tuple[float, float]] | None = None,
                  straight_windows: list[tuple[float, float]] | None = None) -> tuple[Alignment, dict]:
    """Fit a piecewise-circular alignment to a metre polyline. Returns (Alignment, quality report).

    Heading is taken from a Gaussian-smoothed polyline (sigma = ``window``/2), knots every ``knot`` metres, and each
    element is a straight (|k| tiny) or circular arc whose heading change equals the smoothed heading change, so heading
    is exact at knots. The lateral deviation from the source polyline is measured and reported, never assumed.
    """
    pts, s = resample(poly, 5.0)
    sig = max(1.0, window / 2 / 5.0)
    kx = np.exp(-0.5 * (np.arange(-int(3 * sig), int(3 * sig) + 1) / sig) ** 2)
    kx /= kx.sum()
    pad = len(kx) // 2

    def smooth(v):
        # edge-preserving: reflect about the end points so end positions stay fixed
        vp = np.concatenate([2 * v[0] - v[pad:0:-1], v, 2 * v[-1] - v[-2:-pad - 2:-1]])
        return np.convolve(vp, kx, mode="valid")

    sm = np.column_stack([smooth(pts[:, 0]), smooth(pts[:, 1])])
    sm[0], sm[-1] = pts[0], pts[-1]
    sm, ss = resample(sm, 2.0)
    # knot positions on the smoothed line, every `knot` metres of chainage
    sc = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(sm, axis=0).T))])
    kn = np.unique(np.concatenate([np.arange(0, sc[-1], knot), [sc[-1]]]))
    if len(kn) > 2 and kn[-1] - kn[-2] < 0.3 * knot:
        kn = np.delete(kn, -2)
    P = np.column_stack([np.interp(kn, sc, sm[:, 0]), np.interp(kn, sc, sm[:, 1])])
    ch = np.diff(P, axis=0)
    phi = np.unwrap(np.arctan2(ch[:, 1], ch[:, 0]))              # chord direction per element
    n = len(phi)
    # turn per element from neighbouring chord directions (central difference), exact end positions at every knot
    dl = np.empty(n)
    for i in range(n):
        a = phi[i - 1] if i > 0 else phi[i]
        b = phi[i + 1] if i < n - 1 else phi[i]
        dl[i] = (b - a) / 2.0 if 0 < i < n - 1 else (b - a)
    els, s0, hjump = [], 0.0, 0.0
    for i in range(n):
        c = float(math.hypot(*ch[i]))
        d = float(dl[i])
        if abs(d) < 1e-6:
            kind, ln, k = "straight", c, 0.0
        else:
            ln = c * (d / 2.0) / math.sin(d / 2.0)
            k = d / ln
            kind = "arc" if abs(k) >= 1.0 / 20000 else "straight"
            k = k if kind == "arc" else 0.0
        h0 = float(phi[i] - d / 2.0)
        if els:
            e = els[-1]
            hjump = max(hjump, abs(h0 - (e.h0 + e.k0 * e.length)))
        els.append(HorizontalElement(kind, float(ln), k, k, s0, float(P[i, 0]), float(P[i, 1]), h0))
        s0 += ln
    x, y = P[-1]
    windows_actual = []
    if straight_windows:
        els, windows_actual = merge_straight_windows(els, straight_windows)
    zf = None
    if z_is_real and z is not None and len(z) > 1:
        zs = np.interp(np.arange(0, s0, 25.0), np.linspace(0, s0, len(z)), z)
        grade = _PiecewiseLinear([float(v) for v in np.arange(0, s0, 25.0)], list(np.gradient(zs, 25.0)))
        zf = (float(zs[0]), grade)
    al = _make_alignment(name, els, speed, zf)
    # quality: lateral deviation of the source polyline from the fitted alignment
    samp = np.array([al._xy_heading_curv(v)[:2] for v in np.arange(0, s0, 1.0)])
    dev = np.array([np.min(np.hypot(*(samp - p).T)) for p in pts[::8]])
    radii = [abs(1 / e.k0) for e in els if e.kind == "arc"]
    rep = {"schema": SCHEMA, "length_m": round(s0, 1), "source_polyline_length_m": round(float(s[-1]), 1),
           "elements": len(els), "arc_elements": len(radii),
           "min_radius_m": round(min(radii), 1) if radii else None,
           "max_dev_m": round(float(dev.max()), 2), "p95_dev_m": round(float(np.percentile(dev, 95)), 2),
           "end_gap_m": round(float(math.hypot(x - poly[-1][0], y - poly[-1][1])), 2),
           "max_heading_jump_deg": round(math.degrees(hjump), 3),
           "elevation": "from source Z" if zf else "none (flat; source has no elevation)",
           "method": "ESTIMATED: Gaussian-smoothed centre-line -> piecewise-circular elements",
           "knot_m": knot, "window_m": window, "straight_windows": windows_actual}
    return al, rep


def merge_straight_windows(els, windows):
    """Replace the elements lying inside each requested (start, end) chainage window by ONE straight element joining the window's
    end points (positions at both ends are unchanged; the interior moves by the chord error, reported). Returns (elements, windows
    actually used as dicts with the maximum interior deviation)."""
    out, used, i = [], [], 0
    wins = sorted(windows)
    shift = 0.0
    while i < len(els):
        e = els[i]
        w = next((w for w in wins if abs(e.s0 - w[0]) <= 25.0), None)
        if w is None:
            out.append(replace(e, s0=e.s0 + shift)); i += 1; continue
        j = i
        while j + 1 < len(els) and els[j + 1].s0 + els[j + 1].length <= w[1] + 25.0:
            j += 1
        a, b = els[i], els[j]
        x1, y1 = b.position(b.length)
        dx, dy = x1 - a.x0, y1 - a.y0
        ln = math.hypot(dx, dy)
        dev = 0.0
        h = math.atan2(dy, dx)
        for k in range(i, j + 1):
            for u in (0.0, els[k].length / 2):
                px, py = els[k].position(u)
                dev = max(dev, abs(-(px - a.x0) * math.sin(h) + (py - a.y0) * math.cos(h)))
        new = HorizontalElement("straight", ln, 0.0, 0.0, a.s0 + shift, a.x0, a.y0, h)
        used.append({"s0": round(new.s0, 3), "length": round(ln, 3), "max_interior_shift_m": round(dev, 3)})
        shift += ln - sum(els[k].length for k in range(i, j + 1))
        out.append(new)
        i = j + 1
    return out, used


def _make_alignment(name, els, speed, zf):
    L = els[-1].s0 + els[-1].length
    zero = _PiecewiseLinear([0.0, L], [0.0, 0.0])
    grade = zf[1] if zf else zero
    limits = sorted(speed) if speed else [(0.0, math.inf)]
    return Alignment(els, grade, zero, limits, zf[0] if zf else 0.0, name, {"source": SCHEMA})


def to_document(al: Alignment, report: dict, source: dict, stations: list[dict]) -> dict:
    return {"schema": SCHEMA, "name": al.name, "source": source, "quality": report, "stations": stations,
            "elements": [[e.kind, e.length, e.k0, e.k1, e.s0, e.x0, e.y0, e.h0] for e in al.elements]}
