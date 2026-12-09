# Asset registry

| asset id | kind | spec | generator | visual status | geometric | physical spec | notes |
|---|---|---|---|---|---|---|---|
| via-rail.siemens-scv42 | locomotive | ✔ | generators/vehicles/charger.py | FOUNDER APPROVED (2026-12-06) | GENERATED (dimension checks pass) | ✔ (partly ESTIMATED) | visual baseline for fleet |
| via-rail.siemens-venture-coach | coach | ✔ | generators/vehicles/venture.py | FOUNDER APPROVED (2026-12-06) | GENERATED (dimension checks pass) | ✔ (mass 50.8 t, founder-confirmed) | renders/venture-coach/REVIEW.md |
| via-rail.siemens-venture-cab-car | cab car | ✔ | generators/vehicles/venture.py | FOUNDER APPROVED (2026-12-06) | GENERATED (dimension checks pass) | ✔ (mass 50,802 kg, founder-supplied) | cab = SCV-42 nose; renders/venture-cab-car/REVIEW.md |
| track.ballasted-standard | infrastructure | — | generators/infrastructure/track.py | GENERATED | GENERATED | n/a | generic 115RE-class rail, concrete ties |
| via-rail.ottawa-station-generic | station | ✔ (counts sourced; all dimensions ESTIMATED or BLOCKED) | generators/stations/ottawa.py | FOUNDER APPROVED (2026-12-07) | GENERATED (dimension checks pass) | n/a | generic unbranded kit after the Tremblay Rd layout; docs/STATIONS_OTTAWA.md |

Machine-readable: `assets/manifest.json`. Per-asset metadata: `assets/vehicles/<id>/metadata.json`.

## Open discrepancies
* **D-1** Resolved for model inputs: coach 50.8 t and cab car 50,802 kg, both founder-confirmed (2026-12-06).
  The published trainset weight (524.9 t) is still not reproduced by them and is recorded, not used.
| go-transit.mp40ph-3c | locomotive | ✔ | generators/vehicles/mp40.py | FOUNDER APPROVED (2026-12-07) | GENERATED (dimension checks pass) | ✔ (secondary sources; HEP/dynamic brake BLOCKED) | renders/go-mp40ph-3c/REVIEW.md |
| go-transit.bilevel-coach | coach | ✔ | generators/vehicles/bilevel.py | FOUNDER APPROVED (2026-12-07) | GENERATED (dimension checks pass) | ✔ (Wikipedia values; truck centres estimated) | renders/go-bilevel-coach/REVIEW.md |
| go-transit.bilevel-cab-car | cab car | ✔ | generators/vehicles/bilevel.py | FOUNDER APPROVED (2026-12-07) | GENERATED (dimension checks pass) | ✔ (infobox mass 50,910 kg) | renders/go-bilevel-cab-car/REVIEW.md |


| track.turnout-up-no8-136lb-lh / -no15-136-141lb-lh / -no20-136-141lb-lh | turnouts | — | generators/infrastructure/track/turnout_model.py | FOUNDER APPROVED (2026-12-07) | GENERATED | partly ESTIMATED | UP standard drawings (not AREMA); docs/TRACK_AND_SIGNALLING.md |
| gta.brampton | station | ✔ | generators/infrastructure/station_brampton.py | FOUNDER APPROVED (2026-12-07) | GENERATED (dimension checks pass) | — (Metrolinx standards; layout ESTIMATED) | renders/stations/gta.brampton |
| signal.generic-mast-3 / signal.generic-dwarf-2 | signals | — | generators/infrastructure/signals/signal_model.py | FOUNDER APPROVED (2026-12-07) | GENERATED | ESTIMATED | generic, unbranded |

## Variants
| asset id | variant | files | status | notes |
|---|---|---|---|---|
| via-rail.siemens-venture-coach / -cab-car | doors | exports/glb/<id>.doors.lod{0,1,2}.glb | AWAITING VISUAL REVIEW | door leaves as nodes `<P>_door_<L\|R>_1`; contract in metadata `doors` (v1.0.0); approved exports unchanged |
| go-transit.bilevel-coach | doors | exports/glb/go-transit.bilevel-coach.doors.lod{0,1,2}.glb | AWAITING VISUAL REVIEW | doorways `BLC_door_<L\|R>_<1\|2>` with panels `_a`/`_b`; contract v1.1.0 in metadata `doors`; base exports unchanged |
| platform.generic-side | metrolinx-127, level-610 | exports/glb/stations/platform.generic-side.<variant>.glb | GENERATED | standalone side platform, canopy as a separate node; data assets/stations/platform.generic-side/ |
| terminal.generic-union-style | n6 (any N by script) | exports/glb/stations/terminal.generic-union-style.n6.glb | GENERATED | N-track terminal, layout data assets/stations/terminal.generic-union-style/layout.n6.json; not a real station |
| terminal.generic-union-style | throat (n6) | assets/stations/terminal.generic-union-style/throat.n6.json | GENERATED | ladder routes approach → T1..TN (No. 8 by default), data only |
| track.standard-ballasted | straight-50m | exports/glb/track/track.standard-ballasted.straight-50m.glb | GENERATED | tileable generic track; metadata assets/infrastructure/track.standard-ballasted/; section spec specifications/track/standard_track_section.json |
| person.generic / -suitcase / -backpack / person.staff | lod0 + walk clip | exports/glb/people/<id>.glb | AWAITING VISUAL REVIEW | simple unbranded figures, assumed proportions; metadata assets/people/<id>/; renders/people/REVIEW.md |
| equipment.departure-board / platform-display / pa-speaker / staff-post / wayfinding-sign | lod0 | exports/glb/equipment/<id>.glb | AWAITING VISUAL REVIEW | generic, blank screens with UVs; assumed dimensions; renders/station-equipment/REVIEW.md |
| surroundings.<station> (20 stations) | lod0 | exports/glb/surroundings/<station>.glb | AWAITING VISUAL REVIEW | generic plaza, parking, street, trees, furniture and equipment; assumed; index passengers/data/surroundings.json; renders/station-surroundings/REVIEW.md |
