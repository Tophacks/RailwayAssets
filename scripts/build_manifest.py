# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Rebuild the central asset manifest (assets/manifest.json) and ASSET_REGISTRY.md from the per-asset metadata.

    python3 scripts/build_manifest.py            # write both files
    python3 scripts/build_manifest.py --check    # exit 1 if either file is out of date or inconsistent

Rules (integration 2026-12-09):
* Every existing manifest row and field is kept (other scripts, e.g. build_track_models.py, edit their own rows);
  rows are added for every assets/**/metadata.json not yet listed. Nothing is removed silently: a row whose metadata
  disappeared is reported as an error.
* Every row gets a ``classification`` with SEPARATE axes, never merged into one word:
    visual                    FOUNDER APPROVED | AWAITING VISUAL REVIEW | GENERATED (no visual review requested)
    approval_digest           MATCH | MISMATCH | NO APPROVAL      (approval.json content digests vs the exports)
    mathematical_verification PASS (n/n dimension checks) | FAIL (...) | NONE RECORDED
    software_tests            the test modules that exercise the asset family
    engineering               PROVISIONAL (+ basis)            (no asset has verified as-built engineering data)
    empirical_validation      NOT VALIDATED | <metadata value>  (nothing is validated against measurements)
* ``status`` (legacy field) stays the visual status so existing consumers keep working.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO)]

from railwayassets.glb import content_digest  # noqa: E402
from railwayassets.registry import INTERFACE_VERSION  # noqa: E402

MANIFEST = REPO / "assets" / "manifest.json"
REGISTRY_MD = REPO / "ASSET_REGISTRY.md"
SCHEMA_VERSION = "0.2.0"

KIND = {"station": "station", "yard": "yard", "station-equipment": "equipment", "person": "person", "turnout": "turnout",
        "signal": "signal", "locomotive": "locomotive", "passenger-coach": "coach", "passenger-cab-car": "cab_car",
        None: "track"}
EXTRA = [
    ("platform.generic-side", "platform",
     ["exports/glb/stations/platform.generic-side.metrolinx-127.glb", "exports/glb/stations/platform.generic-side.level-610.glb"],
     ["assets/stations/platform.generic-side/"], "GENERATED (no visual review requested)", "standalone generic side platform, category baselines (ED-1)"),
    ("terminal.generic-union-style", "station",
     ["exports/glb/stations/terminal.generic-union-style.n6.glb"],
     ["assets/stations/terminal.generic-union-style/"], "GENERATED (no visual review requested)", "N-track generic terminal; not a real station"),
    ("gta.toronto-union.schematic", "station",
     ["exports/glb/stations/gta.toronto-union.schematic.lod0.glb"],
     ["specifications/stations/gta.toronto-union.json"], "IN PROGRESS (schematic)", "assumed dimensions; as-built unknown (OI-5)"),
]
TESTS = {
    "locomotive": ["tests/assets/test_glb.py", "tests/assets/test_go_assets.py", "tests/assets/test_approvals.py"],
    "coach": ["tests/assets/test_glb.py", "tests/assets/test_go_assets.py", "tests/assets/test_doors.py",
              "tests/assets/test_bilevel_doors.py", "tests/assets/test_consist_door_compatibility.py"],
    "cab_car": ["tests/assets/test_glb.py", "tests/assets/test_go_assets.py", "tests/assets/test_doors.py",
                "tests/assets/test_consist_door_compatibility.py"],
    "station": ["tests/infrastructure", "tests/stations", "tests/passengers/test_passengers.py"],
    "yard": ["tests/infrastructure/test_yards.py", "tests/infrastructure/test_yard_integration_defects.py"],
    "turnout": ["tests/geometry", "tests/assets/test_approvals.py"],
    "signal": ["tests/signalling", "tests/assets/test_approvals.py"],
    "track": ["tests/geometry"],
    "person": ["tests/passengers/test_people_equipment.py"],
    "equipment": ["tests/passengers/test_people_equipment.py"],
    "platform": ["tests/infrastructure"],
}
ENGINEERING_BASIS = {
    "locomotive": "manufacturer/secondary-source dimensions; some physical parameters ESTIMATED or BLOCKED",
    "coach": "secondary-source dimensions; door positions and some parameters ESTIMATED",
    "cab_car": "secondary-source dimensions; cab front ESTIMATED from photographs",
    "station": "platform values from standards or ESTIMATED; arrangement and lengths largely ASSUMED (OI-9, OI-11)",
    "yard": "track plan, counts and dwell ASSUMED; some facts sourced (OI-12)",
    "turnout": "UP standard drawings (not AREMA); some values ESTIMATED",
    "signal": "generic, unbranded; dimensions ESTIMATED",
    "track": "generic 115RE-class section; dimensions from the section spec",
    "person": "simple figures with ASSUMED proportions",
    "equipment": "generic equipment with ASSUMED dimensions",
}


