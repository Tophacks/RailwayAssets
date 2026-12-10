# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Train position system: where every vehicle, bogie and door of a consist is on a track, and where the doors are
against platform faces (docs/TRAIN_POSITION.md; JS port viewer/js/train_position.js).

Conventions (the same as the physics, physics/core/consist.py and TrainL1):

* ``s_front`` is the chainage of the outer coupler face of consist vehicle 0. ``TrainL1.position`` and
  ``TrainL1JS.position`` are exactly this value.
* ``orientation`` +1 (the physics case): vehicle 0 is at the high-chainage end, the others follow towards decreasing
  chainage; vehicle i's centre is at ``s_front + centre_offset[i]`` (centre_offset <= 0). ``orientation`` -1 places the
  same consist the other way round (vehicle 0 at the low end), e.g. a push-pull set entering a terminal cab car first.
* A vehicle's ``reversed`` flag (its own No. 1 / +X end faces decreasing chainage) is combined with ``orientation``.
* The body lies on the chord between the bogie pivots at s_c +- truck_centres/2 (geometry.kinematics.vehicle_pose).
* Door data come from the doors contract (assets/vehicles/<id>/metadata.json ``doors``): each leaf's ``x_range`` along
  the vehicle and its closed surface ``y``. Vehicles without that contract have no doors here.
* Platform faces are dicts with ``id``, ``side`` ("L"/"R" of increasing chainage), ``s0``, ``s1``, ``edge_offset``,
  ``height_above_rail`` in the chainage of the track the train stands on (terminal layout faces, or
  ``faces_on_route`` for a throat route).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .clearance import lateral_offset

SCHEMA = "railwayassets.train-positioning/1.0.0"
REPO = Path(__file__).resolve().parents[1]


def load_positioning(consist_id: str) -> dict:
    return json.loads((REPO / "viewer" / "data" / f"{consist_id}.positioning.json").read_text())


def doors_status(spec_id: str, doors: dict | None) -> str:
    """Why a vehicle has or has no doors here (integration 2026-12-09, additive field). A passenger vehicle without a
    doors contract is reported as MISSING instead of silently having no doors (e.g. go-transit.bilevel-cab-car)."""
    if doors:
        return "contract " + doors["contract_version"]
    cat = json.loads((REPO / "specifications" / "vehicles" / f"{spec_id}.json").read_text()).get("category", "")
    if not cat.startswith("passenger"):
        return "none expected (" + (cat or "unknown category") + ")"
    return "MISSING: passenger vehicle without a doors contract (doors variant not built; see OPEN_ISSUES OI-I4)"


def build_positioning(consist_id: str) -> dict:
    """Positioning data for a consist from its spec files and the vehicles' door contracts."""
    from railwayassets.registry import load_consist
    c = load_consist(consist_id)
    vehicles = []
    for i, v in enumerate(c.vehicles):
        meta_p = REPO / "assets" / "vehicles" / v.spec.id / "metadata.json"
        doors = None
        if meta_p.exists():
            m = json.loads(meta_p.read_text())
            if "doors" in m:
                d = m["doors"]
                doors = dict(contract_version=d["contract_version"], sill_height_above_rail=d["sill_height_above_rail"],
                             clear_width=d["clear_width"],
                             leaves=[dict(node=lf["node"], side=lf["side"], index=lf["index"], x_range=lf["x_range"],
                                          y_surface=lf["rest_translation_blender"][1]) for lf in d["leaves"]])
        vehicles.append(dict(index=i, label=v.label, spec=v.spec.id, length=v.length,
                             truck_centres=v.spec.get("geometry.truck_centres"), reversed=bool(v.reversed),
                             front_offset=c.front_offset[i], centre_offset=c.centre_offset[i], doors=doors,
                             doors_status=doors_status(v.spec.id, doors)))
    return dict(schema=SCHEMA, consist_id=consist_id, name=c.name, length=c.length, vehicles=vehicles,
                convention="s_front = chainage of vehicle 0's outer coupler face (= TrainL1.position). orientation +1: "
                           "vehicle 0 at the high-chainage end (physics); -1: the consist turned round. Vehicle +X = No. 1 end.")


