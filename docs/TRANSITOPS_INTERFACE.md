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
