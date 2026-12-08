# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Pure-Python layout of the generic Ottawa (Tremblay Road) station model - no Blender needed.

Frame (metres, Blender convention, see docs/COORDINATES.md): x along the tracks (0 = middle of the platforms),
y across them (0 = centreline of track 3, +y towards track 5), z up from the top of rail.  The main building is on the
-y side.  Every number comes from specifications/stations/via-rail.ottawa-station-generic.json, where each value is
marked sourced / estimated / blocked; the arrangement of platforms against tracks is illustrative (BLOCKED).

``layout(spec)`` returns plain data: tracks, platforms, building, walkway, ramp, canopies, access cores and a flat list of
``Item`` boxes (role, centre, size, yaw, pitch, max LOD) that ``ottawa.py`` turns into meshes.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO / "specifications" / "stations" / "via-rail.ottawa-station-generic.json"
GRADE = -0.76          # ground / ballast underside, as in generators/infrastructure/track.py
DECK_BOTTOM = GRADE    # platform bodies run from grade to their top surface


def load_spec(path: Path = SPEC_PATH) -> dict:
    return json.loads(Path(path).read_text())


def val(spec: dict, group: str, name: str):
    p = spec["groups"][group][name]
    if p["status"] == "blocked":
        raise KeyError(f"{group}.{name} is BLOCKED and cannot be used as a model input")
    return p["value"]


@dataclass
class Item:
    group: str                     # object the item is merged into
    role: str                      # material role
    centre: tuple
    size: tuple                    # (x, y, z) before rotation
    yaw: float = 0.0               # rotation about z [rad]
    pitch: float = 0.0             # rotation about the box's y axis [rad], applied before yaw
    lod_max: int = 2               # present in LODs 0..lod_max
    lod_min: int = 0               # absent below this LOD number (use for coarse stand-ins)
    tag: str = ""


@dataclass
class Layout:
    track_y: list
    platforms: list
    building: dict
    walkway: dict
    ramp: dict
    canopies: list
    cores: list
    items: list = field(default_factory=list)
    spec_id: str = ""


def track_positions(spec: dict) -> list[float]:
    edge = val(spec, "platforms", "edge_offset_from_track_centre")
    iw = val(spec, "platforms", "island_width")
    free = val(spec, "layout", "track_centre_spacing_no_platform")
    n = val(spec, "layout", "track_count")
    islands = {tuple(p) for p in val(spec, "layout", "illustrative_island_gaps")}
    ys = [0.0]
    for i in range(1, n):
        ys.append(ys[-1] + (2 * edge + iw if (i, i + 1) in islands else free))
    mid = ys[2]                                # track 3 at y = 0
    return [y - mid for y in ys]


def platforms_of(spec: dict, ys: list) -> list[dict]:
    edge = val(spec, "platforms", "edge_offset_from_track_centre")
    L = val(spec, "platforms", "modelled_length")
    z_std = val(spec, "platforms", "standard_level_top_height")
    z_low = val(spec, "platforms", "low_level_top_height")
    sw = val(spec, "platforms", "side_platform_width")
    out = [dict(id="S1", kind="side", level="standard", serves=[1], y0=ys[0] - edge - sw, y1=ys[0] - edge, top=z_std,
                x0=-L / 2, x1=L / 2)]
    for k, (a, b) in enumerate(val(spec, "layout", "illustrative_island_gaps"), start=1):
        out.append(dict(id=f"I{k}", kind="island", level="low", serves=[a, b], y0=ys[a - 1] + edge, y1=ys[b - 1] - edge,
                        top=z_low, x0=-L / 2, x1=L / 2))
    return out


