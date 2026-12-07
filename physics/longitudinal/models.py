# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Longitudinal train dynamics.

Level 1 (``TrainL1``): one kinematic degree of freedom (train chainage s, velocity v);
forces are summed per vehicle at each vehicle's own track position, so gradient, curvature
and brake propagation along the train are represented while the consist moves rigidly.

Level 2 (``TrainL2``): one degree of freedom per vehicle, connected by nonlinear coupler
models (slack, spring-damper, solid draft gear) applied equal-and-opposite.

Equation of motion (per DOF, mandate §18):

    m_eq a = F_traction - F_braking - F_rolling - F_aero - F_gradient - F_curve + F_external

with m_eq including the rotating-mass allowance. Resistive forces always oppose the
direction of motion; at standstill they act as static friction up to their capacity
(stationary state is exact, no creep, no numerical reversal).

Energy is integrated as part of the ODE state so that the accounting uses exactly the
same quadrature as the motion (closure error is a numerical-accuracy metric, see tests).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..core.consist import Consist
from ..core.constants import G, RHO_REF
from ..braking.pneumatic import PneumaticBrakeSystem
from ..braking.brake_pipe import BrakePipeParams, BrakePipeSystem
from ..environment.conditions import Environment
from ..numerical.integrators import INTEGRATORS
from ..resistance.curve import curve_resistance

# energy accumulator layout (appended after kinematic states)
E_KEYS = ("traction", "dynamic_brake", "friction_brake", "mechanical_resistance", "aero_resistance",
          "curve_resistance", "gravity", "external", "engine", "fuel_mass", "db_to_hotel", "db_to_grids",
          "hotel", "coupler_dissipation")
NE = len(E_KEYS)


@dataclass
class Controls:
    throttle: float = 0.0          # 0..1 power command
    reverser: int = 1              # +1 traction towards +chainage, -1 towards -chainage, 0 neutral
    train_brake: float = 0.0       # 0..1 fraction of full service
    emergency: bool = False
    dynamic_brake: float = 0.0     # 0..1
    parking_brake: bool = False
    external_force: float = 0.0    # N along +chainage (tests/coupling to other systems)

    def brake_target(self, service_ratio: float) -> float:
        """Brake cylinder target as fraction of emergency force."""
        return 1.0 if self.emergency else max(0.0, min(1.0, self.train_brake)) * service_ratio


@dataclass
class ForceBreakdown:
    traction: float = 0.0          # signed along +chainage (sum over units)
    traction_demand: float = 0.0   # magnitude before adhesion
    dynamic_brake: float = 0.0     # magnitude
    friction_brake: float = 0.0    # magnitude (after adhesion limiting)
    mechanical: float = 0.0        # magnitude
    aero: float = 0.0              # magnitude
    curve: float = 0.0             # magnitude
    gravity: float = 0.0           # signed
    external: float = 0.0          # signed
    holding: float = 0.0           # parking/holding capacity (static only)
    adhesion_limit: float = 0.0    # traction adhesion limit summed over powered units
    wheel_slip: bool = False
    wheel_slide: bool = False
    engine_power: float = 0.0
    fuel_rate: float = 0.0
    db_to_hotel: float = 0.0
    db_to_grids: float = 0.0
    hotel: float = 0.0
    per_vehicle_resistive: np.ndarray | None = None
    per_vehicle_active: np.ndarray | None = None

    @property
    def resistive(self) -> float:
        return self.dynamic_brake + self.friction_brake + self.mechanical + self.aero + self.curve

    @property
    def active(self) -> float:
        return self.traction + self.gravity + self.external


