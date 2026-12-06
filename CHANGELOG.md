# Changelog

## 0.1.0-dev — engineering foundation (unreleased)
### Licensing
- Repository licensed CC BY-NC-SA 4.0, © 2026 Tophacks: attribution to Tophacks required; commercial use
  only under a separate licence (NOTICE, COMMERCIAL-LICENSING.md). SPDX headers in all source files;
  copyright embedded in GLB `asset.copyright` and asset metadata.
- Founder approval now bound to a GLB content digest (geometry, materials, hierarchy), so embedding the
  copyright string did not change the approved content.
### Approved
- SCV-42 visual baseline FOUNDER APPROVED (2026-12-06); approval bound to the exported GLB hashes.
### Added
- Physics engine `railwayassets.physics`: L1 and L2 longitudinal models, diesel-electric traction,
  pneumatic + dynamic braking, Davis/gradient/curve resistance, Curtius–Kniffler adhesion with rail
  conditions, couplers, energy accounting, four integrators, simulation API with save/restore/telemetry.
- Track geometry `railwayassets.geometry`: straights, arcs, clothoids, vertical curves, cant, vehicle pose.
- JSON schemas and specifications: SCV-42 locomotive, Venture coach, Venture cab car, two consists,
  two liveries; source registry with provenance status per parameter.
- Blender generator for the Siemens Charger SCV-42 (unbranded), bogie and track generators, PBR material
  library with role-based liveries; GLB LOD0–2 export with metadata; 10-view render set and 3 photo
  comparisons.
- Browser viewer + L1 physics lab (three.js) with JS↔Python cross-check tests.
- Experiments A (acceleration), B (braking), D (rail conditions), H (numerical convergence).