def _track_spanning_roofs(spec: dict, pls: list, ys: list, cl: float, soffit: float, cs: float):
    """Roofs that cover each platform AND reach over its tracks (spec canopy.roof_form = spans_tracks, rev2 only).

    Each platform's roof runs from its far edge (side platform) or from the tracks it serves, out to ``ov`` beyond the
    centre of every track it serves, so a train standing there is under the roof.  Roofs of equal length whose spans
    overlap are merged into one continuous roof (islands sharing a track).  Columns stand on the platform centrelines
    only; steel cross-girders at each column line span the whole roof.  All values are ESTIMATED.
    """
    V = lambda g, n: val(spec, g, n)
    ov = V("canopy", "roof_overhang_beyond_track_centre")
    side_len = V("canopy", "side_canopy_length")
    canopies, spans = [], []
    for p in pls:
        length = side_len if p["kind"] == "side" else cl
        ty = [ys[t - 1] for t in p["serves"]]
        y0 = min([p["y0"]] + [y - ov for y in ty])
        y1 = max([p["y1"]] + [y + ov for y in ty])
        ncol = int(length // cs)
        ncol -= ncol % 2                      # even count: no column at x = 0, where the stair head stands
        cols_x = [(i - (ncol - 1) / 2) * cs for i in range(ncol)]
        yc_p = (p["y0"] + p["y1"]) / 2
        canopies.append(dict(platform=p["id"], x0=-length / 2, x1=length / 2, y0=y0, y1=y1, soffit=soffit, columns_x=cols_x, column_y=yc_p,
                             covers_tracks=list(p["serves"]), top=p["top"]))
        spans.append([length, y0, y1, [canopies[-1]]])
    spans.sort(key=lambda s: (s[0], s[1]))
    merged = []
    for s in spans:
        if merged and abs(merged[-1][0] - s[0]) < 1e-9 and s[1] <= merged[-1][2] + 1e-9:
            merged[-1][2] = max(merged[-1][2], s[2])
            merged[-1][3] += s[3]
        else:
            merged.append(list(s))
    items = []
    for length, y0, y1, cs_ in merged:
        w, yc = y1 - y0, (y0 + y1) / 2
        items.append(Item("canopy", "concrete", (0, yc, soffit + 0.125), (length, w, 0.25), lod_max=2, tag="canopy-roof"))
        for c in cs_:
            items.append(Item("canopy", "steel_dark", (0, c["column_y"], soffit - 0.1), (length, 0.4, 0.2), lod_max=1, tag="canopy-beam"))
            for x in c["columns_x"]:
                items.append(Item("canopy", "steel_dark", (x, c["column_y"], (c["top"] + soffit) / 2), (0.28, 0.28, soffit - c["top"]), lod_max=1,
                                  tag="canopy-column"))
        for x in cs_[0]["columns_x"]:
            items.append(Item("canopy", "steel_dark", (x, yc, soffit - 0.1), (0.3, w - 0.2, 0.2), lod_max=1, tag="canopy-cross-girder"))
    for c in canopies:
        c.pop("top")
    return canopies, items


def layout(spec: dict | None = None) -> Layout:
    spec = spec or load_spec()
    V = lambda g, n: val(spec, g, n)
    ys = track_positions(spec)
    pls = platforms_of(spec, ys)
    items: list[Item] = []
    L = V("platforms", "modelled_length")
    tw = V("platforms", "tactile_strip_width")
    # ---------------- platforms ----------------
    for p in pls:
        w = p["y1"] - p["y0"]
        items.append(Item("platforms", "concrete", (0, (p["y0"] + p["y1"]) / 2, (DECK_BOTTOM + p["top"]) / 2),
                          (L, w, p["top"] - DECK_BOTTOM), tag=p["id"]))
        faces = [p["y1"]] if p["kind"] == "side" else [p["y0"], p["y1"]]
        for fy in faces:
            sgn = 1 if fy == p["y1"] else -1
            items.append(Item("platforms", "platform_yellow", (0, fy - sgn * tw / 2, p["top"] + 0.006), (L, tw, 0.012),
                              lod_max=1, tag=p["id"] + "-tactile"))
    # ---------------- walkway (underground) ----------------
    ww, wh, wd = V("walkway", "walkway_clear_width"), V("walkway", "walkway_clear_height"), V("walkway", "walkway_roof_depth_below_rail")
    slab = 0.30
    z_roof_top = -wd
    z_roof_bot = z_roof_top - slab
    z_floor_top = z_roof_bot - wh
    z_floor_bot = z_floor_top - slab
    R = V("walkway", "ramp_centreline_radius")
    rw = V("walkway", "ramp_width")
    grade = V("walkway", "ramp_gradient")
    side = pls[0]
    yc = side["y0"] - (R + rw / 2 + 3.0) - 1.0          # ramp axis (centre of the helix) on the building side of the side platform
    y_far = pls[-1]["y1"] + 3.0
    walkway = dict(x_centre=0.0, y0=yc, y1=y_far, width=ww, clear_height=wh, roof_top=z_roof_top, roof_bottom=z_roof_bot,
                   floor_top=z_floor_top, floor_bottom=z_floor_bot)
    yl = y_far - yc
    for role, zc, h, tag in (("concrete", (z_roof_top + z_roof_bot) / 2, slab, "roof"), ("concrete", (z_floor_top + z_floor_bot) / 2, slab, "floor")):
        items.append(Item("walkway", role, (0, yc + yl / 2, zc), (ww + 2 * 0.3, yl, h), tag="walkway-" + tag))
    for s in (1, -1):
        items.append(Item("walkway", "concrete", (s * (ww / 2 + 0.15), yc + yl / 2, (z_roof_bot + z_floor_top) / 2),
                          (0.30, yl, z_roof_bot - z_floor_top), tag="walkway-wall"))
    items.append(Item("walkway", "interior", (0, yc + yl / 2, z_floor_top + 0.005), (ww, yl, 0.01), lod_max=1, tag="walkway-floor-finish"))
    # ---------------- spiral ramp ----------------
    drop = GRADE - z_floor_top                                   # from grade down to walkway floor top (negative)
    drop = abs(drop)
    path_len = drop / grade
    turns = path_len / (2 * math.pi * R)
    th1 = 0.0                                                    # exit tangent is +y at x = 0
    th0 = th1 - turns * 2 * math.pi
    xc = -R
    ramp = dict(centre=(xc, yc), radius=R, width=rw, gradient=grade, turns=turns, path_length=path_len, theta0=th0, theta1=th1,
                z_top=GRADE, z_bottom=z_floor_top, wall_top=0.9)
    for lod, ds in ((0, 0.5), (1, 1.0), (2, 2.0)):
        n = max(8, math.ceil(path_len / ds))
        step = path_len / n
        for i in range(n):
            s = (i + 0.5) * step
            th = th0 + (s / path_len) * (th1 - th0)
            z = GRADE - s * grade
            px, py = xc + R * math.cos(th), yc + R * math.sin(th)
            yaw = th + math.pi / 2
            pitch = math.atan(grade)
            seg = step * 1.04
            tag = "ramp"
            it_deck = Item("ramp", "concrete", (px, py, z - 0.12), (seg, rw, 0.25), yaw=yaw, pitch=pitch, lod_max=lod, lod_min=lod, tag=tag)
            items.append(it_deck)
            zw0 = z - 0.25
            hw = ramp["wall_top"] - zw0
            ro = R + rw / 2 + 0.15
            items.append(Item("ramp", "concrete", (xc + ro * math.cos(th), yc + ro * math.sin(th), zw0 + hw / 2), (seg, 0.30, hw), yaw=yaw,
                              lod_max=lod, lod_min=lod, tag="ramp-wall"))
            if lod == 0:
                ri = R - rw / 2 + 0.05
                items.append(Item("ramp", "steel_light", (xc + ri * math.cos(th), yc + ri * math.sin(th), z + 0.95), (seg, 0.05, 0.05), yaw=yaw,
                                  pitch=pitch, lod_max=0, tag="ramp-handrail"))
    # ---------------- access cores on each platform ----------------
    cores = []
    for p in pls:
        yc_p = (p["y0"] + p["y1"]) / 2
        cores.append(dict(kind="stair_head", platform=p["id"], x=0.0, y=yc_p, size=(4.0, min(3.0, p["y1"] - p["y0"] - 1.0), 2.6)))
        if any(t in (3, 4) for t in p["serves"]):
            cores.append(dict(kind="elevator", platform=p["id"], x=9.0, y=yc_p, size=(2.4, 2.4, 3.4)))
    plat = {p["id"]: p for p in pls}
    for c in cores:
        top = plat[c["platform"]]["top"]
        sx, sy, sz = c["size"]
        if c["kind"] == "stair_head":
            items.append(Item("access", "concrete", (c["x"], c["y"], top + sz / 2), (sx, sy, sz), lod_max=2, tag="stair-head"))
            items.append(Item("access", "interior", (c["x"], c["y"] - sy / 2 - 0.01, top + 1.0), (2.4, 0.03, 2.0), lod_max=1, tag="stair-opening"))
            items.append(Item("access", "interior", (c["x"], c["y"] + sy / 2 + 0.01, top + 1.0), (2.4, 0.03, 2.0), lod_max=1, tag="stair-opening"))
        else:
            items.append(Item("access", "glass", (c["x"], c["y"], top + sz / 2), (sx, sy, sz), lod_max=2, tag="elevator-glass"))
            for ex in (-1, 1):
                for ey in (-1, 1):
                    items.append(Item("access", "steel_dark", (c["x"] + ex * sx / 2, c["y"] + ey * sy / 2, top + sz / 2), (0.12, 0.12, sz), lod_max=1,
                                      tag="elevator-post"))
            items.append(Item("access", "steel_dark", (c["x"], c["y"], top + sz + 0.1), (sx + 0.2, sy + 0.2, 0.2), lod_max=2, tag="elevator-roof"))
    # ---------------- canopies ----------------
    cl, soffit, cs = V("canopy", "canopy_length"), V("canopy", "canopy_soffit_height"), V("canopy", "column_spacing")
    cgrp = spec["groups"]["canopy"]
    spans_tracks = cgrp.get("roof_form", {}).get("value") == "spans_tracks"
    canopies = []
    if spans_tracks:
        canopies, roof_items = _track_spanning_roofs(spec, pls, ys, cl, soffit, cs)
        items.extend(roof_items)
    for p in pls:
        yc_p = (p["y0"] + p["y1"]) / 2
        if not spans_tracks:
            ncol = int(cl // cs)
            cols_x = [(i - (ncol - 1) / 2) * cs for i in range(ncol)]
            w = p["y1"] - p["y0"] - 0.4
            canopies.append(dict(platform=p["id"], x0=-cl / 2, x1=cl / 2, y0=yc_p - w / 2, y1=yc_p + w / 2, soffit=soffit, columns_x=cols_x,
                                 column_y=yc_p, covers_tracks=[]))
            items.append(Item("canopy", "concrete", (0, yc_p, soffit + 0.125), (cl, w, 0.25), lod_max=2, tag="canopy-roof"))
            items.append(Item("canopy", "steel_dark", (0, yc_p, soffit - 0.1), (cl, w - 0.3, 0.2), lod_max=1, tag="canopy-beam"))
            for x in cols_x:
                items.append(Item("canopy", "steel_dark", (x, yc_p, (p["top"] + soffit) / 2), (0.28, 0.28, soffit - p["top"]), lod_max=1,
                                  tag="canopy-column"))
        # furniture (LOD 0 only)
        for x in (-24.0, -12.0, 12.0, 24.0):
            items.append(Item("furniture", "steel_dark", (x, yc_p + 1.3, p["top"] + 0.25), (2.0, 0.5, 0.06), lod_max=0, tag="bench-seat"))
            items.append(Item("furniture", "steel_dark", (x, yc_p + 1.55, p["top"] + 0.55), (2.0, 0.06, 0.5), lod_max=0, tag="bench-back"))
            for lx in (-0.85, 0.85):
                items.append(Item("furniture", "steel_dark", (x + lx, yc_p + 1.3, p["top"] + 0.12), (0.06, 0.45, 0.24), lod_max=0, tag="bench-leg"))
        for x in (-30.0, -18.0, 18.0, 30.0):
            items.append(Item("furniture", "steel_light", (x, yc_p - 1.6, p["top"] + 2.0), (0.10, 0.10, 4.0), lod_max=0, tag="lamp-post"))
            items.append(Item("furniture", "lamp", (x, yc_p - 1.6, p["top"] + 4.05), (0.5, 0.25, 0.08), lod_max=0, tag="lamp-head"))
    # ---------------- main building (generic massing of the described structure) ----------------
    bl_, bw = V("building", "footprint_length"), V("building", "footprint_width")
    gh, td, ts, cant = (V("building", n) for n in ("glass_skin_height", "truss_depth", "truss_spacing", "truss_cantilever_each_side"))
    px, py = V("building", "pier_size")
    off = V("building", "offset_from_platforms")
    yb = side["y0"] - off - bw / 2
    floor_z = 0.0
    building = dict(centre=(0.0, yb), length=bl_, width=bw, glass_height=gh, truss_depth=td, roof_top=gh + td + 0.5,
                    n_trusses=int(round(bl_ / ts)) + 1, truss_x=[], pier_positions=[], cantilever=cant)
    items.append(Item("building", "concrete", (0, yb, floor_z - 0.3), (bl_ + 8.0, bw + 8.0, 0.6), tag="ground-slab"))
    items.append(Item("building", "interior", (0, yb, floor_z + 0.005), (bl_ - 0.2, bw - 0.2, 0.01), lod_max=1, tag="floor"))
    items.append(Item("building", "interior", (0, yb, gh / 2), (bl_ - 0.4, bw - 0.4, gh), lod_max=1, tag="interior-volume"))
    # non-loadbearing glass skin
    for s in (1, -1):
        items.append(Item("building", "glass", (0, yb + s * bw / 2, gh / 2), (bl_, 0.08, gh), lod_max=2, tag="glass-long"))
        items.append(Item("building", "glass", (s * bl_ / 2, yb, gh / 2), (0.08, bw, gh), lod_max=2, tag="glass-end"))
    nm = int(bl_ // 2.4)
    for i in range(nm + 1):
        x = -bl_ / 2 + i * bl_ / nm
        for s in (1, -1):
            items.append(Item("building", "steel_dark", (x, yb + s * bw / 2, gh / 2), (0.10, 0.14, gh), lod_max=0, tag="mullion"))
    nmy = int(bw // 2.4)
    for i in range(nmy + 1):
        y = yb - bw / 2 + i * bw / nmy
        for s in (1, -1):
            items.append(Item("building", "steel_dark", (s * bl_ / 2, y, gh / 2), (0.14, 0.10, gh), lod_max=0, tag="mullion"))
    for zt in (0.0, gh / 2, gh):
        for s in (1, -1):
            items.append(Item("building", "steel_dark", (0, yb + s * bw / 2, max(zt, 0.04)), (bl_, 0.16, 0.08), lod_max=1, tag="transom"))
            items.append(Item("building", "steel_dark", (s * bl_ / 2, yb, max(zt, 0.04)), (0.16, bw, 0.08), lod_max=1, tag="transom"))
    # Vierendeel trusses (rectangular frames, no diagonals) spanning across the building and cantilevering both sides
    tl = bw + 2 * cant
    nt = building["n_trusses"]
    xs = [-bl_ / 2 + i * bl_ / (nt - 1) for i in range(nt)]
    building["truss_x"] = xs
    ch = 0.5                                                       # chord depth
    for x in xs:
        items.append(Item("building", "steel_dark", (x, yb, gh + ch / 2), (0.5, tl, ch), lod_max=2, tag="truss-bottom-chord"))
        items.append(Item("building", "steel_dark", (x, yb, gh + td - ch / 2), (0.5, tl, ch), lod_max=2, tag="truss-top-chord"))
        nv = int(tl // 3.0)
        for j in range(nv + 1):
            y = yb - tl / 2 + 0.15 + j * (tl - 0.3) / nv
            items.append(Item("building", "steel_dark", (x, y, gh + td / 2), (0.5, 0.35, td - 2 * ch), lod_max=1, tag="truss-vertical"))
        # massive concrete piers just outside the glass line
        for s in (1, -1):
            pyc = yb + s * (bw / 2 + py / 2 + 0.2)
            building["pier_positions"].append((x, pyc))
            items.append(Item("building", "concrete", (x, pyc, (GRADE + gh) / 2), (px, py, gh - GRADE), lod_max=2, tag="pier"))
    # roof deck (the "powerful roofline"): a deep fascia slab over the trusses, overhanging the ends
    items.append(Item("building", "concrete", (0, yb, gh + td + 0.25), (bl_ + 6.0, tl, 0.5), lod_max=2, tag="roof-deck"))
    items.append(Item("building", "concrete", (0, yb, gh + td - 0.4), (bl_ + 6.0, tl, 0.8), lod_max=2, lod_min=2, tag="roof-solid-lod2"))
    return Layout(track_y=ys, platforms=pls, building=building, walkway=walkway, ramp=ramp, canopies=canopies, cores=cores, items=items,
                  spec_id=spec["id"])


def items_for_lod(lay: Layout, lod: int) -> list[Item]:
    """Items present at ``lod``; items flagged lod_min == lod_max apply only to that LOD (coarser stand-ins)."""
    out = []
    for it in lay.items:
        if it.lod_min == it.lod_max:
            if it.lod_min == lod:
                out.append(it)
        elif it.lod_min <= lod <= it.lod_max:
            out.append(it)
    return out
