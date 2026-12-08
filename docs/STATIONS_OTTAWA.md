# Generic Ottawa station (Tremblay Road): notes

Branch `claude/stations-ottawa`. Asset id `via-rail.ottawa-station-generic`. Status: **FOUNDER APPROVED** 2026-12-07 (digest-bound, `approval.json`). Dimensions are still ESTIMATED/BLOCKED; approval covers the look, not accuracy.

This is a **generic, parametric, unbranded** station kit modelled on the layout described for VIA Rail's Ottawa station.
It is not a copy of the real station. The only facts about the real station come from one encyclopedia article
(`wikipedia-ottawa-station`); everything dimensional is an assumption, and nothing was measured from a photograph.

## What was built
| Part | File / output |
|---|---|
| Spec with per-value status (sourced / estimated / blocked) | `specifications/stations/via-rail.ottawa-station-generic.json`, schema `schemas/station-spec.schema.json` |
| Pure-Python layout (no Blender) | `generators/stations/ottawa_layout.py` |
| Blender builder | `generators/stations/ottawa.py` |
| GLB LOD0 / 1 / 2 + metadata | `scripts/build_station_ottawa.py` → `exports/glb/via-rail.ottawa-station-generic.lod{0,1,2}.glb`, `assets/stations/via-rail.ottawa-station-generic/metadata.json` |
| Renders (7 shots, Cycles CPU + OIDN, AgX) | `scripts/render_station_ottawa.py` → `renders/ottawa-station/` (see `REVIEW.md` there) |
| Tests (15) | `tests/stations/test_ottawa.py` |
| Photograph list (linked only, not committed) | `references/ottawa-station/photos.json` |

Contents of the model: one standard-level side platform and three low-level island platforms (160 m modelled length, yellow
edge band, no markings), an underground walkway beneath the tracks, a circular (spiral) ramp down to the walkway, stair heads and
glass elevator towers on the platforms, generic canopies on slender columns, benches and lamp posts (LOD0 only), and a massing of
the main building: non-loadbearing glass skin, exposed cantilevered Vierendeel trusses (rectangular frames with no diagonals) on
concrete piers outside the glass line, and a deep roof deck. Track is not in the asset; the render script places
`generators/infrastructure/track.py` at the track y positions (`track_N_centre` sockets). The existing approved Venture coach and
SCV-42 appear in two renders for scale only; no vehicle file was touched.

Triangles (LOD0 / 1 / 2): 8,772 / 4,296 / 1,380 (budgets in VISUAL_STANDARDS.md are for locomotives; all are far below them).

## Sourced, estimated, blocked
**Sourced** (Wikipedia, `wikipedia-ottawa-station`): five tracks; one standard-level side platform and three low-level island
platforms; platforms joined to the main building by an underground walkway reached by a circular ramp, elevator or escalator;
elevators at the ramp and at tracks 3 and 4; International-style glass-and-steel building with exposed cantilevered Vierendeel
trusses on massive concrete piers, a non-loadbearing glass skin and a powerful roofline; opened 1966.

**Estimated** (each with its method in the spec, confidence "low" unless noted):
* Platform modelled length 160 m: a six-unit VIA set is 21.793 + 5 × 25.908 = 151.3 m (sourced vehicle lengths), rounded up. Not the real length.
* Standard-level platform top 1.22 m: Venture floor height 1.296 m (sourced) less an assumed 0.076 m. Low-level top 0.15 m: placeholder.
* Platform edge offset 1.76 m from track centre: Venture half-width 1.6005 m (sourced) + 0.15 m assumed margin. This is **checked** in
  `tests/stations/test_ottawa.py` against `geometry/clearance.platform_extent` on the approved coach GLB at every platform height, on tangent track and on the inside of a 300 m curve (≥ 0.05 m spare).
  It is a computed kinematic check, not a gauge standard.
* Canopy soffit 5.0 m (Venture height 4.268 m sourced + 0.73 m).
* Island width 6.0 m, side platform 5.0 m, track spacing 4.5 m where no platform lies between tracks, walkway 5.0 × 3.0 m, ramp radius 5.5 m, width 2.2 m, gradient 1:12 (about 1.4 turns), building 72 × 26 m with 7.5 m glass height, 2.4 m truss depth at 9 m spacing, 6.5 m cantilever, 2.2 × 1.2 m piers. All are design assumptions.

**Blocked** (not stated by the sources found; the spec holds no value and the code refuses to read one):
real platform lengths and heights (mm); which tracks each platform serves; real building dimensions, storeys and floor plan; real
ramp radius, width and gradient; whether the real platforms have canopies.

## Known limitations
* The platform-to-track arrangement is illustrative (side platform on track 1; islands between tracks 2|3, 3|4, 4|5).
* The building is a massing study of the described structural idea; its facade, roofline and interior are not those of the real building.
* Ground is not in the GLB; the walkway and ramp are shown exposed. Furniture, lamps and canopies are generic kit parts.
* No signage, wordmarks or logos exist in the model, so there is no branded variant to remove; it is unbranded by construction.
* Only two exterior/platform photographs were found among the openly licensed images; none was used for scaling.

