# Changelog

## 0.3.0-dev - phase 5 final integration (geospatial contract)
### Added
- `railwayassets.geo-export/1.1.0` (`exports/geospatial/1.1.0/`, default of `scripts/build_geospatial.py`): fallback segments no longer expose a centreline
  (`samples: null`, `usable_as_track_geometry: false`, chords moved to a labelled display-only `schematic_connector`); `consumer_rules`; GEO-D1 `migration` block.
- `geospatial/migrate.py`: GEO-D1 chainage map (LocalPlane plane chainage -> GRS80 geodesic chainage, every 1 km) with exact LocalPlane pair.
- `verify_geospatial.py` is version-aware (162 pass / 7 warn / 0 fail on 1.1.0).
### Fixed
- GEO-D1 was mis-stated in 1.0.0 as "positions displaced up to ~12 m". It was an artefact of measuring to the nearest 25 m sample. Perpendicular distance is
  <= 0.96 m; the real effect is a ~0.09 % length scale. 1.0.0 `quality.vs_validated_alignment` numbers and wording corrected (errata, same schema).
- HANDOFFS numbering collision (two H-049): geospatial entries are now H-051/H-052.

## 0.2.0-dev - phase 5.1 geographic reconstruction (`phase5/geospatial`, not merged)
### Added
- `geospatial/`: coordinate contract (per-segment local transverse Mercator, EPSG:3161 network frame, UTM 17/18 reference), cleaning/ordering/fitting pipeline reusing `corridor.georef`,
  terrain context, surroundings-layer converter, versioned export `railwayassets.geo-export/1.0.0` in `exports/geospatial/1.0.0/`; `scripts/build_geospatial.py`,
  `scripts/verify_geospatial.py` (independent, 141 pass / 7 warn / 0 fail), `scripts/fetch_osm_demo_tile.py`; `tests/geospatial/`; docs/GEOSPATIAL.md.
- Ottawa - Brockville re-derived in the new frame from the committed NRWN extracts (real mapped centreline, 10 m source accuracy). Six segments Brockville - Sarnia are
  **labelled fallback station polylines** because the NRWN download, Overpass and the other sources were not reachable (documented, nothing fabricated).
### Findings
- GEO-D1: `corridor.georef.LocalPlane` lengths differ from the GRS80 geodesic by ~0.09 % (a length scale; positions agree to <= 1 m); existing alignments left unchanged.

## 0.2.0-dev — corridor expansion: connected network Ottawa - Toronto Union - Sarnia
### Added
- `railnet/`: connected network built on the unchanged Ottawa - Brockville corridor, joined at Brockville (NRWN link), the CN Kingston Sub to
  Toronto Union (shared station) and the Weston/Halton/Guelph/Strathroy subs to Sarnia. Sourced chainage (VIA timetables, subdivision mileposts),
  schematic straight geometry (curvature and gradients BLOCKED), ASSUMED interlockings and HYPOTHETICAL sidings, bidirectional signalling
  (817 signals, 501 routes), movement-authority API, generic driver reusing the corridor engine's parameters.
- `railnet/data/export/network.json` (`railwayassets.rail-network/1.0.0`); interface 1.1.0 (docs/INTERFACE.md section 9); docs/RAILNET.md.
- Fitted section caps for the new lines (ESTIMATED, not limits); cross-corridor regression runs; NRWN presets for the new lines (not run: blocked).
- 25 sources added to references/sources.json (8 existing station entries gained the coordinates and counts used).

## 0.2.0-dev — integration baseline (`claude/integration-v0.2`, awaiting founder review)
### Integrated
- Merged `claude/go-rolling-stock`, `claude/stations-gta`, `claude/corridor-ottawa`; verified `physics-advanced`, `stations-ottawa` and
  `turnouts-signalling` already contained. Conflict resolutions: docs/INTEGRATION_REPORT.md.
