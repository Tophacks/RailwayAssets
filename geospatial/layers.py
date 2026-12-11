# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Optional geographic surroundings layers (roads, level crossings, bridges, buildings, waterways, land use, facility boundaries).

Layers are plain GeoJSON (lon/lat) with a fixed property schema so any later consumer (Three.js or MapLibre front ends, not built
here) can load them without this package. Only a layer that was actually acquired is written; the manifest lists every other layer as
``blocked`` with the source that would fill it. ``osm_xml_to_layers`` is the reusable converter for OpenStreetMap XML
(``/api/0.6/map`` responses or an ``osmium``/Overpass XML extract): it is exercised on a real demonstration tile (see docs/GEOSPATIAL.md).
OpenStreetMap data are (c) OpenStreetMap contributors, ODbL 1.0: derived layers must carry that attribution and share-alike terms.
"""
from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

OSM_ATTRIBUTION = "(c) OpenStreetMap contributors, Open Database Licence 1.0 (https://www.openstreetmap.org/copyright)"

LAYERS = {
    "roads": {"geometry": "LineString", "props": ["osm_id", "highway", "name", "bridge", "tunnel"],
              "plan": "OSM highway=* (Overpass or regional extract); municipal road centrelines where open"},
    "level_crossings": {"geometry": "Point", "props": ["osm_id", "kind", "barrier", "name"],
                        "plan": "OSM railway=level_crossing / railway=crossing; Transport Canada crossing inventory is the authoritative source (not reachable)"},
    "bridges": {"geometry": "LineString", "props": ["osm_id", "carries", "name", "layer"], "plan": "OSM bridge=* ways; NBI-type provincial inventories (not reachable)"},
    "tunnels": {"geometry": "LineString", "props": ["osm_id", "carries", "name"], "plan": "OSM tunnel=* ways"},
    "buildings": {"geometry": "Polygon", "props": ["osm_id", "building", "name", "height", "levels"],
                  "plan": "OSM building=*; Microsoft/municipal footprints where licence permits"},
    "waterways": {"geometry": "LineString", "props": ["osm_id", "waterway", "name"], "plan": "OSM waterway=*; National Hydro Network (NRCan, not reachable)"},
    "landuse": {"geometry": "Polygon", "props": ["osm_id", "class", "value", "name"], "plan": "OSM landuse/natural/leisure; provincial land cover"},
    "facility_boundaries": {"geometry": "Polygon", "props": ["osm_id", "kind", "name", "operator"],
                            "plan": "OSM railway=station areas, landuse=railway (yards, maintenance facilities)"},
}


def _tags(el) -> dict:
    return {t.get("k"): t.get("v") for t in el.findall("tag")}


def osm_xml_to_layers(xml: bytes | str) -> dict[str, dict]:
    """Convert OSM XML to ``{layer: FeatureCollection}``; also returns ``rail`` (railway ways) for corridor cross-checks."""
    root = ET.fromstring(xml)
    nodes = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in root.findall("node")}
    out = {k: [] for k in list(LAYERS) + ["rail", "stations"]}

    def pt(el):
        return {"type": "Point", "coordinates": list(nodes[el.get("id")])}

    for n in root.findall("node"):
        t = _tags(n)
        if t.get("railway") in ("level_crossing", "crossing"):
            out["level_crossings"].append({"type": "Feature", "geometry": pt(n), "properties": {
                "osm_id": f"node/{n.get('id')}", "kind": t["railway"], "barrier": t.get("crossing:barrier") or t.get("crossing"), "name": t.get("name")}})
        elif t.get("railway") in ("station", "halt") or t.get("public_transport") == "station":
            out["stations"].append({"type": "Feature", "geometry": pt(n), "properties": {"osm_id": f"node/{n.get('id')}", "name": t.get("name"),
                                                                                           "railway": t.get("railway")}})
    for w in root.findall("way"):
        t, ref = _tags(w), [r.get("ref") for r in w.findall("nd")]
        if any(r not in nodes for r in ref) or len(ref) < 2:
            continue
        coords = [list(nodes[r]) for r in ref]
        closed = ref[0] == ref[-1] and len(ref) >= 4
        pid = f"way/{w.get('id')}"
        poly = {"type": "Polygon", "coordinates": [coords]}
        line = {"type": "LineString", "coordinates": coords}
        if t.get("railway") in ("rail", "siding", "yard", "spur", "crossover", "light_rail"):
            out["rail"].append({"type": "Feature", "geometry": line, "properties": {"osm_id": pid, "railway": t["railway"], "service": t.get("service"),
                                                                                    "usage": t.get("usage"), "tracks": t.get("tracks"), "bridge": t.get("bridge"),
                                                                                    "tunnel": t.get("tunnel"), "name": t.get("name")}})
        if "highway" in t and not closed:
            out["roads"].append({"type": "Feature", "geometry": line, "properties": {"osm_id": pid, "highway": t["highway"], "name": t.get("name"),
                                                                                     "bridge": t.get("bridge"), "tunnel": t.get("tunnel")}})
        if t.get("bridge") and t["bridge"] != "no":
            out["bridges"].append({"type": "Feature", "geometry": line, "properties": {"osm_id": pid, "carries": t.get("railway") or t.get("highway") or "other",
                                                                                      "name": t.get("name"), "layer": t.get("layer")}})
        if t.get("tunnel") and t["tunnel"] != "no":
            out["tunnels"].append({"type": "Feature", "geometry": line, "properties": {"osm_id": pid, "carries": t.get("railway") or t.get("highway") or "other",
                                                                                      "name": t.get("name")}})
        if "waterway" in t:
            out["waterways"].append({"type": "Feature", "geometry": line, "properties": {"osm_id": pid, "waterway": t["waterway"], "name": t.get("name")}})
        if closed and "building" in t:
            out["buildings"].append({"type": "Feature", "geometry": poly, "properties": {"osm_id": pid, "building": t["building"], "name": t.get("name"),
                                                                                         "height": t.get("height"), "levels": t.get("building:levels")}})
        if closed:
            for cls in ("landuse", "natural", "leisure"):
                if cls in t and cls != "building":
                    out["landuse"].append({"type": "Feature", "geometry": poly, "properties": {"osm_id": pid, "class": cls, "value": t[cls], "name": t.get("name")}})
            if t.get("landuse") == "railway" or t.get("railway") in ("station", "yard") or t.get("public_transport") == "station":
                out["facility_boundaries"].append({"type": "Feature", "geometry": poly, "properties": {
                    "osm_id": pid, "kind": t.get("landuse") or t.get("railway") or "station", "name": t.get("name"), "operator": t.get("operator")}})
    return {k: {"type": "FeatureCollection", "name": k, "attribution": OSM_ATTRIBUTION, "features": v} for k, v in out.items()}


def layer_index(layers_dir: Path) -> list[dict]:
    idx = []
    for name, spec in LAYERS.items():
        p = layers_dir / f"{name}.geojson"
        if p.exists():
            doc = json.loads(p.read_text())
            idx.append({"layer": name, "geometry": spec["geometry"], "properties": spec["props"], "status": "partial-demonstration",
                        "file": f"layers/{name}.geojson", "features": len(doc["features"]), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                        "coverage": doc.get("coverage"), "attribution": doc.get("attribution")})
        else:
            idx.append({"layer": name, "geometry": spec["geometry"], "properties": spec["props"], "status": "blocked", "file": None,
                        "source_plan": spec["plan"]})
    return idx


def validate_layer(doc: dict, name: str) -> list[str]:
    """Schema check used by the verifier: geometry type and the declared property keys."""
    spec, errs = LAYERS[name], []
    for i, f in enumerate(doc["features"]):
        if f["geometry"]["type"] != spec["geometry"]:
            errs.append(f"{name}[{i}]: geometry {f['geometry']['type']} != {spec['geometry']}")
        if set(f["properties"]) != set(spec["props"]):
            errs.append(f"{name}[{i}]: properties {sorted(f['properties'])} != {sorted(spec['props'])}")
        if len(errs) > 5:
            break
    return errs
