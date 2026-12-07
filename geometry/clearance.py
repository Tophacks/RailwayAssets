# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Curve clearance of vehicles and consists, computed from the exported (approved) GLB geometry.

Three quantities are evaluated, all in the horizontal plane:

* **Swept envelope** — the lateral extent of each vehicle relative to the track centreline
  while it stands on an alignment (body on the chord between its bogie pivots, as in
  ``vehicle_pose``). On a curve of radius R the body overhangs *inside* the curve between the
  bogies (centre throw) and *outside* beyond them (end throw).
* **Inter-vehicle gap** — the minimum distance between the rigid outlines of adjacent vehicles
  (gangway bellows, couplers and hoses are flexible/articulated and excluded). Negative = the
  rigid bodies would overlap.
* **Platform gap** — distance from a platform edge (given offset from the track centre and
  height above rail) to the nearest vehicle part below that height.

Scope and assumptions (see VALIDATION.md):
  * kinematic outline only: no suspension roll/lateral play, wheel/rail play, cant-induced
    lean or dynamic sway; real gauging adds these allowances on top;
  * vehicles are placed at fixed arc-length spacing (coupler face to coupler face) — coupler
    angling is reported, not simulated;
  * outlines are convex hulls per height band, so local recesses are filled (conservative).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from railwayassets.glb import read_glb_bytes

from .alignment import Alignment, AlignmentBuilder
from .kinematics import vehicle_pose

#: material roles that do not form part of the rigid vehicle outline
FLEXIBLE_ROLES = ("rubber", "coupler", "hose")


# ----------------------------------------------------------------------------- GLB geometry
def _trs(n) -> np.ndarray:
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    M = np.eye(4)
    if "scale" in n:
        M = np.diag(list(n["scale"]) + [1.0]) @ M
    if "rotation" in n:
        x, y, z, w = n["rotation"]
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        Rm = np.eye(4); Rm[:3, :3] = R
        M = Rm @ M
    if "translation" in n:
        T = np.eye(4); T[:3, 3] = n["translation"]
        M = T @ M
    return M


def _positions(g, binc, acc_index) -> np.ndarray:
    a = g["accessors"][acc_index]
    assert a["componentType"] == 5126 and a["type"] == "VEC3", "only float VEC3 positions supported"
    bv = g["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    raw = np.frombuffer(binc, dtype=np.uint8, count=stride * (a["count"] - 1) + 12, offset=off)
    idx = (np.arange(a["count"])[:, None] * stride + np.arange(12)[None, :])
    return raw[idx].copy().view("<f4").reshape(-1, 3).astype(float)


@dataclass
class VehicleGeometry:
    """Vertices of one vehicle in its own frame (x forward, y left, z up; origin on rail at centre)."""
    name: str
    body_rigid: np.ndarray            # [N,3] rigid parts carried by the body
    body_all: np.ndarray              # [N,3] body incl. flexible parts (gangways, couplers, hoses)
    bogies: dict = field(default_factory=dict)   # bogie name -> (pivot x, [N,3] verts in bogie frame)

    @classmethod
    def from_glb(cls, path: str | Path) -> "VehicleGeometry":
        g, binc = read_glb_bytes(Path(path).read_bytes())
        mats = [m.get("name", "") for m in g.get("materials", [])]
        to_vehicle = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)  # glTF -> Blender frame
        rigid, every, bogies = [], [], {}
        parents = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", [])}

        def world(i):
            M = _trs(g["nodes"][i])
            while i in parents:
                i = parents[i]
                M = _trs(g["nodes"][i]) @ M
            return M

        def bogie_of(i):
            while True:
                nm = g["nodes"][i].get("name", "")
                if nm.endswith(("_bogie_A", "_bogie_B")):
                    return i
                if i not in parents:
                    return None
                i = parents[i]

        for i, n in enumerate(g["nodes"]):
            if "mesh" not in n:
                continue
            M = to_vehicle @ world(i)
            b = bogie_of(i)
            for p in g["meshes"][n["mesh"]]["primitives"]:
                v = _positions(g, binc, p["attributes"]["POSITION"])
                v = (M[:3, :3] @ v.T).T + M[:3, 3]
                role = mats[p["material"]] if "material" in p else ""
                if b is not None:
                    piv = to_vehicle @ world(b)
                    name = g["nodes"][b]["name"]
                    x0 = float(piv[0, 3])
                    local = v - np.array([x0, 0.0, 0.0])
                    prev = bogies.get(name, (x0, np.zeros((0, 3))))[1]
                    bogies[name] = (x0, np.vstack([prev, local]))
                    continue
                every.append(v)
                if not role.startswith(FLEXIBLE_ROLES):
                    rigid.append(v)
        return cls(Path(path).stem, np.vstack(rigid), np.vstack(every), bogies)

    def hull(self, z0=-1.0, z1=10.0, rigid=True, spacing: float = 0.05) -> np.ndarray:
        """Plan-view convex hull (counter-clockwise [M,2]) of the body parts between heights z0 and z1.

        Edges are resampled every ``spacing`` metres: on a curve the largest inward overhang
        (centre throw) occurs mid-edge, not at a hull vertex.
        """
        v = self.body_rigid if rigid else self.body_all
        v = v[(v[:, 2] >= z0) & (v[:, 2] <= z1)]
        if len(v) < 3:
            return np.zeros((0, 2))
        return densify(v[ConvexHull(v[:, :2]).vertices, :2], spacing)

    def bogie_hulls(self, z0=-1.0, z1=10.0) -> dict:
        out = {}
        for name, (x0, v) in self.bogies.items():
            v = v[(v[:, 2] >= z0) & (v[:, 2] <= z1)]
            if len(v) >= 3:
                out[name] = (x0, v[ConvexHull(v[:, :2]).vertices, :2])
        return out


