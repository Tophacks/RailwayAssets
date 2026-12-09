# Engineering decisions

Each entry: decision, who authorised it, date, evidence status. Only decisions recorded here are binding across sessions.

| id | decision | authorised | evidence |
|---|---|---|---|
| ED-1 | Platform category baselines (127/1,632; 254/1,632; UP Express 1,220/1,791 and 1,220/1,730; mini-platform 533/1,988) are provisional development baselines; they are not verified as-built and not a compliance claim (CN, VIA or other owners not reviewed). Stored with evidence class in `specifications/stations/baselines.json`. | founder 2026-12-07 | 127/1,632 class 2 (documents read); others class 7 (OI-1) |
| ED-2 | Island platform planning width 7.8 m supersedes 7.4 m. | founder 2026-12-07 | DS-04 R02 Table 5-1 clause b ii (read, class 2) |
| ED-3 | Side platform 4.9 m, length 315 m, tactile strip 0.610 m for planning. | founder 2026-12-07 | DS-04 R02 Table 5-1 (class 2); strip width from Level Boarding Part 1 Rev 01 |
| ED-4 | Brampton track spacing stays 4.5 m, explicitly ASSUMED. | founder 2026-12-07 | none |
| ED-5 | Evidence classes 1-7 (as-built, standard, manufacturer, photogrammetric, engineering estimate, assumed, unknown). A standard is not as-built proof. | founder 2026-12-07 | `evidence_registry.json` |
| ED-6 | Clearance results are labelled static, kinematic or dynamic; the station gap reports are kinematic only. Simulated geometric interference is not described as a verified real-world collision risk. | founder 2026-12-07 | `PLATFORM_GAPS.md` |
| ED-7 | CC BY-SA photographs may be shown downsized in comparison sheets with author, source URL, licence version, cropping/resizing disclosure and share-alike respected; they are never bundled as repository assets. | founder 2026-12-07 | `references/stations/photos.json` |
| ED-8 | Visual approval is bound to export content digests; a material change needs renewed approval. Brampton: development baseline approved, final visual approval pending. Production release not approved. | founder 2026-12-07 | `approval.json` rule |
| ED-9 | Station kit is reusable: station-specific meshes are avoided; per-face height/offset/width, curves, subdivisions and double berthing are parameters. | founder 2026-12-07 | `station_kit.py`, `union_layout.py` |

## ED 2026-12-07: platform baselines verified by the founder
The founder reports that the source documents verify the 254 mm / 1,632 mm, UP Express 1,220/1,791 and 1,220/1,730 mm, and mini-platform 533/1,988 mm values as stated.
`baselines.json` now records them as evidence class 2 (status sourced, source `founder-verification-2026-12-07`). The documents themselves (Track Standards Table 19-7, DS-04 MINI-001..003)
were not supplied to this repository, so their names/revisions are still to be recorded. Per-station specs that cite `founder-directive-2026-12-07` keep that citation (the values are unchanged).
The DS-04 island rule (7.8 m width vs 10.67 m spacing, H-005) has NOT been decided: the founder's answer did not state which governs; generators keep 7.8 m width / 11.064 m derived spacing.
