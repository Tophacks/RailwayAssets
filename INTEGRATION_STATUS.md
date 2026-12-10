# Integration status (2026-12-09)

Owned and rewritten by the **lead integration session** on `claude/integration-v0.2` (not yet merged; awaiting founder
review). Details: `docs/INTEGRATION_REPORT.md`. Every engineering item is PROVISIONAL and NOT empirically validated.

| workstream | item | status |
|---|---|---|
| integration | Branches `go-rolling-stock`, `stations-gta`, `corridor-ottawa` | MERGED into `claude/integration-v0.2`; `physics-advanced`, `stations-ottawa`, `turnouts-signalling` verified already contained |
| integration | Central manifest and registry | REBUILT: 130 assets, 5 consists, 0 unregistered GLBs; `scripts/build_manifest.py --check` in CI |
| integration | Downstream interface | `docs/INTERFACE.md` 1.0.0 (tested), `docs/DOWNSTREAM_GUIDE.md` |
| integration | CI | `.github/workflows/ci.yml` (8 jobs), validated locally; first GitHub run pending |
| A stations | 63 GTA station specs (62 built + Union schematic) | GENERATED; `gta.brampton` FOUNDER APPROVED (visual); others AWAITING VISUAL REVIEW; arrangements ASSUMED (OI-9, OI-11) |
| A stations | 19 GO/VIA yards + planning model | GENERATED, AWAITING VISUAL REVIEW; planner fixed for mixed lengths and failed plans (D-Y1, D-Y2) |
| A stations | Corridor stations (Ottawa v1 approved; rev2, Smiths Falls, Fallowfield, Brockville) | Ottawa v1 FOUNDER APPROVED and unchanged; others AWAITING VISUAL REVIEW; curved-track residual (OI-I2) |
| A stations | Evidence registry | REGENERATED from merged specs (1,057 entries) |
| B physics | Longitudinal and advanced physics, clearance | unchanged by the integration; cant, suspension, sway OPEN (OI-6) |
| C rolling stock | SCV-42, Venture coach and cab car, MP40PH-3C, BiLevel coach and cab car | all 6 FOUNDER APPROVED, digests MATCH; BiLevel cab car has no doors variant (OI-I4) |
| C rolling stock | Consists | 5: Venture 6 (2), GO illustrative 10, GO push-pull 10 and 12 |
| passengers | Walking networks and agents | 66 stations (46 added); surroundings GLBs for 20 (OI-I3) |
| corridor | Brockville - Ottawa simulation | runs regenerated with the merged engine (IR-C1); TransitOps export unchanged + `best_fit` |
| signalling | Interlocking, aspects, Ottawa signal plan | generic and ASSUMED |
| corridor expansion | Connected network Ottawa - Toronto Union - Sarnia (`railnet`) | GENERATED: sourced chainage, schematic geometry, ASSUMED layout/signalling; export rail-network/1.0.0; interface 1.1.0 (docs/RAILNET.md) |

## TransitOps corridor requests (2026-12-08)
Details in docs/TRANSITOPS_INTERFACE.md section 8. Illustrative model only; not VIA Rail operations or infrastructure.

| # | Request | Status | Where |
|---|---|---|---|
| 1 | One commit with corridor data + doors/train position/terminal work | **done**: `claude/corridor-ottawa` merged (b9f45cf); no paths moved; imported corridor files byte-identical to 5ac95d6 | §8.1 |
| 2 | Station placement contract + platform faces | **done** for Ottawa rev2, Smiths Falls, Fallowfield (u/v/mirror, CP frame, top-of-rail datum, glTF matrix, faces with evidence labels). **Partial** for Brockville: no station model or spec exists; faces exported from the ASSUMED corridor platforms, island P2 conflicts with the 4.5 m track spacing. Ottawa and Smiths Falls GLBs are straight on curved track: up to 1.6 m (Ottawa west platform end) and 0.67 m off (`station.fit`); **2026-12-09:** additive `station.best_fit` placement reduces this to 0.78 m (OTT) and 0.34 m (SF); a curved model is still needed (OI-I2) | §8.2, `corridor/data/transitops/<CP>.routes.json` |
| 3 | Per-track geometry and routes (SF, Dwyer Hill, Fallowfield, Richmond, Brockville, Ottawa 5+3, plus L0) | **done**: track.js tracks, routes with switch_positions (track-routes/1.0.0), edge ids = geometry.json; JS = Python tested | §8.3 |
| 4 | Corridor station GLB status | **done (report)**: all three AWAITING VISUAL REVIEW with **no renders yet** and no approval; v1 Ottawa approved and unchanged; rev2 does not replace v1 unless the founder approves it; LOD0 < 500 m, LOD2 beyond | §8.4 |
| 5 | Block-signal mast with lamp node names | **partial**: approved `signal.generic-mast-3` + 64 placements at B01–B32; lamps are materials (`sig_lamp_*`), not nodes; a lamp-node variant would need re-approval | §8.5 |
