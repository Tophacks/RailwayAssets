# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Brake-pipe pressure model (Level 2): lumped transmission line + triple-valve / auxiliary reservoir / brake cylinder.

Replaces the fixed ``delay = t0 + d/c`` of :class:`PneumaticBrakeSystem` by states that produce a delay, a finite
wave speed, attenuation and graduated force from the physics of the pipe. Same interface as PneumaticBrakeSystem
(``command``, ``update``, ``forces``, ``cylinder``, ``state``, ``restore``, ``vehicles``, ``distances``), so
``TrainL2(..., brake_model="pipe")`` can use it.

Model (all linearised about the charged pressure ``p0``; documented in docs/PHYSICS.md section 5):

* Brake pipe: one node per vehicle (pressure p_i [Pa], volume V_bp) joined by segments with inertance L and friction R
  (electrical analogue, "telegraph line"):
      C dp_i/dt = q_{i-1} - q_i - q_valve_i - q_vent_i
      L dq_i/dt = p_i - p_{i+1} - R q_i
  with C = V_bp / kappa, kappa = isothermal bulk modulus (= p0 absolute). L is set from the wave speed:
  c = dx / sqrt(L C). Friction R = 2 zeta sqrt(L/C) (damping ratio zeta of one segment).
* Head end: the driver's brake valve exchanges air with node 0 through a conductance toward a target BP pressure.
  Service: target = p0 - (Vc/Va) * f * p_bc_em for the requested brake fraction f (closed-form equalisation, below).
  Emergency: head vent fully open; every vehicle's quick-action valve vents its own node if dp/dt < -qa_rate.
* Triple valve, per vehicle: auxiliary reservoir (pressure p_ar, volume Va) feeds the brake cylinder (p_bc, Vc) while
  p_ar > p_bp (application) until p_ar = p_bp or p_ar = p_bc (equalisation); the cylinder exhausts to atmosphere when
  p_bp > p_ar (release) and the reservoir recharges from the brake pipe through a feed groove (slow).
* Cylinder fraction c_i = p_bc / p_bc_em in [0, 1] is the same quantity as the simple model's cylinder state; brake
  force = c_i * emergency force of the vehicle.

Closed forms used as limit cases in tests: air content conservation (valve closed, no leakage), full equalisation
p_eq = p0 Va / (Va + Vc), graduated service p_bc = (Va/Vc)(p0 - p_bp), wave speed c, linear (Kalker-free) recharge.

