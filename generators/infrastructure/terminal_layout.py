# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Consumer-facing platform and terminal layout data (no Blender), plus the vehicle-to-platform positioning
convention used by TransitOps (docs/TRANSITOPS_INTERFACE.md section 2).

* ``platform_asset_data``: the standalone side platform (specifications/stations/platform.generic-side.json).
* ``terminal_layout``: N parallel platform tracks with island platforms between every adjacent pair
  (specifications/stations/terminal.generic-union-style.json), exported as track.js-compatible alignments plus
  platform faces.
* ``door_at_platform``: where a vehicle door is relative to a platform face, from the vehicle's chainage and
  orientation. Exact on curves: the body is placed on the chord between bogie pivots (``vehicle_pose``) and the
  door point is projected back onto the track (``lateral_offset``).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from geometry.alignment import AlignmentBuilder
from geometry.clearance import lateral_offset

from .station_layout import REPO
from .union_layout import baselines, berths, category

import json

LAYOUT_SCHEMA = "railwayassets.terminal-layout/1.0.0"
PLATFORM_SCHEMA = "railwayassets.platform-asset/1.0.0"
SIDE = {"L": 1, "R": -1}


def _spec(name: str) -> dict:
    return json.loads((REPO / "specifications" / "stations" / f"{name}.json").read_text())


def _v(spec, key):
    return spec[key]["value"]


def alignment_elements(al) -> list[dict]:
    """Horizontal elements in the viewer/data/tracks.json format read by viewer/js/track.js."""
    return [dict(kind=e.kind, s0=e.s0, length=e.length, k0=e.k0, k1=e.k1, x0=e.x0, y0=e.y0, h0=e.h0)
            for e in al.elements]


# --------------------------------------------------------------------------- standalone platform
def platform_asset_data(variant: str, length: float | None = None) -> dict:
    spec = _spec("platform.generic-side")
    P = spec["parameters"]
    cat = spec["variants"][variant]["category"]
    h, e = category(cat)
    c = baselines()["platform_categories"][cat]
    L = length if length is not None else P["length"]["value"]
    return dict(
        schema=PLATFORM_SCHEMA, id=f"platform.generic-side.{variant}", category=cat,
        frame=spec["frame"], length=L, height_above_rail=h, edge_offset=e,
        width=P["width"]["value"], edge_strip_width=P["edge_strip_width"]["value"],
        canopy=dict(underside_above_platform=P["canopy_underside_above_platform"]["value"],
                    underside_above_rail=round(h + P["canopy_underside_above_platform"]["value"], 6),
                    column_line_offset=round(e + P["canopy_column_clearance_from_edge"]["value"], 6),
                    depth=P["canopy_depth"]["value"], s0=0.0, s1=L * P["canopy_length_fraction"]["value"],
                    column_spacing=P["canopy_column_spacing"]["value"]),
        evidence=dict(height_above_rail=c["height_atr"]["status"], edge_offset=c["edge_offset"]["status"],
                      length=P["length"]["status"], width=P["width"]["status"],
                      canopy_underside=P["canopy_underside_above_platform"]["status"], canopy_depth="assumed"),
        ground_z=P["ground_z"]["value"])


# --------------------------------------------------------------------------- terminal
@dataclass(frozen=True)
class FaceData:
    id: str
    platform: str
    track: int
    side: str           # "L" or "R" of the track's direction of increasing chainage
    s0: float
    s1: float
    height_above_rail: float
    edge_offset: float
    edge_strip_width: float
    category: str


