# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build a self-contained static folder of the corridor demo for copying into another site.

usage: python scripts/bundle_corridor_demo.py [outdir]     (default site/corridor-demo)
Copies corridor_demo/, its recorded runs and only the GLBs it loads (assets/exports/glb/...). Needs no server code.
"""
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "site" / "corridor-demo"
if out.exists():
    shutil.rmtree(out)
src = REPO / "corridor_demo"
shutil.copytree(src, out, ignore=shutil.ignore_patterns("__pycache__"))
app = (out / "app.js").read_text()
assert 'const ROOT = "..";' in app
(out / "app.js").write_text(app.replace('const ROOT = "..";', 'const ROOT = "./assets";'))
geom = json.loads((src / "data" / "geometry.json").read_text())
need = set()
for c in geom["cps"].values():
    if c.get("station"):
        need |= {c["station"]["glb"].replace("{lod}", str(l)) for l in (0, 2)}
for f in (src / "data").glob("run-*.json"):
    for car in json.loads(f.read_text())["consist"]["cars"]:
        need |= {f"exports/glb/{car['spec']}.lod{l}.glb" for l in (1, 2)}
for rel in sorted(need):
    dst = out / "assets" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / rel, dst)
for n in ("NOTICE", "LICENSE"):
    if (REPO / n).exists():
        shutil.copy2(REPO / n, out / n)
(out / "README.txt").write_text(
    "Brockville - Smiths Falls - Ottawa corridor demo (RailwayAssets by Tophacks, CC BY-NC-SA 4.0; three.js MIT in vendor/).\n"
    "Software-simulated; geometry estimated from NRWN centre-lines; track layout, speeds and signalling ASSUMED; not an operating timetable.\n"
    "Static files only: copy this folder anywhere under a web root and open index.html over http(s) (file:// will not work).\n"
    "Keep the attribution; commercial use needs a separate licence from Tophacks.\n")
print(f"{out}: {sum(p.stat().st_size for p in out.rglob('*') if p.is_file()) / 1e6:.1f} MB, {len(need)} GLBs")