class _TrainBase:
    """Shared machinery: subsystems, controls, stepping, telemetry, serialisation."""

    fidelity = 0

    def __init__(self, consist: Consist, alignment, environment: Environment | None = None,
                 s0: float = 0.0, v0: float = 0.0, dt: float = 0.05, integrator: str = "rk4",
                 curve_model: str = "rockl", adhesion_utilisation: float = 0.95, splitting: str = "strang",
                 curve_scale: float = 1.0, brake_model: str = "simple", brake_pipe_params=None, motor_thermal=None):
        self.consist = consist
        self.alignment = alignment
        self.env = environment or Environment()
        self.dt = dt
        self.integrator_name = integrator
        self.integrator = INTEGRATORS[integrator]
        if splitting not in ("strang", "lie"):
            raise ValueError("splitting must be 'strang' or 'lie'")
        self.splitting = splitting
        self.curve_model = curve_model
        #: multiplier on the empirical curve resistance (uncertainty bounds; 1.0 = model as published)
        self.curve_scale = curve_scale
        self.adhesion_utilisation = adhesion_utilisation
        self.t = 0.0
        self.controls = Controls()
        self.units = consist.propulsion_units()
        if motor_thermal is not None:             # optional traction-motor thermal derating (physics/traction/thermal.py)
            from ..traction.thermal import MotorThermal
            for _, u in self.units:
                u.attach_thermal(MotorThermal(motor_thermal))
        bp = consist.brake_params()
        ref = consist.vehicles[consist.controlling_vehicle].spec
        if brake_model == "simple":
            self.brakes = PneumaticBrakeSystem(bp, consist.brake_distances(),
                                               ref.get("braking.propagation_speed"), ref.get("braking.initial_delay"))
        elif brake_model == "pipe":
            # brake-pipe pressure model (physics/braking/brake_pipe.py): delay, wave speed and graduation emerge from the pipe
            lens = [v.length for v in consist.vehicles]
            self.brakes = BrakePipeSystem(bp, consist.brake_distances(), ref.get("braking.propagation_speed"),
                                          ref.get("braking.initial_delay"), spacing=[(a + b) / 2 for a, b in zip(lens, lens[1:])],
                                          params=brake_pipe_params or BrakePipeParams(), head_index=consist.controlling_vehicle)
        else:
            raise ValueError("brake_model must be 'simple' or 'pipe'")
        self.brake_model = brake_model
        self._service_ratio = min(b.service_ratio for b in bp)
        self._davis = consist.davis()
        self._mass = np.array([v.mass for v in consist.vehicles])
        self._meq = np.array([v.equivalent_mass for v in consist.vehicles])
        self._len = np.array([v.length for v in consist.vehicles])
        self._centre = np.array(consist.centre_offset)
        self._braked_N = np.array([consist.braked_normal_load(i) for i in range(consist.n)])
        self._driven_N = {i: consist.driven_normal_load(i) for i, _ in self.units}
        self._holding = np.array([b.holding_force for b in bp])
        self.stationary = abs(v0) < 1e-9
        self.last = ForceBreakdown()
        self._prev_a = 0.0
        self.jerk = 0.0
        self.odometer = 0.0  # cumulative |distance| travelled by the train
        self._init_state(s0, v0)

    # ------------------------------------------------------------------ commands
    def set_throttle(self, x: float): self.controls.throttle = max(0.0, min(1.0, x))
    def set_reverser(self, d: int): self.controls.reverser = int(np.sign(d))
    def set_train_brake(self, x: float): self.controls.train_brake = max(0.0, min(1.0, x)); self.controls.emergency = False
    def emergency_brake(self, on: bool = True): self.controls.emergency = on
    def set_dynamic_brake(self, x: float): self.controls.dynamic_brake = max(0.0, min(1.0, x))
    def set_parking_brake(self, on: bool): self.controls.parking_brake = on

    # ------------------------------------------------------------------ helpers
    def _track(self, s_centres):
        a = self.alignment
        grade = np.array([a.grade(float(s)) for s in s_centres])
        curv = np.array([a.curvature(float(s)) for s in s_centres])
        return grade, curv

    def _lead_index(self, direction: int) -> int:
        return 0 if direction >= 0 else self.consist.n - 1

    def _headwind(self, s_front: float, direction: int) -> float:
        if self.env.wind_speed == 0.0 or direction == 0:
            return 0.0
        return self.env.headwind(self.alignment.at(s_front).heading, direction)

    def _vehicle_forces(self, s_centres, v_vehicles, direction: int) -> ForceBreakdown:
        """Per-vehicle force evaluation. ``direction`` = motion sign used for resistances."""
        n = self.consist.n
        grade, curv = self._track(s_centres)
        adh = self.env.adhesion_model(self.adhesion_utilisation)
        fb = ForceBreakdown()
        res = np.zeros(n)
        act = np.zeros(n)
        # gravity (signed) per vehicle
        gvec = -self._mass * G * np.sin(np.arctan(grade))
        act += gvec
        fb.gravity = float(gvec.sum())
        # running resistance
        lead = self._lead_index(direction if direction != 0 else self.controls.reverser or 1)
        vw = self._headwind(float(s_centres[lead]), direction) if direction else 0.0
        for i, d in enumerate(self._davis):
            vi = abs(v_vehicles[i])
            mech = d.mechanical(vi)
            c = d.c_lead if i == lead else d.c_trailing
            va = vi + vw
            aero = c * va * abs(va) * self.env.air_density / RHO_REF
            aero = max(aero, 0.0) if vi > 0 else 0.0
            cr = self.curve_scale * curve_resistance(self._mass[i], 1.0 / abs(curv[i]) if curv[i] else math.inf, self.curve_model)
            res[i] += mech + aero + cr
            fb.mechanical += mech; fb.aero += aero; fb.curve += cr
        # friction brakes, limited by adhesion (WSP assumed to hold at the limit)
        fbrake = np.array(self.brakes.forces())
        if self.controls.parking_brake:
            fbrake = np.maximum(fbrake, self._holding)
        # traction and dynamic brake on powered units
        hotel_total = 0.0
        for i, u in self.units:
            vi = v_vehicles[i]
            n_drv = self._driven_N[i] * math.cos(math.atan(grade[i]))
            lim = adh.limit(n_drv, vi)
            dem = u.tractive_effort_demand(vi)
            te = min(dem, lim)
            if dem > lim + 1e-9:
                fb.wheel_slip = True
            fb.traction_demand += dem
            fb.adhesion_limit += lim
            ft = self.controls.reverser * te
            act[i] += ft
            fb.traction += ft
            db = u.dynamic_brake_demand(vi)
            # blended: dynamic + friction on the locomotive share adhesion
            tot = db + fbrake[i]
            if tot > lim:
                fb.wheel_slide = True
                scale = lim / tot
                db *= scale; fbrake[i] *= scale
            res[i] += db
            fb.dynamic_brake += db
            pe, used, grids = u.engine_power(te * abs(vi), db * abs(vi))
            fb.engine_power += pe
            fb.fuel_rate += u.fuel_rate(pe)
            fb.db_to_hotel += used; fb.db_to_grids += grids
            hotel_total += u.params.aux_power + u.params.hep_demand
        fb.hotel = hotel_total
        powered = {i for i, _ in self.units}
        for i in range(n):
            if i in powered:
                continue
            lim = adh.limit(self._braked_N[i], v_vehicles[i])
            if fbrake[i] > lim:
                fbrake[i] = lim; fb.wheel_slide = True
        res += fbrake
        fb.friction_brake = float(fbrake.sum())
        fb.external = self.controls.external_force
        act[0] += fb.external
        fb.per_vehicle_resistive = res
        fb.per_vehicle_active = act
        return fb

    def _update_subsystems(self, dt: float, t: float | None = None):
        """Advance the actuator states (engine/DB excitation, brake cylinders: exact first-order responses)
        over [t, t + dt]; the commands are latched at the start of the step (``self.t``)."""
        t = self.t if t is None else t
        c = self.controls
        n_units = max(len(self.units), 1)
        for _, u in self.units:
            u.update(c.throttle if c.reverser != 0 else 0.0, c.dynamic_brake, dt)
            if u.thermal is not None:
                u.update_thermal(abs(self.last.traction) / n_units, self.velocity, dt)
        self.brakes.command(self.t, c.brake_target(self._service_ratio))
        self.brakes.update(t, dt)
        self.env.advance(dt)

    # ------------------------------------------------------------------ public stepping
    def step(self, dt: float | None = None):
        dt = self.dt if dt is None else dt
        v_before = self.velocity
        if self.splitting == "strang":
            # Strang splitting: actuators dt/2, mechanics dt (seeing the mid-step actuator state), actuators dt/2.
            # Second order in dt overall, so the mechanical integrator's order is not capped at one (Experiment H).
            self._update_subsystems(dt / 2, self.t)
            self._advance(dt)
            self._update_subsystems(dt / 2, self.t + dt / 2)
            self._refresh_last()
        else:  # "lie": actuators first, then mechanics (first order; kept for comparison)
            self._update_subsystems(dt)
            self._advance(dt)
        self.t += dt
        a = self.acceleration
        self.jerk = (a - self._prev_a) / dt
        self._prev_a = a
        self.odometer += abs(self.velocity + v_before) * 0.5 * dt
        return self

    def run(self, duration: float, record: list | None = None, every: int = 1, controller=None):
        n = int(round(duration / self.dt))
        for k in range(n):
            if controller is not None:
                controller(self)
            self.step()
            if record is not None and k % every == 0:
                record.append(self.telemetry())
        return record

    # ------------------------------------------------------------------ telemetry
    def energy(self) -> dict:
        return {k: float(self._y[self._ne0 + j]) for j, k in enumerate(E_KEYS)}

    def telemetry(self) -> dict:
        fb = self.last
        front = self.alignment.at(self.position)
        v = self.velocity
        from ..lateral import unbalanced_lateral_acceleration
        e = self.energy()
        return {
            "t": self.t, "s": self.position, "v": v, "v_kmh": v * 3.6, "a": self.acceleration, "jerk": self.jerk,
            "throttle": self.controls.throttle, "train_brake": self.controls.train_brake,
            "emergency": self.controls.emergency, "dynamic_brake_cmd": self.controls.dynamic_brake,
            "traction_force": fb.traction, "traction_demand": fb.traction_demand, "adhesion_limit": fb.adhesion_limit,
            "dynamic_brake_force": fb.dynamic_brake, "friction_brake_force": fb.friction_brake,
            "mechanical_resistance": fb.mechanical, "aero_resistance": fb.aero, "curve_resistance": fb.curve,
            "gradient_force": fb.gravity, "wheel_slip": fb.wheel_slip, "wheel_slide": fb.wheel_slide,
            "engine_power": fb.engine_power, "fuel_rate": fb.fuel_rate,
            "fuel_used_kg": e["fuel_mass"], "fuel_used_l": e["fuel_mass"] / 0.835,
            "energy_traction_J": e["traction"], "energy_engine_J": e["engine"],
            "brake_cylinders": list(self.brakes.cylinder),
            "stationary": self.stationary, "grade": front.grade, "curvature": front.curvature,
            "lateral_acc": v * v * front.curvature,
            "unbalanced_lateral_acc": unbalanced_lateral_acceleration(v, front.curvature, front.cant),
            "speed_limit": front.speed_limit, "odometer": self.odometer,
            "coupler_forces": self.coupler_forces(),
            "motor_temp_k": max((u.state.motor_temp for _, u in self.units if u.thermal is not None), default=None),
            "derate": min((u.derate_factor() for _, u in self.units), default=1.0),
        }

    def coupler_forces(self) -> list[float]:
        return []

    def kinetic_energy(self) -> float:
        raise NotImplementedError

    def energy_balance_error(self, ke0: float, pe_c0: float = 0.0) -> float:
        """|ΔKE + ΔPE_coupler - net work| [J]."""
        e = self.energy()
        net = (e["traction"] + e["gravity"] + e["external"] - e["dynamic_brake"] - e["friction_brake"]
               - e["mechanical_resistance"] - e["aero_resistance"] - e["curve_resistance"] - e["coupler_dissipation"])
        return abs(self.kinetic_energy() + self.coupler_potential() - ke0 - pe_c0 - net)

    def coupler_potential(self) -> float:
        return 0.0

    # ------------------------------------------------------------------ serialisation
    def save_state(self) -> dict:
        return {
            "fidelity": self.fidelity, "t": self.t, "y": self._y.tolist(), "stationary": self.stationary,
            "controls": vars(self.controls).copy(), "prev_a": self._prev_a, "jerk": self.jerk,
            "odometer": self.odometer,
            "units": [vars(u.state).copy() for _, u in self.units],
            "brakes": self.brakes.state(), "env": self.env.state(),
        }

    def restore_state(self, st: dict):
        if st["fidelity"] != self.fidelity:
            raise ValueError("state fidelity mismatch")
        self.t = st["t"]; self._y = np.array(st["y"], dtype=float); self.stationary = st["stationary"]
        for k, v in st["controls"].items():
            setattr(self.controls, k, v)
        self._prev_a = st["prev_a"]; self.jerk = st["jerk"]; self.odometer = st["odometer"]
        for (_, u), us in zip(self.units, st["units"]):
            for k, v in us.items():
                setattr(u.state, k, v)
        self.brakes.restore(st["brakes"]); self.env.restore(st["env"])
        self._refresh_last()
        return self


