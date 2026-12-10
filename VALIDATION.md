# Validation record — RailwayAssets v0.1

Terms: **MATHEMATICALLY VERIFIED** = reproduces an analytic/reference solution in an automated test.
**EMPIRICALLY VALIDATED** = agrees with measured data — *nothing in v0.1 has this status.*
Run everything with `.venv/bin/python -m pytest` (Blender-dependent tests use the `bpy` wheel).

## Physics (tests/physics)
| check | method | tolerance | status |
|---|---|---|---|
| Constant-force motion | closed form s = ½at² | 1e-9 rel | verified |
| Rotary mass allowance | a = F/(m(1+λ)) | 1e-9 rel | verified |
| Constant-decel stopping distance | v²/2a incl. delay | 1e-3 rel | verified |
| No velocity reversal under braking | zero-crossing location | v ≥ 0 | verified |
| Gradient force, holding on grade | m g sin θ; static capacity | 1e-9 | verified |
| Davis coast-down | SciPy `solve_ivp` (rtol 1e-10) | 1e-4 m | verified |
| Integrator orders (smooth problem) | log₂ error ratio | ±0.35 | Euler 1, Heun 2, RK4 4 |
| Energy closure L1 / L2 | ΔKE + ΔPE − ΣW | 1e-6 rel | verified |
| Brake propagation timing | delay = t₀ + d/c | 1 step | verified |
| Traction limits (TE, P/v, adhesion) | per-regime closed form | 1e-9 rel | verified |
| L2 momentum / coupler split / L1–L2 agreement | conservation & comparison | documented in tests | verified |
| Deterministic replay, save/restore, telemetry export | bit-exact repeat | exact | verified |
| JS browser port vs Python L1 (3 scenarios) | trace comparison | 1e-6 m/s, 1e-5 m | verified |

## Numerical convergence (Experiment H, experiments/results/experiment_H.md)
* L1 now uses **Strang splitting** (actuators dt/2 → mechanics dt → actuators dt/2) and integrates the delayed
  brake command exactly between command arrivals. With Heun or RK4 the position error after the 300 s scenario
  falls from 0.14 m (dt 1 s) to 1.1 mm (dt 0.05 s), against 0.81 m at 0.05 s before; roughly second order,
  not monotone where the traction curve and adhesion limit have kinks. Euler stays first order. Lie splitting
  remains selectable (`splitting="lie"`) and is reported alongside for comparison. RK4 is still limited to
  about second order overall by the splitting and the non-smooth force laws; its benefit is energy closure (≈1e-13).
* L2 semi-implicit Euler stable for dt ≤ 0.02 s on the standard set; peak coupler force converged
  (174.8 kN at all tested dt); energy closure first order (9e-4 at 0.02 s → 4.5e-5 at 0.001 s).

## Experiments A, B, D (experiments/results)
Model outputs with ESTIMATED parameters (transmission efficiency, brake rates, Willans fuel line, adhesion
condition factors, coach mass). Plausibility only, e.g. standard set 0–160 km/h in ~250 s; emergency stop
from 160 km/h ~950 m (dry). **Not compared with VIA Rail operational data; not calibrated.**

## Geometry (tests/geometry)
Alignment continuity (position/heading/curvature), clothoid against Fresnel integrals, exact elevation
integral, cant, vehicle pose on curves — mathematically verified.

## Assets
| check | SCV-42 LOD0 | status |
|---|---|---|
| Length over couplers 21.793 m | 21.793 m (measured from mesh) | pass |
| Body width ≤ 3.048 m | 2.960 m | pass |
| Envelope incl. mirrors ≤ 3.148 m | 3.131 m | pass |
| Height ≤ 4.48 m (+0.05) | 4.50 m (antenna tip) | pass within tolerance |
| Truck centres 12.44 m | 12.44 m | pass |
| Metadata against `asset-metadata.schema.json` | valid | pass |
| GLB re-import (tests/assets/test_glb.py) | see test | automated |
| **Visual accuracy** | renders + photo comparisons in renders/charger | **FOUNDER APPROVED** 2026-12-06 (hash-bound, approval.json) |

Visual inspection: the renders were inspected by the generating agent (images viewed during iteration) and
compared side-by-side with three Commons photographs, then approved by the founder on 2026-12-06.

## Clearance (geometry/clearance.py, scripts/clearance_study.py) — GENERATED
Kinematic clearance of the approved LOD0 outlines: swept envelope on curves of 1000–90 m, the whole standard set
pulled through curves and S-curves of 300/150/90 m (rigid gaps between cars, relative yaw, coupler-face offset),
and the smallest platform-edge offset not reached at each platform height (tangent, R300, R150; inside/outside).
Results: experiments/results/clearance.md. Tests (tests/geometry/test_clearance.py) check the method against
closed forms on box vehicles and check that the rigid outlines of the set stay apart down to R = 90 m.
Limits: no suspension travel, wheel/rail play, cant lean or dynamic sway; coupler/gangway articulation limits are
not documented, so no pass/fail is asserted for them; no comparison with a published vehicle gauge or platform
standard (none assumed). Pivots are spaced along the track by arc length (chord < 1 mm short at R ≥ 120 m).

