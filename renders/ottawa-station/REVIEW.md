# Generic Ottawa station: visual review

Status: **FOUNDER APPROVED** 2026-12-07 (reply "Approved all"; known differences accepted as-is; interior not in scope). Bound to the export digests in `assets/stations/via-rail.ottawa-station-generic/approval.json`; any geometry change needs re-approval. Rendered by `scripts/render_station_ottawa.py` (Cycles CPU, 48 samples,
OIDN, AgX; settings in `render_manifest.json`). The generating agent looked at 01, 02, 03, 04, 05 and 06; 07 was rendered but not inspected.
This is a generic parametric model; all dimensions are ESTIMATED or BLOCKED (see `docs/STATIONS_OTTAWA.md`). It was not compared with any photograph.

| Shot | Content |
|---|---|
| 01_plan | orthographic plan |
| 02_overview | oblique overview: platforms, canopies, ramp well, building |
| 03_building | building massing: glass skin, Vierendeel trusses, piers, roof deck |
| 04_platforms | platform level with the approved Venture coach and SCV-42 on track 3 (scale only) |
| 05_spiral_ramp | spiral ramp well from above |
| 06_cutaway | no ground: walkway under the platforms and the ramp |
| 07_canopy_core | canopy columns, stair head and elevator tower |

## Known differences / weaknesses (for the founder to accept or reject)
1. The building is a massing of the *described* structural idea, not the real facade or roofline; the roof deck is a plain slab.
2. The ramp's outer wall is built from flat panels, so gaps and facets show on close inspection; the ramp has no ceiling or lighting detail.
3. Ground is a flat green plane with a hole at the ramp; it is a render aid and not in the GLB.
4. The platform-to-track assignment is illustrative; the real one is BLOCKED.
5. Materials are generic (concrete, dark glass, dark steel); the yellow band is a plain edge strip with no markings or text.
6. The stair heads are plain boxes with dark panels, not detailed stairs or escalators.