# --------------------------------------------------------------------------- track position
def _effective_reversed(v, orientation):
    return bool(v["reversed"]) != (orientation < 0)


def vehicle_centre(v, s_front, orientation=1):
    return s_front + orientation * v["centre_offset"]


def train_extent(pos: dict, s_front: float, orientation: int = 1) -> tuple[float, float]:
    """(lowest, highest) chainage occupied by the train (coupler faces)."""
    return (s_front - pos["length"], s_front) if orientation > 0 else (s_front, s_front + pos["length"])


def place_train(al, pos: dict, s_front: float, orientation: int = 1) -> dict:
    """Every vehicle's centre chainage, world pose (x, y, yaw of its +X axis), bogie pivots and coupler-end chainages."""
    out = []
    for v in pos["vehicles"]:
        s_c = vehicle_centre(v, s_front, orientation)
        tc = v["truck_centres"]
        pf, pr = al.at(s_c + tc / 2), al.at(s_c - tc / 2)
        rev = _effective_reversed(v, orientation)
        yaw = math.atan2(pf.y - pr.y, pf.x - pr.x) + (math.pi if rev else 0.0)
        yaw = (yaw + math.pi) % (2 * math.pi) - math.pi
        no1 = s_c + (-v["length"] / 2 if rev else v["length"] / 2)
        out.append(dict(index=v["index"], label=v["label"], spec=v["spec"], s_centre=s_c, reversed_on_track=rev,
                        x=0.5 * (pf.x + pr.x), y=0.5 * (pf.y + pr.y), yaw=yaw,
                        bogie_pivots=[[pf.x, pf.y], [pr.x, pr.y]], bogie_chainages=[s_c + tc / 2, s_c - tc / 2],
                        no1_end_chainage=no1, no2_end_chainage=2 * s_c - no1))
    lo, hi = train_extent(pos, s_front, orientation)
    return dict(s_front=s_front, orientation=orientation, extent=[lo, hi], vehicles=out)


# --------------------------------------------------------------------------- doors
def _door_geometry(al, v, leaf, s_c, rev):
    tc = v["truck_centres"]
    pf, pr = al.at(s_c + tc / 2), al.at(s_c - tc / 2)
    cx, cy = 0.5 * (pf.x + pr.x), 0.5 * (pf.y + pr.y)
    yaw = math.atan2(pf.y - pr.y, pf.x - pr.x) + (math.pi if rev else 0.0)
    c, s = math.cos(yaw), math.sin(yaw)
    y = leaf["y_surface"]

    def proj(x):
        p = np.array([cx + c * x - s * y, cy + s * x + c * y])
        return lateral_offset(al, p, s_c + (-x if rev else x))

    ends = sorted(proj(x)[1] for x in leaf["x_range"])
    d_mid, s_mid = proj(0.5 * (leaf["x_range"][0] + leaf["x_range"][1]))
    return s_mid, ends, d_mid


