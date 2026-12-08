# TransitOps interface (consumer contract)

TransitOps vendors an allow-list of RailwayAssets files verbatim and checks them by hash. This page lists what each
request added, which files to import, the schema/contract versions, and compatibility notes. Rule kept throughout:
**existing files, schemas and GLB node names stay as they were**; new capability arrives in new files or as optional,
additive JSON keys. Validation labels: *mathematically verified* (closed-form checks), *software validated*
(automated consistency and cross-language tests), *not empirically validated* (no measured data).

## 1. Vehicle doors (Venture coach and cab car)
* Files: `exports/glb/via-rail.siemens-venture-{coach,cab-car}.doors.lod{0,1,2}.glb` (new), `viewer/js/doors.js` (new),
  `assets/vehicles/via-rail.siemens-venture-{coach,cab-car}/metadata.json` (additive keys `doors`, `variants`,
  components of kind `door_leaf`), specs `specifications/vehicles/via-rail.siemens-venture-{coach,cab-car}.json`
  (additive group `doors`), `schemas/vehicle-spec.schema.json` (optional `doors` group).
* The approved `.lod*.glb` files are byte-identical (approval digests unchanged). The doors GLBs contain every node of the
  approved GLB plus `VCOACH_door_L_1`, `VCOACH_door_R_1` (`VCAB_…` for the cab car), each with a `_trim` child.
* Contract `doors.contract_version` 1.0.0: animate the leaf node's **translation only**:
  `t(p) = rest + plug_delta·min(p/f,1) + (open_delta − plug_delta)·max(0,(p−f)/(1−f))`, p ∈ [0,1], f = `plug_phase_fraction`.
  All vectors are given in glTF (`*_gltf`) and Blender (`*_blender`) frames. `doorTranslation()` and `stepDoor()` in
  `viewer/js/doors.js` implement it; `nominal_open_time_s` 3.0 / `nominal_close_time_s` 3.5 are ASSUMED.
* Passenger door sides: both (`L` = left facing the No. 1 / +X end = glTF −Z; `R` = glTF +Z). One leaf per side at the
  No. 2 (−X) end. Clear width 0.864 m and sill (floor) height 1.296 m are data-sheet values; leaf height, plug travel,
  slide direction and timings are estimated/assumed (spec `doors` group carries status per value).
* SCV-42: not done (optional; it has crew doors only).
* **BiLevel coach (added 2026-12-08, contract 1.1.0):** `exports/glb/go-transit.bilevel-coach.doors.lod{0,1,2}.glb`;
  metadata `doors`, `variants`, components `doorway` / `door_leaf`; spec group `doors`. Two bi-parting doorways per side
  (`BLC_door_<L|R>_<1|2>`, 1 nearer the No. 1 end). The doorway node does **not** move; its two panel children
  `…_a` (slides −X) and `…_b` (slides +X) do, by their own width after a 50 mm outward step, with translations local
  to the doorway node. `animatedNodes(doors)` in `viewer/js/doors.js` lists the nodes to drive for either version
  (v1.0.0 Venture leaves, v1.1.0 BiLevel panels); `doorTranslation` is unchanged. Sill 0.457 m (documented lower-level
  floor); doorway positions and widths (1.21 m and 1.40 m) are photo estimates; the modelled doorway's bottom edge is
  0.16 m above the floor (unresolved). Base BiLevel GLBs are byte-identical.
* Labels: software validated (tests/assets/test_doors.py); kinematics not empirically validated; visual status of the
  doors variant AWAITING VISUAL REVIEW (renders/venture-doors/).

## 2. Platforms, terminal layout and door-to-platform positioning
* Files (all new):
  * `exports/glb/stations/platform.generic-side.{metrolinx-127,level-610}.glb`, data `assets/stations/platform.generic-side/<variant>.json`
    (schema `railwayassets.platform-asset/1.0.0`), spec `specifications/stations/platform.generic-side.json`.
  * `exports/glb/stations/terminal.generic-union-style.n6.glb`, data `assets/stations/terminal.generic-union-style/layout.n6.json`
    (schema `railwayassets.terminal-layout/1.0.0`), spec `specifications/stations/terminal.generic-union-style.json`
    (`terminal-spec/1.0.0`). Other sizes: `scripts/build_transitops_stations.py --tracks N` (1–14 tested; layout data
    also from `generators.infrastructure.terminal_layout.terminal_layout(N)`, no Blender needed).
  * `viewer/js/platform.js` (`lateralOffset`, `doorAtPlatform`), Python `generators/infrastructure/terminal_layout.py`.
