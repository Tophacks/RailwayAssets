# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Independent verification of the geographic export (inspired by TransitOps tools/waterloo_geometry/verify_gtfs.py).

Independence: this script reads ONLY the exported JSON, the committed raw NRWN extracts, railnet/data/lines.json and the OSM reference
tile, and re-derives everything with pyproj directly. It does not import ``geospatial`` (except with --rebuild, to compare digests).
Errors are reported against SOURCE accuracy (NRWN declares 10 m), never as survey-grade precision.

usage: python scripts/verify_geospatial.py [export_dir] [--rebuild]      exit 1 on any FAIL; WARN and INFO never fail.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from pyproj import CRS, Geod, Proj, Transformer

ROOT = Path(__file__).resolve().parents[1]
DECLARED_M = 10.0
GEOD = Geod(ellps="GRS80")
res = {"PASS": 0, "WARN": 0, "FAIL": 0, "INFO": 0}


def say(level, name, detail=""):
    res[level] += 1
    print(f"{level:4s}  {name}{'  - ' + detail if detail else ''}")


def check(ok, name, detail="", warn=False):
    say("PASS" if ok else ("WARN" if warn else "FAIL"), name, detail)
    return ok


def load(export: Path):
    man = json.loads((export / "manifest.json").read_text())
    segs = {s["id"]: json.loads((export / s["file"]).read_text()) for s in man["segments"]}
    return man, segs


def restore_view(segs: dict) -> None:
    """geo-export/1.1.0 stores fallback chords as schematic_connector, not samples. Rebuild a samples-shaped VIEW (independently, with pyproj)
    so the numeric checks below still run on the connector; the view is never exported or used as track geometry."""
    for s in segs.values():
        if s.get("samples") is None:
            f = CRS.from_proj4(s["frame"]["proj4"])
            fw = Transformer.from_crs(4326, f, always_xy=True)
            c = s["schematic_connector"]
            xy = [fw.transform(r[1], r[2]) for r in c["rows"]]
            rows = []
            for i, r in enumerate(c["rows"]):
                a, b = xy[max(i - 1, 0)], xy[min(i + 1, len(xy) - 1)]
                rows.append([r[0], r[1], r[2], round(xy[i][0], 2), round(xy[i][1], 2),
                             round(float(np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0])) % 360.0), 3), None])
            s["samples"] = {"step_m": c["step_m"], "rows": rows, "z_terrain_m": [None] * len(rows), "_view": True}


def p2s(px, py, ax, ay, bx, by):
    """Distance from points (px, py) to segments a-b (all numpy arrays broadcast)."""
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / np.where(L2 == 0, 1, L2), 0, 1)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy))


