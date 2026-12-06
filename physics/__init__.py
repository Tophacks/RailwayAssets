# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""RailwayAssets standalone railway physics engine (``railwayassets.physics``).

Independent of Blender, rendering and dispatching. All quantities SI.
See PHYSICS_SPECIFICATION.md for model definitions and validation status.
"""
from .core.parameters import Parameter, VehicleSpec, SpecificationError
from .core.consist import Consist, ConsistVehicle
from .environment.conditions import Environment
from .longitudinal.models import TrainL1, TrainL2
from .api import Simulation

__all__ = ["Parameter", "VehicleSpec", "SpecificationError", "Consist", "ConsistVehicle", "Environment",
           "TrainL1", "TrainL2", "Simulation"]
