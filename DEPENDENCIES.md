# Cross-workstream dependencies

| from | needs | from | status |
|---|---|---|---|
| A stations | GO and UP Express vehicle geometry for platform gaps (H-006) | C rolling stock | GO MP40, BiLevel coach and cab car now AVAILABLE (2026-12-09); UP Express still BLOCKED; GO gaps not yet computed |
| A stations | independent-bogie clearance function (H-002) | B physics | DONE 2026-12-07 (`platform_extent`) |
| A stations | Track Standards Table 19-7 / s19.5.2 and DS-04 mini-platform drawings | founder / documents | OPEN (OI-1) |
| A stations | registry rows for `gta.brampton` (H-001) | integration | DONE 2026-12-07 |
| B physics | platform geometry per category and `baselines.json` | A stations | AVAILABLE |
| B physics | confirmed Venture skirt height (H-003) | C rolling stock | OPEN |
| D evidence | per-session parameter feeds | A, B, C | A available (`evidence_registry.json`); B, C not yet |
| D demo | three.js (MIT), vendored in corridor_demo/vendor/three | corridor demo | AVAILABLE |
| RailOps, TransitOps | assets, specs, geometry, positions, doors, platforms, nav networks, yards, signalling, telemetry | integration | AVAILABLE: docs/INTERFACE.md 1.0.0, docs/DOWNSTREAM_GUIDE.md |
| C rolling stock | Blender run for BiLevel cab car doors (H-043) | rolling stock | OPEN |
| RailOps | connected network export (railnet) | corridor expansion | AVAILABLE: railnet/data/export/network.json, docs/RAILNET.md |
| corridor expansion | NRWN geometry and VIA GTFS for the new lines | founder / admin (H-045) | BLOCKED: hosts not reachable |
