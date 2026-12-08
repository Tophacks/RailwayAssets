# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Extract centre-lines and stations for a corridor expansion segment from downloaded NRWN Ontario v2.0 shapefiles.

usage: python -I scripts/extract_nrwn_segment.py <segment> <dir with NRWN_ON_2_0_*.shp> <out.geojson>
segments: see PRESETS. Source: Natural Resources Canada, NRWN Ontario v2.0, Open Government Licence - Canada.
The raw download is never committed; the derived extract is. Keeps only attributes needed for provenance.
"""
import json
import sys

import shapefile

KEEP = ("TRACKCLASS", "TRACKNAME", "NUMTRACKS", "SUBDI1NAME", "OPERATOENA", "STATUS", "SPEEDPASSE", "GEOACCURA")
PRESETS = {
    # VIA Ottawa - Toronto trains use the CP Brockville Subdivision between Smiths Falls and Brockville,
    # then the CN Kingston Subdivision. Near each end keep any track within `near_deg` of the station point.
    "smiths-falls-brockville": {
        "bbox": (-76.1, 44.55, -75.6, 44.95),
        "subdivisions": [("Canadian Pacific", "Brockville")],
        "near": {"Smiths Falls": (-76.0173536, 44.9057842), "Brockville": (-75.69278, 44.59204)},
        "near_deg": (0.02, 0.013),
        "stations": ("Smiths Falls", "Brockville"),
    },
}


def main(name, d, out):
    P = PRESETS[name]
    bb0 = P["bbox"]
    dx, dy = P["near_deg"]
    feats = []
    r = shapefile.Reader(d.rstrip("/") + "/NRWN_ON_2_0_TRACK", encoding="cp1252")
    for sr in r.iterShapeRecords():
        rec = sr.record.as_dict()
        bb = sr.shape.bbox
        if not (bb[0] < bb0[2] and bb[2] > bb0[0] and bb[1] < bb0[3] and bb[3] > bb0[1]):
            continue
        on_sub = (rec["OPERATOENA"], rec["SUBDI1NAME"]) in P["subdivisions"]
        near = any(abs(x - cx) < dx and abs(y - cy) < dy for x, y in sr.shape.points for cx, cy in P["near"].values())
        if not (on_sub or near):
            continue
        pts = [[round(x, 7), round(y, 7)] for x, y in sr.shape.points]
        feats.append({"type": "Feature", "properties": {k.lower(): rec[k] for k in KEEP} | {"nid": rec["NID"]},
                      "geometry": {"type": "LineString", "coordinates": pts}})
    st = shapefile.Reader(d.rstrip("/") + "/NRWN_ON_2_0_STATION", encoding="cp1252")
    seen = set()
    for sr in st.iterShapeRecords():
        x, y = sr.shape.points[0]
        nm = sr.record["STNENNAME"]
        if nm in P["stations"] and sr.record["STNTYPE"] == "Passenger Station" and nm not in seen \
                and bb0[0] < x < bb0[2] and bb0[1] < y < bb0[3]:
            seen.add(nm)
            feats.append({"type": "Feature", "properties": {"station": nm, "stntype": sr.record["STNTYPE"]},
                          "geometry": {"type": "Point", "coordinates": [round(x, 7), round(y, 7)]}})
    doc = {"type": "FeatureCollection", "name": f"nrwn-on-2.0-{name}",
           "attribution": "Contains information licensed under the Open Government Licence - Canada. Natural Resources Canada, National Railway Network (NRWN) Ontario v2.0.",
           "features": feats}
    json.dump(doc, open(out, "w"), separators=(",", ":"))
    print(len(feats), "features;", "stations:", sorted(seen))


if __name__ == "__main__":
    main(*sys.argv[1:4])
