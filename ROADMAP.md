# Roadmap

Status keys: NOT STARTED · IN PROGRESS · GENERATED · AWAITING VISUAL REVIEW · FOUNDER APPROVED ·
MATHEMATICALLY VERIFIED · EMPIRICALLY VALIDATED · BLOCKED

## v0.1 — engineering foundation (this branch)
| item | status |
|---|---|
| Repository structure, packaging, schemas, source registry | GENERATED |
| L1 / L2 physics, braking, traction, adhesion, couplers, energy, API | MATHEMATICALLY VERIFIED |
| Track geometry (straight, arc, clothoid, vertical curves, cant) | MATHEMATICALLY VERIFIED |
| SCV-42 locomotive model, LOD0–2 GLB, metadata | FOUNDER APPROVED (2026-12-06) |
| SCV-42 review renders (10) + 3 reference comparisons | FOUNDER APPROVED (2026-12-06) |
| Browser viewer + L1 physics lab (JS port cross-checked) | GENERATED |
| Experiments A, B, D, H | GENERATED (model outputs) |
| Experiments C, E, F, G | NOT STARTED |
| Venture cab car model, LOD0–2 GLB, metadata, review renders | FOUNDER APPROVED (2026-12-06) |
| Venture coach model, LOD0–2 GLB, metadata, review renders | FOUNDER APPROVED (2026-12-06) |
| Viewer: whole trainset (locomotive + 4 coaches + cab car), curve following | GENERATED |

## Gate: founder visual approval of the SCV-42 — PASSED 2026-12-06
Approval is bound to the approved exports (`assets/vehicles/via-rail.siemens-scv42/approval.json`); fleet
expansion is unblocked. The known differences in renders/charger/REVIEW.md were accepted as-is and remain
optional refinements (any change requires re-approval).

## v0.2 — Venture trainset
* ~~Venture coach and cab car generators sharing the BodyProfile/regions toolkit; gangways~~ — done,
  FOUNDER APPROVED 2026-12-06 (renders/venture-*/REVIEW.md). Consist coupler-face spacing is tested.
* ~~Clearance testing~~ — kinematic curve/S-curve/platform-edge study done (experiments/results/clearance.md,
  GENERATED). Next: suspension and play allowances, coupler/gangway limits, comparison with a published gauge.
* ~~Resolve D-1 (car mass)~~ — founder-confirmed 2026-12-06 (coach 50.8 t, cab car 50,802 kg).
* ~~Viewer: render the whole consist~~; ~~curve following with `vehicle_pose`~~ — done: straight, R 600 m and R 190 m
  oval tracks; bodies on the pivot chord, bogies yaw with the track (JS port cross-checked with Python).

## v0.3 — physics depth
* ~~Strang splitting so L1 trajectory accuracy follows the integrator order~~ — done (Experiment H: 0.81 m → 1.1 mm at dt 0.05 s).
* Experiment C (freight dynamics) stays BLOCKED until freight specifications exist.
* ~~Experiments E (curving and ride) and G (fleet energy, uncertainty ranges)~~ — done (GENERATED; ESTIMATED inputs, branch `claude/physics-advanced`).
* ~~Brake-pipe pressure model (L2), wheel-slip dynamics, traction motor thermal limits~~ — done as optional / stand-alone models with limit-case tests and Experiments M1-M3; not calibrated.
* ~~Curve resistance in the browser L1 port, cross-checked on curved track~~ — done.
* Calibration plan against published or measured runs — written (docs/PHYSICS.md §5); needs data to execute; would enable EMPIRICALLY VALIDATED.

## v0.4 — fleet expansion (after approval)
GO Transit (MP40PH-3C, BiLevel), Ontario Northland Northlander (SC-42 / Venture-based), freight reference
consists; turnout geometry and terminal/platform infrastructure (Experiment F).

## Decisions pending from the founder
* Whether reference photographs may be bundled (currently linked only).

## Stations (claude/stations-ottawa)
* Generic Ottawa (Tremblay Road) station kit — built, AWAITING VISUAL REVIEW; see `docs/STATIONS_OTTAWA.md`.
* Real platform lengths/heights, track assignment and building dimensions stay BLOCKED until a source supplies them.
* Next if approved: reuse the platform/canopy/access kit for other stations; connect the throat to the turnout network (needs the turnouts branch merged).