def rel(p: Path) -> str:
    return str(p.relative_to(REPO))


def glb_files(meta: dict, row: dict | None) -> list[str]:
    files = [l["file"] for l in meta.get("lods", []) if isinstance(l, dict) and "file" in l]
    if not files and isinstance(meta.get("glb"), dict) and "file" in meta["glb"]:
        files = [meta["glb"]["file"]]
    if not files and isinstance(meta.get("glb"), list):
        files = list(meta["glb"])
    if not files and row:
        files = list(row.get("glb", []))
    return files


def visual_of(meta: dict) -> str:
    v = meta.get("validation")
    s = (v.get("visual") if isinstance(v, dict) else None) or meta.get("status") or "GENERATED"
    return s if s in ("FOUNDER APPROVED", "AWAITING VISUAL REVIEW") else "GENERATED (no visual review requested)"


def approval_of(asset_dir: Path, meta: dict, files: list[str]) -> tuple[str, str | None]:
    p = asset_dir / "approval.json"
    if not p.exists():
        return "NO APPROVAL", None
    a = json.loads(p.read_text())
    want = a.get("approved_content_digest", {})
    for i, f in enumerate(files):
        lvl = str(i)
        for l in meta.get("lods", []):
            if isinstance(l, dict) and l.get("file") == f and "level" in l:
                lvl = str(l["level"])
        fp = REPO / f
        if lvl not in want or not fp.exists() or content_digest(fp.read_bytes()) != want[lvl]:
            return "MISMATCH", rel(p)
    return "MATCH", rel(p)


def math_of(meta: dict) -> str:
    dc = meta.get("dimension_checks") or []
    if not dc:
        return "NONE RECORDED"
    ok = sum(1 for c in dc if c.get("passed"))
    return f"PASS ({ok}/{len(dc)} dimension checks)" if ok == len(dc) else f"FAIL ({len(dc) - ok}/{len(dc)} dimension checks failed)"


def empirical_of(meta: dict) -> str:
    v = meta.get("validation")
    phys = v.get("physical") if isinstance(v, dict) else None
    if phys in (None, "NOT STARTED"):
        return "NOT VALIDATED"
    return f"NOT VALIDATED ({phys})" if "VALIDATED" not in str(phys).upper() else str(phys)


