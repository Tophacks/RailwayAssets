# GO Transit rolling stock (branch `claude/go-rolling-stock`)

Status: **MP40PH-3C — FOUNDER APPROVED 2026-12-07** (approval.json, digest-bound). **BiLevel coach — FOUNDER APPROVED 2026-12-07.** **BiLevel cab car — FOUNDER APPROVED 2026-12-07.** Standard GO consists: GENERATED (physics smoke-tested only).

## What exists
| item | file |
|---|---|
| spec | `specifications/vehicles/go-transit.mp40ph-3c.json` |
| generator | `generators/vehicles/mp40.py` (reuses `charger.build_end`, `bogie.build_bogie`; `bogie.py` untouched) |
| build / render | `scripts/build_go_mp40.py`, `scripts/render_go_mp40.py`, `scripts/render_go_comparisons.py` |
| outputs | `exports/glb/go-transit.mp40ph-3c.lod{0,1,2}.glb`, `assets/vehicles/go-transit.mp40ph-3c/metadata.json`, `renders/go-mp40ph-3c/`, `renders/go-comparisons/` |
| references | `references/go-transit/photos.json` (links + attribution only), `reference-sheet.md` |
| livery | `specifications/liveries/go-transit-inspired.json` (colours only) plus the built-in `generic-unbranded` |
| tests | `tests/assets/test_go_assets.py` |

Triangles: LOD0 148,088 / LOD1 53,700 / LOD2 13,897 (locomotive budgets 250k / 60k / 15k).

## BiLevel coach (go-transit.bilevel-coach)
Files: `specifications/vehicles/go-transit.bilevel-coach.json`, `generators/vehicles/bilevel.py`,
`scripts/build_go_bilevel.py`, `scripts/render_go_bilevel.py`, `exports/glb/go-transit.bilevel-coach.lod{0,1,2}.glb`
(110k / 43k / 12.8k triangles), `renders/go-bilevel-coach/` (REVIEW.md), `references/go-transit/bilevel-reference-sheet.md`.
* **Sourced (Wikipedia, itself citing a model-maker article, not a manufacturer):** length 25.908 m, width 3.0 m,
  height 4.851 m, floor heights 18 / 51 in, truck wheelbase 2.59 m, mass 49,450 kg, 136-162 seats, 480/575 V AC supply.
* **Estimated:** truck centres 19.5 m (range 18-21, from one photograph), wheel diameter 36 in (assumed), hotel load
  40 kW per coach, all body layout, brake/coupler/Davis values.
* **GO-2 (mass):** infobox 49,450 kg (agrees with a Transit Toronto snippet, ~49.5 t) versus 'about 61,000 kg' in the
  article body. 49,450 kg used; range 49,450-61,000 kg recorded.
* **Power source:** coaches are unpowered; hotel power comes from the locomotive's head-end power (480/575 V AC).
  The MP40's HEP rating is BLOCKED, so the per-coach 40 kW is an estimate with no tested supply margin.
* One candidate Commons photo (Agincourt cab car) was **not used**: tagged CC0 but carries another
  photographer's watermark, so its licence is unclear.

## BiLevel cab car (go-transit.bilevel-cab-car)
Same generator (`bilevel.build("cab_car")`, `scripts/build_go_bilevel.py --kind cab_car`,
`scripts/render_go_bilevel_cab.py`), 110k / 43k / 13k triangles, `renders/go-bilevel-cab-car/`. The body behind the cab block
is the approved coach geometry; the cab end (rounded white fairing, raked windshield, lamps, cab side door, end sill and
coupler) is ESTIMATED from distant photographs of cab cars 325 and 372 (CC BY-SA 4.0, linked in `photos.json`).
Spec values are the coach's, except mass 50,910 kg (Wikipedia infobox cab-car figure; GO-2 range to 61,000 kg) and
unknown seating. Truck spacing is the coach's estimate (19.5 m).

