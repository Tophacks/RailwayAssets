# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""PRELIMINARY terminal-shed schematic built from the station kit: five parallel tracks (Union numbering 2-6),
four island platforms whose faces have DIFFERENT heights, edge offsets and widths, barrel-vault shed bays,
stairs and elevators, and a double-berthed platform. A layout test bed - it is NOT the as-built Union shed:
spacings, widths and the shed profile are assumed (specifications/stations/gta.toronto-union.json)."""
from __future__ import annotations

import math

from generators.core.builder import PartBuilder
from generators.infrastructure import station_kit as kit
from generators.infrastructure import union_layout as ul
from generators.infrastructure.station_brampton import materials
from generators.infrastructure.station_layout import load_station_spec, val

# (north track, south track, island width, north face category, south face category)
ISLANDS = [(2, 3, 7.8, "mixed_use", "mixed_use"),
           (3, 4, 7.8, "metrolinx_only", "mixed_use"),
           (4, 5, 9.4, "mixed_use", "mixed_use"),
           (5, 6, 7.8, "mixed_use", "accessibility_mini_platform")]
TRACKS = (2, 3, 4, 5, 6)
LENGTH = 315.0
MARGIN = 60.0
TRAIN_LENGTH = 150.0          # placeholder train used for berthing (not a vehicle in this repo)


def layout():
    """Track y positions (+y north) and island objects; spacing is derived per island from its width and faces."""
    spec = load_station_spec("gta.toronto-union")
    gap = val(spec, "layout", "double_berth_gap")
    isl = [ul.make_island(n, s, w, MARGIN, LENGTH, nc, sc) for n, s, w, nc, sc in ISLANDS]
    ys = ul.track_ys([i.required_spacing for i in isl])
    for i in isl:
        i.subdivisions = ul.berths(LENGTH, TRAIN_LENGTH, gap)
    return spec, isl, dict(zip(TRACKS, ys))


def build(lod=0, track_mats=None):
    import bpy
    from geometry.alignment import AlignmentBuilder
    from generators.infrastructure.track import build_track
    spec, isl, y = layout()
    col = bpy.context.scene.collection
    mats = materials()
    al = {t: AlignmentBuilder(f"t{t}", x0=-(LENGTH / 2 + MARGIN), y0=y[t]).straight(LENGTH + 2 * MARGIN).build() for t in TRACKS}
    plat = PartBuilder("station_platforms"); plat.role_index("platform_concrete"); plat.role_index("tactile_yellow")
    furn = PartBuilder("station_furniture"); furn.role_index("steel_dark")
    shed = PartBuilder("station_shed"); shed.role_index("canopy_roof"); shed.role_index("steel_dark")
    acc = PartBuilder("station_access"); acc.role_index("brick")
    spans = {}
    for i in isl:
        sp = y[i.north_track] - y[i.south_track]
        spans[i.north_face.number] = kit.island_platform(plat, al[i.north_track], al[i.south_track], i, sp, ds=10.0)
        # berth markers on the north-track face (double berthing), blank
        kit.berth_markers(furn, al[i.north_track], ul_platform_spec(i, -1, i.north_face, al), i.subdivisions)
        # access: one stair and one elevator per island, offset from the centre line (shed columns stand on it)
        xm = MARGIN + LENGTH * 0.5
        kit.elevator_tower(acc, al[i.north_track], xm, -(sp / 2) + 2.0, i.north_face.height, (2.2, 2.4))
        n = int(math.ceil((i.north_face.height - kit.GROUND_Z) / 0.15))
        kit.stair_flight(plat, al[i.north_track], xm + 6.0, -(sp / 2) + 2.0, i.north_face.height, n, 0.15, 0.30, 1.8, handrails=lod == 0,
                         fit_to_ground=True)
    # shed bays: columns stand on the island centre lines; the two outer bays reach 4 m past the outer tracks
    cl = [-(y[TRACKS[0]] - y[i.north_track]) - (y[i.north_track] - y[i.south_track]) / 2 for i in isl]   # centre lines, lateral from track 2
    edges = [4.0] + [c for c in cl] + [-(y[TRACKS[0]] - y[TRACKS[-1]]) - 4.0]
    for d_from, d_to in zip(edges[:-1], edges[1:]):
        kit.shed_bay(shed, al[TRACKS[0]], MARGIN, MARGIN + LENGTH, d_from, d_to, 6.5, 2.5)
    objs = {}
    for pb in (plat, furn, shed, acc):
        if len(pb.bm.faces):
            objs[pb.name] = pb.to_object(col, mats, smooth_angle=None)
    for t in TRACKS if track_mats is not None else ():
        build_track(col, track_mats, length=LENGTH + 2 * MARGIN, alignment=al[t], ground=False, name=f"track_{t}")
    return objs, dict(spec=spec, islands=isl, y=y, spans=spans)


def ul_platform_spec(isl, side, face, al):
    from generators.infrastructure.station_layout import PlatformSpec
    return PlatformSpec(f"p{face.number}", side, isl.s0, isl.length, face.height, face.edge_offset, 1.0, 0.610)