def build() -> tuple[dict, list[str], list[str]]:
    old = json.loads(MANIFEST.read_text())
    rows = {(r.get("id") or r.get("asset_id")): r for r in old["assets"]}
    order = list(rows)
    errors, warnings = [], []
    metas = {}
    for mp in sorted(REPO.glob("assets/**/metadata.json")):
        m = json.loads(mp.read_text())
        aid = m.get("asset_id") or m.get("id") or mp.parent.name
        metas[aid] = (mp, m)
    extra_ids = {e[0] for e in EXTRA}
    for aid in rows:
        md = rows[aid].get("metadata")
        if aid in metas or aid in extra_ids or aid.startswith("surroundings."):
            continue
        if not md:
            warnings.append(f"{aid}: manifest row without metadata.json")
        elif not (REPO / md).exists():
            errors.append(f"{aid}: manifest row points to {md}, which does not exist")
        else:
            errors.append(f"{aid}: {md} exists but does not declare this asset id")
    referenced = set()
    for aid, (mp, m) in metas.items():
        row = rows.get(aid)
        files = glb_files(m, row)
        kind = (row or {}).get("kind") or KIND.get(m.get("category"), m.get("category") or "track")
        if row is None:
            row = {"id": aid, "kind": kind}
            rows[aid] = row
            order.append(aid)
        row.setdefault("name", m.get("name", aid))
        row.setdefault("metadata", rel(mp))
        spec = m.get("spec")
        if isinstance(spec, str) and spec and "spec" not in row:
            row["spec"] = spec
        row["glb"] = files if files else row.get("glb", [])
        visual = visual_of(m)
        appr, appr_path = approval_of(mp.parent, m, files)
        if appr_path:
            row["approval"] = appr_path
        if m.get("review") and "review" not in row:
            row["review"] = m["review"]
        # legacy single status = visual status (kept for test_approvals.py and existing consumers)
        legacy = row.get("status")
        row["status"] = visual if visual != "GENERATED (no visual review requested)" else (legacy or "GENERATED")
        if legacy and legacy != row["status"]:
            warnings.append(f"{aid}: manifest status '{legacy}' corrected to metadata '{row['status']}'")
        if visual == "FOUNDER APPROVED" and appr != "MATCH":
            errors.append(f"{aid}: metadata says FOUNDER APPROVED but approval digest is {appr}")
        if appr == "MATCH" and visual != "FOUNDER APPROVED":
            errors.append(f"{aid}: approval.json matches the exports but metadata says {visual}")
        for f in files:
            referenced.add(f)
            if not (REPO / f).exists():
                errors.append(f"{aid}: GLB {f} missing")
        variants = row.get("variants") if isinstance(row.get("variants"), dict) else {}
        for v in m.get("variants", []) if isinstance(m.get("variants"), list) else []:
            vf = [l["file"] for l in v.get("lods", []) if isinstance(l, dict) and "file" in l]
            variants.setdefault(v["id"], {}).update({"glb": vf or variants.get(v["id"], {}).get("glb", []),
                                                     "status": v.get("status", "GENERATED")})
        for v in variants.values():
            referenced.update(v.get("glb", []))
        if variants:
            row["variants"] = variants
        row["classification"] = {
            "visual": visual,
            "approval_digest": appr,
            "mathematical_verification": math_of(m),
            "software_tests": TESTS.get(kind, []),
            "engineering": "PROVISIONAL: " + ENGINEERING_BASIS.get(kind, "values partly ESTIMATED or ASSUMED"),
            "empirical_validation": empirical_of(m),
        }
        row["glb_content_digest"] = {f: content_digest((REPO / f).read_bytes()) for f in files if (REPO / f).exists()}
    # surroundings: one GLB per station, indexed by passengers/data/surroundings.json (no per-asset metadata)
    sur = json.loads((REPO / "passengers/data/surroundings.json").read_text())
    for r in sur["stations"]:
        aid = f"surroundings.{r['station']}"
        f = r["glb"]["file"]
        referenced.add(f)
        row = rows.get(aid) or {"id": aid, "kind": "surroundings"}
        if aid not in order:
            order.append(aid)
        row.update({"name": f"Generic surroundings of {r['station']}", "metadata": "passengers/data/surroundings.json",
                    "glb": [f], "status": r["status"], "station": r["station"]})
        row["classification"] = {"visual": r["status"], "approval_digest": "NO APPROVAL",
                                 "mathematical_verification": "NONE RECORDED",
                                 "software_tests": ["tests/passengers/test_people_equipment.py"],
                                 "engineering": "PROVISIONAL: generic plaza, parking and street, ASSUMED",
                                 "empirical_validation": "NOT VALIDATED"}
        row["glb_content_digest"] = {f: content_digest((REPO / f).read_bytes())}
        rows[aid] = row
    # data-only assets without a metadata.json (statuses as recorded in the previous ASSET_REGISTRY.md / OI-5)
    for aid, kind, files, data, status, eng in EXTRA:
        row = rows.get(aid) or {"id": aid, "kind": kind}
        if aid not in order:
            order.append(aid)
        row.update({"name": aid, "metadata": None, "data": data, "glb": files, "status": status})
        row["classification"] = {"visual": status, "approval_digest": "NO APPROVAL", "mathematical_verification": "NONE RECORDED",
                                 "software_tests": TESTS.get(kind, []), "engineering": "PROVISIONAL: " + eng,
                                 "empirical_validation": "NOT VALIDATED"}
        row["glb_content_digest"] = {f: content_digest((REPO / f).read_bytes()) for f in files}
        referenced.update(files)
        rows[aid] = row
    orphans = sorted(rel(p) for p in REPO.glob("exports/glb/**/*.glb") if rel(p) not in referenced)
    consists = []
    for cp in sorted((REPO / "specifications/consists").glob("*.json")):
        c = json.loads(cp.read_text())
        consists.append({"id": c["id"], "name": c.get("name", ""), "spec": rel(cp),
                         "vehicles": [v["spec"] for v in c.get("vehicles", [])],
                         "positioning": f"viewer/data/{c['id']}.positioning.json"
                         if (REPO / f"viewer/data/{c['id']}.positioning.json").exists() else None,
                         "status": c.get("status", "unspecified")})
    data_products = {
        "station_navigation": {"index": "passengers/data/stations/index.json", "schema": "railwayassets.station-nav/1.0.0"},
        "corridor_tracks_routes": {"index": "corridor/data/transitops/index.json", "schema": "railwayassets.track-routes/1.0.0"},
        "corridor_runs": {"index": "corridor_demo/data/runs.json", "geometry": "corridor_demo/data/geometry.json"},
        "yard_specs": {"dir": "specifications/stations/yards", "planner": "generators/infrastructure/yard_layout.py"},
        "evidence_registry": {"file": "specifications/stations/evidence_registry.json"},
        "rail_network": {"file": "railnet/data/export/network.json", "schema": "railwayassets.rail-network/1.1.0",
                         "doc": "docs/RAILNET.md"},
        "interface": {"doc": "docs/INTERFACE.md", "version": INTERFACE_VERSION},
    }
    man = {"schema_version": SCHEMA_VERSION,
           "generated_by": "scripts/build_manifest.py",
           "classification_axes": ["visual", "approval_digest", "mathematical_verification", "software_tests",
                                   "engineering", "empirical_validation"],
           "not_real": "Generic, unbranded models; engineering values are PROVISIONAL and nothing is empirically validated.",
           "assets": [rows[a] for a in order],
           "consists": consists,
           "data_products": data_products,
           "unregistered_glb": orphans}
    return man, errors, warnings