## Not yet implemented validations (mandate §45)
Turnout geometry, door pivots, LOD silhouette metric, gauging against a published kinematic gauge.

Venture coach and cab car: dimension checks pass (metadata.json). Both cars FOUNDER APPROVED
2026-12-06 (digest-bound, approval.json).
Their renders were inspected by the generating agent and compared side-by-side with Commons photographs
8 and 76.

## Open discrepancies
* **D-1 — Venture car mass.** Wikipedia lists 50,802 kg per car (type unattributed). The Siemens data sheet gives
  524,903 kg for a trainset of one locomotive, four coaches and one cab car, i.e. ≈ 81 t per passenger car after
  subtracting 120 t for the locomotive. The two cannot both describe the same vehicles. **Cab car: resolved
  2026-12-06** — the founder supplied 50,802 kg (source `founder-2026-12-06-cab-car-mass`). **Coach: resolved
  2026-12-06** — the founder confirmed 50.8 t per coach (source `founder-2026-12-06-coach-mass`). Model inputs are
  therefore settled. With these masses the set is ~374 t, so the 524.9 t data-sheet figure stays unexplained (it may
  include payload, fuel or another basis); it is recorded here but not used.

## Stations — generic Ottawa station (tests/stations)
| check | method | status |
|---|---|---|
| Spec provenance: every value sourced / estimated (with method) / blocked; sources exist | schema + test | verified |
| BLOCKED values cannot be read as inputs | test | verified |
| 5 tracks; 1 standard-level side + 3 low-level islands; tracks 3 and 4 have elevators | layout test | verified |
| Platform edge clears the approved Venture coach at every platform height (tangent, R = 300 m inside), margin ≥ 0.05 m | `geometry/clearance.platform_extent` on the coach GLB | GENERATED (kinematic check; not a gauge standard) |
| Canopy underside ≥ Venture height 4.268 m + 0.3 m; modelled platform ≥ six-unit set length | arithmetic on sourced vehicle values | verified |
| Spiral ramp: path length × gradient = drop; exits on the walkway axis | closed form | verified |
| Mesh dimension checks, metadata schema, GLB validity, LOD monotonic, digests | built assets | pass |
| Resemblance to the real station | none attempted: not measured from photos; dimensions ESTIMATED | NOT VALIDATED |
| Functional model: graph connectivity, ramp edge = layout path length, step-free routes avoid stairs, boarding step/gap vs coach, berth fit | tests/stations/test_ottawa_function.py | verified (arithmetic on ESTIMATED inputs; not validated against real flows) |

## Turnouts, network and signalling (tests/geometry/test_turnouts.py, tests/signalling) — GENERATED
Closed-form and drawing-table checks only (frog angle to 5″; spread tables No. 8 0.15″, No. 15 0.024″, No. 20 3.7″ with a recorded source discrepancy); interlocking route-conflict cases; GLB structure. No empirical validation.


## Advanced physics (branch claude/physics-advanced; tests/physics, tests/viewer) — MATHEMATICALLY VERIFIED / GENERATED
| check | method | tolerance | status |
|---|---|---|---|
| Balance speed, speed for a given cant deficiency, required cant | exact/closed form and round trips | 1e-9 | verified |
| Bogie yaw `tc/2R` and mid-chord offset `R(1-cos(tc/2R))` vs `vehicle_pose` | closed form, 4 radius/vehicle cases | 1e-6 rel | verified |
| Curve resistance scale / none model in L1 | exact ratio | 1e-9 | verified |
| Brake-pipe: emergency equalisation, graduated service, air content conservation, wave speed (low damping) | closed forms | 0.5 %, 1e-9, 5 % | verified |
| Wheel slip: creep law peak/slope, steady creep, locked-wheel stop, constant-decel stop with inertia | closed forms | 1e-6 to 3 % | verified |
| Motor thermal: continuous rating, exponential step (dt-independent), time constant, closed-loop derate equilibrium | closed forms | 1e-6 to 1e-12 | verified |
| JS L1 port on curved track (4 scenarios on tracks.json ovals) | trace comparison | 1e-6 m/s, 1e-5 m, curve force 1e-9 rel | verified |
Experiments E, G, M1-M3 are model outputs with ESTIMATED parameters (cant deficiency, duty cycles, brake-pipe, creep and thermal
constants are scenario or estimated values). **Nothing in this block is empirically validated**; no regulatory cant limit has been sourced.

| Operations sandbox: network consistent, ladder west of platforms, interlocking conflicts, stops within the berth margin, parked sets remove platform faces, queue release after a platform clears, determinism | tests/stations/test_ottawa_ops.py | verified (logic on a generic layout with ESTIMATED speeds; not validated against real operations) |


