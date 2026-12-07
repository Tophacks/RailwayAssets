# GO Transit rolling stock (branch `claude/go-rolling-stock`)

Status: **MP40PH-3C — FOUNDER APPROVED 2026-12-07** (approval.json, digest-bound). BiLevel coach, cab car and the standard GO
consist are NOT STARTED (they follow founder approval of the MP40, per the task order).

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

## Sourced vs estimated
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

## Limitations
See `known_limitations` in `metadata.json` and `renders/go-mp40ph-3c/REVIEW.md`.
