# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Build the Smiths Falls and Fallowfield generic stations with the existing spec-driven kit generator.

Usage: .venv/bin/python scripts/build_station_corridor.py [id ...]
Reuses generators/infrastructure/station_generic.py unchanged; only the metadata (sources, limitations) differs from the
GTA stations because VIA low-level platforms do not use Metrolinx standard values. Status stays AWAITING VISUAL REVIEW.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src"), str(REPO / "scripts")]

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import build_station_generic as bsg  # noqa: E402
from generators.core import bl  # noqa: E402
from generators.infrastructure import station_generic as sg  # noqa: E402
from generators.infrastructure.station_layout import load_station_spec, val  # noqa: E402
from build_charger import export_glb, mesh_stats  # noqa: E402
from railwayassets.glb import content_digest  # noqa: E402

IDS = ["via-rail.smiths-falls-station-generic", "via-rail.fallowfield-station-generic", "via-rail.brockville-station-generic"]
WIKI = {"via-rail.smiths-falls-station-generic": "wikipedia-smiths-falls-station",
        "via-rail.fallowfield-station-generic": "wikipedia-fallowfield-station",
        "via-rail.brockville-station-generic": "wikipedia-brockville-station"}


def build(sid):
    spec = load_station_spec(sid)
    lods, checks, info = {}, [], None
    for lod in (0, 1, 2):
        bl.reset_scene()
        objs, info = sg.build(sid, lod)
        bpy.context.view_layer.update()
        st = mesh_stats(None)
        glb = REPO / "exports" / "glb" / "stations" / f"{sid}.lod{lod}.glb"
        export_glb(glb)
        st.update(file=str(glb.relative_to(REPO)), bytes=glb.stat().st_size, content_digest=content_digest(glb.read_bytes()))
        lods[f"lod{lod}"] = st
        if lod == 0:
            h = val(spec, "platform", "height_atr")
            ob = bpy.data.objects["station_platforms"]
            co = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
            L = val(spec, "layout", "platform_length")
            deck = co[(co[:, 2] > 0.05) & (np.abs(co[:, 0]) < L / 2 - 1.0)]
            top = float(np.median(deck[:, 2])) if len(deck) else float("nan")
            # tactile band sits proud of the deck: the deck top is the most common (mode) height of upward vertices
            vals, cnt = np.unique(np.round(deck[:, 2], 4), return_counts=True)
            top = float(vals[cnt.argmax()])
            checks.append(dict(name="platform_deck_height_atr", spec=h, model=round(top, 4), tolerance=0.02, passed=bool(abs(top - h) <= 0.02),
                               note="most common deck-surface height on the built platform mesh"))
            built = {"side": sum(p["kind"] == "side" for p in info["platforms"]), "island": sum(p["kind"] == "island" for p in info["platforms"])}
            for k, v in val(spec, "layout", "platform_counts").items():
                checks.append(dict(name=f"{k}_platform_count", spec=v, model=built[k], tolerance=0, passed=built[k] == v, source=WIKI[sid]))
            ntr = val(spec, "layout", "track_count")
            tsrc = spec["layout"]["track_count"]["sources"][0] if spec["layout"]["track_count"]["sources"] else WIKI[sid]
            checks.append(dict(name="track_count", spec=ntr, model=len(info["ys"]), tolerance=0, passed=len(info["ys"]) == ntr, source=tsrc))
            pv = co[:, 0]
            checks.append(dict(name="platform_length", spec=L, model=round(float(pv.max() - pv.min()), 3), tolerance=0.01,
                               passed=bool(abs(pv.max() - pv.min() - L) <= 0.01), note="ESTIMATED generic length (one six-unit set), not the real length"))
    return spec, lods, checks, info


def main(ids):
    from railwayassets.registry import schema_validator
    bad = 0
    for sid in ids or IDS:
        spec, lods, checks, info = build(sid)
        meta = bsg.metadata(sid, spec, lods, checks)
        meta["sources"] = [WIKI[sid], "siemens-via-venture-datasheet-2024", "siemens-marc-charger-datasheet-2024", "nrcan-nrwn-ontario-2.0"]
        meta["generator"] = "generators/infrastructure/station_generic.py (kit: station_kit.py)"
        meta["build_script"] = "scripts/build_station_corridor.py"
        meta["known_limitations"] = [
            "Only platform and track COUNTS come from the cited article; plan order, spacing, platform length (160 m = one six-unit set) and widths are ESTIMATED/ASSUMED (the spec says which). Real length and height are BLOCKED.",
            "Platform height 0.127 m is a generic low-level placeholder; no Metrolinx/GO standard value is claimed for VIA stations.",
            "Station buildings, level crossings, sidings, signals and wires are not modelled.",
            "No photograph or map of this station was used; do not treat the geometry as a depiction. Straight track only; no logos or lettering.",
            "Position comes from the NRWN station point (about 10 m accuracy), see corridor/data/smiths_falls_ottawa.alignment.json."]
        if sid == "via-rail.brockville-station-generic":
            meta["sources"].insert(1, "founder-brockville-photos-2026-12-09")
            meta["known_limitations"] = [
                "Platform count (1) is from the article; side-platform type and 3 tracks come from the founder (photo and statement), not a source. Order, spacing, length (160 m = one six-unit set), widths and height are ESTIMATED/ASSUMED; real length and height are BLOCKED.",
                "Platform height 0.127 m is a generic low-level placeholder; no VIA value is claimed.",
                "The 1872 brick station building, parking, signals, level crossings and sidings are not modelled.",
                "The founder's photo was used for the arrangement only; nothing was measured from it. Straight track only; no logos or lettering.",
                "Position is the article's coordinates. Not placed in the corridor: its Brockville control point is a model boundary about 2 km north of the station."]
        out = REPO / "assets" / "stations" / sid / "metadata.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(meta, indent=2) + "\n")
        errs = [e.message for e in schema_validator("asset-metadata.schema.json").iter_errors(meta)]
        ok = not errs and all(c["passed"] for c in checks)
        bad += not ok
        print(f"[build] {sid}: {[lods[k]['triangles'] for k in lods]} tris, checks {'PASS' if ok else 'FAIL'} {errs or [c for c in checks if not c['passed']]}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
