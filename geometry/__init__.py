# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Track alignment geometry (pure Python/NumPy; no Blender dependency).

Coordinate convention (shared by physics, generators and viewer — see docs/COORDINATES.md):
  * World frame: right-handed, x = east, y = north, z = up, metres.
  * Chainage ``s`` [m] is arc length along the horizontal alignment.
  * Heading is measured counter-clockwise from +x [rad]; curvature +ve = turning left.
  * Gradient = dz/ds_horizontal (rise/run); cant = superelevation height of the outer rail [m]
    (+ve raises the right rail when curving left, i.e. cant sign follows curvature sign).
"""
from .alignment import Alignment, AlignmentBuilder, HorizontalElement, TrackPoint
from .kinematics import VehiclePose, vehicle_pose

__all__ = ["Alignment", "AlignmentBuilder", "HorizontalElement", "TrackPoint", "VehiclePose", "vehicle_pose"]