* **Platform asset.** Frame: +X along the serving track (chainage s = x), +Y left, +Z up; origin on the track centreline at
  top of rail at the platform start; the platform is on the left (+Y), so mirror in Y for a right-hand one. Nodes:
  `platform_body` (deck edge at y = `edge_offset`, top at `height_above_rail`), `platform_tactile_strip`,
  `platform_canopy` (optional: hide or drop the node). Variants: `metrolinx-127` (0.127 m / 1.632 m) and `level-610`
  (0.610 m / 1.753 m), both sourced Metrolinx values via `baselines.json`; width 4.9 m and strip 0.61 m sourced; length
  315 m is a planning value. Canopy underside 3.483 m above the deck (sourced), columns 2.44 m behind the edge (sourced),
  roof leading edge 0.4 m in front of the column line, depth 3.2 m (assumed).
* **Terminal layout.** N parallel straight tracks `T1..TN` (T1 north at y = 0, then −y), s = 0 at the throat end; the
  platforms run s = 120…435 m, the stub ends at s = 455 m (buffer stops not modelled). Island `I<i>` between Ti and
  Ti+1 (deck 7.8 m, sourced planning width), side platforms `S1` and `S<N>` outside. Track spacing = island width + the
  two edge offsets (11.064 m with 127 mm faces), so the decks have exactly the spec width. Each track's `elements` use
  the `viewer/data/tracks.json` format and load directly into `new Track(...)` (track.js). Each **face** (`T<n>L` /
  `T<n>R`) gives the track, side, `s0`/`s1`, `height_above_rail`, `edge_offset`, `edge_lateral` (signed),
  category, evidence status and placeholder berths. GLB nodes: `platform_<face>`, `tactile_<face>`, `canopy_<platform>`
  (placeholder flat canopies; island canopy columns on the centre line). Track geometry is not in this GLB.