All numerical values in ``BrakePipeParams`` are ESTIMATED generic values (typical order of magnitude for a 90 psi
passenger air brake); NONE is taken from a Siemens, VIA Rail or AAR document. The model is unvalidated (see VALIDATION.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

KPA = 1e3


@dataclass
class BrakePipeParams:
    p0: float = 620.0 * KPA          # charged brake pipe / reservoir gauge pressure [Pa]   (ESTIMATED, ~90 psi)
    v_bp: float = 0.015              # brake-pipe volume per vehicle incl. hoses [m^3]       (ESTIMATED)
    v_ar: float = 0.100              # auxiliary reservoir volume [m^3]                     (ESTIMATED)
    v_bc: float = 0.030              # brake cylinder volume at working stroke [m^3]        (ESTIMATED)
    zeta: float = 0.35               # damping ratio of one pipe segment                     (ESTIMATED)
    # conductances are volumetric-equivalent flow per pressure difference [m^3/s/Pa]; a vessel of volume V with
    # conductance g has first-order time constant tau = V / (kappa g)  (kappa ~ 7.2e5 Pa)
    head_conductance: float = 6.0e-8  # head-end service reduction (BP pipe, tau ~ 2.4 s for 7 vehicles)   (ESTIMATED)
    head_recharge: float = 4.0e-8     # head-end recharge                                               (ESTIMATED)
    emergency_vent: float = 1.5e-7    # emergency vent, at the head and by quick action at each vehicle  (ESTIMATED)
    qa_threshold: float = 40.0 * KPA  # quick action opens when a vehicle's BP falls this far below its reservoir (ESTIMATED)
    valve_gain: float = 4.0e-8        # triple-valve application conductance AR->BC (tau ~ 1 s)         (ESTIMATED)
    release_gain: float = 7.0e-9      # BC exhaust conductance on release (tau ~ 6 s)                   (ESTIMATED)
    feed_gain: float = 2.5e-9         # AR recharge feed-groove conductance BP->AR (tau ~ 1 min)        (ESTIMATED)
    deadband: float = 6.0 * KPA       # lap offset p_ar - p_bp at which application stops              (ESTIMATED)

    @property
    def kappa(self) -> float:
        """Isothermal bulk modulus used to linearise: absolute pressure of the charged system [Pa]."""
        return self.p0 + 101325.0

    @property
    def p_bc_emergency(self) -> float:
        """Brake-cylinder pressure after full equalisation (emergency) [Pa]: p0 Va / (Va + Vc)."""
        return self.p0 * self.v_ar / (self.v_ar + self.v_bc)

    def p_bp_for_fraction(self, f: float) -> float:
        """Brake-pipe pressure that laps the valve at a steady cylinder pressure f * p_bc_emergency.

        Mass balance AR -> BC (isothermal, linearised): Vc p_bc = Va (p0 - p_ar) and the valve laps at
        p_ar = p_bp + deadband, so p_bp = p0 - deadband - (Vc/Va) f p_bc_em for f > 0 (and p0 for f = 0)."""
        f = max(0.0, min(1.0, f))
        if f == 0.0:
            return self.p0
        return self.p0 - self.deadband - (self.v_bc / self.v_ar) * f * self.p_bc_emergency


@dataclass
class BrakePipeSystem:
    vehicles: list                   # BrakeVehicleParams (force scaling only)
    distances: list[float]           # m from controlling cab (kept for interface compatibility)
    propagation_speed: float         # m/s: pipe wave speed c
    initial_delay: float             # s: kept for interface compatibility (not used: delay emerges from the pipe)
    spacing: list[float] | None = None   # segment lengths between consecutive vehicles [m] (default 25.0)
    params: BrakePipeParams = field(default_factory=BrakePipeParams)
    head_index: int = 0
    dt_max: float | None = None
    cylinder: list[float] = field(default_factory=list)

    def __post_init__(self):
        n = len(self.vehicles)
        p = self.params
        self.n = n
        self.spacing = list(self.spacing) if self.spacing is not None else [25.0] * max(n - 1, 0)
        self.p_bp = np.full(n, p.p0)
        self.q = np.zeros(max(n - 1, 0))
        self.p_ar = np.full(n, p.p0)
        self.p_bc = np.zeros(n)
        self.target_fraction = 0.0
        self.emergency = False
        self._C = p.v_bp / p.kappa
        self._Lseg = np.array([(dx / self.propagation_speed) ** 2 / self._C for dx in self.spacing])
        self._Rseg = 2.0 * p.zeta * np.sqrt(self._Lseg / self._C)
        # explicit staggered scheme is stable for dt <= 2/omega_max (~ 2 sqrt(LC) per segment); use a safe fraction
        dt_cfl = min([math.sqrt(L * self._C) for L in self._Lseg] or [1.0])
        self._dt_int = self.dt_max or 0.5 * dt_cfl
        self._t_cmd = -1e9
        self.cylinder = [0.0] * n

    # ---- interface (as PneumaticBrakeSystem) ------------------------------------------------------------------
    def command(self, t: float, target: float) -> None:
        """Latch the driver's command: ``target`` in [0,1] = fraction of EMERGENCY force; 1.0 = emergency application."""
        target = max(0.0, min(1.0, target))
        self.emergency = target >= 1.0
        self.target_fraction = target

    def update(self, t: float, dt: float) -> None:
        n_sub = max(1, int(math.ceil(dt / self._dt_int)))
        h = dt / n_sub
        for _ in range(n_sub):
            self._substep(h)
        em = self.params.p_bc_emergency
        self.cylinder = [float(x) for x in np.clip(self.p_bc / em, 0.0, 1.0)]

    def forces(self) -> list[float]:
        return [c * vp.emergency_force for c, vp in zip(self.cylinder, self.vehicles)]

    def state(self) -> dict:
        return {"cylinder": list(self.cylinder), "p_bp": self.p_bp.tolist(), "q": self.q.tolist(), "p_ar": self.p_ar.tolist(),
                "p_bc": self.p_bc.tolist(), "target": self.target_fraction, "emergency": self.emergency}

    def restore(self, st: dict) -> None:
        self.p_bp = np.array(st["p_bp"]); self.q = np.array(st["q"]); self.p_ar = np.array(st["p_ar"])
        self.p_bc = np.array(st["p_bc"]); self.target_fraction = st["target"]; self.emergency = st["emergency"]
        self.cylinder = list(st["cylinder"])

    # ---- model -----------------------------------------------------------------------------------------------
    def air_content(self) -> float:
        """Sum of (volume/kappa) x pressure over all vessels [m^3]: conserved when all valves are closed."""
        p = self.params
        k = p.kappa
        return float(np.sum(p.v_bp / k * self.p_bp) + np.sum(p.v_ar / k * self.p_ar) + np.sum(p.v_bc / k * self.p_bc))

    def _substep(self, h: float) -> None:
        p = self.params
        n, C, k = self.n, self._C, p.kappa
        pbp, ar, bc = self.p_bp, self.p_ar, self.p_bc
        # --- head-end valve flow into node 0 (positive = into the pipe)
        if self.emergency:
            q_head = -p.emergency_vent * (pbp[self.head_index])
        else:
            tgt = p.p_bp_for_fraction(self.target_fraction)
            err = pbp[self.head_index] - tgt
            q_head = -p.head_conductance * err if err > 0 else -p.head_recharge * err
        # --- local quick action and triple valve exchange (flows out of / into the pipe node)
        q_vent = np.zeros(n)
        if self.emergency:
            trig = (ar - pbp) > p.qa_threshold
            q_vent[trig] = p.emergency_vent * pbp[trig]
        dp = ar - pbp
        # application: BC fills from AR while dp exceeds the lap offset and the reservoir is above the cylinder
        drive = np.minimum(dp - p.deadband, ar - bc)
        q_ar_bc = p.valve_gain * np.maximum(drive, 0.0)
        # release: BC exhausts when the pipe has been recharged above the lap point (hysteresis half a deadband)
        releasing = dp < 0.5 * p.deadband
        q_bc_out = np.where(releasing, p.release_gain * bc, 0.0)
        # reservoir recharge from the pipe through the feed groove whenever the pipe is above the reservoir
        q_feed = p.feed_gain * np.maximum(pbp - ar, 0.0)
        # --- update (staggered leapfrog: flows first, then pressures)
        if n > 1:
            damp = np.exp(-self._Rseg / self._Lseg * h)
            drive = (pbp[:-1] - pbp[1:]) / self._Lseg
            self.q = self.q * damp + drive * h * (1 + damp) / 2.0
        qin = np.zeros(n)
        qout = np.zeros(n)
        if n > 1:
            qin[1:] = self.q
            qout[:-1] = self.q
        qin[self.head_index] += q_head
        net = qin - qout - q_vent - q_feed
        self.p_bp = pbp + h * net / C
        self.p_ar = ar + h * k / p.v_ar * (q_feed - q_ar_bc)
        self.p_bc = np.maximum(bc + h * k / p.v_bc * (q_ar_bc - q_bc_out), 0.0)
        self.p_bp = np.maximum(self.p_bp, 0.0)
        self.p_ar = np.maximum(self.p_ar, 0.0)