def terminal_layout(n_tracks: int | None = None, spec_name: str = "terminal.generic-union-style") -> dict:
    """Plan: tracks run +x (east) from s = 0 (throat end) to a stub end; track 1 is northernmost at y = 0 and
    track n at y = -sum(spacings). Island i lies between tracks i and i+1; spacing = island width + both edge offsets."""
    spec = _spec(spec_name)
    n = int(n_tracks if n_tracks is not None else _v(spec, "n_tracks"))
    if not 1 <= n <= 30:
        raise ValueError("n_tracks out of range")
    Lp, a0, a1 = _v(spec, "platform_length"), _v(spec, "approach_length"), _v(spec, "end_length")
    over, default = _v(spec, "face_overrides"), _v(spec, "face_category")
    strip = _v(spec, "edge_strip_width")
    s0, s1 = a0, a0 + Lp

    def face(track, side, pid):
        cat = over.get(f"{track}:{side}", default)
        h, e = category(cat)
        return FaceData(f"T{track}{side}", pid, track, side, s0, s1, h, e, strip, cat)

    platforms, faces = [], []
    if _v(spec, "outer_side_platforms"):
        f = face(1, "L", "S1")
        faces.append(f)
        platforms.append(dict(id="S1", kind="side", width=_v(spec, "side_width"), faces=[f.id]))
    ys = [0.0]
    for i in range(1, n):
        fn, fs = face(i, "R", f"I{i}"), face(i + 1, "L", f"I{i}")
        w = _v(spec, "island_width")
        ys.append(ys[-1] - (w + fn.edge_offset + fs.edge_offset))
        faces += [fn, fs]
        platforms.append(dict(id=f"I{i}", kind="island", width=w, faces=[fn.id, fs.id], between_tracks=[i, i + 1]))
    if _v(spec, "outer_side_platforms") and n > 1:
        f = face(n, "R", f"S{n}")
        faces.append(f)
        platforms.append(dict(id=f"S{n}", kind="side", width=_v(spec, "side_width"), faces=[f.id]))
    elif _v(spec, "outer_side_platforms"):
        f = face(1, "R", "S1R")
        faces.append(f)
        platforms.append(dict(id="S1R", kind="side", width=_v(spec, "side_width"), faces=[f.id]))

    L = a0 + Lp + a1
    tracks = []
    for t, y in zip(range(1, n + 1), ys):
        al = AlignmentBuilder(f"T{t}", x0=0.0, y0=y).straight(L).build()
        tracks.append(dict(id=f"T{t}", number=t, name=f"Platform track {t}", length=L, closed=False, y=y,
                           stub_end_chainage=L, elements=alignment_elements(al)))
    bl = berths(Lp, _v(spec, "berth_train_length"), _v(spec, "berth_gap"))
    cats = baselines()["platform_categories"]
    face_list = []
    for f in faces:
        d = f.__dict__.copy()
        d.update(edge_lateral=SIDE[f.side] * f.edge_offset,
                 evidence=dict(height_above_rail=cats[f.category]["height_atr"]["status"],
                               edge_offset=cats[f.category]["edge_offset"]["status"]),
                 berths=[dict(s0=round(s0 + a, 6), s1=round(s0 + b, 6)) for a, b in bl])
        face_list.append(d)
    return dict(schema=LAYOUT_SCHEMA, id=f"{spec['id']}.n{n}", spec=f"specifications/stations/{spec_name}.json",
                status="GENERATED", n_tracks=n,
                frame="world x east (along the tracks), y north, z up, top of rail z = 0; heading CCW from +x. "
                      "Same as viewer/data/tracks.json. glTF node positions: (x, z, -y).",
                chainage="s = 0 at the throat end of every track; increases towards the stub end",
                tracks=tracks, platforms=platforms, faces=face_list,
                not_modelled=["throat and turnouts (see item 3)", "buffer stops", "train shed", "concourses",
                              "cant and curvature at platforms (all straight)"])


def track_alignment(track: dict):
    """Rebuild a geometry Alignment from an exported track (straight elements only here)."""
    b = None
    for e in track["elements"]:
        if b is None:
            b = AlignmentBuilder(track["id"], x0=e["x0"], y0=e["y0"], heading0=e["h0"])
        if e["kind"] != "straight":
            raise ValueError("only straight terminal tracks are exported")
        b.straight(e["length"])
    return b.build()


# --------------------------------------------------------------------------- positioning convention
def door_at_platform(al, face: dict, s_centre: float, reversed_: bool, truck_centres: float, leaf: dict,
                     sill_height: float) -> dict:
    """Position of one door leaf (doors contract ``leaves[i]``: x_range, side, rest_translation_blender) against a
    platform face when the vehicle's body centre (midway between bogie pivots) is at chainage ``s_centre``.

    ``reversed_`` False: vehicle +X (No. 1 end) points towards increasing chainage, so vehicle-left = track-left.
    Returns the chainage range the doorway covers on the track, whether it faces the platform and lies within it,
    the lateral gap from the closed door surface to the platform edge (on the door's mid line) and the step height."""
    pf, pr = al.at(s_centre + truck_centres / 2), al.at(s_centre - truck_centres / 2)
    cx, cy = 0.5 * (pf.x + pr.x), 0.5 * (pf.y + pr.y)
    yaw = math.atan2(pf.y - pr.y, pf.x - pr.x) + (math.pi if reversed_ else 0.0)
    c, s = math.cos(yaw), math.sin(yaw)
    y_door = leaf["rest_translation_blender"][1]
    out = []
    for x in leaf["x_range"]:
        p = np.array([cx + c * x - s * y_door, cy + s * x + c * y_door])
        d, sc = lateral_offset(al, p, s_centre + (-x if reversed_ else x))
        out.append((sc, d))
    xm = 0.5 * sum(leaf["x_range"])
    pm = np.array([cx + c * xm - s * y_door, cy + s * xm + c * y_door])
    d_mid, s_mid = lateral_offset(al, pm, s_centre + (-xm if reversed_ else xm))
    track_side = "L" if d_mid > 0 else "R"
    lo, hi = sorted(o[0] for o in out)
    return dict(leaf=leaf["node"], s_mid=s_mid, s_range=[lo, hi], track_side=track_side,
                faces_platform=track_side == face["side"],
                within_platform=face["s0"] <= lo and hi <= face["s1"],
                lateral_gap=face["edge_offset"] - abs(d_mid),
                step_height=sill_height - face["height_above_rail"])
