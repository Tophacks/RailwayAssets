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