## Standard GO consists (`specifications/consists/`)
* `go-transit.mp40-10-bilevel`: MP40PH-3C + 9 coaches + cab car (10 BiLevels).
* `go-transit.mp40-12-bilevel`: MP40PH-3C + 11 coaches + cab car (12 BiLevels; matches the 12-car train in the BiLevel
  article's photo caption).
Status `estimated`: the standard consist is not documented in the sources read. Loco leads (`controlling_vehicle` 0), cab
car last and reversed; `hep_demand` is 0 W from the traction engine (GO-3). Both load in the physics engine and run;
a 180 s full-throttle smoke run reaches about 111 km/h (10 cars) and 103 km/h (12 cars) on straight level track. These
numbers are NOT validation: every resistance, braking, adhesion and efficiency value is literature-derived or estimated,
and no GO operating data was used.
Conflicts carried by the consists: GO-1 (loco mass 129-134 t), GO-2 (BiLevel mass 49.5 t vs about 61 t, up to about
+130 t on a 12-BiLevel train), GO-3 (head-end power: a 12-car train needs about 0.5 MW if the 40 kW/car estimate
holds, against an unrated C27-class supply of at most about 0.7 MW electrical, or 0.4-0.8 MW in another source).
Dynamic braking is not modelled (rating not found).

## Sourced vs estimated (MP40PH-3C)
No manufacturer or operator document (MPI/Wabtec, Metrolinx) could be reached, so **nothing is marked
`manufacturer_verified`**; a test enforces this.
* **Independently documented** (Wikipedia MPXpress family page, agreeing with the fan data sheet where both give
  a value): length 68 ft, width, height, wheel diameter, truck wheelbase, 4,000 hp, 85,000 lbf starting effort,
  93 mph, mass (see GO-1), minimum curve.
* **Estimated**: truck centres (one fan-compiled sheet), transmission efficiency 0.82, auxiliary power 150 kW,
  continuous effort, Davis coefficients, brake rates and time constants, coupler and fuel parameters, frontal
  area, adhesion values. Each carries a note or range.
* **Photo-derived (ESTIMATED, method in `reference-sheet.md`)**: all body detail positions, nose, windows,
  roof pods, livery boundaries. Photos are oblique; positions are proportional, not metric.
* **BLOCKED / unknown**: `hep_capacity` (sources conflict: C27 ~1,000 hp versus 400–800 kW figures) and the
  **dynamic-brake rating** (two secondary sources say a dynamic brake is fitted; no rating found). The spec
  models dynamic brake as 0 N / 0 W as a placeholder, flagged `estimated`; this is not a claim that the locomotive
  has none.

## Discrepancies (to be copied into VALIDATION.md)
* **GO-1 — MP40PH-3C mass.** Sources give 285,000–295,000 lb (129.3–133.8 t); the spec uses 288,000 lb
  (130.6 t) with that range. Not resolved; no primary figure.
* **GO-2 — BiLevel car mass / power source.** Recorded in `wikipedia-bombardier-bilevel`; to be handled with
  the BiLevel specs (Task 2).
* **GO-3 — HEP source.** The MP40 carries a separate C27 generator for head-end power. The spec therefore sets
  `hep_demand_default` = 0 so traction power is not derated; physics consists should set `hep_demand` 0.

## Livery and branding
Colours only (green body, white band/nose shield). No roundel, wordmark, trillium or unit numerals. The
`generic-unbranded` livery remains available. The extra livery JSON sits in `specifications/liveries/` because
`load_livery` reads that path; it is a new unique file, not an edit to a shared one. Finishes
`paint_go_green`, `paint_go_white` and `paint_mesh_dark` are registered at runtime by `mp40.py`.

## Requests to other sessions
* **Physics:** MP40 spec has `dynamic_brake_force_max` = 0 (placeholder, see above) and `hep_demand_default` = 0;
  please do not read zero as a measured value. If a real rating is found, it replaces the placeholder.
* **Founder/viewer:** none yet.
* **Physics:** the GO consists use `hep_demand` 0 and a zero dynamic brake; revisit both when ratings are found. Mass could be swept 49.5-61 t per car (GO-2) in a sensitivity study.

## Limitations
See `known_limitations` in `metadata.json` and `renders/go-mp40ph-3c/REVIEW.md`.