# ----------------------------------------------------------------------------- placement
def _rot(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, -s], [s, c]])


def place_body(hull_xy: np.ndarray, alignment: Alignment, s_centre: float, truck_centres: float, reversed_: bool = False):
    """World-frame outline of a body whose centre is at chainage ``s_centre`` (chord between pivots)."""
    pose = vehicle_pose(alignment, s_centre, truck_centres, 1.0)
    yaw = pose.yaw + (math.pi if reversed_ else 0.0)
    return (hull_xy @ _rot(yaw).T) + np.array(pose.centre[:2])


def place_bogie(hull_xy: np.ndarray, alignment: Alignment, s_pivot: float, reversed_: bool = False):
    tp = alignment.at(s_pivot)
    yaw = tp.heading + (math.pi if reversed_ else 0.0)
    return (hull_xy @ _rot(yaw).T) + np.array([tp.x, tp.y])


def lateral_offset(alignment: Alignment, p, s_guess: float, iters: int = 30) -> tuple[float, float]:
    """Signed lateral offset of world point ``p`` from the track centreline (+ left of the direction of
    increasing chainage) and the chainage of its foot point (Newton iteration on the tangent condition)."""
    s = float(np.clip(s_guess, 0.0, alignment.length))
    for _ in range(iters):
        tp = alignment.at(s)
        t = np.array([math.cos(tp.heading), math.sin(tp.heading)])
        d = np.asarray(p, float) - np.array([tp.x, tp.y])
        f = d @ t
        k = alignment.curvature(s)
        n = np.array([-t[1], t[0]])
        denom = 1.0 - k * (d @ n)
        step = f / denom if abs(denom) > 1e-9 else f
        s_new = float(np.clip(s + step, 0.0, alignment.length))
        if abs(s_new - s) < 1e-10:
            s = s_new
            break
        s = s_new
    tp = alignment.at(s)
    n = np.array([-math.sin(tp.heading), math.cos(tp.heading)])
    return float((np.asarray(p, float) - np.array([tp.x, tp.y])) @ n), s


# ----------------------------------------------------------------------------- polygon distance
def _points_to_polygon(P: np.ndarray, Q: np.ndarray) -> float:
    """Minimum distance from the points P to the closed polyline Q (vectorised)."""
    A, B = Q, np.roll(Q, -1, axis=0)
    AB = B - A                                            # [m,2]
    AP = P[:, None, :] - A[None, :, :]                    # [n,m,2]
    t = np.clip((AP * AB).sum(-1) / np.maximum((AB * AB).sum(-1), 1e-18), 0.0, 1.0)
    D = AP - t[..., None] * AB
    return float(np.sqrt((D * D).sum(-1)).min())


def _overlap_depth(P, Q):
    """Minimum separating-axis overlap of two convex polygons (<= 0 means separated)."""
    depth = math.inf
    for poly in (P, Q):
        E = np.roll(poly, -1, axis=0) - poly
        N = np.stack([-E[:, 1], E[:, 0]], axis=1)
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-18
        a, b = P @ N.T, Q @ N.T
        o = np.minimum(a.max(0), b.max(0)) - np.maximum(a.min(0), b.min(0))
        if (o <= 0).any():
            return 0.0
        depth = min(depth, float(o.min()))
    return depth