class TrainL1(_TrainBase):
    """Level-1 operational model: single DOF, per-vehicle force evaluation."""

    fidelity = 1

    def _init_state(self, s0, v0):
        self._ne0 = 2
        self._y = np.zeros(2 + NE)
        self._y[0], self._y[1] = s0, v0
        self._acc = 0.0
        self._refresh_last()

    @property
    def position(self) -> float: return float(self._y[0])
    @property
    def velocity(self) -> float: return float(self._y[1])
    @property
    def acceleration(self) -> float: return self._acc

    def kinetic_energy(self) -> float:
        return 0.5 * float(self._meq.sum()) * self.velocity ** 2

    def _forces(self, s, v, direction):
        centres = s + self._centre
        return self._vehicle_forces(centres, np.full(self.consist.n, v), direction)

    def _deriv(self, direction):
        meq = float(self._meq.sum())

        def f(t, y):
            s, v = y[0], y[1]
            fb = self._forces(s, v, direction)
            a = (fb.active - direction * fb.resistive) / meq
            av = abs(v)
            d = np.zeros_like(y)
            d[0] = v; d[1] = a
            e = d[2:]
            e[0] = fb.traction * v
            e[1] = fb.dynamic_brake * av
            e[2] = fb.friction_brake * av
            e[3] = fb.mechanical * av
            e[4] = fb.aero * av
            e[5] = fb.curve * av
            e[6] = fb.gravity * v
            e[7] = fb.external * v
            e[8] = fb.engine_power
            e[9] = fb.fuel_rate
            e[10] = fb.db_to_hotel
            e[11] = fb.db_to_grids
            e[12] = fb.hotel
            return d
        return f

    def _static_step(self, dt) -> float:
        """Handle standstill for dt. Returns remaining time if the train breaks away."""
        s = self.position
        fb = self._forces(s, 0.0, 0)
        cap = fb.resistive + fb.holding
        if abs(fb.active) <= cap:
            self._y[1] = 0.0
            self._acc = 0.0
            self.last = fb
            # standstill energy: engine still supplies hotel loads
            self._y[2 + 8] += fb.engine_power * dt
            self._y[2 + 9] += fb.fuel_rate * dt
            self._y[2 + 12] += fb.hotel * dt
            return 0.0
        self.stationary = False
        return dt

    def _advance(self, dt):
        remaining = dt
        guard = 0
        while remaining > 1e-12 and guard < 4:
            guard += 1
            if self.stationary:
                remaining = self._static_step(remaining)
                if remaining <= 0:
                    return
                # break-away: motion direction from net active force
                fb = self._forces(self.position, 0.0, 0)
                direction = 1 if fb.active > 0 else -1
            else:
                direction = 1 if self.velocity > 0 else -1 if self.velocity < 0 else 0
                if direction == 0:
                    self.stationary = True
                    continue
            f = self._deriv(direction)
            if self.integrator_name == "semi_implicit_euler":
                y1 = self.integrator(f, self.t, self._y, remaining, 1)
            else:
                y1 = self.integrator(f, self.t, self._y, remaining)
            if y1[1] * direction < 0:  # velocity reversal => stop at zero crossing
                v0 = self._y[1]
                frac = v0 / (v0 - y1[1]) if v0 != y1[1] else 1.0
                frac = min(max(frac, 0.0), 1.0)
                h = remaining * frac
                if h > 1e-9:
                    y1 = self.integrator(f, self.t, self._y, h, 1) if self.integrator_name == "semi_implicit_euler" \
                        else self.integrator(f, self.t, self._y, h)
                else:
                    y1 = self._y.copy()
                y1[1] = 0.0
                self._y = y1
                self.stationary = True
                remaining -= h
                continue
            self._y = y1
            remaining = 0.0
        self._refresh_last()

    def _refresh_last(self):
        v = self.velocity
        direction = 1 if v > 0 else -1 if v < 0 else 0
        fb = self._forces(self.position, v, direction)
        self.last = fb
        if self.stationary and direction == 0:
            cap = fb.resistive + fb.holding
            self._acc = 0.0 if abs(fb.active) <= cap else (fb.active - math.copysign(cap, fb.active)) / float(self._meq.sum())
        else:
            self._acc = (fb.active - direction * fb.resistive) / float(self._meq.sum())