## Stations (stations session; updated 2026-12-07)
| item | status |
|---|---|
| Station kit + Brampton baseline `gta.brampton` | FOUNDER APPROVED (2026-12-07, approval.json) |
| Brampton: raised accessible boarding pad + ramps, curved shelter roofs (provisional founder values) | GENERATED |
| Brampton: entrance-building accuracy, accurate signage, photo-matched cameras, improved materials/lighting | NOT STARTED (OPEN_ISSUES OI-4) |
| Toronto Union: research, `union_layout.py`, schematic shed/islands/double berthing | IN PROGRESS (assumed dimensions; not the as-built shed) |
| Station evidence registry (7 classes) | GENERATED |
| Next: Union per-platform data once Track Standards Table 19-7 and as-built sources are read; further GTA stations from the kit | NOT STARTED |
Coordination documents: SESSION_OWNERSHIP.md, HANDOFFS.md, OPEN_ISSUES.md, ENGINEERING_DECISIONS.md, DEPENDENCIES.md, INTEGRATION_STATUS.md.
| Spec-driven GTA stations: Kitchener line (9) and Lakeshore (6) from platform/track counts | GENERATED (AWAITING VISUAL REVIEW; layouts assumed, not surveyed) |
| Acton and remaining GTA stations | NOT STARTED (Acton: no infobox data) |

## Track network and signalling (claude/turnouts-signalling)
* Turnout (No. 8/15/20) and signal (mast, dwarf) models FOUNDER APPROVED 2026-12-07 (approval.json).
* Done (GENERATED): turnout geometry from UP drawings, crossovers, network graph with route chainage, generic interlocking and aspects, turnout and signal GLBs.
* Next: viewer/physics use of `Route.to_alignment()`; rulebook-specific signalling if text is supplied; No. 20 sheet discrepancy.

## TransitOps interface requests (2026-12-07; docs/TRANSITOPS_INTERFACE.md)
| item | status |
|---|---|
| 1. Venture door nodes, door metadata and 0..1 animation contract (doors variant GLBs) | GENERATED, AWAITING VISUAL REVIEW; software validated |
| 2. Platform asset (127 / 610 mm, canopy node), N-track terminal layout (data + GLB), door-to-platform positioning | GENERATED; software validated, not empirically validated |
| 3. Turnout alignments (No. 8/15/20, both hands), terminal throat ladder routes to N tracks, computed diverging speeds, JS vehiclePose through turnouts | GENERATED; software validated; diverging speed ASSUMED |
| 4. Standard ballasted track GLB (tileable 50.02 m) + published cross-section spec | GENERATED; software validated |
| 5. Browser physics: per-vehicle chainage gradient, speed-limit lookup, per-vehicle payload | done; software validated (JS = Python) |
| 6a. Lab data for the cab-car-leading Venture consist | done; software validated |
| 6b. Georeferenced alignment export (lat/lon, curvature, elevation) | BLOCKED: no corridor dataset; format proposed in docs/TRANSITOPS_INTERFACE.md |
| 7. Train position system: vehicles, bogies and doors on the track, door status against platform faces, stopping positions (docs/TRAIN_POSITION.md) | GENERATED; software validated |
| 8. BiLevel coach doors (contract 1.1.0, bi-parting panels) and GO consist for positioning/physics | GENERATED, AWAITING VISUAL REVIEW; software validated |
| 9. Viewer: terminal platforms, throat routes, door highlighting when stopped | GENERATED; JS logic cross-checked with Python; not yet viewed in a browser |
| 10. Corridor data for TransitOps: per-track geometry, routes, faces, station placement, block signals (TRANSITOPS_INTERFACE §8) | GENERATED; software validated; Ottawa/Smiths Falls GLB fit on curves open; corridor station renders not made |
| 11. Passengers at stations: walking networks, information devices, boarding agents (docs/PASSENGERS.md) | GENERATED; software tested; behaviour values assumed |
| Corridor: run demo in a browser, ORWN comparison, intermediate block signals, double berthing, sourced speeds/timetable | open (see docs/CORRIDOR_SIM.md) |
- Stations: remaining GTA stations added (42) and the GO/VIA yards (8, `docs/YARDS.md`). Next: founder review of the new assets; verify counts/orders against as-built sources; Kennedy, Acton, Courtice, Bowmanville; further layovers once their facts are retrievable.
