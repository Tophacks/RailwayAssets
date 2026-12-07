# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Parametric station kit (Blender): platforms, canopies, shelters, stairs, ramps, elevators, tunnels,
footbridges, fences, light poles, blank signs and parking edges, all placed on a ``geometry.Alignment``.

Every element is positioned by (chainage s, lateral offset d, height z) on the alignment, so platforms and
fences follow curves. Heights are measured from top of rail (z = 0 on a level alignment; the alignment
elevation is added). No logos or lettering: signs are blank panels. Dimensions come from the caller (read
from ``specifications/stations/<id>.json``); the defaults below are generic placeholders, not standards.
"""
from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix, Vector

from generators.core.shapes import add_box, add_cylinder, add_grid, merge_into
from generators.infrastructure.station_layout import PlatformSpec, offset_point

GROUND_Z = -0.75  # model ground plane, as in generators/infrastructure/track.py


# --------------------------------------------------------------------------- placement helpers
def loc(alignment, s: float, d: float, z: float = 0.0) -> tuple[float, float, float]:
    x, y, zt = offset_point(alignment, s, d)
    return (x, y, zt + z)


def yaw_matrix(alignment, s: float) -> Matrix:
    return Matrix.Rotation(alignment.at(s).heading, 3, "Z")


def box_at(bm, alignment, s, d, z, size, bevel=0.0, yaw=0.0):
    """Box of ``size`` (along track, across, up) centred at (s, d, z)."""
    rot = Matrix.Rotation(alignment.at(s).heading + yaw, 3, "Z")
    return add_box(bm, size, center=loc(alignment, s, d, z), bevel=bevel, rot=rot)


def _frames(alignment, s0, s1, ds):
    n = max(2, int(math.ceil((s1 - s0) / ds)) + 1)
    return list(np.linspace(s0, s1, n))


def _cap(bm, verts_row, flip=False):
    try:
        f = bm.faces.new(list(reversed(verts_row)) if flip else verts_row)
        return f
    except ValueError:
        return None


def sweep_profile(bm, alignment, s0, s1, profile, side, ds, d0=0.0):
    """Sweep a closed (lateral, z) profile along the alignment; lateral is signed by ``side`` and measured
    from lateral ``d0``. Returns nothing; end caps are added."""
    ss = _frames(alignment, s0, s1, ds)
    P = np.array([[loc(alignment, s, d0 + side * l, z) for l, z in profile] for s in ss])
    vs = add_grid(bm, P, closed_v=True, flip=(side < 0))
    nv = len(profile)
    _cap(bm, vs[:nv], flip=(side > 0))
    _cap(bm, vs[-nv:], flip=(side < 0))


def strip(bm, alignment, s0, s1, l0, l1, z, side, ds, d0=0.0):
    """Flat horizontal strip between laterals l0 and l1 at height z."""
    ss = _frames(alignment, s0, s1, ds)
    P = np.array([[loc(alignment, s, d0 + side * l0, z), loc(alignment, s, d0 + side * l1, z)] for s in ss])
    add_grid(bm, P, flip=(side > 0))


# --------------------------------------------------------------------------- platform
def platform(pb, alignment, plat: PlatformSpec, ds: float = 5.0, boarding_blue=None):
    """Side platform: concrete body, tactile edge strip (yellow, ``edge_strip_width`` wide) and an optional
    blue boarding-area strip ``boarding_blue = (s_from, s_to)`` just behind the tactile strip."""
    prof = [(plat.edge_offset, GROUND_Z), (plat.edge_offset, plat.height),
            (plat.edge_offset + plat.width, plat.height), (plat.edge_offset + plat.width, GROUND_Z)]
    pb.add("platform_concrete", sweep_profile, alignment, plat.s0, plat.s1, prof, plat.side, ds,
           d0=plat.track_centre_offset)
    pb.add("tactile_yellow", strip, alignment, plat.s0, plat.s1, plat.edge_offset,
           plat.edge_offset + plat.edge_strip_width, plat.height + 0.004, plat.side, ds, d0=plat.track_centre_offset)
    if boarding_blue:
        a, b = boarding_blue
        pb.add("boarding_blue", strip, alignment, a, b, plat.edge_offset + plat.edge_strip_width,
               plat.edge_offset + plat.edge_strip_width + 1.2, plat.height + 0.004, plat.side, ds,
               d0=plat.track_centre_offset)


# --------------------------------------------------------------------------- canopy and shelter
def canopy(pb, alignment, plat: PlatformSpec, s0, s1, underside_atr: float, depth: float = 3.2,
           column_spacing: float = 7.5, back_clear: float = 2.44, thickness: float = 0.18, detail=True):
    """Platform canopy: one flat roof plane whose underside is ``underside_atr`` above the platform top,
    on columns at ``back_clear`` from the platform edge (DS-04 minimum edge-to-structure clearance)."""
    d = plat.track_centre_offset + plat.side * (plat.edge_offset + back_clear + depth / 2 - 0.4)
    z_roof = plat.height + underside_atr + thickness / 2
    sm = 0.5 * (s0 + s1)
    pb.add("canopy_roof", lambda bm: box_at(bm, alignment, sm, d, z_roof, (s1 - s0, depth, thickness)))
    n_col = max(2, int(round((s1 - s0) / column_spacing)) + 1)
    for s in np.linspace(s0 + 0.2, s1 - 0.2, n_col):
        dc = plat.track_centre_offset + plat.side * (plat.edge_offset + back_clear)
        pb.add("steel_dark", lambda bm, s=s, dc=dc: add_cylinder(bm, 0.11, underside_atr, center=loc(alignment, s, dc, plat.height + underside_atr / 2), segments=10 if detail else 6))
    return z_roof


def shelter(pb, alignment, plat: PlatformSpec, s, size=(3.0, 1.8, 2.5), back_clear: float = 2.44, detail=True):
    """Glazed open-front platform shelter standing ``back_clear`` behind the edge (back wall away from the track)."""
    L, W, H = size
    d = plat.track_centre_offset + plat.side * (plat.edge_offset + back_clear + W / 2)
    z0 = plat.height
    pb.add("roof_metal", lambda bm: box_at(bm, alignment, s, d, z0 + H + 0.05, (L + 0.3, W + 0.4, 0.1)))
    dback = d + plat.side * (W / 2 - 0.03)
    pb.add("glass", lambda bm: box_at(bm, alignment, s, dback, z0 + H / 2, (L, 0.04, H - 0.1)))
    for k in (-1, 1):
        pb.add("glass", lambda bm, k=k: box_at(bm, alignment, s + k * (L / 2 - 0.02), d, z0 + H / 2, (0.04, W, H - 0.1)))
    for k in (-1, 0, 1):
        pb.add("steel_dark", lambda bm, k=k: box_at(bm, alignment, s + k * (L / 2 - 0.03), dback, z0 + H / 2, (0.08, 0.08, H)))
    if detail:
        pb.add("steel_dark", lambda bm: box_at(bm, alignment, s, dback - plat.side * 0.25, z0 + 0.45, (L - 0.4, 0.4, 0.05)))  # bench


# --------------------------------------------------------------------------- stairs, ramps, elevators
def stair_flight(pb, alignment, s, d, z_top, n_steps, riser, tread, width, yaw=0.0, handrails=True, ground=GROUND_Z,
                 fit_to_ground=False):
    """Straight descending flight starting at (s, d) with its top edge at ``z_top``, running along local +x
    (rotated by ``yaw`` from the track direction). Solid concrete steps down to ``ground``. With
    ``fit_to_ground`` the riser is set to (z_top - ground) / n_steps so all risers are equal and the last
    one meets the ground; the riser actually used is returned."""
    if fit_to_ground:
        riser = (z_top - ground) / n_steps
    for i in range(n_steps):
        top = z_top - (i + 1) * riser
        h = top - ground
        if h <= 0.01:
            continue
        ox = (i + 0.5) * tread
        pos = Vector(loc(alignment, s, d, 0.0))
        rot = Matrix.Rotation(alignment.at(s).heading + yaw, 3, "Z")
        c = pos + rot @ Vector((ox, 0.0, ground + h / 2))
        pb.add("platform_concrete", lambda bm, c=c, h=h: add_box(bm, (tread, width, h), center=tuple(c), rot=rot))
    if handrails:
        run = n_steps * tread
        drop = n_steps * riser
        for sy in (-1, 1):
            p0 = Vector(loc(alignment, s, d, z_top + 0.95)) + rot @ Vector((0.0, sy * (width / 2 + 0.03), 0.0))
            p1 = p0 + rot @ Vector((run, 0.0, -drop))
            pb.add("paint_white", _rail_between, tuple(p0), tuple(p1), 0.025)
            for t in (0.0, 1.0):
                pp = p0 + (p1 - p0) * t
                pb.add("paint_white", lambda bm, pp=pp: add_cylinder(bm, 0.03, 0.95, center=(pp.x, pp.y, pp.z - 0.475), segments=6))
    return riser


def _rail_between(bm, a, b, r=0.025, segments=6):
    a, b = Vector(a), Vector(b)
    d = b - a
    L = d.length
    q = d.to_track_quat("Z", "Y")
    tmp_c = add_cylinder(bm, r, L, center=(0, 0, 0), segments=segments)
    from bmesh.ops import transform
    m = Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4()
    transform(bm, matrix=m, verts=tmp_c)


def ramp(pb, alignment, s, d, z_top, length, width, yaw=0.0, ground=GROUND_Z):
    """Sloped walk descending from ``z_top`` to ``ground`` over ``length`` (slope = drop / length)."""
    import bmesh
    drop = z_top - ground
    rot = Matrix.Rotation(alignment.at(s).heading + yaw, 3, "Z")
    o = Vector(loc(alignment, s, d, 0.0))
    pts = [(0, -width / 2, ground), (0, width / 2, ground), (0, width / 2, z_top), (0, -width / 2, z_top),
           (length, -width / 2, ground), (length, width / 2, ground)]
    P = [tuple(o + rot @ Vector(p)) for p in pts]

    def mk(bm):
        v = [bm.verts.new(p) for p in P]
        for f in ((0, 1, 2, 3), (0, 4, 5, 1), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)):
            bm.faces.new([v[i] for i in f])
    pb.add("platform_concrete", mk)
    return drop / length


def elevator_tower(pb, alignment, s, d, z_base, size=(2.2, 2.4), height=3.4):
    """Glazed elevator shaft: steel frame, glass faces, flat roof."""
    L, W = size
    pb.add("glass", lambda bm: box_at(bm, alignment, s, d, z_base + height / 2, (L - 0.1, W - 0.1, height)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            pb.add("steel_dark", lambda bm, sx=sx, sy=sy: box_at(bm, alignment, s + sx * L / 2, d + sy * W / 2, z_base + height / 2, (0.12, 0.12, height)))
    pb.add("roof_metal", lambda bm: box_at(bm, alignment, s, d, z_base + height + 0.08, (L + 0.3, W + 0.3, 0.16)))


def entrance_building(pb, alignment, s, d, z_base, size=(3.2, 3.2, 3.6), roof="hipped"):
    """Brick tunnel-entrance building with a hipped roof (or flat metal roof) and a dark doorway on the
    track side. ``size`` = footprint along/across the track and total height to the ridge."""
    L, W, H = size
    wall_h = H * 0.62
    pb.add("brick", lambda bm: box_at(bm, alignment, s, d, z_base + wall_h / 2, (L, W, wall_h)))
    pb.add("glass", lambda bm: box_at(bm, alignment, s, d - np.sign(d) * (W / 2 + 0.01), z_base + wall_h * 0.45, (L * 0.45, 0.04, wall_h * 0.7)))
    h = Matrix.Rotation(alignment.at(s).heading, 3, "Z")
    o = Vector(loc(alignment, s, d, z_base + wall_h))
    oh = 0.35
    rh = H - wall_h

    def hip(bm):
        a, b = L / 2 + oh, W / 2 + oh
        k = min(a, b) * 0.9
        base = [(-a, -b), (a, -b), (a, b), (-a, b)]
        top = [(-(a - k), -(b - k)), ((a - k), -(b - k)), ((a - k), (b - k)), (-(a - k), (b - k))]
        vb = [bm.verts.new(tuple(o + h @ Vector((x, y, 0.0)))) for x, y in base]
        vt = [bm.verts.new(tuple(o + h @ Vector((x, y, rh)))) for x, y in top]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([vb[i], vb[j], vt[j], vt[i]])
        bm.faces.new(vt)
    if roof == "hipped":
        pb.add("roof_shingle", hip)
    else:
        pb.add("roof_metal", lambda bm: box_at(bm, alignment, s, d, z_base + wall_h + 0.1, (L + 0.6, W + 0.6, 0.2)))


# --------------------------------------------------------------------------- tunnel and footbridge
def tunnel(pb, alignment, s, d_from, d_to, width=3.2, clear_height=2.7, floor_z=-3.2, wall=0.3):
    """Pedestrian tunnel under the tracks running across the alignment from lateral d_from to d_to."""
    dm = 0.5 * (d_from + d_to)
    span = abs(d_to - d_from)
    # across-track box built as three slabs; local 'size' axes: (along track, across, up)
    pb.add("tunnel_concrete", lambda bm: box_at(bm, alignment, s, dm, floor_z - wall / 2, (width + 2 * wall, span, wall)))
    pb.add("tunnel_concrete", lambda bm: box_at(bm, alignment, s, dm, floor_z + clear_height + wall / 2, (width + 2 * wall, span, wall)))
    for sx in (-1, 1):
        pb.add("tunnel_concrete", lambda bm, sx=sx: box_at(bm, alignment, s + sx * (width / 2 + wall / 2), dm, floor_z + clear_height / 2, (wall, span, clear_height)))


def footbridge(pb, alignment, s, d_from, d_to, clearance=7.0, width=3.0, tower=2.4):
    """Closed-parapet footbridge over the tracks with a stair/elevator tower at each end (generic kit part)."""
    dm = 0.5 * (d_from + d_to)
    span = abs(d_to - d_from)
    pb.add("steel_dark", lambda bm: box_at(bm, alignment, s, dm, clearance, (width, span, 0.4)))
    for sx in (-1, 1):
        pb.add("steel_dark", lambda bm, sx=sx: box_at(bm, alignment, s + sx * (width / 2 - 0.05), dm, clearance + 0.55, (0.1, span, 1.1)))
    for d in (d_from, d_to):
        pb.add("steel_dark", lambda bm, d=d: box_at(bm, alignment, s, d, clearance / 2, (tower, tower, clearance)))


# --------------------------------------------------------------------------- fences, poles, signs, parking
def fence(pb, alignment, s0, s1, d, height=1.1, post_spacing=2.0, rails=2, role="paint_white", ds=2.0, post=0.06):
    """Post-and-rail fence along lateral offset ``d`` from chainage s0 to s1; follows curves."""
    ss = _frames(alignment, s0, s1, post_spacing)
    for s in ss:
        pb.add(role, lambda bm, s=s: box_at(bm, alignment, s, d, height / 2, (post, post, height)))
    for k in range(rails):
        z = height * (k + 1) / (rails + 0.4) if rails > 1 else height * 0.9
        P = np.array([[loc(alignment, s, d - 0.02, z - 0.02), loc(alignment, s, d + 0.02, z + 0.02)] for s in _frames(alignment, s0, s1, ds)])
        pb.add(role, lambda bm, P=P: add_grid(bm, P))
        P2 = np.array([[loc(alignment, s, d - 0.02, z + 0.02), loc(alignment, s, d + 0.02, z - 0.02)] for s in _frames(alignment, s0, s1, ds)])
        pb.add(role, lambda bm, P=P2: add_grid(bm, P, flip=True))


def light_pole(pb, alignment, s, d, z_base, height=7.0, arm=1.0, toward=0, detail=True):
    """Tapered pole with a single arm and luminaire head; ``toward`` = +1/-1 lateral side the arm points to."""
    pb.add("pole_black", lambda bm: add_cylinder(bm, 0.07, height, center=loc(alignment, s, d, z_base + height / 2), segments=12 if detail else 6, radius2=0.11))
    if toward:
        da = d + toward * arm / 2
        pb.add("pole_black", lambda bm: box_at(bm, alignment, s, da, z_base + height - 0.1, (0.08, arm, 0.08)))
        pb.add("lamp_white_off", lambda bm: box_at(bm, alignment, s, d + toward * arm, z_base + height - 0.14, (0.6, 0.26, 0.1)))


def blank_sign(pb, alignment, s, d, z_base, width=1.2, height=0.5, mount_height=2.8, colour="neutral"):
    """Pole-mounted blank double-sided sign panel (no text or logo). ``colour``: 'neutral' or 'dark_blue'."""
    role = "sign_blank_neutral" if colour == "neutral" else "sign_blank_dark_blue"
    pb.add("pole_black", lambda bm: add_cylinder(bm, 0.045, mount_height, center=loc(alignment, s, d, z_base + mount_height / 2), segments=8))
    pb.add(role, lambda bm: box_at(bm, alignment, s, d, z_base + mount_height - height / 2 + 0.05, (0.04, width, height)))


def parking_edge(pb, alignment, s0, s1, d, depth=18.0, side=-1, stall_width=2.6, stall_length=5.0, curb_h=0.15, ds=4.0):
    """Asphalt lot with a curb on the edge line at lateral ``d`` and painted stall lines, extending ``depth``
    away from the track on ``side``. Dimensions are generic placeholders."""
    pb.add("asphalt", strip, alignment, s0, s1, 0.0, depth, 0.0, side, ds, d0=d)
    pb.add("platform_concrete", lambda bm: box_at(bm, alignment, 0.5 * (s0 + s1), d + side * 0.1, curb_h / 2, (s1 - s0, 0.2, curb_h)))
    n = int((s1 - s0) / stall_width)
    for i in range(n + 1):
        s = s0 + i * stall_width
        pb.add("paint_line_white", lambda bm, s=s: box_at(bm, alignment, s, d + side * (0.4 + stall_length / 2), 0.004, (0.1, stall_length, 0.006)))


# --------------------------------------------------------------------------- curved roofs, raised boarding, terminal elements
def arch_profile(width: float, rise: float, z_spring: float, thickness: float, segments: int = 12):
    """Closed (lateral, z) outline of a circular-arc shell of chord ``width`` and ``rise`` (lateral 0 = centre).
    The crown outer surface is at z_spring + rise; the shell is ``thickness`` thick (radially)."""
    if rise <= 0 or width <= 0:
        raise ValueError("width and rise must be positive")
    R = (width * width / 4 + rise * rise) / (2 * rise)
    a = math.asin(min(1.0, width / (2 * R)))
    if rise > R:      # more than a semicircle: not supported
        raise ValueError("rise exceeds a semicircle")
    phis = np.linspace(-a, a, segments + 1)
    zc = z_spring + rise - R
    outer = [(R * math.sin(p), zc + R * math.cos(p)) for p in phis]
    Ri = max(R - thickness, 0.01)
    inner = [(Ri * math.sin(p), zc + Ri * math.cos(p)) for p in phis[::-1]]
    return outer + inner


def arched_roof(pb, alignment, s0, s1, d_centre, width, z_spring, rise, thickness=0.08, role="roof_metal",
                segments=12, ds=2.0):
    """Curved (barrel) roof of chord ``width`` centred on lateral ``d_centre``, swept from s0 to s1."""
    prof = arch_profile(width, rise, z_spring, thickness, segments)
    pb.add(role, sweep_profile, alignment, s0, s1, prof, +1, ds, d0=d_centre)


def curved_shelter(pb, alignment, plat: PlatformSpec, s, size=(3.0, 1.8, 2.5), back_clear=2.44, rise=0.35, detail=True):
    """Shelter like ``shelter`` but with a barrel roof across the track (rise ``rise`` over the shelter depth).
    The roof's lowest edge is at ``size[2]`` above the platform; its crown is ``rise`` higher."""
    L, W, H = size
    d = plat.track_centre_offset + plat.side * (plat.edge_offset + back_clear + W / 2)
    z0 = plat.height
    arched_roof(pb, alignment, s - (L + 0.3) / 2, s + (L + 0.3) / 2, d, W + 0.4, z0 + H, rise, 0.06, ds=L + 0.3)
    dback = d + plat.side * (W / 2 - 0.03)
    pb.add("glass", lambda bm: box_at(bm, alignment, s, dback, z0 + H / 2, (L, 0.04, H - 0.1)))
    for k in (-1, 1):
        pb.add("glass", lambda bm, k=k: box_at(bm, alignment, s + k * (L / 2 - 0.02), d, z0 + H / 2, (0.04, W, H - 0.1)))
    for k in (-1, 0, 1):
        pb.add("steel_dark", lambda bm, k=k: box_at(bm, alignment, s + k * (L / 2 - 0.03), dback, z0 + H / 2, (0.08, 0.08, H)))
    if detail:
        pb.add("steel_dark", lambda bm: box_at(bm, alignment, s, dback - plat.side * 0.25, z0 + 0.45, (L - 0.4, 0.4, 0.05)))


