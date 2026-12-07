# Changelog

## 0.1.0-dev — engineering foundation (unreleased)
### Changed — numerical accuracy (Experiment H finding)
- L1/L2 step with Strang splitting of actuator and mechanical updates (`splitting="strang"`, default; `"lie"`
  kept for comparison); brake cylinders integrate the delayed command exactly between command arrivals.
  JS port updated identically (cross-check still within 1e-6 m/s). Experiment H now compares both:
  Heun/RK4 position error at dt 0.05 s 0.81 m → 1.1 mm. Experiments A, B and D regenerated (changes are
  within the old splitting error).
### Added — viewer curve following
- `viewer/js/track.js`: port of the alignment closed forms (straight, arc, clothoid) and `vehicle_pose`;
  `scripts/export_tracks.py` → `viewer/data/tracks.json` (20 km straight; ovals R 600 m and R 190 m with
  clothoid transitions, closing exactly). Viewer has a Track selector; track, ties and ballast are swept along
  the alignment; each body sits on its pivot chord and its bogies yaw to the track tangent.
- `tests/viewer/test_track_crosscheck.py`: JS positions, headings, curvature and vehicle poses match Python
  (1e-7 m, 1e-10 rad). The browser physics still has no curve resistance (noted in the viewer).
### Added — clearance testing (GENERATED)
- `geometry/clearance.py`: vehicle outlines from the approved GLBs, body placement on the pivot chord,
  closed-form curve throws, polygon gaps, whole-consist sweep, platform-edge extent.
- `scripts/clearance_study.py` → `experiments/results/clearance.{json,md}` and plots: envelope on curves,
  standard set through curves and S-curves (gaps stay ≥ 0.42 m at R = 90 m), platform-edge tables.
- `tests/geometry/test_clearance.py`: closed-form checks on box vehicles and asset clearance checks.
### Changed — coach mass provenance
- Venture coach mass 50.8 t confirmed by the founder (value unchanged; provenance and notes updated).
  Discrepancy D-1 resolved for model inputs.
### Changed — cab car mass
- Venture cab car mass set to 50,802 kg (founder-supplied, was 52,000 kg ESTIMATED); Davis A/B scaled with
  mass. Lab data and Experiments A, B, D regenerated (standard set 0–160 km/h 250.7 s → 249.9 s).
### Approved
- Venture cab car FOUNDER APPROVED (2026-12-06); approval bound to the exported GLB content digests
  (`assets/vehicles/via-rail.siemens-venture-cab-car/approval.json`).
- Venture coach FOUNDER APPROVED (2026-12-06), bound the same way
  (`assets/vehicles/via-rail.siemens-venture-coach/approval.json`). The whole standard trainset is now approved.
### Added — Venture trainset (FOUNDER APPROVED 2026-12-06)
- `generators/vehicles/venture.py`: Venture coach and cab car from one carbody family; data-sheet length,
  width, height, floor height, door width and truck centres; photo-derived window band, doors, gangways,
  roof HVAC, skirts; cab car reuses the approved SCV-42 nose. Air-spring disc-braked passenger bogies.
- `scripts/build_venture.py` (GLB LOD0–2 + schema-valid metadata with dimension checks) and
  `scripts/render_venture.py` (review renders per car and of the whole trainset); comparison sheets against
  Commons photographs 8 and 76 (`renders/venture-comparisons`, photo licence applies).
- References: `references/venture/photos.json` and `reference-sheet.md`.
- Viewer shows the whole trainset from the consist specification (vehicle order, spacing at coupler
  faces, reversed cab car); wheel rotation uses each vehicle's rolling radius.
- Tests: GLB/metadata checks for all three vehicles, Venture layout and consist spacing tests.
### Changed
- `BogieParams.sanders` (default on) so passenger bogies omit sand pipes; SCV-42 exports unchanged
  (content digests still match approval.json).
### Licensing
- Repository licensed CC BY-NC-SA 4.0, © 2026 Tophacks: attribution to Tophacks required; commercial use
  only under a separate licence (NOTICE, COMMERCIAL-LICENSING.md). SPDX headers in all source files;
  copyright embedded in GLB `asset.copyright` and asset metadata.
- Founder approval now bound to a GLB content digest (geometry, materials, hierarchy), so embedding the
  copyright string did not change the approved content.
