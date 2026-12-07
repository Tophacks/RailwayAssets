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