### Fixed
- Yard planner: mixed-length occupancy in metres (D-Y1); reservations released when a plan fails (D-Y2).
- `build_go_bilevel.py --kind cab_car --doors-only` built a coach (merge defect).
- Tests that skipped or failed without Blender or across numpy builds (yards, corridor simulation, train control, doors).
### Added
- `scripts/build_manifest.py`: manifest (130 assets, 5 consists) and ASSET_REGISTRY.md generated, with separate classification axes.
- `docs/INTERFACE.md` 1.0.0, `docs/DOWNSTREAM_GUIDE.md`, `docs/ENVIRONMENT.md`, `requirements-ci.txt`, `.github/workflows/ci.yml`.
- `station.best_fit` placement on curved track; positioning `doors_status`; positioning for GO push-pull consists.
- Passenger walking networks for 46 more GTA stations.
### Changed
- Corridor runs, Ottawa reports and the site bundle regenerated with the merged engine (IR-C1).

## 0.1.0-dev — engineering foundation (unreleased)
### Changed — corridor train control (2026-12-09)
- Block and passing-place signals now show a generic four-aspect cascade and trains obey them (lineside mode, new default; `cab` mode keeps the earlier behaviour).
- Driver model: holds limits until the rear clears, anticipates brake build-up and diesel power response.
- New: a generic protection check (never triggered on the final runs), optional late-train-first meet priority, and a rail-condition setting.
- Section caps refitted. Fixed a crash when several engines share one corridor. All rules are ASSUMED and generic, not VIA or CN practice. See docs/CORRIDOR_SIM.md.

### Added — Brockville station (generic)
- `via-rail.brockville-station-generic`: one side platform (Wikipedia) beside 3 tracks (founder), built with the
  generic station kit (`scripts/make_corridor_station_specs.py`, `scripts/build_station_corridor.py`). Station building
  not modelled; not placed in the corridor (its control point is a model boundary ~2 km north). AWAITING VISUAL REVIEW.
### Changed — Ottawa rev2 main building (founder photos, 2026-12-09)
- rev2 hall fronts the side platform across an apron and steps; its trusses (with diagonals, as photographed) cantilever
  from a pier row over the side platform and tracks 1-2 for 260 m and are that roof; the circular ramp is inside the
  hall; main block and wings follow the aerial view (optional `building.plan_form` and related keys). All dimensions
  ESTIMATED. The circulation graph gains a hall -> apron -> side platform step route. Review shots 14-16 added.
### Changed — Ottawa rev2 roofs (founder photo, aerial view and correction)
- rev2 roofs follow the founder's images and correction (2026-12-08/09): one building-side roof covers tracks 1 and 2;
  each island has its own long, separate roof (optional spec keys `canopy.roof_form`, `roof_covers_tracks`,
  `roof_overhang_beyond_track_centre`, `side_canopy_length`). Roof lengths 450 m (islands) and 260 m (side) are read
  from the unscaled aerial view and ESTIMATED. Review renders in `renders/ottawa-station-rev2/`. v1 approved exports unchanged.
### Added — passengers at stations
- `passengers/` (station walking networks with departure boards, PA zones, platform displays, signs and a staff post
  for 20 stations; individually tracked passenger agents that find out the track, walk, wait, queue, board and alight),
  `scripts/export_passengers.py`, `passengers/data/`, `tests/passengers`, docs/PASSENGERS.md. Behaviour values assumed.
- `viewer/js/passengers.js` (JS port, identical events to Python), `viewer/passengers.html` + `passengers_view.js`
  (instanced simple people, live departure board and platform displays, trains with lit doors, walking routes).
- Simple people GLBs (4 variants, `walk` clip), station equipment GLBs (5), generic surroundings GLBs for all 20
  stations; `generators/people/`, `station_equipment.py`, `station_surroundings.py`, build and render scripts; review
  renders in `renders/people/`, `renders/station-equipment/`, `renders/station-surroundings/`. AWAITING VISUAL REVIEW.
### Added — corridor data for TransitOps
- Merged `claude/corridor-ottawa` (no paths moved). `corridor/transitops.py`, `scripts/export_corridor_transitops.py`,
  `corridor/data/transitops/` (per-track geometry, routes with switch positions, platform faces, station placement and
  fit for BRK, L0, SF, L1, L2, FF, OTT; block-signal placements), `tests/corridor/test_transitops_export.py`;
  docs/TRANSITOPS_INTERFACE.md section 8.
