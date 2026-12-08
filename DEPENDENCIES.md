# Cross-workstream dependencies

| from | needs | from | status |
|---|---|---|---|
| A stations | GO and UP Express vehicle geometry for platform gaps (H-006) | C rolling stock | BLOCKED for those vehicles; SCV-42 and Venture checked |
| A stations | independent-bogie clearance function (H-002) | B physics | DONE 2026-12-07 (`platform_extent`) |
| A stations | Track Standards Table 19-7 / s19.5.2 and DS-04 mini-platform drawings | founder / documents | OPEN (OI-1) |
| A stations | registry rows for `gta.brampton` (H-001) | integration | DONE 2026-12-07 |
| B physics | platform geometry per category and `baselines.json` | A stations | AVAILABLE |
| B physics | confirmed Venture skirt height (H-003) | C rolling stock | OPEN |
| D evidence | per-session parameter feeds | A, B, C | A available (`evidence_registry.json`); B, C not yet |
| D demo | three.js (MIT), vendored in corridor_demo/vendor/three | corridor demo | AVAILABLE |