def _wedge(bm, alignment, s_a, s_b, d0, d1, z_a, z_b, z_base):
    """Sloped slab between chainages s_a (top at z_a) and s_b (top at z_b), laterals d0..d1, solid to z_base."""
    P = [loc(alignment, s, d, z) for (s, z) in ((s_a, z_a), (s_b, z_b)) for d in (d0, d1)]
    B = [loc(alignment, s, d, z_base) for s in (s_a, s_b) for d in (d0, d1)]
    v = [bm.verts.new(p) for p in P + B]      # 0..3 top (a:d0,d1  b:d0,d1), 4..7 base
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        bm.faces.new([v[i] for i in f])


def raised_boarding_platform(pb, alignment, plat: PlatformSpec, s0, s1, height, edge_offset, depth=3.0,
                             ramp_slope=1.0 / 12.0, strip_width=None, rail_height=0.9, ds=2.0, detail=True):
    """Raised accessible boarding platform ('mini-platform') on top of a lower side platform: a pad of ``height``
    ATR whose edge is ``edge_offset`` from the track centreline (further out than the host edge), ``depth`` deep,
    with a tactile strip on its edge and a ramp at each end rising from the host platform at ``ramp_slope``
    (rise / run). Ramps extend outwards beyond s0 and s1. Returns dict(ramp_length, pad=(s0, s1))."""
    strip_w = plat.edge_strip_width if strip_width is None else strip_width
    if height <= plat.height:
        raise ValueError("raised platform must be higher than the host platform")
    rise = height - plat.height
    run = rise / ramp_slope
    d_a = plat.track_centre_offset + plat.side * edge_offset
    d_b = plat.track_centre_offset + plat.side * (edge_offset + depth)
    lo, hi = sorted((d_a, d_b))
    pb.add("platform_concrete", lambda bm: _wedge(bm, alignment, s0, s1, lo, hi, height, height, plat.height))
    for s_pad, s_far in ((s0, s0 - run), (s1, s1 + run)):
        pb.add("platform_concrete", lambda bm, s_pad=s_pad, s_far=s_far: _wedge(bm, alignment, s_far, s_pad, lo, hi, plat.height, height, plat.height) if s_far < s_pad
               else _wedge(bm, alignment, s_pad, s_far, lo, hi, height, plat.height, plat.height))
    pb.add("tactile_yellow", strip, alignment, s0, s1, edge_offset, edge_offset + strip_w, height + 0.004, plat.side, ds,
           d0=plat.track_centre_offset)
    if detail:     # guard rail along the pad's back edge and both ramp sides' outer edge
        fence(pb, alignment, s0 - run, s1 + run, d_b - plat.side * 0.05, rail_height, 2.0, 2, "paint_white", ds=ds)
    return dict(ramp_length=run, pad=(s0, s1))


