# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Extract the Smiths Falls - Ottawa centre-lines + stations from the downloaded NRWN Ontario v2.0 shapefiles.

usage: python -I scripts/extract_corridor_nrwn.py <dir with NRWN_ON_2_0_*.shp> <out.geojson>
Source: Natural Resources Canada, National Railway Network (NRWN) Ontario v2.0, Open Government Licence - Canada.
Only attributes needed for provenance are kept. The raw download is never committed; this derived extract is.
"""
import json, sys
import shapefile

BBOX = (-76.1, 44.85, -75.6, 45.45)
SF = (-76.0173536, 44.9057842)   # NRWN station point, Smiths Falls
KEEP = ("TRACKCLASS", "TRACKNAME", "NUMTRACKS", "SUBDI1NAME", "OPERATOENA", "STATUS", "SPEEDPASSE", "GEOACCURA")


def main(d, out):
    feats = []
    r = shapefile.Reader(d.rstrip("/") + "/NRWN_ON_2_0_TRACK", encoding="cp1252")
    for sr in r.iterShapeRecords():
        rec = sr.record.as_dict(); bb = sr.shape.bbox
        if not (bb[0] < BBOX[2] and bb[2] > BBOX[0] and bb[1] < BBOX[3] and bb[3] > BBOX[1]):
            continue
        via = rec["OPERATOENA"] == "VIA Rail" and rec["SUBDI1NAME"] in ("Smiths Falls", "Alexandria", "Beachburg")
        # CP-owned track through Smiths Falls station (VIA trains run on it): keep only within ~1.5 km of the station
        near = rec["OPERATOENA"] == "Canadian Pacific" and any(
            abs(x - SF[0]) < 0.02 and abs(y - SF[1]) < 0.013 for x, y in sr.shape.points)
        if not (via or near):
            continue
        pts = [[round(x, 7), round(y, 7)] for x, y in sr.shape.points]
        feats.append({"type": "Feature", "properties": {k.lower(): rec[k] for k in KEEP} | {"nid": rec["NID"]},
                      "geometry": {"type": "LineString", "coordinates": pts}})
    st = shapefile.Reader(d.rstrip("/") + "/NRWN_ON_2_0_STATION", encoding="cp1252")
    for sr in st.iterShapeRecords():
        x, y = sr.shape.points[0]
        if BBOX[0] < x < BBOX[2] and BBOX[1] < y < BBOX[3]:
            feats.append({"type": "Feature", "properties": {"station": sr.record["STNENNAME"], "stntype": sr.record["STNTYPE"]},
                          "geometry": {"type": "Point", "coordinates": [round(x, 7), round(y, 7)]}})
    doc = {"type": "FeatureCollection", "name": "nrwn-on-2.0-smiths-falls-ottawa",
           "attribution": "Contains information licensed under the Open Government Licence - Canada. Natural Resources Canada, National Railway Network (NRWN) Ontario v2.0.",
           "features": feats}
    json.dump(doc, open(out, "w"), separators=(",", ":"))
    print(len(feats), "features")


if __name__ == "__main__":
    main(*sys.argv[1:3])