### Added — viewer: terminal, throat and door highlighting
- `viewer/js/station.js` (throat routes as tracks, platform stop, door highlight states), `viewer/tools/run_station.mjs`,
  `tests/viewer/test_js_station.py`. Viewer: trainset picker (Venture / GO), doors-variant GLBs, terminal platforms
  and throat drawn, doors at a platform highlighted when stopped, "Open doors".
### Added — BiLevel doors and GO consist
- BiLevel coach doors variant (contract 1.1.0: doorway nodes with two bi-parting panel nodes), spec `doors` group,
  `animatedNodes()` in doors.js, renders/go-bilevel-doors/; consist `go-transit.mp40-bilevel-10` with lab and
  positioning data. Base BiLevel exports unchanged.
### Added — train position system
- `geometry/train_position.py` and `viewer/js/train_position.js`: vehicles and bogies on the track from the physics
  position, every door's chainage, side and status against platform faces, stopping helpers; positioning data
  `viewer/data/<consist>.positioning.json`; example `stops.n6.json`; docs/TRAIN_POSITION.md.
### Added — generic Ottawa station kit (FOUNDER APPROVED 2026-12-07, branch claude/stations-ottawa)
- `generators/stations/` (pure-Python layout + Blender builder), `scripts/build_station_ottawa.py`, `scripts/render_station_ottawa.py`:
  five tracks; one standard-level side platform and three low-level islands; underground walkway with a spiral ramp; stair heads and
  elevators; generic canopies; massing of the glass-and-steel building with Vierendeel trusses on piers. Unbranded. GLB LOD0–2 (8,772 / 4,296 / 1,380 triangles).
- `specifications/stations/via-rail.ottawa-station-generic.json` (+ `schemas/station-spec.schema.json`): layout facts sourced from one
  article; every dimension ESTIMATED with its method; real lengths, heights, assignments and building dimensions BLOCKED.
- Sources `wikipedia-ottawa-station`, `commons-ottawa-station-category`; photo list `references/ottawa-station/photos.json` (linked only).
- Functional model `generators/stations/ottawa_function.py` + `scripts/build_station_function.py` → `functional.json` (routes, boarding step/gap vs the approved coach, berths); GLBs unchanged.
- Operations sandbox `generators/stations/ottawa_ops.py` + `scripts/run_station_ops.py` (generic crossover ladder, interlocking, physics stop-at-berth, parked/waiting scenarios) and merged `claude/turnouts-signalling` and `claude/physics-advanced` into this branch.
- `tests/stations/test_ottawa.py` (15 tests incl. platform-edge clearance against the approved coach). Notes: `docs/STATIONS_OTTAWA.md`.

### Added — TransitOps interface 4-6
- Standard track segment GLB `track.standard-ballasted.straight-50m` and `specifications/track/standard_track_section.json`.
- `TrainL1JS` options `gradient` as a function of chainage (per vehicle), `speedLimit`, `payload`; `withPayload`;
  `viewer/js/profile.js`; optional lab-data keys `payload`, `davis_a_per_kg`; cab-car-leading lab data.
- Georeferenced alignment export BLOCKED (no corridor dataset); format proposed.
### Added — TransitOps interface 3: turnout and throat alignments
- `assets/track/turnout_alignments.json` (through and diverging track.js alignments per turnout and hand) and
  `throat.n6.json` (ladder from one approach to N platform tracks: routes, switch positions, speed-limit breakpoints,
  network edges); computed diverging speeds (`specifications/track/diverging_speed.json`, ASSUMED cant deficiency).
### Added — TransitOps interface 2: platforms and terminal layout
- `platform.generic-side.{metrolinx-127,level-610}` GLBs (nodes `platform_body`, `platform_tactile_strip`, `platform_canopy`)
  and data; `terminal.generic-union-style` N-track layout (`layout.n6.json`, schema terminal-layout/1.0.0, track.js
  elements, platform faces, berths) and GLB; `viewer/js/platform.js` and `terminal_layout.door_at_platform` positioning.