## Requests to other sessions
* `assets/manifest.json` and `ASSET_REGISTRY.md`: I appended one row each (`kind: station`). If the manifest consumer or the viewer
  expects only vehicle kinds, it may need to skip `kind: station`.
* Whoever owns `pyproject.toml`: `generators/stations/` is a new package.
* Whoever owns the turnouts/track work: this station expects five parallel straight tracks; a future throat/ladder should connect at x = ±80 m.
* Anyone with Ottawa data (timetable pdfs are not needed): platform lengths/heights and track assignment would unblock real values.

## Founder decisions needed
1. Visual review of the seven renders (`renders/ottawa-station/REVIEW.md`); only the founder sets FOUNDER APPROVED.
2. Is a generic model acceptable, or should a specific platform arrangement be supplied (then the BLOCKED items can be filled)?
3. Should the renders and docs keep the name "Ottawa", or should the asset be renamed generic until real dimensions exist?
4. May the model keep the illustrative track assignment, or should it be removed from the renders?

## Functional model (added 2026-12-07)
Founder preference: functionality over more visual detail. `generators/stations/ottawa_function.py` (pure Python) and
`scripts/build_station_function.py` → `assets/stations/via-rail.ottawa-station-generic/functional.json` (status GENERATED; GLBs untouched,
so the approval digests still hold). Inputs are the spec's new `operations` group (all ESTIMATED: walking speed 1.2 m/s, stairs 1.75 run per rise,
elevator 25 s dwell + 0.5 m/s, 4 m berth margin, design consist 151.3 m).
* **Circulation graph** (entrance → ramp → walkway → stair heads / elevators) with shortest routes by walking time. Fastest entrance-to-platform
  times with these assumptions: S1 83 s, I1 93 s, I2 101 s, I3 109 s; step-free: I1 134 s, I2 142 s, I3 150 s.
* **Finding: the side platform S1 has no step-free route** because the only elevators placed are those the source mentions (tracks 3 and 4). The real station is
  not claimed to behave this way; this is a model consequence to decide on.
* **Finding: elevators sit at x = +9 m beside the 5 m walkway.** Their link to the walkway is an assumed 9 m spur that is not in the approved GLB;
  fixing it changes geometry and would need re-approval.
* **Boarding vs the approved Venture coach** (floor 1.296 m, sourced): step-up 0.076 m at the standard platform, 1.146 m at the low-level islands (a portable
  step or lift would be needed there; the model has none); horizontal gap to the body 0.20 m tangent, 0.06 m on the inside of a 300 m curve at S1.
  Values only; no accessibility standard was applied.
* **Berths**: the six-unit set (151.3 m) fits all seven platform faces with only 0.7 m spare at the 4 m end margins.
* Not modelled: passenger flow, queues, timetable, door/dwell behaviour, signalling to the platforms (see the turnouts/signalling branch).

## Operations sandbox (added 2026-12-07, founder gave authority to take it to simulation)
No operating documents are available (the founder noted Union and Ottawa trains are sometimes parked back to back or wait on a track; that
practice is not documented in anything I could source). So operations are **generic scenarios, not observed practice**, and the real throat,
signalling, rules and timetable are BLOCKED (spec group `operations_sim`, all values ESTIMATED).

`generators/stations/ottawa_ops.py` (pure Python) combines: the station layout; a generic west-end crossover ladder 1-2-3-4-5 built with
`geometry/network.py` (UP No. 15 turnout table as a stand-in) and `signalling/interlocking.py` route locking (merged from `claude/turnouts-signalling`);
and the longitudinal train model (merged from `claude/physics-advanced`) driving the real Venture standard set to a berth with a simple braking controller.
Trains arrive from the west, are routed to a platform track, stop (the stop error is reported, within about 1-2 m here), dwell, and leave east.
Trains can be **parked** (stabled, standing back to back) or **wait outside** until a track is free. 1 s tick; runs in seconds.
`scripts/run_station_ops.py` -> `experiments/results/station_ottawa_ops.{json,md}`; tests `tests/stations/test_ottawa_ops.py`.

Results (generated arrivals): baseline 5 trains, no waits; back-to-back sets on T3 and a set at the east end of T5 take those faces out (trains use T1, T2, T4);
six arrivals with 30 min dwells fill all five tracks and the sixth waits ~1351 s; a stabled set ahead of the berth on a through track blocks departure and
the queue (deliberate deadlock demonstration).

Limits: occupancy is edge-based except on the platform track (x intervals); one consist type; one cruise speed per route; no signal aspects/ATC,
no reverse moves, no shunting, no coupling/uncoupling, no passenger flow; the 700 m ladder length follows from the stand-in turnouts and is not Ottawa's.

### Requests to other sessions / founder
* Real operating information would turn BLOCKED items into data: track plan and switch layout at the station, direction of running, where sets are
  stabled and for how long, dwell times, and any timetable (public timetables show times but not track use or stabling).
* Decide whether the sandbox should model through running only (as now) or reversing/shunting moves.
* The merges of the turnouts and physics branches into this branch conflicted only in append-only files (kept both sides).