def island_platform(pb, north_alignment, south_alignment, island, spacing: float, ds: float = 5.0):
    """Island platform between two tracks: each face is built from its own track with its own height and edge
    offset (faces need not match); the span between the edges is split equally at the platform centre.
    ``spacing`` is the actual centre-to-centre track distance. Returns the usable width."""
    span = spacing - island.north_face.edge_offset - island.south_face.edge_offset
    if span <= 0:
        raise ValueError("tracks too close for the platform edges")
    for A, face, side in ((north_alignment, island.north_face, -1), (south_alignment, island.south_face, +1)):
        p = PlatformSpec(f"p{face.number}", side, island.s0, island.length, face.height, face.edge_offset, span / 2, 0.610)
        platform(pb, A, p, ds=ds)
    return span


def shed_bay(pb, alignment, s0, s1, d_from, d_to, z_spring, rise, column_spacing=12.0, thickness=0.12):
    """One barrel-vault bay of a train shed spanning lateral d_from..d_to, with columns at both springings.
    Generic placeholder structure, not the Union shed."""
    arched_roof(pb, alignment, s0, s1, 0.5 * (d_from + d_to), abs(d_to - d_from), z_spring, rise, thickness,
                role="canopy_roof", segments=16, ds=min(10.0, s1 - s0))
    for s in _frames(alignment, s0 + 0.3, s1 - 0.3, column_spacing):
        for d in (d_from, d_to):
            pb.add("steel_dark", lambda bm, s=s, d=d: add_cylinder(bm, 0.15, z_spring + 0.1, center=loc(alignment, s, d, (z_spring + 0.1) / 2), segments=8))


def berth_markers(pb, alignment, plat: PlatformSpec, berths_along: list[tuple[float, float]], z=None):
    """Blank train-stop markers (no text) at each berth's two ends, on the platform behind the tactile strip."""
    z = plat.height if z is None else z
    d = plat.track_centre_offset + plat.side * (plat.edge_offset + plat.edge_strip_width + 0.4)
    for a, b in berths_along:
        for s in (plat.s0 + a, plat.s0 + b):
            pb.add("sign_blank_neutral", lambda bm, s=s: box_at(bm, alignment, s, d, z + 0.75, (0.05, 0.4, 0.3)))
            pb.add("pole_black", lambda bm, s=s: add_cylinder(bm, 0.03, 0.6, center=loc(alignment, s, d, z + 0.3), segments=6))
