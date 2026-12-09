# Integration status (2026-12-07)

Written by the stations session; entries for other workstreams reflect only what this session can see in the repository, not their
live state. The lead integration session owns this file.

| workstream | item | status |
|---|---|---|
| A | Station kit (platform, canopy, shelter incl. curved roof, raised boarding pad + ramps, stairs, elevators, tunnels, island platform, shed bay, berth markers) | GENERATED, 82 station tests |
| A | `gta.brampton` | AWAITING VISUAL REVIEW (development baseline approved; final visual approval pending); engineering PROVISIONAL; NOT VALIDATED empirically |
| A | `gta.toronto-union` | IN PROGRESS: research + parametric schematic (`gta.toronto-union.schematic.lod0.glb`, assumed dimensions) |
| A | Evidence registry feed | GENERATED (`specifications/stations/evidence_registry.json`) |
| B | Bogie-independent clearance, curvature, cant | bogie independence DONE in `geometry/clearance.py` (2026-12-07); cant, suspension, sway OPEN (H-002) |
| C | Rolling stock | approved SCV-42 / Venture coach / cab car unchanged (digests checked by station tests) |
| coordination | Registry rows for Brampton | DONE 2026-12-07 (manifest + ASSET_REGISTRY, FOUNDER APPROVED) |
| A | Spec-driven stations: 9 Kitchener-line + 6 Lakeshore (`station_generic.py`, `build_station_generic.py`) | GENERATED, AWAITING VISUAL REVIEW; arrangement assumed from counts (OI-9); registry rows pending (H-007) |

## TransitOps corridor requests (2026-12-08)
Details in docs/TRANSITOPS_INTERFACE.md section 8. Illustrative model only; not VIA Rail operations or infrastructure.

| # | Request | Status | Where |
|---|---|---|---|
| 1 | One commit with corridor data + doors/train position/terminal work | **done**: `claude/corridor-ottawa` merged (b9f45cf); no paths moved; imported corridor files byte-identical to 5ac95d6 | §8.1 |
| 2 | Station placement contract + platform faces | **done** for Ottawa rev2, Smiths Falls, Fallowfield (u/v/mirror, CP frame, top-of-rail datum, glTF matrix, faces with evidence labels). **Partial** for Brockville: no station model or spec exists; faces exported from the ASSUMED corridor platforms, island P2 conflicts with the 4.5 m track spacing. Ottawa and Smiths Falls GLBs are straight on curved track: up to 1.6 m (Ottawa west platform end) and 0.67 m off (`station.fit`) | §8.2, `corridor/data/transitops/<CP>.routes.json` |
| 3 | Per-track geometry and routes (SF, Dwyer Hill, Fallowfield, Richmond, Brockville, Ottawa 5+3, plus L0) | **done**: track.js tracks, routes with switch_positions (track-routes/1.0.0), edge ids = geometry.json; JS = Python tested | §8.3 |
| 4 | Corridor station GLB status | **done (report)**: all three AWAITING VISUAL REVIEW with **no renders yet** and no approval; v1 Ottawa approved and unchanged; rev2 does not replace v1 unless the founder approves it; LOD0 < 500 m, LOD2 beyond | §8.4 |
| 5 | Block-signal mast with lamp node names | **partial**: approved `signal.generic-mast-3` + 64 placements at B01–B32; lamps are materials (`sig_lamp_*`), not nodes; a lamp-node variant would need re-approval | §8.5 |
| Spec-driven GTA stations: 42 more (Lakeshore, Barrie, Richmond Hill, Stouffville, Milton lines) | GENERATED (AWAITING VISUAL REVIEW; layouts assumed, not surveyed) |
| GO and VIA yards (8): specs, planning model, GLB LOD0-2, renders | GENERATED (AWAITING VISUAL REVIEW; track plan assumed; facts sourced) |
| Not built: Kennedy, Acton, Courtice, Bowmanville; other layovers | NOT STARTED |
| gta.brampton | FOUNDER APPROVED (visual, 2026-12-07); engineering NOT VALIDATED |
| Stations Kennedy, Acton, Courtice, Bowmanville; 19 yards in total | GENERATED (AWAITING VISUAL REVIEW) |
