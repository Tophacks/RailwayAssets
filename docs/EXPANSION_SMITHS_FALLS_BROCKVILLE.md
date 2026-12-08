# Expansion phase 1: Smiths Falls – Brockville (alignment only)

VIA Ottawa – Toronto trains leave the Smiths Falls line at Smiths Falls and run south to Brockville, where they join the
CN Kingston Subdivision. This segment is the first step west towards Toronto (plan: docs/EXPANSION_UNION_SARNIA.md).

## What was done
| Step | Where |
|---|---|
| Extract from NRWN Ontario v2.0 (OGL-Canada; raw download not committed) | `scripts/extract_nrwn_segment.py smiths-falls-brockville <shp dir> <out>` → `references/corridor/nrwn_smiths_falls_brockville.geojson` |
| Shortest path between the NRWN station points over Main / Connecting / Crossover track, fitted piecewise-circular alignment | `corridor/nrwn_segment.py` (same method as `corridor/smiths_falls_ottawa.py`) |
| Saved alignment + quality report | `corridor/data/smiths_falls_brockville.alignment.json` |
| Tests (rebuild = saved, fit quality, honest status, reload) | `tests/corridor/test_expansion_segment.py` |

## Result (ESTIMATED geometry)
* Length 44.95 km (source polyline 44.98 km); 1124 elements, minimum fitted radius 243 m (a smoothing artefact is possible at the ends; not a sourced radius).
* Fit to the NRWN centre-line: p95 deviation 1.6 m, max 7.9 m (NRWN accuracy is about ±10 m).
* Path: 44.8 km CP Brockville Subdivision main track, 0.1 km CP Winchester Subdivision at Smiths Falls.
* Stations: Smiths Falls at 0.0 km, Brockville at 44.87 km (4.9 m from the centre-line).
* NRWN sidings touching the path: about 10.0 km (370 m), 10.9 km (555 m), and a pair near Brockville (44.2–44.5 km, 344 m and 281 m); plus crossovers at both ends. These are NRWN classifications, not a verified track layout.

## Not known (BLOCKED)
* Speed limits (NRWN speed fields are -1), gradients (NRWN Z = 0), signal locations, real siding lengths and use.
* How VIA trains run through Brockville onto the Kingston Subdivision: the CN junction layout needs its own extract.

## Phase 2 (done, 2026-12)
The segment is now part of the running network (Brockville – Smiths Falls – Ottawa); see docs/CORRIDOR_SIM.md, "the line now runs Brockville – Smiths Falls – Ottawa".

## Original phase-2 plan
Join this alignment to the Smiths Falls end of the existing network (whether trains run straight through or reverse at Smiths Falls is unknown and needs the founder), add Brockville as a station CP, and use the NRWN sidings as candidate passing places only after the founder confirms them.