### Added — TransitOps interface 1: Venture doors (docs/TRANSITOPS_INTERFACE.md)
- Doors variant exports `exports/glb/<venture id>.doors.lod{0,1,2}.glb`: door leaves cut from the body as nodes
  `<P>_door_<L|R>_1`; metadata `doors` contract v1.0.0 (0..1 open parameter, plug-then-slide translation, nominal
  times), `variants`, `door_leaf` components; spec `doors` group; `viewer/js/doors.js`. Approved exports unchanged.
### Integration (2026-12-07)
- Merged claude/physics-advanced, claude/go-rolling-stock, claude/stations-gta and claude/turnouts-signalling.
  Shared files reconciled by keeping both sides; sources.json and manifest.json merged by id (no conflicting ids).
### Approved
- Founder approved 2026-12-07, digest-bound: Brampton station (`gta.brampton`), turnouts No. 8/15/20 and the
  mast and dwarf signals (`assets/stations/gta.brampton/approval.json`, `assets/track/*/approval.json`).
  `tests/assets/test_approvals.py` checks every approval against the exported GLBs, metadata and manifest.
### Fixed — clearance (HANDOFFS H-002)
- `geometry.clearance.platform_extent` keeps each bogie on the curve (pivot on the track, axis on the tangent)
  instead of swinging it with the body. Low-platform values on curves drop to the wheel/bogie reach (coach R150
  inside below 0.30 m: 1.091 → 0.817 m). Clearance study and Brampton gap report regenerated.
### Added — GO Transit BiLevel coach (AWAITING VISUAL REVIEW)
### Added — GO Transit BiLevel cab car (AWAITING VISUAL REVIEW) and standard GO consists
- Cab-car spec, generator cab end, GLB LOD0–2, renders and photo comparison; `go-transit.mp40-10-bilevel` and `-12-bilevel` consists (estimated, smoke-tested only). BiLevel coach founder approved 2026-12-07.
### Added — GO Transit BiLevel coach (FOUNDER APPROVED)
- Spec (Wikipedia values, estimated truck centres), generator, GLB LOD0–2, renders, photo comparison; MP40PH-3C founder approved 2026-12-07.
### Added — GO Transit MP40PH-3C (FOUNDER APPROVED)
- Sourced spec (secondary sources only), procedural model with GLB LOD0–2, metadata, review renders, photo comparisons, tests; docs/GO_TRANSIT.md.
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

## Track network and signalling (claude/turnouts-signalling, unreleased)
- Added turnout and crossover geometry, track network graph, generic signalling package, turnout and signal models, docs/TRACK_AND_SIGNALLING.md.


## Advanced physics (claude/physics-advanced, unreleased)
- Experiments E (curving, speed from cant, articulation, curve resistance bounds) and G (parametric duty cycles with sensitivity and seeded Monte Carlo).
- Optional brake-pipe pressure model (L2), wheel slip/slide model, traction-motor thermal derating, with tests and Experiments M1-M3.
- Browser L1 port: per-vehicle curve resistance, cross-checked on curved track; docs/PHYSICS.md with the calibration plan.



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

## Track network and signalling (claude/turnouts-signalling, unreleased)
- Added turnout and crossover geometry, track network graph, generic signalling package, turnout and signal models, docs/TRACK_AND_SIGNALLING.md.

