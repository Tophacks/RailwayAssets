# RailwayAssets

Procedural railway assets, track geometry and deterministic train physics, built from documented
specifications. v0.1 is the engineering foundation: a physics engine verified against analytic solutions,
and a visual baseline locomotive (Siemens Charger, VIA Rail SCV-42, unbranded) **awaiting founder visual
review** before the fleet is expanded.

> Nothing here is EMPIRICALLY VALIDATED. Physics results are model outputs with partly estimated
> parameters; 3D models are reconstructed from public photographs and data sheets, not manufacturer CAD.

## Layout
| path | contents |
|---|---|
| `physics/` | `railwayassets.physics` — L1/L2 longitudinal dynamics, traction, braking, adhesion, couplers, energy, API |
| `geometry/` | `railwayassets.geometry` — alignments (straights, arcs, clothoids, vertical curves, cant), vehicle pose |
| `src/railwayassets/` | package root, specification registry and schema validation |
| `specifications/` | vehicle, consist and livery JSON (every parameter has value, unit, status, sources) |
| `schemas/` | JSON Schemas |
| `references/` | source registry, SCV-42 photo list and reference sheet |
| `generators/` | Blender (bpy) generators: body surface toolkit, materials, Charger, bogie, track |
| `scripts/` | build/export, render, comparison and data-export scripts |
| `exports/glb/` | GLB LOD0–2 (Git LFS) |
| `assets/` | manifest and per-asset metadata |
| `renders/charger/` | review renders, comparison sheets, render manifest |
| `viewer/` | three.js viewer + browser physics lab |
| `experiments/` | reproducible experiments A, B, D, H and their results |
| `tests/` | pytest suite (physics, geometry, assets, JS cross-check) |

## Quick start
```bash
uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -e ".[dev,blender,experiments]"
.venv/bin/python -m pytest                       # all tests
.venv/bin/python scripts/build_charger.py        # GLB LODs + metadata (+ dimension checks)
.venv/bin/python scripts/render_charger.py       # review renders (Cycles CPU, several minutes)
.venv/bin/python experiments/run_experiments.py  # experiments A B D H
python3 -m http.server 8000                      # then open http://localhost:8000/viewer/
```

```python
from railwayassets.physics.api import Simulation
from railwayassets.geometry.alignment import Alignment
sim = Simulation.from_ids("via-rail.venture-standard-6", track=Alignment.straight(20000, gradient=0.005))
sim.set_throttle(1.0); sim.advance(120.0)
print(sim.velocity() * 3.6, "km/h", sim.energy()["fuel_volume_L"], "L")
```

## Documents
[ROADMAP](ROADMAP.md) · [ASSET_REGISTRY](ASSET_REGISTRY.md) · [PHYSICS_SPECIFICATION](PHYSICS_SPECIFICATION.md) ·
[VISUAL_STANDARDS](VISUAL_STANDARDS.md) · [VALIDATION](VALIDATION.md) · [CHANGELOG](CHANGELOG.md) ·
[COORDINATES](docs/COORDINATES.md) · [Licence status](LICENSE_PENDING.md)

## Branding
Manufacturer and operator names identify the prototypes only. No logos, wordmarks or registered graphics
are reproduced; the VIA-inspired livery uses colours only, and a generic unbranded livery is provided.
