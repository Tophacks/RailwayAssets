# Physics specification — RailwayAssets v0.1

Standalone, deterministic longitudinal train dynamics (`railwayassets.physics`). SI units throughout.
Status of every model below: **MATHEMATICALLY VERIFIED** where an analytic test exists (see VALIDATION.md);
**not EMPIRICALLY VALIDATED** — no comparison against measured train runs has been made.

## 1. Fidelity levels
| level | class | state | use |
|---|---|---|---|
| L1 | `TrainL1` | train position *s*, speed *v* (+ energy accumulators) | timetable/operations, energy, braking curves |
| L2 | `TrainL2` | per-vehicle *xᵢ*, *vᵢ*; nonlinear couplers | coupler forces, slack action, brake propagation effects |
| L3 | — | NOT STARTED (research: 3-D multibody, wheel–rail contact) | |

L1 evaluates every force **per vehicle** at its own chainage (gradient, curvature) and sums them, so long
trains on changing gradients are handled correctly without the point-mass error.

## 2. Equation of motion (L1)
m_eq · dv/dt = Σ F_active − sign(v) · Σ F_resistive, with m_eq = Σ mᵢ(1 + rotary allowanceᵢ).

* F_active = traction (signed by reverser) + gravity (−m g sin atan(grade)) + external.
* F_resistive (magnitudes) = Davis mechanical + aerodynamic + curve + friction brake + dynamic brake.
* **Standstill** is handled exactly: the train stays at rest while |ΣF_active| ≤ ΣF_resistive (static
  friction-like capacity incl. holding brake); speed zero-crossings are located within a step, so
  braking never produces reversal.

## 3. Running resistance
Modified Davis per vehicle: R = A + B|v| + C·v_air|v_air|·ρ/ρ_ref. A and B from the modified Davis
(Hay 1982) style coefficients in each specification; C is **position dependent** (`c_lead` for the
leading vehicle, `c_trailing` otherwise) to avoid counting nose drag once per car. ρ from pressure and
temperature (ideal gas), ρ_ref = ISA sea level. Head-wind component from environment wind.

## 4. Gradient and curvature
Gravity uses the exact sin(atan(grade)). Curve resistance per vehicle at its own centre curvature: Röckl (default), AREMA 0.8 lb/ton/degree,
or `none`; `curve_scale` multiplies it for uncertainty bounds. Cant, cant deficiency, speed from cant and articulation closed forms:
`physics/lateral/curving.py` (docs/PHYSICS.md §1). No cant or deficiency limit is encoded (BLOCKED, no source).

## 5. Traction (diesel-electric)
F_demand = p · min(TE_max, η·P_wheel,max / max(|v|, 0.1 m/s)), P_wheel,max = (P_rated − P_aux − P_HEP)·η,
with p the throttle passed through a first-order engine response (τ_engine). F = min(F_demand, μ(v)·N_driven·cos θ).
Traction is cut above `max_operating_speed`. Engine power and fuel: Willans line ṁ = ṁ_idle + bsfc·P_engine;
dynamic-brake energy first supplies hotel loads, surplus to grids.

## 6. Adhesion
μ(v) = (0.161 + 7.5/(v_kmh + 44)) (Curtius–Kniffler) × condition factor × utilisation (0.95, estimated).
Condition factors (estimates inside literature ranges): dry 1.0, wet 0.65, snow 0.5, ice 0.35, leaves 0.3,
contaminated 0.45, sanded wet 0.85. Optional seeded Ornstein–Uhlenbeck variability (default off).
Friction brake force above the adhesion limit is capped (ideal wheel-slide protection).

## 7. Braking
Pneumatic: command propagates along the train at `propagation_speed` after `initial_delay`; each cylinder
follows a first-order response (apply/release time constants). Force = cylinder × emergency rate × vehicle
mass (load-compensated). Service = `service_brake_rate / emergency_brake_rate` of emergency. Dynamic brake:
min(F_max, P_max/v) with linear fade below `fade_speed`; blended with friction braking on the locomotive
within the adhesion limit. Analytic braking-curve utilities in `physics.braking.curves`.
Optional L2 brake-pipe pressure model (`TrainL2(..., brake_model="pipe")`, `physics/braking/brake_pipe.py`): lumped pipe line,
triple valve, reservoir and cylinder; see docs/PHYSICS.md §3.1. Wheel slip/slide dynamics (`physics/adhesion/creep.py`) and the
optional traction-motor thermal derating (`TrainL1(..., motor_thermal=...)`) are documented in §3.2-3.3; both are off by default.

## 8. Couplers (L2)
Series draft-gear springs with slack: zero force within ±slack/2, linear stiffness k beyond, damping c
(only when engaged, never sign-flipping the force), stiff "solid" stop beyond draft-gear travel.
L2 uses regularised Coulomb resistance near zero speed (v_reg 0.01 m/s) and a whole-train freeze test.

## 9. Energy accounting
Accumulated inside the ODE state: traction, dynamic brake, friction brake, mechanical/aero/curve
resistance, gravity, external, engine shaft, fuel mass, DB→hotel, DB→grids, hotel, coupler dissipation.
Closure |ΔKE + ΔPE_coupler − ΣW| is tested (VALIDATION.md).

## 10. Numerics
Integrators: explicit Euler, Heun, RK4, semi-implicit (symplectic) Euler; SciPy `solve_ivp` reference.
Subsystems (engine lag, brake cylinders, environment) are advanced once per step *before* the
mechanical integration (Lie splitting) — this limits L1 trajectory accuracy to **first order in dt**
regardless of integrator (Experiment H). Recommended: L1 dt = 0.1 s (operations), ≤ 0.05 s for brake
timing; L2 dt = 0.005 s (stable and converged coupler peaks down to 0.02 s for the standard set).

## 11. API
`railwayassets.physics.api.Simulation(consist, track, environment, fidelity, dt, integrator, s0, v0)`;
commands `set_throttle/set_reverser/set_brake/emergency/set_dynamic_brake/set_parking_brake`; `step()`,
`advance(duration, controller)`; queries `state()`, `vehicle_states()`, `coupler_forces()`, `energy()`;
`save_state()/restore_state()` (bit-exact replay) and `export_telemetry(path)` (CSV/JSON). API_VERSION 0.1.0.

## 12. Browser port
`viewer/js/physics_l1.js` re-implements L1 for a constant gradient, optional horizontal curvature (per-vehicle curve
resistance, Röckl/AREMA/none, scale), no wind, no variability, simple brake model, no motor thermal model. It is cross-checked against
Python to 1e-6 m/s on straight and curved track (`tests/viewer/test_js_crosscheck.py`).

## 13. Known limitations
No lateral/vertical dynamics (only kinematic lateral-acceleration indicators); wheel slip/slide, brake-pipe pressure and
motor thermal models exist as optional or stand-alone components with ESTIMATED / scenario parameters and are not coupled to the
browser port; the default L1/L2 brake model is still delay + first order and the default adhesion model an algebraic cap;
fuel/efficiency parameters partly ESTIMATED; no calibration against measured runs (plan in docs/PHYSICS.md §5).