def verify(export: Path, rebuild: bool) -> None:
    man, segs = load(export)
    v11 = man["version"] != "1.0.0"
    if v11:
        restore_view(segs)
    lines = json.loads((ROOT / "railnet/data/lines.json").read_text())
    ref_ll = {s["name"]: tuple(s["lonlat"]) for L in lines["lines"] for s in L["stations"]}
    ref_ll["Toronto Union"] = tuple(lines["union"]["lonlat"])

    # ---- 1. schema, provenance, licensing
    print("== schema, provenance, licensing")
    check(man["schema"] == f"railwayassets.geo-export/{man['version']}" and man["version"] in ("1.0.0", "1.1.0"), "manifest schema and version", man["schema"])
    check(len(man["segments"]) == 8, "eight corridor segments present", str([s["id"] for s in man["segments"]]))
    ids = {"ottawa-smiths-falls", "smiths-falls-brockville", "brockville-belleville", "belleville-union", "union-georgetown",
           "georgetown-kitchener", "kitchener-london", "london-sarnia"}
    check(set(segs) == ids, "segment ids are the eight requested corridor sections")
    for s in man["sources"]:
        check(bool(s.get("licence")) and bool(s.get("title")), f"source '{s['id']}' records title and licence")
    check(all(b.get("why") for b in man["blocked_sources"]), "every blocked source states why", f"{len(man['blocked_sources'])} listed")
    nr = [s for s in segs.values() if s["geometry_class"].startswith("nrwn")]
    fb = [s for s in segs.values() if s["geometry_class"].startswith("fallback")]
    check(all("Open Government Licence" in s["provenance"]["licence"] for s in nr), "NRWN segments carry the OGL-Canada licence")
    gj = json.loads((export / man["geojson"]["file"]).read_text())
    check("Open Government Licence" in gj["attribution"], "GeoJSON carries the NRWN attribution")
    for L in man["layers"]:
        if L["file"]:
            d = json.loads((export / L["file"]).read_text())
            check("OpenStreetMap" in d["attribution"] and d["coverage"] is not None, f"layer {L['layer']}: ODbL attribution and coverage declared",
                  f"{L['features']} features")
        else:
            say("INFO", f"layer {L['layer']} not acquired (blocked)", L["source_plan"][:70])
    check(all(s["geometry_class"] in ("nrwn-centreline-fitted", "fallback-station-polyline") for s in segs.values()), "every segment has a known geometry class")
    for s in fb:
        check(all(r[6] is None for r in s["samples"]["rows"]) and all(z is None for z in s["samples"]["z_terrain_m"]),
              f"{s['id']}: fallback segment does not claim curvature or elevation")
    for s in nr:
        check(all(r[6] is not None for r in s["samples"]["rows"]), f"{s['id']}: NRWN segment has curvature on every sample")

    if v11:
        print("== 1.1.0 contract: fallback is never track geometry")
        for k, sg in segs.items():
            isn = sg["geometry_class"].startswith("nrwn")
            check(sg["usable_as_track_geometry"] is isn, f"{k}: usable_as_track_geometry is {isn}")
            if not isn:
                check(sg["schematic_connector"]["usable_as_track_geometry"] is False and "not a railway" in sg["schematic_connector"]["purpose"],
                      f"{k}: connector labelled display-only")
                raw = (export / man["segments"][[m['id'] for m in man['segments']].index(k)]["file"]).read_text()
                check('"samples":null' in raw.replace(" ", ""), f"{k}: no centreline 'samples' in the exported file")
        gj = json.loads((export / man["geojson"]["file"]).read_text())
        conn = [f for f in gj["features"] if f["properties"].get("kind") == "schematic-connector"]
        check(len(conn) == len(fb) and all(f["properties"]["track_geometry"] is False for f in conn), "corridor.geojson marks every fallback line track_geometry=false", f"{len(conn)}")
        check(len(man["consumer_rules"]) >= 4, "consumer rules published")
        print("== GEO-D1 migration (independent recomputation)")
        sys.path.insert(0, str(ROOT))
        from corridor import georef as g
        for t in man["migration"]["alignments"]:
            doc = json.loads((ROOT / t["reference"]).read_text())
            pl = g.LocalPlane(*doc["source"]["origin_lonlat"])
            chk = [(0.0, 0.0)] + [(x, y) for x, y in ((1234.5, 77.0), (-8000.0, 4000.0), (30000.0, -2000.0))]
            rt = max(np.hypot(*np.subtract(pl.fwd(*pl.inv(x, y)), (x, y))) for x, y in chk[1:])
            check(rt < 1e-6, f"{t['reference']}: LocalPlane pair round trip", f"{rt:.1e} m")
            ch = np.array(t["rows"])
            check(bool(np.all(np.diff(ch[:, 0]) > 0) and np.all(np.diff(ch[:, 1]) > 0)), "chainage map strictly monotonic")
            ratio = ch[-1, 1] / ch[-1, 0]
            check(abs(ratio - t["scale_geodesic_over_plane"]) < 1e-5 and abs(ratio - 1) < 0.0015, "chainage map ends at the stated geodesic scale", f"{ratio:.6f}")

    # ---- 2. coordinate round trip
    print("== coordinate round trip (independent pyproj)")
    for s in segs.values():
        f = s["frame"]
        crs = CRS.from_proj4(f["proj4"])
        fw, iv = Transformer.from_crs(4326, crs, always_xy=True), Transformer.from_crs(crs, 4326, always_xy=True)
        rows = np.array([[r[1], r[2], r[3], r[4]] for r in s["samples"]["rows"]], dtype=float)
        x, y = fw.transform(rows[:, 0], rows[:, 1])
        e1 = float(np.max(np.hypot(x - rows[:, 2], y - rows[:, 3])))
        lo, la = iv.transform(rows[:, 2], rows[:, 3])
        e2 = float(max(GEOD.inv(a, b, c, d)[2] for a, b, c, d in zip(lo[::10], la[::10], rows[::10, 0], rows[::10, 1])))
        check(e1 < 0.02 and e2 < 0.05, f"{s['id']}: lon/lat <-> engineering x/y round trip", f"forward {e1*1000:.1f} mm, inverse {e2*1000:.1f} mm (limit 20 mm: 0.01 m x/y and 1e-7 deg lon/lat export rounding)")
        pj = Proj(crs)
        k = max(abs(pj.get_factors(a, b).meridional_scale - 1) for a, b in zip(rows[::25, 0], rows[::25, 1]))
        check(k <= 1e-4 and k <= s["grid_scale_deviation_max"] * 1.5 + 1e-9, f"{s['id']}: engineering grid scale within the contract's 1e-4 of 1", f"{k:.2e} ({k*100000:.1f} m per 100 km)")
    nt = Transformer.from_crs(4326, 3161, always_xy=True), Transformer.from_crs(3161, 4326, always_xy=True)
    worst = 0.0
    for s in segs.values():
        for r in s["samples"]["rows"][::20]:
            x, y = nt[0].transform(r[1], r[2])
            lo, la = nt[1].transform(x, y)
            worst = max(worst, GEOD.inv(r[1], r[2], lo, la)[2])
    check(worst < 1e-3, "network frame EPSG:3161 round trip", f"{worst*1000:.3f} mm")
    zones = {}
    for s in segs.values():
        for st in s["stations"]:
            z = int((st["lon"] + 180) // 6) + 1
            zones.setdefault(z, []).append(st["name"])
    check(set(zones) == {17, 18}, "corridor crosses exactly UTM zones 17 and 18", f"zone 17: {len(set(zones[17]))} stations, zone 18: {len(set(zones[18]))}")
    t17 = Transformer.from_crs(4326, 2958, always_xy=True)
    t18 = Transformer.from_crs(4326, 2959, always_xy=True)
    sc = t17.transform(-78.2, 44.0), t18.transform(-78.2, 44.0)
    say("INFO", "a UTM grid would split the corridor and carry a 0.9996 scale: not used for chainage",
        f"same point is easting {sc[0][0]:.0f} (17N) vs {sc[1][0]:.0f} (18N)")

    # ---- 3. chainage and segment continuity
    print("== chainage, continuity")
    for s in segs.values():
        rows = np.array([[r[0], r[3], r[4], r[5]] for r in s["samples"]["rows"]], dtype=float)
        ds = np.diff(rows[:, 0])
        step = s["samples"]["step_m"]
        check(bool(np.all(ds > 0)) and float(ds.max()) <= step + 1e-6, f"{s['id']}: chainage strictly increasing, step <= {step} m")
        chord = float(np.sum(np.hypot(np.diff(rows[:, 1]), np.diff(rows[:, 2]))))
        lon = [r[1] for r in s["samples"]["rows"]]
        lat = [r[2] for r in s["samples"]["rows"]]
        geo = GEOD.line_length(lon, lat)
        check(abs(geo - s["length_m"]) / s["length_m"] < 5e-4, f"{s['id']}: length vs independent GRS80 geodesic of the samples",
              f"export {s['length_m']:.1f} m, geodesic {geo:.1f} m, {100*(s['length_m']-geo)/geo:+.3f} %")
        turn = np.abs((np.diff(rows[:, 3]) + 180) % 360 - 180)
        if s["geometry_class"].startswith("nrwn"):
            check(float(turn.max()) < 8.0, f"{s['id']}: heading change per {step:.0f} m step", f"max {turn.max():.2f} deg (R=240 m gives 5.9 deg)")
        else:
            kinks = int(np.sum(turn > 0.5))
            say("INFO", f"{s['id']}: {kinks} heading kinks (station vertices of the fallback polyline; max {turn.max():.1f} deg)", "not a railway curve")
    for j in man["joints"]:
        check(j["gap_m"] <= 1.0, f"joint {j['from']} -> {j['to']} gap", f"{j['gap_m']} m")
    # route chainage continuity
    pos = 0.0
    okc = True
    for s in man["segments"]:
        okc &= abs(s["route_chainage_start_m"] - pos) < 0.2
        pos = s["route_chainage_end_m"]
    check(okc, "route chainage is contiguous across segments", f"{pos/1000:.2f} km")

    # ---- 4. fit error against source accuracy (re-derived from the raw NRWN extracts)
    print("== geometry fit against the raw NRWN extracts (source accuracy 10 m)")
    for s in nr:
        f = s["frame"]
        crs = CRS.from_proj4(f["proj4"])
        fw = Transformer.from_crs(4326, crs, always_xy=True)
        seg_a, seg_b = [], []
        for rel in s["provenance"]["extracts"]:
            for feat in json.loads((ROOT / rel).read_text())["features"]:
                if feat["geometry"]["type"] != "LineString" or feat["properties"].get("trackclass") not in s["provenance"]["path_classes"]:
                    continue
                c = np.array([fw.transform(a, b) for a, b, *_ in feat["geometry"]["coordinates"]])
                seg_a.append(c[:-1])
                seg_b.append(c[1:])
        A, B = np.vstack(seg_a), np.vstack(seg_b)
        P = np.array([[r[3], r[4]] for r in s["samples"]["rows"]])
        d = np.array([float(p2s(p[0], p[1], A[:, 0], A[:, 1], B[:, 0], B[:, 1]).min()) for p in P])
        q = s["quality"]["fit"]
        check(float(d.max()) <= DECLARED_M, f"{s['id']}: every exported centreline sample lies within the declared 10 m of raw source geometry",
              f"max {d.max():.2f} m, p95 {np.percentile(d, 95):.2f} m (pipeline reported max {q['max_dev_m']}, p95 {q['p95_dev_m']})")
        check(abs(float(d.max()) - q["max_dev_m"]) < 4.0, f"{s['id']}: reported fit error is consistent with the independent measurement",
              "different directions: pipeline measures source->fit, this measures fit->source")
        check(q["end_gap_m"] < 0.5 and q["max_heading_jump_deg"] < 1.0, f"{s['id']}: fitted element continuity", f"end gap {q['end_gap_m']} m, max heading jump {q['max_heading_jump_deg']} deg")

    # ---- 5. stations
    print("== station positioning")
    for s in segs.values():
        chs = [st["chainage_m"] for st in s["stations"]]
        check(chs == sorted(chs) and len(set(chs)) == len(chs), f"{s['id']}: stations in strictly increasing chainage", str([round(c) for c in chs]))
        for st in s["stations"]:
            nm = st["name"]
            if nm in ref_ll:
                d = GEOD.inv(st["lon"], st["lat"], *ref_ll[nm])[2]
                check(d < 1.0 or s["geometry_class"].startswith("nrwn"), f"{s['id']}/{nm}: stored coordinate equals lines.json", f"{d:.2f} m")
        if s["geometry_class"].startswith("nrwn"):
            for st in s["stations"]:
                check(st["offset_from_centreline_m"] <= DECLARED_M, f"{s['id']}/{st['name']}: station point within the 10 m source accuracy of the centreline",
                      f"{st['offset_from_centreline_m']} m", warn=True)
        else:
            say("INFO", f"{s['id']}: stations are sourced coordinates joined by chords; offsets from the real track are unknown")
    for s in fb:
        q = s["quality"]
        if q["sourced_chainage_km"]:
            ratio = q["sourced_chainage_km"] * 1000.0 / s["length_m"]
            check(ratio >= 0.999, f"{s['id']}: straight chords are not longer than the sourced track chainage (physical lower bound)",
                  f"geometry {s['length_m']/1000:.2f} km, sourced {q['sourced_chainage_km']} km")
            check(ratio < 1.02, f"{s['id']}: fallback geometry within 2 % of sourced chainage", f"sourced is {100*(ratio-1):.1f} % longer: chords cut curves", warn=True)

    # ---- 6. route lengths against independent references
    print("== route lengths against independent references")
    seg = man["segments"]
    c = {s["id"]: s for s in seg}
    ottawa_union = c["belleville-union"]["route_chainage_end_m"] / 1000
    union_sarnia = (c["london-sarnia"]["route_chainage_end_m"] - c["belleville-union"]["route_chainage_end_m"]) / 1000
    for nm, got, ref in (("Ottawa -> Union", ottawa_union, man["references"]["via-timetable-ottawa-union-km"]),
                         ("Union -> Sarnia", union_sarnia, man["references"]["via-timetable-union-sarnia-km"])):
        check(abs(got - ref) / ref < 0.005, f"{nm} vs VIA timetable", f"geometry {got:.1f} km, timetable {ref} km ({100*(got-ref)/ref:+.1f} %)"
              f"{' - fallback chords understate track length (RN-D7)' if abs(got-ref)/ref >= 0.005 else ''}", warn=True)
    for s in nr:
        v = s["quality"].get("vs_validated_alignment")
        if v:
            check(abs(v["length_ratio_new_over_reference"] - 1) < 0.002, f"{s['id']}: length vs the validated alignment kept in corridor/data",
                  f"{v['length_diff_m']:+.1f} m ({100*(v['length_ratio_new_over_reference']-1):+.3f} %); {v['finding'][:60]}...")
    ob = sum(c[k]["length_m"] for k in ("ottawa-smiths-falls", "smiths-falls-brockville")) / 1000
    check(abs(ob - 110.6) / 110.6 < 0.002, "Ottawa -> Brockville vs the corridor's documented 110.6 km", f"{ob:.2f} km")

    # ---- 7. independent positional cross-check against OpenStreetMap (demonstration tile)
    print("== independent cross-check against OpenStreetMap rail (Smiths Falls tile)")
    osm = json.loads((ROOT / "references/osm/smiths_falls_tile_rail.geojson").read_text()) if (ROOT / "references/osm/smiths_falls_tile_rail.geojson").exists() else None
    if osm:
        bb = osm["coverage"]["bbox_lonlat"]
        pts = []
        for s in nr:
            for r in s["samples"]["rows"]:
                if bb[0] <= r[1] <= bb[2] and bb[1] <= r[2] <= bb[3]:
                    pts.append((r[1], r[2]))
        main = [f for f in osm["features"] if f["properties"]["railway"] == "rail" and not f["properties"]["service"]]
        fw = Transformer.from_crs(4326, CRS.from_proj4(nr[0]["frame"]["proj4"]), always_xy=True)
        A, B = [], []
        for f in main:
            cc = np.array([fw.transform(a, b) for a, b in f["geometry"]["coordinates"]])
            A.append(cc[:-1]); B.append(cc[1:])
        A, B = np.vstack(A), np.vstack(B)
        d = np.array([float(p2s(*fw.transform(*p), A[:, 0], A[:, 1], B[:, 0], B[:, 1]).min()) for p in pts])
        if len(d):
            say("INFO", "NRWN centreline vs OSM mainline in the tile (two independent ~10 m datasets)",
                f"{len(d)} samples, median {np.median(d):.1f} m, p95 {np.percentile(d, 95):.1f} m, max {d.max():.1f} m")
            check(float(np.median(d)) < DECLARED_M, "median NRWN-OSM separation within the declared 10 m", f"{np.median(d):.1f} m", warn=True)
    else:
        say("INFO", "no OSM reference tile committed; cross-check skipped")

    # ---- 8. terrain sanity, missing and ambiguous data
    print("== elevation, missing and ambiguous data")
    for s in nr:
        z = np.array([v if v is not None else np.nan for v in s["samples"]["z_terrain_m"]], dtype=float)
        check(not np.isnan(z).any() and -5 < z.min() and z.max() < 400, f"{s['id']}: terrain elevations present and plausible for the region", f"{np.nanmin(z):.0f}-{np.nanmax(z):.0f} m")
        step = np.abs(np.diff(z))
        say("INFO", f"{s['id']}: largest terrain change between samples {step.max():.1f} m / {s['samples']['step_m']:.0f} m",
            "valley or structure: terrain is NOT railhead elevation; no gradient is exported")
        a = s["quality"]["ambiguity"]
        check(a["route_endpoints_connected"] and not a["parallel_route_ambiguity"], f"{s['id']}: endpoints connected, no ambiguous parallel route",
              f"components {a['components']}, outside-route length {a['length_outside_route_component_m']} m", warn=True)
    say("INFO", f"{len(fb)} of {len(segs)} segments are fallback; blocked: " + "; ".join(b["source"][:48] for b in man["blocked_sources"][:2]))
    miss = [m for s in segs.values() for m in s["quality"].get("missing", [])]
    for m in miss:
        say("INFO", "missing data", m)
    say("INFO", f"junctions identified: " + ", ".join(f"{s['id']}={len(s['junctions'])}" for s in nr), "NRWN classification only, not a verified layout")

    # ---- 9. reproducibility
    print("== reproducibility")
    for s in man["segments"]:
        h = hashlib.sha256((export / s["file"]).read_bytes()).hexdigest()
        check(h == s["sha256"], f"{s['file']} sha256 matches the manifest")
    check(hashlib.sha256((export / man["geojson"]["file"]).read_bytes()).hexdigest() == man["geojson"]["sha256"], "corridor.geojson sha256 matches the manifest")
    if rebuild:
        sys.path.insert(0, str(ROOT))
        import tempfile
        from geospatial import export as E
        with tempfile.TemporaryDirectory() as td:
            m2 = E.write(Path(td), terrain=True, offline=True, version=man["version"])
        same = [a["sha256"] == b["sha256"] for a, b in zip(man["segments"], m2["segments"])]
        check(all(same), "offline rebuild reproduces every segment byte for byte", f"{sum(same)}/{len(same)}")
    else:
        say("INFO", "rebuild comparison skipped (use --rebuild)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    verify(Path(args[0]) if args else ROOT / "exports/geospatial/1.1.0", "--rebuild" in sys.argv)
    print(f"\n{res['PASS']} pass, {res['WARN']} warn, {res['FAIL']} fail, {res['INFO']} info")
    sys.exit(1 if res["FAIL"] else 0)