def polygon_gap(P: np.ndarray, Q: np.ndarray) -> float:
    """Minimum distance between two convex polygons; negative = penetration depth when they overlap."""
    d = _overlap_depth(P, Q)
    if d > 0:
        return -d
    return min(_points_to_polygon(P, Q), _points_to_polygon(Q, P))


# ----------------------------------------------------------------------------- test alignments
def curve_alignment(radius: float, arc_length: float = 400.0, tangent: float = 160.0, left: bool = True) -> Alignment:
    """Tangent - circular arc - tangent (no transitions: the worst case at the tangent points)."""
    b = AlignmentBuilder(f"R{radius:g}").straight(tangent)
    if math.isfinite(radius):
        b = b.arc(arc_length, radius=radius, left=left).force_straight(tangent)
    else:
        b = b.straight(arc_length + tangent)
    return b.build()


def reverse_curve_alignment(radius: float, arc_length: float = 120.0, tangent: float = 160.0, between: float = 0.0) -> Alignment:
    """Left arc followed by a right arc of the same radius (S-curve), optional tangent between them."""
    b = AlignmentBuilder(f"S{radius:g}").straight(tangent).arc(arc_length, radius=radius, left=True)
    if between > 0:
        b = b.force_straight(between).arc(arc_length, radius=radius, left=False)
    else:
        b = b.arc(arc_length, radius=radius, left=False)
    return b.force_straight(tangent).build()


# ----------------------------------------------------------------------------- consist study
@dataclass
class ConsistVehicle:
    spec_id: str
    length: float
    truck_centres: float
    geometry: VehicleGeometry
    reversed: bool = False


def consist_positions(vehicles: list[ConsistVehicle], s_front: float) -> list[float]:
    """Chainage of each vehicle centre; vehicle 0's front coupler face at ``s_front``, faces touching."""
    out, s = [], s_front
    for v in vehicles:
        out.append(s - v.length / 2)
        s -= v.length
    return out


def consist_clearance(vehicles: list[ConsistVehicle], alignment: Alignment, s_fronts, z_band=(0.5, 4.6)) -> dict:
    """Worst-case swept envelope and inter-vehicle gaps of a consist pulled through ``alignment``.

    ``s_fronts``: front-coupler chainages to evaluate (the train is moved through the curve).
    Returns per vehicle the envelope left/right of the centreline, and per joint the minimum rigid
    gap, the largest relative body yaw and the largest distance between the two coupler-face
    centres (with faces touching on straight track; on curves the faces part or shift because each
    body sits on its own chord — the coupler and draft gear must take this up).
    """
    hulls = [v.geometry.hull(*z_band, spacing=0.5) for v in vehicles]     # envelope (centre throw mid-edge)
    corners = [v.geometry.hull(*z_band, spacing=math.inf) for v in vehicles]  # exact convex outline for gaps
    env = [[0.0, 0.0] for _ in vehicles]
    gaps = [math.inf] * (len(vehicles) - 1)
    yaw_diff = [0.0] * (len(vehicles) - 1)
    face_off = [0.0] * (len(vehicles) - 1)
    for sf in s_fronts:
        cs = consist_positions(vehicles, sf)
        placed = []
        for i, (v, h, c, sc) in enumerate(zip(vehicles, hulls, corners, cs)):
            w = place_body(h, alignment, sc, v.truck_centres, v.reversed)
            placed.append(place_body(c, alignment, sc, v.truck_centres, v.reversed))
            for p in w:
                o, _ = lateral_offset(alignment, p, sc)
                env[i][0] = max(env[i][0], o)
                env[i][1] = max(env[i][1], -o)
        for i in range(len(vehicles) - 1):
            gaps[i] = min(gaps[i], polygon_gap(placed[i], placed[i + 1]))
            y0 = vehicle_pose(alignment, cs[i], vehicles[i].truck_centres, 1.0).yaw
            y1 = vehicle_pose(alignment, cs[i + 1], vehicles[i + 1].truck_centres, 1.0).yaw
            yaw_diff[i] = max(yaw_diff[i], abs((y0 - y1 + math.pi) % (2 * math.pi) - math.pi))
            # coupler faces (physical rear of i, physical front of i+1) placed with their own bodies
            p0 = vehicle_pose(alignment, cs[i], vehicles[i].truck_centres, 1.0)
            p1 = vehicle_pose(alignment, cs[i + 1], vehicles[i + 1].truck_centres, 1.0)
            f0 = np.array(p0.centre[:2]) + _rot(p0.yaw) @ np.array([-vehicles[i].length / 2, 0.0])
            f1 = np.array(p1.centre[:2]) + _rot(p1.yaw) @ np.array([vehicles[i + 1].length / 2, 0.0])
            face_off[i] = max(face_off[i], float(np.linalg.norm(f0 - f1)))
    return dict(envelope_left=[e[0] for e in env], envelope_right=[e[1] for e in env],
                min_gap=gaps, max_relative_yaw_deg=[math.degrees(a) for a in yaw_diff],
                max_coupler_face_offset=face_off)