## Smiths Falls - Ottawa corridor (claude/corridor-ottawa, unreleased)
- NRWN alignment importer (`corridor/georef.py`), connected network (`corridor/network.py`), autonomous multi-train engine (`corridor/engine.py`), scenarios, exporter, three.js demo (`corridor_demo/`), Ottawa rev2 (500 m provisional) and Smiths Falls / Fallowfield stations; docs/CORRIDOR_SIM.md, CORRIDOR_INTEGRATION.md, EXPANSION_UNION_SARNIA.md. Software-simulated only.
- Intermediate block signals (assumed ~3 km), single-line direction lock, `follow` scenario; curved-track crossovers; Ottawa rebuilt on a curved ladder with a 3-track yard; double berthing.
- Dwell model (passenger counts, level vs step boarding, assumed per-passenger times); timetable loader (`corridor/timetable.py`, no timetable shipped); `boarding` scenario.
- Expansion phase 1: Smiths Falls - Brockville alignment from NRWN (`corridor/nrwn_segment.py`, `scripts/extract_nrwn_segment.py`), docs/EXPANSION_SMITHS_FALLS_BROCKVILLE.md.
- VIA GTFS timetable: converter (`scripts/gtfs_to_corridor_timetable.py`), sourced weekday `via-2026-12-09` scenario; demo shows clock time for timetable runs.
- Weekend timetable day: Sunday `via-2026-12-13` (14 trains).
- Timetable runs: section speed caps fitted to VIA's schedule (`scripts/fit_section_speeds.py`, estimated); sets turn at Ottawa (assumed first-in-first-out pairing, 15 min minimum); Saturday `via-2026-12-12`; demo table of scheduled vs simulated arrivals.
- Network extended to Brockville - Smiths Falls - Ottawa (default; old line via `build(line="smiths-falls-ottawa")`): Brockville model boundary, loop L0, Smiths Falls through station with an assumed passing track; timetables and section speeds redone for the whole line.
- Brockville boundary has 3 tracks (founder).
- Smiths Falls Sub passing sidings (founder) checked against NRWN mileposts and road crossings: L1 is Dwyer Hill; L2 (Richmond) kept as unconfirmed; Fallowfield and Smiths Falls East noted.
- `scripts/natural_meets.py`: where opposing timetable trains would cross if neither waited (each train simulated alone; estimated).
- Corridor demo view: illustrative sky and fields, train labels, status overlay, travel-direction follow camera, track diagram with passing places drawn as loops, time-distance train graph with VIA scheduled arrivals, coloured event list; site bundle refreshed.
- Stations: 42 further spec-driven GTA stations (Lakeshore, Barrie, Richmond Hill, Stouffville, Milton) - GLB LOD0-2, metadata, renders, tests.
- Yards: `yard_layout.py` (turnout geometry, capacity, routes, greedy service plan), `yard_spec.py`, `yard_kit.py`, `yard_builder.py`, `scripts/build_yard.py`, `render_yard.py`, `yard_service_report.py`;
  8 yard specs (Willowbrook, Whitby, VIA Toronto Maintenance Centre, Bathurst North, Don, Barrie, Georgetown, Heritage Road) with sourced facilities and assumed layouts; `docs/YARDS.md`; sources registered.
- Brampton: founder visual approval recorded (2026-12-07, `assets/stations/gta.brampton/approval.json`, bound to the export digests); metadata status FOUNDER APPROVED.
- Stations: Kennedy (Stouffville-line platform), Acton and Courtice (counts assumed), Bowmanville (planned) added. Yards: 11 more layovers from the Wikipedia layover table (trains stored, addresses) incl. UP Express storage and two planned facilities; existing layovers resized to the sourced train counts (19 yards).
- Baselines: 254 mm, UP Express and mini-platform values upgraded to evidence class 2 on the founder's verification (2026-12-07); evidence registry regenerated. DS-04 island rule still awaiting a decision.
- Ottawa station signalling (generic, ASSUMED): home signal and eight departure signals, a 16-route table (all 120 route pairs conflict through the single approach track), and a signal-box recorder stored in every run (`ottawa`). Demo: "Ottawa signal box" strip, signals with aspects in 3D, and an "Ottawa throat" camera.
- Ottawa station equipment inventory (layout / model / sourced / ASSUMED rule basis per item) with switch moves per run, and Ottawa staff tasks, roster and demand generated from each run (ASSUMED roles and durations). Demo: staff strip, equipment panel, point machines in 3D.
- Ottawa boarding (founder): the Venture deploys its own automatic steps at low-level platforms and staff stand outside the door. Portable boarding aids removed from the equipment inventory; the platform-aid staff role is now "stands outside the doors" (source `founder-venture-low-platform-steps`).
- Ottawa platform aids: usually one per car (founder), so a standard Venture set at a low-level platform needs 5 aids at once; staff blocks in all runs and the staff report recomputed.

## Phase 5.2 infrastructure (phase5/infrastructure)
- rail-network export 1.1.0 (yards in graph, engineering report, variants, migration map); interface 1.2.0.
- Independent geometry validator, transition retrofit, Brockville tangent fix, Breslau 2.6 km passing track, variants, capacity benchmark. See docs/INFRASTRUCTURE_AUDIT.md.
