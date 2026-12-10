# Reproducible environment

Integration v0.2 (2026-12-09) was tested in this environment; CI (`.github/workflows/ci.yml`) installs the same pins.

| component | version | notes |
|---|---|---|
| Python | 3.13.18 (CI: 3.13; `pyproject.toml` requires >= 3.11) | |
| numpy / scipy | 2.5.3 / 1.18.1 | `pyproject.toml` minimums: numpy >= 1.26, scipy >= 1.11 |
| jsonschema (+ referencing, jsonschema-specifications, rpds-py, attrs) | 4.26.0 (0.37.0, 2025.9.1, 2026.6.3, 26.1.0) | schema validation |
| pytest | 9.1.1 | |
| matplotlib | 3.11.2 | experiments only |
| setuptools | 84.2.1 | editable install without build isolation |
| Node.js | 22.23.5 (CI: 22) | JavaScript cross-checks (`viewer/tools/*.mjs`) |
| Blender (`bpy`) | 5.3.0 used by generators (metadata `blender`) | **not** in CI or in the integration environment |

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-ci.txt
pip install --no-deps --no-build-isolation -e .
python -m pytest -q
```

## Without Blender
Tests that build geometry import `bpy` and **skip** when it is absent (`pytest -rs` lists them; 20 skips in the
integration run). Nothing that needs Blender is claimed as tested by CI. Generating GLBs, renders, the BiLevel cab
car doors variant and station surroundings requires Blender 5.3 (`.venv/bin/python` with `bpy`).

Pure planning code that lives in modules importing `bmesh` (e.g. `generators/infrastructure/station_generic.plan`)
can be run for **data generation only** with import-only stubs on `PYTHONPATH` (any use of a Blender object raises).
The integration used this for passenger walking networks and corridor runs and verified it by regenerating existing
outputs byte-for-byte. Stubs must never be used to build or export geometry.

## Numerical reproducibility
Results are deterministic for a given environment. Floating-point results can differ in the last digit between
numpy/scipy builds; regression tests compare such values to a relative tolerance of 1e-9, not bit-for-bit.
