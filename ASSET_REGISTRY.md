# Asset registry

| asset id | kind | spec | generator | visual status | geometric | physical spec | notes |
|---|---|---|---|---|---|---|---|
| via-rail.siemens-scv42 | locomotive | ✔ | generators/vehicles/charger.py | FOUNDER APPROVED (2026-12-06) | GENERATED (dimension checks pass) | ✔ (partly ESTIMATED) | visual baseline for fleet |
| via-rail.siemens-venture-coach | coach | ✔ | — | NOT STARTED | NOT STARTED | ✔ (mass discrepancy D-1) | unblocked — next |
| via-rail.siemens-venture-cab-car | cab car | ✔ | — | NOT STARTED | NOT STARTED | ✔ (mass ESTIMATED) | unblocked — next |
| track.ballasted-standard | infrastructure | — | generators/infrastructure/track.py | GENERATED | GENERATED | n/a | generic 115RE-class rail, concrete ties |

Machine-readable: `assets/manifest.json`. Per-asset metadata: `assets/vehicles/<id>/metadata.json`.

## Open discrepancies
* **D-1** Venture coach mass (spec 50.8 t) vs published trainset weight 524.9 t — not reconcilable with the
  documented composition; see the coach specification notes.
