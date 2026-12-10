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
| Corridor simulation and train control | corridor session(s) | `corridor/`, `corridor_demo/`, `site/corridor-demo/`, `scripts/*corridor*`, `scripts/ottawa_*.py`, `experiments/results/corridor_sim.md`, `experiments/results/ottawa_*` |
| Connected network (Ottawa - Toronto Union - Sarnia) | corridor expansion session | `railnet/`, `scripts/fit_railnet_speeds.py`, `scripts/run_railnet_sim.py`, `scripts/export_railnet.py`, `tests/railnet/`, `docs/RAILNET.md` |
| Passengers | passengers session | `passengers/`, `generators/people/`, `station_equipment.py`, `station_surroundings.py`, `viewer/js/passengers*.js` |
| Yards | stations session | `generators/infrastructure/yard_*.py`, `specifications/stations/yards/`, `assets/stations/yards/`, `docs/YARDS.md` |
| Evidence registry (workstream D) | integration session (station-side feed: stations session) | station parameters feed `specifications/stations/evidence_registry.json` |
| Shared registries, cross-workstream conflicts | lead integration session | see list above, plus `scripts/build_manifest.py` (generates `assets/manifest.json` and `ASSET_REGISTRY.md`), `docs/INTERFACE.md`, `docs/DOWNSTREAM_GUIDE.md`, `docs/INTEGRATION_REPORT.md`, `.github/workflows/`, `requirements-ci.txt` |

Rules: previously approved vehicle GLBs are not modified silently (`approval.json` digests). A session that needs a
change in another session's files files a request in `HANDOFFS.md` instead of editing.

Integration 2026-12-09 (`claude/integration-v0.2`): `ASSET_REGISTRY.md` and `assets/manifest.json` are now generated; edit metadata and run `scripts/build_manifest.py` instead of editing them (scripts that update their own manifest rows, such as `build_track_models.py`, keep working: rows are preserved). Cross-owner edits made by the integration session are listed in `docs/INTEGRATION_REPORT.md` section 7.
