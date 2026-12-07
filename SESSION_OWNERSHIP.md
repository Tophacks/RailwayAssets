# Session ownership

Created by the **stations session** on 2026-12-07 from the founder directive of that date and the original per-session
write-scope briefs. Ownership below is what this session knows; the **lead integration session** owns this file and
should correct it. Shared registry files (`assets/manifest.json`, `ASSET_REGISTRY.md`, `references/sources.json`,
`CHANGELOG.md`, `ROADMAP.md`, `VALIDATION.md`): append only, edit only your own rows/sections, never reformat.

| subsystem | owner | paths (this list is only what is known to the stations session) |
|---|---|---|
| Station architecture and infrastructure (workstream A) | stations session | `generators/infrastructure/` (station_*, union_*), `specifications/stations/`, `references/stations/`, `assets/stations/`, `exports/glb/stations/`, `renders/stations/`, `scripts/*station*.py`, `tests/infrastructure/`, `docs/STATIONS.md` |
| Railway engineering and physics (workstream B) | physics/geometry session | `physics/`, `geometry/` (incl. `geometry/clearance.py`), `src/railwayassets/physics`, `experiments/` |
| Rolling stock (workstream C) | rolling-stock session | `generators/vehicles/`, `assets/vehicles/`, approved `exports/glb/*.glb`, `renders/charger`, `renders/venture-*` |
| Viewer | viewer session | `viewer/` |
| Evidence registry (workstream D) | integration session (station-side feed: stations session) | station parameters feed `specifications/stations/evidence_registry.json` |
| Shared registries, cross-workstream conflicts | lead integration session | see list above |

Rules: previously approved vehicle GLBs are not modified silently (`approval.json` digests). A session that needs a
change in another session's files files a request in `HANDOFFS.md` instead of editing.
