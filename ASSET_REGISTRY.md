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