* **Positioning convention.** A vehicle stands on track T with its body centre (midway between the bogie pivots, the
  GLB origin) at chainage `s_c`. `reversed = false` means the vehicle's +X (No. 1 end) points towards increasing s, so
  vehicle-left = track-left. The body lies on the chord between the pivots at `s_c ± tc/2` (`vehiclePose`).
  `doorAtPlatform(track, face, s_c, reversed, tc, leaf, sill)` (JS) and `door_at_platform` (Python) give, for a door
  leaf from the doors contract (section 1): the chainage range the doorway covers, the track side it is on,
  `faces_platform`, `within_platform`, `lateral_gap` (edge offset − lateral distance of the closed door surface, on the
  door's mid line) and `step_height` (sill − platform height). On straight track s_door = s_c ± x_door exactly. To
  stop door 1 at a chainage s*, set s_c = s* − x_door (or + x_door when reversed).
* Labels: software validated (tests/infrastructure/test_terminal.py: GLB dimensions against the data, layout rules for
  N = 1, 2, 6, 14, JS = Python on a curve and a straight, closed-form chord offset on R 300 m); the positioning
  geometry is mathematically verified for the straight and circular cases tested; nothing is empirically validated
  and the terminal is not any real station. Visual status GENERATED (not rendered or reviewed).

## 3. Turnouts and the terminal throat
* Files (all new): `assets/track/turnout_alignments.json` (schema `railwayassets.turnout-alignments/1.0.0`),
  `assets/stations/terminal.generic-union-style/throat.n6.json` (schema `railwayassets.track-routes/1.0.0`),
  `specifications/track/diverging_speed.json`, `generators/infrastructure/throat.py`,
  `scripts/export_transitops_track.py [--tracks N] [--turnout id]`. Existing turnout specs, GLBs and the
  `geometry.turnouts` / `geometry.network` APIs are unchanged and used as they are.
* **Turnout alignments.** For each published turnout (UP No. 8, No. 15, No. 20) and each hand: the through route and the
  diverging centre line (P.S. at the origin, facing +x, 50 m tangent tail) as track.js `elements`, plus lead, curve
  length, frog chainage, switch angle and curve-end heading. Load an entry with `new Track(entry.diverging)`.
* **Throat.** Approach track `A` on the T1 line → right-hand turnout `SW1` at s = 200 m starts a ladder at the turnout's
  curve-end angle; on the ladder, left-hand turnouts `SW2…SWN` of the same type return each route exactly parallel at
  the platform track's y (both turn by the same curve-end heading), with a straight tail ending at x = 0 where T_k
  starts. Default turnout No. 8 (an assumed choice for a low-speed terminal; `--turnout` changes it; No. 15 is tested).
  Each route `R<k>` runs from the approach start to T_k's stub end and gives `elements` (load with `new Track(route)`),
  `edges` (network edge ids), `switch_positions` (normal/reverse per switch, for TransitOps' interlocking),
  `platform_track_chainage_offset` (s_track = s_route − offset; add it to a face's `s0`/`s1` from section 2) and
  `speed_limits`. The network `edges` (with nodes) are also exported for consumers that route themselves.
* **Joints.** As in `geometry.network`, the turnout model's diverging centre line starts at `centre_start()`, 22.19 mm
  from the P.S. for No. 8 (9.35 mm No. 15, 6.84 mm No. 20), and the heading steps by the switch angle (1.772° for No. 8)
  at the P.S.; `joint_gaps` lists them. Elements carry their own start poses, so track.js reproduces this exactly.
  The tail-to-platform-track joint is exact (< 1 µm, 0 rad).
* **Diverging speed.** No published diverging speed exists in the drawings used. The limit is **computed and ASSUMED**:
  v = √(g·E_u·R_min/G_c) with an assumed 76 mm cant deficiency, no cant, and G_c = 1.5 m, rounded down to 1 km/h:
  **No. 8 32 km/h, No. 15 60 km/h, No. 20 80 km/h**. It is an upper bound from lateral acceleration alone (switch entry,
  frog and rule-book limits are not considered) and is not any operator's authorised speed: TransitOps should override
  it with a timetable value where one exists. In routes it applies from each reverse-leg P.S. over the turnout curve
  length; elsewhere `null` (no limit from this geometry).
* **vehiclePose through a turnout.** The existing `Track` and `vehiclePose` (track.js) evaluate the route elements; they
  agree with Python `vehicle_pose` to 1e-7 m / 1e-10 rad through all switches and the ladder (tests/geometry/test_throat.py).
* Labels: geometry software validated and mathematically verified for the properties tested (routes coincide with the
  platform tracks to 1e-9 m, exact parallel return, mirror symmetry of hands, route = network edges, JS = Python);
  turnout geometry itself is as checked against the drawings in docs/TRACK_AND_SIGNALLING.md; diverging speed ASSUMED;
  nothing empirically validated.

## 4. Standard ballasted track
* Files (new): `exports/glb/track/track.standard-ballasted.straight-50m.glb` (one node `track_standard`),
  `assets/infrastructure/track.standard-ballasted/metadata.json`, cross-section spec `specifications/track/standard_track_section.json`
  (schema `railwayassets.track-section-spec/1.0.0`), `scripts/build_track_segment.py`. `generators/infrastructure/track.py`
  is unchanged; the spec publishes its constants.
* Frame as the vehicles: +X along the track, origin on the centreline at top of rail. The segment is 50.02 m = 82 tie
  pitches of 0.61 m, ties at (i + 0.5)·0.61 m, so copies placed at x = k·50.02 m tile with a continuous tie pitch.
  Gauge 1.435 m; rail centres ±0.7524 m; simplified 115RE-class rail (168.3 mm); ties 2.59 × 0.28 × 0.23 m; ballast crest
  2.9 m at −0.25 m, toe ±2.9 m at −0.75 m (ground). For curves, sweep the same section along an alignment with
  `build_track(alignment=...)`.
* Labels: software validated (tests/assets/test_track_segment.py: bounds, top of rail, rail centres, gauge, tie pitch
  against the spec); rail outline estimated, ties and ballast assumed generic values; not empirically validated.

## 5. Browser physics (`viewer/js/physics_l1.js`, additive options)
* `new TrainL1JS(data, { gradient, speedLimit, payload, ... })`; existing options and behaviour are unchanged
  (a number for `gradient` behaves exactly as before).
  * `gradient`: number or function s → grade, now evaluated **at each vehicle's centre** (gravity and the driven-axle
    normal load per vehicle), as Python `TrainL1`. Curve resistance was already per vehicle via `curvature`.
  * `speedLimit`: function s → m/s; `tr.speedLimit` gives the limit at the front (as Python `telemetry()["speed_limit"]`).
    The model does not enforce it (no driver or ATP logic); it is information for TransitOps.
  * `payload`: kg per vehicle; `withPayload(data, payload)` applies it as `physics/core/consist.py` does (mass and
    equivalent mass + payload; Davis A + `davis_a_per_kg`·Δm; Davis B, braked and driven normal loads, emergency and
    holding brake forces × mass ratio).
* New `viewer/js/profile.js`: `piecewiseLinear([[s, grade]…])` (Alignment grade semantics, steps allowed) and
  `stepLimits([[s, m/s | null]…])` (Alignment speed_limit semantics). Route `speed_limits` from section 3 load directly.
* Lab data (`viewer/data/*.json`, schema id unchanged `railwayassets.lab-consist/0.1.0`): two optional per-vehicle keys,
  `payload` and `davis_a_per_kg`; everything else byte-for-byte the same values. `withPayload` needs them (re-export
  older files with `scripts/export_lab_data.py`).
* Labels: software validated (tests/viewer/test_js_profile_payload.py: JS = Python to 1e-6 m/s and 1e-5 m with grade
  steps, a vertical curve, an R 400 curve with transitions, speed limits and payloads; parameters after `withPayload` =
  Python consist to 1e-12); the physics itself is as documented in docs/PHYSICS*.md and is not empirically validated.

## 6. Data
* **Cab-car-leading Venture consist**: `viewer/data/via-rail.venture-standard-6-cab-leading.json` (new), from
  `specifications/consists/via-rail.venture-standard-6-cab-leading.json`: brake propagation starts at the cab car
  (brake distances 127.5 … 0 m), run with reverser −1 so the train moves towards decreasing chainage. Cross-checked
  JS = Python in the cab-leading scenario of tests/viewer/test_js_profile_payload.py. Software validated only.
* **Georeferenced alignment: BLOCKED.** No corridor dataset (surveyed or open centre-line geometry with elevations)
  is in the repository, and none was fetched, so nothing is exported. Proposed format when one is available
  (`railwayassets.georef-alignment/0.1.0`, not yet implemented): `{ crs: "EPSG:4326", geoid/vertical datum,
  source: {id, licence, date, accuracy}, origin: {lat, lon, h, projection: "local ENU tangent plane"},
  elements: [track.js elements in the local plane], stations: [{s, lat, lon, h, curvature, grade, cant}] }`,
  with a test that the elements reproduce the sampled stations within the stated source accuracy.

## Compatibility summary (items 1–6)
* No existing file was removed or renamed, and no existing GLB node name was changed; approved GLBs are byte-identical.
* Changed existing files, additively: Venture metadata/specs (`doors`, `variants`, components), `schemas/vehicle-spec.schema.json`
  (optional `doors`), `viewer/data/via-rail.venture-standard-6.json` (2 optional keys per vehicle, so its hash changes),
  `viewer/js/physics_l1.js` (new options and export `withPayload`; defaults unchanged), `viewer/tools/run_scenario.mjs`
  (optional scenario keys), `scripts/export_lab_data.py`, `specifications/stations/evidence_registry.json` (22 entries
  added for the new station specs), and the registry, roadmap, validation and changelog documents.
* New schema/contract versions: doors contract 1.0.0, platform-asset 1.0.0, terminal-spec 1.0.0, terminal-layout 1.0.0,
  turnout-alignments 1.0.0, track-routes 1.0.0, diverging-speed-spec 1.0.0, track-section-spec 1.0.0.

## 7. Train position system
See docs/TRAIN_POSITION.md. New files: `geometry/train_position.py`, `viewer/js/train_position.js`,
`viewer/data/via-rail.venture-standard-6{,-cab-leading}.positioning.json` (schema `railwayassets.train-positioning/1.0.0`),
`scripts/export_train_positioning.py`, example `assets/stations/terminal.generic-union-style/stops.n6.json`
(`railwayassets.train-stops-example/1.0.0`). No existing file's behaviour changed. Software validated.