## GO Transit discrepancies (go-rolling-stock; detail in docs/GO_TRANSIT.md)
* **GO-1 — MP40PH-3C mass.** Figures found range 285,000–295,000 lb; the spec uses 288,000 lb with that range. Open.
* **GO-2 — BiLevel coach mass.** Wikipedia infobox 49,450 kg (agrees with Transit Toronto snippet ~49.5 t) vs about 61,000 kg in the article body. 49,450 kg used, range to 61,000 kg. Open.
* **GO-4 — BiLevel cab car mass.** Infobox 50,910 kg vs the same about 61,000 kg body-text figure as GO-2; infobox used.
* **GO-3 — MP40 HEP.** Separate C27 head-end engine, so `hep_demand_default` = 0; dynamic-brake rating is BLOCKED (placeholder 0).

## Stations (stations session)
* `gta.brampton`: dimension checks measured on the built LOD0 mesh pass (platform height, edge offset, tactile strip, length, raised-pad height and edge
  offset); the spec values are Metrolinx standards or founder-directed provisional values, not as-built measurements. Status: MATHEMATICALLY consistent
  with its spec; **NOT EMPIRICALLY VALIDATED**.
* Platform-edge gaps (`renders/stations/gta.brampton/PLATFORM_GAPS.md`) are **kinematic only** (no suspension, play, sway, cant, tolerance); a negative
  gap would mean the standard offset is struck in the model, not a verified real-world collision risk. Closed form and placement now agree (bogies kept on the
  track in `platform_extent` since 2026-12-07; HANDOFFS H-002).
* Evidence classes for every station parameter: `specifications/stations/evidence_registry.json` (no class-1 as-built measurement exists).
* Union schematic: geometry self-consistency tests only (`tests/infrastructure/test_union_*.py`); dimensions are assumed.

## Turnouts, network and signalling (tests/geometry/test_turnouts.py, tests/signalling) — GENERATED
Closed-form and drawing-table checks only (frog angle to 5″; spread tables No. 8 0.15″, No. 15 0.024″, No. 20 3.7″ with a recorded source discrepancy); interlocking route-conflict cases; GLB structure. No empirical validation.

## TransitOps interface (docs/TRANSITOPS_INTERFACE.md)
| item | check | label |
|---|---|---|
| Venture doors variant | node names, rest translations, leaf width = clear width, open/plug deltas vs spec, JS contract = Python formula, approved exports byte-identical (tests/assets/test_doors.py, test_approvals.py) | software validated; door kinematics and timings ASSUMED — not empirically validated |
| Platform asset and terminal layout | GLB node bounds = data (height, edge offset, width, length, canopy), spacing = width + offsets for N = 1, 2, 6, 14, export = generator (tests/infrastructure/test_terminal.py) | software validated; not empirically validated |
| Door-to-platform positioning | straight: exact s and gap; curve R 300: gap = offset − (R(1−cos(tc/2R)) + y); JS = Python to 1e-6 | mathematically verified (cases tested), software validated |
| Turnout and throat routes | routes coincide with platform tracks (1e-9 m), exact parallel return, hands mirror, route elements = network edges, speed sections = reverse switches, JS Track/vehiclePose = Python (tests/geometry/test_throat.py) | software validated; diverging speed computed from an ASSUMED cant deficiency — not empirically validated |
| Standard track segment | GLB bounds, rail centres, gauge, tie pitch vs the section spec (tests/assets/test_track_segment.py) | software validated; generic dimensions, not empirically validated |
| BiLevel doors variant | doorway and panel nodes at every LOD, base nodes kept, contract vs spec, JS panel animation = Python (tests/assets/test_bilevel_doors.py); base exports byte-identical | software validated; door positions ESTIMATED from a photograph, kinematics ASSUMED — not empirically validated |
| Train position system | vehicle centres/ends/yaw and door chainages exact on straight track, door stops exact on R 300, throat route = platform track, offsets = physics, JS = Python (tests/geometry/test_train_position.py) | software validated; mathematically verified for the cases tested; not empirically validated |
| Browser physics profiles and payload | JS = Python with grade profile, curve, speed limits, payload, cab-car leading (tests/viewer/test_js_profile_payload.py) | software validated; not empirically validated |
| Corridor alignment fit | p95 deviation 1.4 m, max 7.2 m vs NRWN centre-line (tests/corridor) | software validated; NRWN ±10 m, no ORWN comparison |
| Corridor simulation | no edge overlaps, stops within 3 m, meets at loops, fleet staging (tests/corridor, experiments/results/corridor_sim.md) | software simulated; not compared with real operations; browser demo smoke-tested in headless Chromium only |
* Yards: geometry tests (frog angle, S-curve closure, built ballast at each track end) and a planning model (capacity, route, greedy service plan) with unit tests; **kinematic and static only,
  NOT EMPIRICALLY VALIDATED**; track plans are assumed and not compared with any as-built layout. Stations (42 further): self-consistency checks only.
