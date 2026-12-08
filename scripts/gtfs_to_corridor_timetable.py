# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Convert VIA Rail's GTFS schedule into a corridor-timetable/0.1 file for one service day (Smiths Falls - Ottawa only).

usage: python -I scripts/gtfs_to_corridor_timetable.py <unzipped GTFS dir> <YYYYMMDD> <out.json>
Source: VIA Rail GTFS (viarail.zip), Open Government Licence - Canada v2 (sources.json: via-rail-gtfs-2026-11).
The raw feed is not committed; the derived file is, with attribution.

Times at Ottawa, Fallowfield and Smiths Falls are copied from the feed (status "sourced").  Trains that pass Smiths Falls
without stopping have no time there; the model still needs one, because Smiths Falls is the edge of the modelled line.
For those the Smiths Falls time is ESTIMATED from the feed itself: the shortest Smiths Falls <-> Fallowfield time of the
trains that do stop at both (the stop is then a pass, with no dwell).  Each such stop is marked {"estimated": true}.
"""
import csv
import datetime as dt
import json
import sys

CODES = {"OTTW": "OTT", "FALL": "FF", "SMTF": "SF"}
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def secs(t):
    h, m, s = (int(x) for x in t.split(":"))
    return h * 3600 + m * 60 + s


def hms(v):
    return f"{v // 3600:02d}:{v % 3600 // 60:02d}:{v % 60:02d}"


def main(d, date, out):
    R = lambda f: list(csv.DictReader(open(f"{d}/{f}", encoding="utf-8-sig")))
    feed = R("feed_info.txt")[0]
    day = dt.date(int(date[:4]), int(date[4:6]), int(date[6:]))
    stop_cp = {s["stop_id"]: CODES[s["stop_code"]] for s in R("stops.txt") if s.get("stop_code") in CODES}
    cal = {c["service_id"]: c for c in R("calendar.txt")}
    exc = {(c["service_id"], c["date"]): c["exception_type"] for c in R("calendar_dates.txt")}

    def runs(sid):
        e = exc.get((sid, date))
        if e:
            return e == "1"
        c = cal.get(sid)
        return bool(c) and c["start_date"] <= date <= c["end_date"] and c[DAYS[day.weekday()]] == "1"

    trips = {t["trip_id"]: t for t in R("trips.txt")}
    st = {}
    for r in R("stop_times.txt"):
        if r["stop_id"] in stop_cp:
            st.setdefault(r["trip_id"], []).append(r)
    # Smiths Falls <-> Fallowfield running time, from trains that stop at both (any day): used for non-stopping trains
    sf_ff = []
    for rows in st.values():
        t = {stop_cp[r["stop_id"]]: r for r in rows}
        if "SF" in t and "FF" in t:
            a, b = (t["SF"]["departure_time"], t["FF"]["arrival_time"]) if int(t["SF"]["stop_sequence"]) < int(t["FF"]["stop_sequence"]) \
                else (t["FF"]["departure_time"], t["SF"]["arrival_time"])
            sf_ff.append(secs(b) - secs(a))
    run_sf_ff = min(sf_ff)
    trains = []
    for tid, rows in st.items():
        trip = trips[tid]
        if not runs(trip["service_id"]) or len(rows) < 2:
            continue
        rows.sort(key=lambda r: int(r["stop_sequence"]))
        cps = [stop_cp[r["stop_id"]] for r in rows]
        up = cps.index("OTT") > cps.index("FF") if "OTT" in cps else False
        stops = []
        for r in rows:
            cp = stop_cp[r["stop_id"]]
            s = {"cp": cp}
            first, last = (cp == "SF" and up) or (cp == "OTT" and not up), (cp == "OTT" and up) or (cp == "SF" and not up)
            if not first:
                s["arr"] = r["arrival_time"]
            if not last:
                s["dep"] = r["departure_time"]
            stops.append(s)
        if "SF" not in cps:                         # passes Smiths Falls: boundary time estimated
            ff = next(r for r in rows if stop_cp[r["stop_id"]] == "FF")
            if up:
                stops.insert(0, {"cp": "SF", "dep": hms(secs(ff["arrival_time"]) - run_sf_ff), "estimated": True})
            else:
                stops.append({"cp": "SF", "arr": hms(secs(ff["departure_time"]) + run_sf_ff), "estimated": True})
        if up and stops[0]["cp"] != "SF" or (not up and stops[0]["cp"] != "OTT"):
            continue
        trains.append({"id": trip.get("trip_short_name") or tid, "direction": "up" if up else "down", "stops": stops})
    first = min(secs(t["stops"][0]["dep"]) for t in trains)
    origin = max(0, (first - 600) // 3600 * 3600)
    trains.sort(key=lambda t: secs(t["stops"][0]["dep"]))
    est = sum(1 for t in trains for s in t["stops"] if s.get("estimated"))
    desc = (f"VIA's published schedule for {day.strftime('%A %d %b %Y')} (GTFS): {len(trains)} trains between Ottawa and Smiths Falls. "
            f"Times sourced; {est} Smiths Falls pass times estimated.")
    doc = {"schema": "corridor-timetable/0.1", "status": "sourced", "source": "via-rail-gtfs-2026-11", "description": desc,
           "attribution": "Contains information licensed under the Open Government Licence - Canada. VIA Rail Canada GTFS schedule.",
           "service_date": date, "feed_start_date": feed["feed_start_date"], "feed_end_date": feed["feed_end_date"],
           "time_origin": hms(origin),
           "notes": ["Times are VIA's published schedule, not actual running.",
                     f"Smiths Falls times marked estimated: Fallowfield time +/- {run_sf_ff // 60} min (shortest scheduled SF-FF time in the feed); those trains do not stop there.",
                     "Platform tracks, consist and passenger counts are not in the feed.",
                     "Each trip is modelled on its own: trains appear at their first modelled stop and leave the model at the last."],
           "trains": trains}
    json.dump(doc, open(out, "w"), indent=1)
    print(len(trains), "trains;", "origin", hms(origin), "; SF-FF min run", run_sf_ff, "s")


if __name__ == "__main__":
    main(*sys.argv[1:4])