def door_positions(al, pos: dict, s_front: float, faces: list[dict] = (), orientation: int = 1) -> list[dict]:
    """Every door leaf of the train: chainage, track side, and the platform face it opens onto (if any).

    ``status``: ``at_platform`` (the whole doorway lies within a face on that side), ``partly_at_platform`` (it
    overlaps a face's end) or ``no_platform``. ``lateral_gap`` = face edge offset - lateral distance of the closed door
    surface (on the door's mid line); ``step_height`` = sill - platform height (> 0: step down to the platform)."""
    out = []
    for v in pos["vehicles"]:
        if not v.get("doors"):
            continue
        s_c = vehicle_centre(v, s_front, orientation)
        rev = _effective_reversed(v, orientation)
        for lf in v["doors"]["leaves"]:
            s_mid, (a, b), d_mid = _door_geometry(al, v, lf, s_c, rev)
            side = "L" if d_mid > 0 else "R"
            best, cover = None, 0.0
            for f in faces:
                if f["side"] != side:
                    continue
                ov = min(b, f["s1"]) - max(a, f["s0"])
                if ov > cover:
                    best, cover = f, ov
            r = dict(vehicle=v["index"], label=v["label"], leaf=lf["node"], vehicle_side=lf["side"], track_side=side,
                     s_mid=s_mid, s_range=[a, b], face=None, status="no_platform", lateral_gap=None, step_height=None)
            if best is not None:
                full = best["s0"] <= a and b <= best["s1"]
                r.update(face=best["id"], status="at_platform" if full else "partly_at_platform",
                         lateral_gap=best["edge_offset"] - abs(d_mid),
                         step_height=v["doors"]["sill_height_above_rail"] - best["height_above_rail"])
            out.append(r)
    return out


def platform_summary(al, pos, s_front, face: dict, orientation=1) -> dict:
    """How the train sits at one platform face: overhang at each end and which doors on the face's side open onto it."""
    lo, hi = train_extent(pos, s_front, orientation)
    doors = door_positions(al, pos, s_front, [face], orientation)
    on_side = [d for d in doors if d["track_side"] == face["side"]]
    return dict(face=face["id"], extent=[lo, hi], fits=face["s0"] <= lo and hi <= face["s1"],
                overhang_low=max(0.0, face["s0"] - lo), overhang_high=max(0.0, hi - face["s1"]),
                doors_on_platform_side=len(on_side),
                doors_at_platform=sum(d["status"] == "at_platform" for d in on_side),
                doors_partly=sum(d["status"] == "partly_at_platform" for d in on_side),
                doors_off_platform=sum(d["status"] == "no_platform" for d in on_side))


# --------------------------------------------------------------------------- stopping
def s_front_for_leading_end(pos, s_lead: float, travel: int = 1, orientation: int = 1) -> float:
    """s_front that puts the train's leading end (the end facing the direction of travel) at chainage ``s_lead``."""
    lo_rel, hi_rel = train_extent(pos, 0.0, orientation)
    return s_lead - (hi_rel if travel > 0 else lo_rel)


def s_front_centred_on(pos, face, orientation: int = 1) -> float:
    lo_rel, hi_rel = train_extent(pos, 0.0, orientation)
    return 0.5 * (face["s0"] + face["s1"]) - 0.5 * (lo_rel + hi_rel)


def s_front_for_door(al, pos, vehicle: int, leaf: str, s_target: float, orientation: int = 1, iters: int = 8) -> float:
    """s_front that puts the middle of door ``leaf`` of ``vehicle`` at chainage ``s_target`` (exact on straight
    track; on curves the chord geometry is solved by fixed-point iteration)."""
    v = pos["vehicles"][vehicle]
    lf = next(x for x in v["doors"]["leaves"] if x["node"] == leaf)
    rev = _effective_reversed(v, orientation)
    xm = 0.5 * (lf["x_range"][0] + lf["x_range"][1])
    s_front = s_target - orientation * v["centre_offset"] - (-xm if rev else xm)
    for _ in range(iters):
        s_mid, _, _ = _door_geometry(al, v, lf, vehicle_centre(v, s_front, orientation), rev)
        if abs(s_mid - s_target) < 1e-10:
            break
        s_front += s_target - s_mid
    return s_front


def faces_on_route(route: dict, layout: dict) -> list[dict]:
    """Faces of the route's platform track (terminal layout) shifted into route chainage (throat route export)."""
    off = route["platform_track_chainage_offset"]
    track = next(t for t in layout["tracks"] if t["id"] == route["to_track"])
    return [dict(f, s0=f["s0"] + off, s1=f["s1"] + off) for f in layout["faces"] if f["track"] == track["number"]]
