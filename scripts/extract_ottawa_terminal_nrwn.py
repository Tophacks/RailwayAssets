# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Extract NRWN Ontario v2.0 track features within 2.5 km of Ottawa station (yard, siding, main) for layout comparison.

usage: python -I scripts/extract_ottawa_terminal_nrwn.py <dir with NRWN_ON_2_0_TRACK.shp> <out.geojson>
Source: Natural Resources Canada, National Railway Network (NRWN) Ontario v2.0, Open Government Licence - Canada (2016/17, +/-10 m).
"""
import json, math, sys
import shapefile

LON0, LAT0 = -75.65167, 45.41639      # station point (Wikipedia coordinates; NRWN station point is within metres)


def main(d, out):
    k = 111320 * math.cos(math.radians(LAT0))
    feats = []
    for sr in shapefile.Reader(d.rstrip("/") + "/NRWN_ON_2_0_TRACK", encoding="cp1252").iterShapeRecords():
        p = sr.shape.points
        if p and min(math.hypot((x - LON0) * k, (y - LAT0) * 110574) for x, y in p) < 2500:
            r = sr.record.as_dict()
            feats.append({"type": "Feature", "properties": {"trackclass": r["TRACKCLASS"], "trackname": r["TRACKNAME"], "numtracks": r["NUMTRACKS"],
                                                            "operator": r["OPERATOENA"], "subdivision": r["SUBDI1NAME"], "nid": r["NID"]},
                          "geometry": {"type": "LineString", "coordinates": [[round(x, 7), round(y, 7)] for x, y in p]}})
    json.dump({"type": "FeatureCollection", "name": "nrwn-on-2.0-ottawa-terminal",
               "attribution": "Contains information licensed under the Open Government Licence - Canada. Natural Resources Canada, NRWN Ontario v2.0.",
               "features": feats}, open(out, "w"), separators=(",", ":"))
    print(len(feats), "features")


if __name__ == "__main__":
    main(*sys.argv[1:3])