def registry_md(man: dict) -> str:
    L = ["# Asset registry", "",
         "Generated from `assets/manifest.json` by `scripts/build_manifest.py` (do not edit by hand; the lead integration session owns it).",
         "Classification axes are kept separate: **visual** approval, **approval digest** (approval.json vs exports), "
         "**mathematical verification** (dimension checks), **engineering** status and **empirical validation**. "
         "Software tests are listed per family in the manifest.", ""]
    from collections import Counter
    vis = Counter(a["classification"]["visual"] for a in man["assets"])
    kinds = Counter(a["kind"] for a in man["assets"])
    L += ["## Summary", "", f"* assets: {len(man['assets'])} ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))})",
          f"* visual: {', '.join(f'{k} {n}' for k, n in sorted(vis.items()))}",
          "* engineering: all PROVISIONAL; empirical validation: none validated",
          f"* consists: {len(man['consists'])}; GLB files not registered to an asset: {len(man['unregistered_glb'])}", ""]
    L += ["## Assets", "", "| asset id | kind | visual | approval digest | dimension checks | engineering | empirical | LODs |", "|---|---|---|---|---|---|---|---|"]
    for a in sorted(man["assets"], key=lambda r: (r["kind"], r["id"])):
        c = a["classification"]
        L.append(f"| {a['id']} | {a['kind']} | {c['visual']} | {c['approval_digest']} | {c['mathematical_verification']} | PROVISIONAL | "
                 f"{c['empirical_validation']} | {len(a.get('glb', []))} |")
    L += ["", "## Variants", "", "| asset id | variant | files | status |", "|---|---|---|---|"]
    for a in man["assets"]:
        for vid, v in (a.get("variants") or {}).items():
            L.append(f"| {a['id']} | {vid} | {len(v.get('glb', []))} | {v.get('status', '')} |")
    L += ["", "## Consists", "", "| consist | vehicles | positioning |", "|---|---|---|"]
    for c in man["consists"]:
        L.append(f"| {c['id']} | {len(c['vehicles'])} | {c['positioning'] or '-'} |")
    L += ["", "## GLB files not registered to an asset", ""]
    L += [f"* `{f}`" for f in man["unregistered_glb"]] or ["* none"]
    L += ["", "## Open discrepancies", "",
          "* **D-1** (Venture mass) Resolved for model inputs: coach 50.8 t and cab car 50,802 kg, both founder-confirmed (2026-12-06). "
          "The published trainset weight (524.9 t) is still not reproduced by them and is recorded, not used (see docs/INTEGRATION_REPORT.md, IR-V1).",
          "* Other engineering discrepancies: `OPEN_ISSUES.md`, `VALIDATION.md`, `docs/GO_TRANSIT.md` (GO-1..GO-3).", ""]
    return "\n".join(L)


def main(argv):
    man, errors, warnings = build()
    text = json.dumps(man, indent=2) + "\n"
    md = registry_md(man)
    for w in warnings:
        print("[warn]", w)
    for e in errors:
        print("[error]", e)
    if "--check" in argv:
        stale = MANIFEST.read_text() != text or REGISTRY_MD.read_text() != md
        if stale:
            print("[error] assets/manifest.json or ASSET_REGISTRY.md is out of date: run scripts/build_manifest.py")
        return 1 if (errors or stale) else 0
    MANIFEST.write_text(text)
    REGISTRY_MD.write_text(md)
    print(f"{len(man['assets'])} assets, {len(man['consists'])} consists, {len(man['unregistered_glb'])} unregistered GLBs")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