def throw_on_radius(hull_xy: np.ndarray, truck_centres: float, radius: float) -> dict:
    """Exact inside/outside overhang of a body outline on a constant-radius curve (closed form).

    The pivots lie on the circle, so the chord midpoint is at distance d = sqrt(R^2 - (tc/2)^2)
    from the curve centre. A body point (x, y) (y toward the curve centre) lies at radius
    r = sqrt(x^2 + (d - y)^2); its offset inside the track centreline is R - r.
    """
    R = radius
    d = math.sqrt(R * R - (truck_centres / 2) ** 2)
    x, y = hull_xy[:, 0], hull_xy[:, 1]
    inside = R - np.sqrt(x ** 2 + (d - y) ** 2)        # y>0 toward the centre (left-hand curve)
    outside = np.sqrt(x ** 2 + (d - y) ** 2) - R
    half = float(np.abs(y).max())
    return dict(inside=float(inside.max()), outside=float(outside.max()),
                centre_throw=R - d, half_width=half,
                inside_extra=float(inside.max()) - float(y.max()), outside_extra=float(outside.max()) + float(y.min()))


def densify(poly: np.ndarray, spacing: float) -> np.ndarray:
    """Insert points along each edge of a closed polygon so no edge is longer than ``spacing``."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        n = max(1, int(math.ceil(np.linalg.norm(b - a) / spacing)))
        out.extend(a + (b - a) * (k / n) for k in range(n))
    return np.array(out)


def plan_hull(points_xyz: np.ndarray, spacing: float = 0.05) -> np.ndarray:
    if len(points_xyz) < 3:
        return np.zeros((0, 2))
    return densify(points_xyz[ConvexHull(points_xyz[:, :2]).vertices, :2], spacing)


def platform_extent(geom: VehicleGeometry, truck_centres: float, z_top: float, radius: float = math.inf,
                    side: str = "inside", z_bottom: float = 0.05) -> float:
    """Largest lateral distance from the track centreline reached by any rigid part between ``z_bottom``
    and ``z_top`` (platform height), with the vehicle on a curve of ``radius``; ``side`` = which side of
    the curve the platform is on. A platform edge closer to the track centre than this value would be struck.

    The body sits on the chord between its pivots (``throw_on_radius``); each bogie sits with its pivot on the
    curve and its axis along the tangent, so its point (u, v) (v toward the curve centre) lies at radius
    sqrt(u^2 + (R - v)^2). (Before 2026-12-07 bogies were swung rigidly with the body, which understated the
    gap by up to 0.27 m at platform heights where only bogie parts are below; stations HANDOFFS H-002.)"""
    def below(v):
        return v[(v[:, 2] >= z_bottom) & (v[:, 2] <= z_top)]
    body = below(geom.body_rigid)
    bogies = [below(bv) for _, bv in geom.bogies.values()]
    if not math.isfinite(radius):
        pts = [p[:, 1] for p in [body] + bogies if len(p)]
        return float(max(np.abs(p).max() for p in pts)) if pts else 0.0
    reach = []
    if len(body) >= 3:
        t = throw_on_radius(plan_hull(body), truck_centres, radius)
        reach.append(t["inside"] if side == "inside" else t["outside"])
    R = radius
    for b in bogies:
        if len(b) >= 3:
            h = plan_hull(b)
            r = np.sqrt(h[:, 0] ** 2 + (R - h[:, 1]) ** 2)
            reach.append(float((R - r).max() if side == "inside" else (r - R).max()))
    return max(reach) if reach else 0.0


def max_half_width_below(geom: VehicleGeometry, z_top: float, z_bottom: float = 0.05) -> float:
    """Largest |y| of any rigid part (body or bogie) between ``z_bottom`` and ``z_top`` on straight track."""
    v = np.vstack([geom.body_rigid] + [bv for _, bv in geom.bogies.values()])
    v = v[(v[:, 2] >= z_bottom) & (v[:, 2] <= z_top)]
    return float(np.abs(v[:, 1]).max()) if len(v) else 0.0