### Approved
- SCV-42 visual baseline FOUNDER APPROVED (2026-12-06); approval bound to the exported GLB hashes.
### Added
- Physics engine `railwayassets.physics`: L1 and L2 longitudinal models, diesel-electric traction,
  pneumatic + dynamic braking, Davis/gradient/curve resistance, Curtius–Kniffler adhesion with rail
  conditions, couplers, energy accounting, four integrators, simulation API with save/restore/telemetry.
- Track geometry `railwayassets.geometry`: straights, arcs, clothoids, vertical curves, cant, vehicle pose.
- JSON schemas and specifications: SCV-42 locomotive, Venture coach, Venture cab car, two consists,
  two liveries; source registry with provenance status per parameter.
- Blender generator for the Siemens Charger SCV-42 (unbranded), bogie and track generators, PBR material
  library with role-based liveries; GLB LOD0–2 export with metadata; 10-view render set and 3 photo
  comparisons.
- Browser viewer + L1 physics lab (three.js) with JS↔Python cross-check tests.
- Experiments A (acceleration), B (braking), D (rail conditions), H (numerical convergence).

### Added — stations
- Parametric GTA station kit (`generators/infrastructure/station_kit.py`, `station_layout.py`): platforms with tactile edge strip, canopies,
  shelters, stairs, ramps, elevators, entrance buildings, tunnels, footbridges, fences, light poles, blank signs and parking edges, placed on a
  `geometry.Alignment` so they follow curves.
- Brampton GO / VIA baseline station `gta.brampton` (AWAITING VISUAL REVIEW): spec with per-value status and sources, LOD0-2 GLB exports,
  metadata, review renders including the approved Venture trainset at the platform, platform-edge gap report (kinematic only), tests.
- Sources: Metrolinx Level Boarding Part 1 Rev 01, GTS-3004 sheet 2, DS-04 v2.0 (values cited, documents not redistributed).
- Station kit: curved (barrel) roofs and `curved_shelter`, `raised_boarding_platform` with ramps, `island_platform` (faces with different height/offset),
  `shed_bay`, `berth_markers`; `union_layout.py` (platform numbering rule, categories, double berthing); preliminary Toronto Union schematic
  (`gta.toronto-union`, assumed dimensions, IN PROGRESS); `specifications/stations/baselines.json`; station evidence registry (7 classes);
  Brampton rebuilt with a raised boarding pad (provisional 533 mm / 1,988 mm) and curved shelter roofs. Coordination documents added (SESSION_OWNERSHIP,
  HANDOFFS, OPEN_ISSUES, ENGINEERING_DECISIONS, DEPENDENCIES, INTEGRATION_STATUS).
- Spec-driven GTA stations (`station_generic.py`): Bloor, Weston, Etobicoke North, Malton, Bramalea, Mount Pleasant, Georgetown, Guelph Central, Kitchener, Guildwood, Oakville,
  Aldershot, Oshawa, Burlington, Pickering - LOD0-2 GLB, metadata, plan/aerial renders, tests. Layout from platform/track counts (Wikipedia); arrangement and dimensions assumed.
- Stations: 42 further spec-driven GTA stations (Lakeshore, Barrie, Richmond Hill, Stouffville, Milton) - GLB LOD0-2, metadata, renders, tests.
- Yards: `yard_layout.py` (turnout geometry, capacity, routes, greedy service plan), `yard_spec.py`, `yard_kit.py`, `yard_builder.py`, `scripts/build_yard.py`, `render_yard.py`, `yard_service_report.py`;
  8 yard specs (Willowbrook, Whitby, VIA Toronto Maintenance Centre, Bathurst North, Don, Barrie, Georgetown, Heritage Road) with sourced facilities and assumed layouts; `docs/YARDS.md`; sources registered.
- Brampton: founder visual approval recorded (2026-12-07, `assets/stations/gta.brampton/approval.json`, bound to the export digests); metadata status FOUNDER APPROVED.
- Stations: Kennedy (Stouffville-line platform), Acton and Courtice (counts assumed), Bowmanville (planned) added. Yards: 11 more layovers from the Wikipedia layover table (trains stored, addresses) incl. UP Express storage and two planned facilities; existing layovers resized to the sourced train counts (19 yards).
- Baselines: 254 mm, UP Express and mini-platform values upgraded to evidence class 2 on the founder's verification (2026-12-07); evidence registry regenerated. DS-04 island rule still awaiting a decision.