class TrainL2(_TrainBase):
    """Level-2 model: one DOF per vehicle with nonlinear couplers.

    Near standstill the per-vehicle resistive forces use a regularised Coulomb law
    (saturation speed ``v_reg``); a whole-train static check then freezes the train
    exactly when the resistive capacity can hold it.
    """

    fidelity = 2
    v_reg = 0.01      # m/s
    v_freeze = 0.005  # m/s

    def __init__(self, *a, integrator: str = "semi_implicit_euler", dt: float = 0.005, **kw):
        super().__init__(*a, integrator=integrator, dt=dt, **kw)
        self._couplers = self.consist.couplers()
        self._spacing = np.array([(self._len[i] + self._len[i + 1]) / 2 for i in range(self.consist.n - 1)])

    def _init_state(self, s0, v0):
        n = self.consist.n
        self._n = n
        self._ne0 = 2 * n
        self._y = np.zeros(2 * n + NE)
        self._y[:n] = s0 + self._centre
        self._y[n:2 * n] = v0
        self._acc_vec = np.zeros(n)
        self._cf = np.zeros(max(n - 1, 0))
        self._couplers = self.consist.couplers()
        self._spacing = np.array([(self._len[i] + self._len[i + 1]) / 2 for i in range(n - 1)])
        self._refresh_last()

    @property
    def position(self) -> float:
        return float(self._y[0] + self._len[0] / 2)

    @property
    def velocity(self) -> float:
        n = self._n
        return float(np.dot(self._meq, self._y[n:2 * n]) / self._meq.sum())

    @property
    def acceleration(self) -> float:
        return float(np.dot(self._meq, self._acc_vec) / self._meq.sum())

    def vehicle_positions(self) -> np.ndarray:
        return self._y[:self._n].copy()

    def vehicle_velocities(self) -> np.ndarray:
        return self._y[self._n:2 * self._n].copy()

    def coupler_forces(self) -> list[float]:
        return [float(x) for x in self._cf]

    def coupler_potential(self) -> float:
        n = self._n
        x = self._y[:n]
        return float(sum(c.potential_energy((x[i] - x[i + 1]) - self._spacing[i]) for i, c in enumerate(self._couplers)))

    def kinetic_energy(self) -> float:
        n = self._n
        return float(0.5 * np.dot(self._meq, self._y[n:2 * n] ** 2))

    def _coupler(self, x, v):
        n = self._n
        cf = np.zeros(n - 1)
        diss = 0.0
        for i, c in enumerate(self._couplers):
            e = (x[i] - x[i + 1]) - self._spacing[i]
            de = v[i] - v[i + 1]
            fcp = c.force(e, de)
            cf[i] = fcp
            # spring-only part to estimate damping dissipation
            fs = c.force(e, 0.0)
            diss += (fcp - fs) * de
        return cf, diss

    def _deriv(self):
        n = self._n
        meq = self._meq

        def f(t, y):
            x, v = y[:n], y[n:2 * n]
            vm = float(np.dot(meq, v) / meq.sum())
            direction = 1 if vm > 0 else -1 if vm < 0 else (self.controls.reverser or 1)
            fb = self._vehicle_forces(x, v, direction)
            sat = np.clip(v / self.v_reg, -1.0, 1.0)
            res = fb.per_vehicle_resistive * sat
            cf, diss = self._coupler(x, v)
            fc = np.zeros(n)
            fc[:-1] -= cf   # tension pulls leading vehicle back
            fc[1:] += cf    # and trailing vehicle forward
            a = (fb.per_vehicle_active - res + fc) / meq
            d = np.zeros_like(y)
            d[:n] = v
            d[n:2 * n] = a
            e = d[2 * n:]
            # work by each force family (signed power sums)
            powered = [i for i, _ in self.units]
            pv = fb.per_vehicle_resistive
            e[0] = fb.traction * (float(np.mean(v[powered])) if powered else 0.0)
            # resistive dissipation: distribute by family proportionally per vehicle
            tot_res = float(np.dot(res, v))
            fam = np.array([fb.dynamic_brake, fb.friction_brake, fb.mechanical, fb.aero, fb.curve])
            s_fam = fam.sum()
            if s_fam > 0:
                e[1:6] = fam / s_fam * tot_res
            mg = -self._mass * G * np.sin(np.arctan(np.array([self.alignment.grade(float(xx)) for xx in x])))
            e[6] = float(np.dot(mg, v))
            e[7] = fb.external * v[0]
            e[8] = fb.engine_power; e[9] = fb.fuel_rate; e[10] = fb.db_to_hotel; e[11] = fb.db_to_grids
            e[12] = fb.hotel; e[13] = diss
            self._scratch = (a, cf, fb)
            return d
        return f

    def _static_holds(self) -> tuple[bool, ForceBreakdown]:
        n = self._n
        fb = self._vehicle_forces(self._y[:n], np.zeros(n), 0)
        return abs(fb.active) <= fb.resistive + fb.holding, fb

    def _advance(self, dt):
        n = self._n
        if self.stationary:
            holds, fb = self._static_holds()
            if holds:
                self._y[n:2 * n] = 0.0
                self._acc_vec[:] = 0.0
                self.last = fb
                self._y[2 * n + 8] += fb.engine_power * dt
                self._y[2 * n + 9] += fb.fuel_rate * dt
                self._y[2 * n + 12] += fb.hotel * dt
                return
            self.stationary = False
        f = self._deriv()
        if self.integrator_name == "semi_implicit_euler":
            self._y = self.integrator(f, self.t, self._y, dt, n)
        else:
            self._y = self.integrator(f, self.t, self._y, dt)
        v = self._y[n:2 * n]
        if np.max(np.abs(v)) < self.v_freeze:
            holds, _ = self._static_holds()
            if holds:
                self._y[n:2 * n] = 0.0
                self.stationary = True
        self._refresh_last()

    def _refresh_last(self):
        f = self._deriv()
        f(self.t, self._y)
        a, cf, fb = self._scratch
        self._acc_vec = a if not self.stationary else np.zeros(self._n)
        self._cf = cf
        self.last = fb
