# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Stable programmatic interface for consuming applications (TransitOps, RailOps, viewers).

    from railwayassets.physics import Simulation
    sim = Simulation.from_ids("via-rail.venture-standard-6", track=Alignment.straight(5000))
    sim.set_throttle(1.0)
    sim.advance(60.0)
    print(sim.state()["v_kmh"])

The interface is decoupled from Blender, Three.js and any game engine.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .core.consist import Consist
from .environment.conditions import Environment
from .longitudinal.models import TrainL1, TrainL2
from .energy.accounting import energy_report

API_VERSION = "0.1.0"


class Simulation:
    def __init__(self, consist: Consist, track, environment: Environment | None = None, fidelity: int = 1,
                 dt: float | None = None, integrator: str | None = None, s0: float = 0.0, v0: float = 0.0, **kw):
        cls = {1: TrainL1, 2: TrainL2}[fidelity]
        args = {}
        if dt is not None:
            args["dt"] = dt
        if integrator is not None:
            args["integrator"] = integrator
        self.train = cls(consist, track, environment or Environment(), s0=s0, v0=v0, **args, **kw)
        self.telemetry: list[dict] = []
        self.record = True
        self.record_every = 1
        self._k = 0

    @classmethod
    def from_ids(cls, consist_id: str, track, **kw) -> "Simulation":
        from railwayassets.registry import load_consist
        return cls(load_consist(consist_id), track, **kw)

    # -- commands
    def set_throttle(self, x: float): self.train.set_throttle(x)
    def set_reverser(self, d: int): self.train.set_reverser(d)
    def set_brake(self, x: float): self.train.set_train_brake(x)
    def emergency(self, on: bool = True): self.train.emergency_brake(on)
    def set_dynamic_brake(self, x: float): self.train.set_dynamic_brake(x)
    def set_parking_brake(self, on: bool): self.train.set_parking_brake(on)

    # -- time
    def step(self):
        self.train.step()
        if self.record and self._k % self.record_every == 0:
            self.telemetry.append(self.train.telemetry())
        self._k += 1
        return self

    def advance(self, duration: float, controller=None):
        n = int(round(duration / self.train.dt))
        for _ in range(n):
            if controller is not None:
                controller(self.train)
            self.step()
        return self

    # -- queries
    def state(self) -> dict: return self.train.telemetry()
    @property
    def time(self) -> float: return self.train.t
    def position(self) -> float: return self.train.position
    def velocity(self) -> float: return self.train.velocity
    def acceleration(self) -> float: return self.train.acceleration
    def coupler_forces(self) -> list[float]: return self.train.coupler_forces()
    def energy(self) -> dict: return energy_report(self.train)
    def environment(self) -> dict:
        e = self.train.env
        return {"rail_condition": e.rail_condition, "temperature_k": e.temperature_k, "wind_speed": e.wind_speed,
                "wind_from_deg": e.wind_from_deg, "air_density": e.air_density}

    def vehicle_states(self) -> list[dict]:
        """Per-vehicle chainage, velocity and wheel odometry for rendering."""
        t = self.train
        out = []
        if t.fidelity == 2:
            xs, vs = t.vehicle_positions(), t.vehicle_velocities()
        else:
            xs = [t.position + o for o in t.consist.centre_offset]
            vs = [t.velocity] * t.consist.n
        for i, v in enumerate(t.consist.vehicles):
            out.append({"index": i, "label": v.label, "spec": v.spec.id, "s_centre": float(xs[i]),
                        "v": float(vs[i]), "reversed": v.reversed})
        return out

    # -- persistence
    def save_state(self) -> dict:
        return {"api_version": API_VERSION, "train": self.train.save_state()}

    def restore_state(self, st: dict):
        self.train.restore_state(st["train"])
        return self

    def export_telemetry(self, path: str | Path):
        path = Path(path)
        rows = self.telemetry
        if path.suffix == ".json":
            path.write_text(json.dumps(rows))
        else:
            keys = [k for k in rows[0] if not isinstance(rows[0][k], list)]
            with path.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)
        return path
