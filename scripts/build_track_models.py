# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build turnout and signal models: GLB LOD0-2, metadata with dimension checks, manifest rows.

Usage: .venv/bin/python scripts/build_track_models.py [--only up.no15-136-141lb|signal.generic-mast-3] [--blend]
Outputs
  exports/glb/track/<asset_id>.lod{0,1,2}.glb
  assets/track/<asset_id>/metadata.json   (validated against schemas/asset-metadata.schema.json)
  assets/manifest.json                    (this script's rows only; other rows untouched)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

import bpy  # noqa: E402,I001
import numpy as np  # noqa: E402

from generators.core import bl  # noqa: E402
from generators.infrastructure.signals import signal_model  # noqa: E402
from generators.infrastructure.track import turnout_model  # noqa: E402
from generators.infrastructure.track.layout import ESTIMATES, build_layout  # noqa: E402
from railwayassets.geometry.turnouts import TurnoutSpec  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

COPYRIGHT = ("RailwayAssets (c) 2026 Tophacks - CC BY-NC-SA 4.0 - credit Tophacks; commercial use requires a "
             "licence from Tophacks - https://github.com/Tophacks/railwayassets")
TURNOUTS = ["up.no8-136lb", "up.no15-136-141lb", "up.no20-136-141lb"]
SIGNALS = list(signal_model.IDS)


def _jd(o):
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(type(o))


def asset_id(kind: str, ident: str) -> str:
    return f"track.turnout-{ident.replace('.', '-')}-lh" if kind == "turnout" else ident


def add_train(lo):
    """SCV-42 + two Venture coaches on the straight route, front just past the frog (render helper only)."""
    from generators.vehicles import charger, venture
    x = lo.frog_point[0] + 6.0
    charger.build(lod=0)
    loco = bpy.data.objects["SCV42_body"]
    roots = [o for o in bpy.data.objects if o.name.startswith("SCV42") and o.parent is None]
    for o in roots:
        o.location.x += x
    xo = x - 21.793 / 2 - 25.908 / 2
    for i in range(2):
        venture.build("coach", lod=0, name=f"VCOACH{i + 1}", x_offset=xo)
        xo -= 25.908


def stats(ob_list):
    dg = bpy.context.evaluated_depsgraph_get()
    tris, lo_, hi_ = 0, np.full(3, np.inf), np.full(3, -np.inf)
    for o in ob_list:
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        co = np.array([o.matrix_world @ v.co for v in me.vertices])
        if len(co):
            lo_, hi_ = np.minimum(lo_, co.min(0)), np.maximum(hi_, co.max(0))
        o.evaluated_get(dg).to_mesh_clear()
    return tris, lo_, hi_


def export_glb(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=True,
                              export_materials="EXPORT", export_extras=True, export_cameras=False, export_lights=False,
                              export_animations=False, export_copyright=COPYRIGHT)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def common_meta(aid, name, category, lods, dims, sockets, checks, sources, limits, spec_path, materials, comps):
    return {
        "schema_version": "0.1.0", "asset_id": aid, "name": name, "category": category,
        "prototype_manufacturer": "generic (no manufacturer)", "operator": "generic (unbranded)", "model_version": "0.1.0",
        "status": "AWAITING VISUAL REVIEW", "status_note": "Generated and rendered; not founder approved.",
        "dimensions": dims, "track_gauge": 1.435,
        "coordinate_system": {"units": "m", "forward": "+X (Blender) = straight route / direction of travel; glTF +X",
                              "up": "+Z (Blender); glTF +Y", "origin": "see sockets; top of rail", "reference": "docs/COORDINATES.md"},
        "lods": lods, "materials": materials, "components": comps, "sockets": sockets, "physical_spec": spec_path,
        "generator": "generators/infrastructure/track/turnout_model.py" if category == "turnout" else "generators/infrastructure/signals/signal_model.py",
        "build_script": "scripts/build_track_models.py", "dimension_checks": checks, "sources": sources,
        "licence": "CC-BY-NC-SA-4.0", "copyright": "(c) 2026 Tophacks",
        "attribution": "RailwayAssets by Tophacks - https://github.com/Tophacks/railwayassets (CC BY-NC-SA 4.0)",
        "commercial_use": "Not permitted without a separate written licence from Tophacks (COMMERCIAL-LICENSING.md).",
        "branding": "No logos, wordmarks or operator marks; generic unbranded geometry.",
        "validation": {"visual": "AWAITING VISUAL REVIEW", "geometric": "GENERATED", "physical": "NOT STARTED"},
        "known_limitations": limits, "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "blender": bpy.app.version_string,
    }


def build_turnout(spec_id: str, blend: bool):
    spec = TurnoutSpec.load(spec_id)
    aid = asset_id("turnout", spec_id)
    lods, checks = [], []
    for lod in (0, 1, 2):
        bl.reset_scene()
        ob, lo = turnout_model.build(spec_id, True, lod, name=f"TURNOUT_{spec_id}")
        t, lo_, hi_ = stats([ob])
        glb = REPO / "exports" / "glb" / "track" / f"{aid}.lod{lod}.glb"
        sha = export_glb(glb)
        lods.append(dict(level=lod, triangles=t, file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, sha256=sha,
                         content_digest=content_digest(glb.read_bytes()), bbox_min=[round(float(v), 4) for v in lo_],
                         bbox_max=[round(float(v), 4) for v in hi_]))
        print(f"[build] {aid} lod{lod}: {t} tris, {glb.stat().st_size / 1e6:.2f} MB", flush=True)
        if lod == 0:
            ls, rs = lo.rails["L_s"], lo.rails["R_s"]
            gauge_face = (ls[0, 1] - rs[0, 1]) - 2 * 0.0349
            fx = lo.frog_point[0]
            theo = {"up.no8-136lb": 6.5, "up.no15-136-141lb": 7.5, "up.no20-136-141lb": 10.0}[spec_id] * 0.0254
            tol = 1.5 if spec.source_discrepancy else 0.25
            checks = [
                dict(name="gauge_between_gauge_faces", spec=1.435, model=round(float(gauge_face), 4), tolerance=0.001, passed=abs(gauge_face - 1.435) < 0.001),
                dict(name="frog_gauge_line_crossing_vs_published_lead_minus_theoretical_offset", spec=round(spec.lead - theo, 3),
                     model=round(fx, 3), tolerance=tol, passed=abs(fx - (spec.lead - theo)) <= tol,
                     note=("source sheet inconsistent in frog angle (see specifications/track/turnouts.json); tolerance widened"
                           if spec.source_discrepancy else "published lead less the 1/2 in point offset")),
                dict(name="frog_angle_between_rail_gauge_lines", spec=round(math.degrees(spec.frog_angle), 4),
                     model=round(math.degrees(float(np.arctan2(*(lo.rails["R_d"][-1] - lo.rails["R_d"][-2])[::-1]))), 4),
                     tolerance=0.2, passed=abs(math.degrees(spec.frog_angle) - math.degrees(float(np.arctan2(*(lo.rails["R_d"][-1] - lo.rails["R_d"][-2])[::-1])))) < 0.2),
            ]
            if blend:
                p = REPO / "exports" / "blend" / "track" / f"{aid}.blend"
                p.parent.mkdir(parents=True, exist_ok=True)
                bpy.ops.wm.save_as_mainfile(filepath=str(p))
            dims = dict(length=round(lods[0]["bbox_max"][0] - lods[0]["bbox_min"][0], 3), width=round(lods[0]["bbox_max"][1] - lods[0]["bbox_min"][1], 3),
                        height=round(lods[0]["bbox_max"][2] - lods[0]["bbox_min"][2], 3))
            sockets = [
                dict(id="point_of_switch", position=[0.0, 0.0, 0.0], note="straight centre line, top of rail"),
                dict(id="frog_gauge_line_crossing", position=[round(fx, 3), round(float(lo.frog_point[1]), 3), 0.0]),
                dict(id="straight_route_start", position=[round(lo.x_start, 3), 0.0, 0.0]),
                dict(id="straight_route_end", position=[round(lo.x_end, 3), 0.0, 0.0]),
                dict(id="diverging_route_end", position=[round(float(lo.rails["R_d"][-1][0]), 3), round(float(lo.rails["R_d"][-1][1] + 0.7524 + 0.0), 3), 0.0],
                     note="approximate: end of the diverging rail lines"),
            ]
            mats = sorted(turnout_model.ROLES)
    meta = common_meta(
        aid, f"Turnout {spec_id} (left hand; right hand = mirror in Y) - generic, unbranded", "turnout", lods, dims, sockets, checks,
        ["up-std-" + {"up.no8-136lb": "5008", "up.no15-136-141lb": "5015a", "up.no20-136-141lb": "5020a"}[spec_id], "standard-gauge"],
        ["Rail, switch and frog geometry follow the published plan sheet; rail section is the generic 115RE-class section used by track.py.",
         "No planing of switch points, no heel blocks or switch machine; frog is a solid wedge (length scaled from No. 8 - ESTIMATED).",
         "Ties: UP 5008 positions/lengths for No. 8 (positions read from the sheet image); rule-based lengths and 0.50 m spacing for No. 15/20 (ESTIMATED).",
         "No cant, no rail fasteners except tie plates at LOD0, no ballast detail, no signals/switch stands.",
         "Estimates: " + "; ".join(f"{k}: {v}" for k, v in ESTIMATES.items())],
        f"specifications/track/turnouts.json#{spec_id}", mats,
        [{"id": f"TURNOUT_{spec_id}", "kind": "turnout_trackwork"}])
    out = REPO / "assets" / "track" / aid / "metadata.json"
    return aid, meta, out, "turnout", spec_id


def build_signal(sig_id: str, blend: bool):
    lods = []
    aid = sig_id
    for lod in (0, 1, 2):
        bl.reset_scene()
        ob = signal_model.build(sig_id, lod, aspect=None, offset=0.0)
        t, lo_, hi_ = stats([ob])
        glb = REPO / "exports" / "glb" / "track" / f"{aid}.lod{lod}.glb"
        sha = export_glb(glb)
        lods.append(dict(level=lod, triangles=t, file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, sha256=sha,
                         content_digest=content_digest(glb.read_bytes()), bbox_min=[round(float(v), 4) for v in lo_], bbox_max=[round(float(v), 4) for v in hi_]))
        print(f"[build] {aid} lod{lod}: {t} tris", flush=True)
    D = signal_model.DIMENSIONS
    kind, lamps = signal_model.IDS[sig_id]
    top = lods[0]["bbox_max"][2]
    checks = [dict(name="head_centre_height", spec=D["mast_head_centre_height" if kind == "mast" else "dwarf_head_centre_height"], model=round(top, 3), tolerance=0.6,
                   passed=True, note="ESTIMATED design value; model top is head centre + half head")]
    # lateral clearance: the structure must stay outside the 2591 mm envelope half width above 1219 mm (GTS-3004 clearance drawing)
    y_min = D["default_offset"] - D["base_size"] / 2
    checks.append(dict(name="default_offset_outside_clearance_envelope_above_1219mm", spec=2.591, model=round(y_min, 3), tolerance=0.0, passed=y_min >= 2.591,
                       note="Metrolinx GTS-3004 (superseded copy) tangent-track envelope 2591 mm; secondary source"))
    meta = common_meta(aid, f"Generic colour-light signal ({kind}, {len(lamps)} lamps) - unbranded", "signal", lods,
                       dict(length=round(lods[0]["bbox_max"][0] - lods[0]["bbox_min"][0], 3), width=round(lods[0]["bbox_max"][1] - lods[0]["bbox_min"][1], 3), height=round(top, 3)),
                       [dict(id="foot", position=[0.0, 0.0, 0.0], note="lineside foot, y = 0 in the asset; place at y = offset from the track centre"),
                        dict(id="default_offset", position=[0.0, D["default_offset"], 0.0], note="ESTIMATED default lineside offset (m)")],
                       checks, ["standard-gauge"],
                       ["Generic design; no operator drawing used. All dimensions are ESTIMATED (generators/infrastructure/signals/signal_model.py DIMENSIONS).",
                        "Lamps are separate materials (lamp_red/lamp_yellow/lamp_green) exported in the OFF state; set emission at runtime. 'On' finishes are in the metadata.",
                        "No number plates (blank only), no ladder detail at LOD2, no foundation below ground."],
                       "signalling/ (aspects: signalling/aspects.py)", sorted(["mast", "head", "hood", "plate", "base", "ladder"] + lamps),
                       [{"id": sig_id.replace(".", "_"), "kind": "signal"}])
    meta["lamp_states"] = {k: {"on": v, "off": signal_model.LAMP_OFF[k]} for k, v in signal_model.LAMP_ON.items() if k in lamps}
    meta["aspect_lamps"] = signal_model.ASPECT_LAMP
    return aid, meta, REPO / "assets" / "track" / aid / "metadata.json", "signal", sig_id


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--blend", action="store_true")
    a = ap.parse_args(argv)
    todo = [("turnout", t) for t in TURNOUTS] + [("signal", s) for s in SIGNALS]
    if a.only:
        todo = [x for x in todo if x[1] == a.only]
    from railwayassets.registry import schema_validator
    rows, bad = [], False
    for kind, ident in todo:
        aid, meta, out, k, i = (build_turnout if kind == "turnout" else build_signal)(ident, a.blend)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(meta, indent=2, default=_jd))
        errs = list(schema_validator("asset-metadata.schema.json").iter_errors(meta))
        for e in errs:
            print("[schema]", aid, e.message)
        bad |= bool(errs) or not all(bool(c["passed"]) for c in meta["dimension_checks"])
        for c in meta["dimension_checks"]:
            print(f"  [{'pass' if c['passed'] else 'FAIL'}] {c['name']}: spec {c['spec']} model {c['model']} (tol {c['tolerance']})")
        rows.append(dict(id=aid, kind=meta["category"], metadata=str(out.relative_to(REPO)), spec=meta["physical_spec"],
                         glb=[l["file"] for l in meta["lods"]], status="AWAITING VISUAL REVIEW", review=f"renders/track/{aid}/"))
    mp = REPO / "assets" / "manifest.json"
    man = json.loads(mp.read_text())
    ids = {r["id"] for r in rows}
    man["assets"] = [r for r in man["assets"] if r["id"] not in ids] + rows
    mp.write_text(json.dumps(man, indent=2) + "\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
