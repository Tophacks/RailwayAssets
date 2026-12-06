# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Geometry-driven vehicle articulation on an alignment.

Each vehicle body is carried by two bogie pivots spaced ``truck_centres`` apart along the
track. Bogie pivots sit exactly on the alignment (independently), the body is placed on the
chord between pivots, and bogie yaw relative to the body is the difference between the
track tangent at each pivot and the chord direction. The whole train is NOT rotated as a
rigid object.

Wheel rotation angle = travelled distance / wheel radius (no slip) plus optional slip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .alignment import Alignment


@dataclass(frozen=True)
class VehiclePose:
    centre: tuple[float, float, float]      # body reference point on rail-top plane, midway between pivots
    yaw: float                              # body heading [rad]
    pitch: float                            # body pitch [rad] (+ve nose up)
    roll: float                             # body roll from cant [rad] (suspension roll not included)
    bogie_positions: tuple[tuple[float, float, float], tuple[float, float, float]]
    bogie_yaw_relative: tuple[float, float]  # [rad], front, rear
    bogie_pitch: tuple[float, float]
    wheel_angle: float                       # [rad]


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def vehicle_pose(alignment: Alignment, s_centre: float, truck_centres: float,
                 wheel_radius: float, odometer: float = 0.0, slip_distance: float = 0.0) -> VehiclePose:
    """Pose of a vehicle whose body centre is at chainage ``s_centre``.

    ``odometer`` is the vehicle's cumulative travelled distance (signed) used for wheel
    rotation; ``slip_distance`` adds simulated slip (wheel surface distance - travel).
    """
    pf = alignment.at(s_centre + truck_centres / 2)
    pr = alignment.at(s_centre - truck_centres / 2)
    dx, dy, dz = pf.x - pr.x, pf.y - pr.y, pf.z - pr.z
    yaw = math.atan2(dy, dx)
    horiz = math.hypot(dx, dy)
    pitch = math.atan2(dz, horiz)
    roll = 0.5 * (pf.cant_angle + pr.cant_angle)
    centre = ((pf.x + pr.x) / 2, (pf.y + pr.y) / 2, (pf.z + pr.z) / 2)
    return VehiclePose(
        centre, yaw, pitch, roll,
        ((pf.x, pf.y, pf.z), (pr.x, pr.y, pr.z)),
        (_wrap(pf.heading - yaw), _wrap(pr.heading - yaw)),
        (pf.pitch - pitch, pr.pitch - pitch),
        (odometer + slip_distance) / wheel_radius,
    )
