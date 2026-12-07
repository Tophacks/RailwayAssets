# Physics — advanced models, experiments and calibration plan

Branch `claude/physics-advanced`. Read with `PHYSICS_SPECIFICATION.md` (core equations, levels, API). Everything below is
**model output with documented and ESTIMATED parameters**. Nothing here is EMPIRICALLY VALIDATED: no measured or published run data
has been compared. "Verified" means reproduces a closed form or limit case in `tests/physics`.

## 1. Curving and ride (Experiment E)
* Conventions: cant `c` (m) is outer-rail height over the rail-centre distance `e` = 1.5 m; cant deficiency `d = e v² k / g − c`
  (small-angle, EN 13803 style). `physics/lateral/curving.py`: exact balance speed `sqrt(g R tan φ)`, speed for a given
  deficiency `sqrt(g R (c + d)/e)`, required cant, quasi-static lateral acceleration, `cant_speed_limits(alignment, deficiency)`
  (a conservative piecewise speed-limit profile from the alignment's cant, usable with `AlignmentBuilder.speed_limit`).
* **No cant or cant-deficiency limit is encoded.** Limits belong to the regulator / line owner and are BLOCKED until sourced
  (the regulatory text could not be fetched from this environment, and nothing was quoted from memory). Experiments sweep
  deficiency 50–150 mm as a labelled scenario parameter.
* Articulation: `geometry.kinematics.vehicle_pose` puts pivots at ±tc/2 *in chainage*; on a circular arc the bogie yaw relative
  to the body chord is exactly `tc/(2R)` and the body mid-point offset is `R(1 − cos(tc/2R))` (tests compare to the pose function to 1e-6).
* Curve resistance (per vehicle at its own centre curvature): Röckl and AREMA, `curve_scale` multiplier for bounds, `"none"` to switch
  it off. The empirical formulae scatter by about ±50 %; the experiment reports both models and a ±50 % envelope.
* Not modelled: centre-of-gravity height, roll stiffness, tilt, wheel-rail contact forces, derailment/overturning, comfort indices
  (all UNKNOWN for the Venture/SCV-42 in the specifications). `lateral` quantities are kinematic indicators.
* Result summary: `experiments/results/experiment_E.md`. At R 600 m / 100 mm cant a 100 mm deficiency scenario gives 100.8 km/h.
  Curve resistance of the standard set is 4.4 kN at 600 m and 11.5 kN at 190 m (Röckl); over a 180° turn it is about 3 % of wheel energy.

## 2. Fleet energy and fuel (Experiment G)
Three PARAMETRIC duty cycles (8 / 30 / 90 km legs with 100 / 130 / 160 km/h caps and 120 / 180 / 300 s dwells) on the standard set;
**not timetables**, no operator service is represented. Outputs: fuel per leg, per 100 train-km, per tonne-km, wheel energy, dynamic-brake
energy reused for head-end power, the share of fuel burned stopped. Uncertainty: each ESTIMATED / literature-derived input is moved alone
to the bounds recorded in the vehicle specification (one-at-a-time table) and all together by a seeded Monte Carlo (24 draws, uniform,
independent) — a spread, not a confidence interval, because the ranges are themselves estimates. Head-end power per car, brake-specific
fuel consumption and the aerodynamic Davis terms dominate. The Willans fuel line is ESTIMATED (the engine map is unpublished) so
absolute litres are indicative only.

## 3. New component models (each with a closed-form / limit-case test and an experiment)
### 3.1 Brake-pipe pressure (L2 option, `brake_model="pipe"`)
`physics/braking/brake_pipe.py`. Linearised lumped transmission line (inertance, friction, volume per vehicle) driven by a head-end valve,
with triple valve, auxiliary reservoir and brake cylinder per vehicle, graduated service lap, release/recharge and quick-action emergency.
Same interface as the simple model so `TrainL2(..., brake_model="pipe")` swaps it in; L1 and the browser port keep the simple model.
Tests (`tests/physics/test_brake_pipe.py`): emergency equalisation `p0 Va/(Va+Vc)`; graduated service `p_bc = (Va/Vc)(p0 − p_ar)` and
cylinder fraction = commanded fraction; air content conserved when all valves are closed; wave speed = design `c` in the low-damping
limit (244 vs 250 m/s); release and recharge; state round trip; L2 stopping distance within 15 % of the simple model.
Experiment M1: the pipe model's service application is slower and its head-to-rear delay grows much faster with train length than the
simple model (a consequence of the fixed ESTIMATED head-end conductance — the long-train rows are an artefact, not predictions); its
emergency application is faster. Emergency stops are insensitive to the pipe parameters; service stops are sensitive to the head-end
conductance (−3 % to +6 % for a factor of 2 either way). All pipe and valve parameters are generic ESTIMATES, not VIA Rail, Siemens or AAR data.

### 3.2 Wheel slip and slide (`physics/adhesion/creep.py`)
Single wheelset: rational creep law (peak at critical creep ξc = 2 %, ESTIMATED), wheel rotation and vehicle translation, optional
ramp-limited slip/slide protection (scenario tuning). Tests (`tests/physics/test_creep.py`): law shape and slope; steady creep
`ξc(1 − √(1 − φ²))/φ` reached for sub-peak torque; runaway above the peak; locked-wheel deceleration `μ N 2ξc/(1 + ξc²)/m` (3 %);
constant-deceleration stop including the wheel's rotational inertia (1 %); protection shortens stops on low adhesion.
Experiment M2: with protection an axle realises 0.89–0.93 of the adhesion peak when the demand is at or above 0.95 of it (the L1/L2 models use an
ESTIMATED utilisation of 0.95, so this supports the order of magnitude only). Wheelset inertia is UNKNOWN in the specification (swept).
This module does not feed back into L1/L2 (they keep the algebraic adhesion cap).

### 3.3 Traction-motor thermal limit (optional, `TrainL1(..., motor_thermal=ThermalParams(...))`)
`physics/traction/thermal.py`: one-node winding temperature, copper loss ∝ force² (optional temperature coefficient), iron loss and
speed-dependent cooling, linear derating between 160 and 190 °C. Exact exponential time stepping. The SCV-42 continuous tractive effort is
UNKNOWN, so `continuous_fraction` is a scenario parameter. Tests (`tests/physics/test_thermal.py`): the continuous rating reaches the
derating start temperature; step is independent of dt and equals the closed form; time constant `C/h`; stalled vs ventilated; derate
curve; copper-feedback runaway limit; closed-loop equilibrium `d(T)F_dem = F_cont √((T − T_amb)/(T_start − T_amb))`; default has no effect.
Experiment M3: with continuous rating 35 % of maximum the standard set derates after about 30 min on a 3 % grade; ratings of 50 % and
above never derate within 40 min. Mechanism and sensitivity only.

## 4. Browser L1 port with curved track
`viewer/js/physics_l1.js` now takes an optional `curvature(s)` function and `curveModel` / `curveScale`, and evaluates curve resistance per
vehicle at its own centre exactly as Python. `viewer/tools/run_scenario.mjs` loads `viewer/data/tracks.json` (`"track"` key in the scenario).
`tests/viewer/test_js_crosscheck.py` adds four scenarios on the ovals (R 190 m and 600 m; Röckl, AREMA, scaled, none): speed 1e-6 m/s,
position 1e-5 m, fuel 1e-7 rel, per-step curve force 1e-9 rel. The tests assert that the scenarios really are in curves.

## 5. Calibration plan (plan only — nothing here has been run on measured data)
**Principle.** A parameter changes status from ESTIMATED / literature-derived to `experimentally_calibrated` only with a named dataset
(source, date, conditions, vehicle), the fitting method, the fitted value with an uncertainty, and a hold-out check. Model-level status
becomes EMPIRICALLY VALIDATED only for the scenarios a hold-out dataset covers. Until data exist, VALIDATION.md keeps "nothing empirically
validated". Datasets must be openly licensed or supplied by the founder / an operator; they are linked, not committed, unless
the licence permits and the founder agrees. No proprietary game data, no logos.

**Data needed (none is in the repository).** For the same vehicle set: (1) event-recorder or test-run logs: time, chainage, speed, throttle
notch, brake commands, brake-pipe / cylinder pressures if available, 1 Hz or faster; (2) fuel use (metered) per run, engine hours at idle;
(3) published or measured stopping distances with conditions; (4) coast-downs on level tangent track; (5) track data (grade, curvature,
cant, speed limits) for the run; (6) vehicle mass at the time (payload). Timetables give run times only and are not a substitute for 1–5.

**Order of work, by influence found in Experiments G, B, E (largest first)**
| step | parameters | data | method | acceptance (PROPOSED — to be agreed with the founder) |
|---|---|---|---|---|
| 1 | Davis A, B, C(lead), C(trailing) | level coast-downs at 2–3 speeds, wind recorded | least squares on `m_eq dv/dt = −R(v)` with grade and wind correction; closed-form check on a synthetic run first | residual speed RMS < 0.3 m/s; parameters inside the spec bounds or the bound is revised |
| 2 | engine efficiency chain: `η_trans`, aux, head-end power per car | full-throttle acceleration, notch logs | fit wheel power from `m_eq a + R v` against notch | acceleration speed-time RMS < 2 km/h |
| 3 | fuel: `bsfc`, idle rate | metered fuel per run + idle periods | two-parameter linear fit of fuel vs engine energy and time | fuel per run within the Monte Carlo 5–95 % band, then narrow it |
| 4 | brake rates, propagation delay, apply/release constants, (pipe model: head conductance, valve gains) | service and emergency stops, pressure traces | fit delay then rate; for the pipe model fit pressure traces first | stop distance within 5 % at three speeds |
| 5 | adhesion factors and utilisation | traction/braking in low-adhesion conditions (logged slips) | compare wheel-speed excess with the creep model | order-of-magnitude agreement only; wide bounds retained |
| 6 | curve resistance, cant deficiency practice | runs through curves of known radius, lateral accelerometer if available | compare extra force and lateral acceleration with the envelope | inside the ±50 % envelope, then narrow |
| 7 | motor thermal | winding temperature or current logs, continuous rating from the manufacturer | fit `continuous_fraction` and time constant | until manufacturer data exist the thermal model stays a scenario tool |
Each fit is run twice: on a training subset and on held-out runs; uncertainty is propagated with the Experiment G machinery
(sensitivity table + seeded Monte Carlo) so the reported spread shrinks as parameters are calibrated. Results are recorded in
`experiments/results/calibration_<dataset>.md` and in the specification's `status`/`sources`/`uncertainty` fields (spec files belong to
another session: request their update through the founder), and VALIDATION.md gets a row per dataset.

**Risks.** Operator data may be confidential; single-vehicle-set data cannot validate other fleets; the creep and thermal models need
quantities (wheelset inertia, motor ratings, brake valve data) that only the manufacturer holds.

## Requests to other sessions
* Specifications (`specifications/vehicles/*.json`): when calibration data exist, add the datasets as sources and set the status of the
  fitted parameters; add wheelset inertia, motor ratings and continuous tractive effort if the manufacturer supplies them (all UNKNOWN now).
* `viewer/data/tracks.json` and `scripts/export_tracks.py` carry horizontal geometry only (no cant, grade or speed limits); a viewer that
  wants cant-derived limits needs those exported (not in this session's scope).

## Founder decisions needed
1. Which regulatory or operator cant / cant-deficiency limits apply (and a source), so Experiment E can report compliance rather than a sweep.
2. Whether the pipe model should become the default for L2 (its service application is slower than the simple model's until the head-end
   parameters are fitted), or stay optional.
3. Which datasets can be obtained for the calibration plan, and the acceptance thresholds above.
4. Whether duty-cycle parameters (station spacing, speed cap, dwell) for a particular service should be supplied for Experiment G.
