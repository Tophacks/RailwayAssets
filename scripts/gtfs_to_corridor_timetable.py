# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Convert VIA Rail's GTFS schedule into a corridor-timetable/0.1 file for one service day (Brockville / Smiths Falls - Ottawa only).

usage: python -I scripts/gtfs_to_corridor_timetable.py <unzipped GTFS dir> <YYYYMMDD> <out.json> [brockville-ottawa|smiths-falls-ottawa]
Source: VIA Rail GTFS (viarail.zip), Open Government Licence - Canada v2 (sources.json: via-rail-gtfs-2026-11).
The raw feed is not committed; the derived file is, with attribution.

Times at Ottawa, Fallowfield, Smiths Falls and Brockville are copied from the feed (status "sourced"). The model line ends
at Brockville (default) or Smiths Falls (``smiths-falls-ottawa``). A train that passes that end stop without stopping has
no time there, but the model needs one, so it is ESTIMATED from the feed itself: the time at the nearest stop the train
does make, minus/plus the shortest scheduled time between the end stop and that stop over all trains in the feed.
Each such stop is marked {"estimated": true, "estimated_from": <stop>}. Intermediate stops a train passes are simply
not calls (the train runs through).
"""
import csv
import datetime as dt
import json
import sys

CODES = {"OTTW": "OTT", "FALL": "FF", "SMTF": "SF", "BRKV": "BRK"}
LINES = {"brockville-ottawa": ["BRK", "SF", "FF", "OTT"], "smiths-falls-ottawa": ["SF", "FF", "OTT"]}
NAMES = {"BRK": "Brockville", "SF": "Smiths Falls"}
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def secs(t):
    h, m, s = (int(x) for x in t.split(":"))
    return h * 3600 + m * 60 + s


def hms(v):
    return f"{v // 3600:02d}:{v % 3600 // 60:02d}:{v % 60:02d}"


def main(d, date, out, line="brockville-ottawa"):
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
    order = LINES[line]
    e0, inner = order[0], order[1]
    # boundary <-> each other stop: shortest scheduled time over trains that stop at both (any day); used when a train passes
    # the boundary stop without stopping
    run_e0 = {}
    for rows in st.values():
        t = {stop_cp[r["stop_id"]]: r for r in rows}
        if e0 not in t:
            continue
        for x in order[1:]:
            if x in t:
                a, b = (t[e0]["departure_time"], t[x]["arrival_time"]) if int(t[e0]["stop_sequence"]) < int(t[x]["stop_sequence"]) \
                    else (t[x]["departure_time"], t[e0]["arrival_time"])
                run_e0[x] = min(run_e0.get(x, 10 ** 9), secs(b) - secs(a))
    trains = []
    for tid, rows in st.items():
        trip = trips[tid]
        rows = [r for r in rows if stop_cp[r["stop_id"]] in order]
        if not runs(trip["service_id"]) or len(rows) < 2 or not ({"FF", "OTT"} & {stop_cp[r["stop_id"]] for r in rows}):
            continue
        rows.sort(key=lambda r: int(r["stop_sequence"]))
        cps = [stop_cp[r["stop_id"]] for r in rows]
        up = order.index(cps[-1]) > order.index(cps[0])
        stops = []
        for k, r in enumerate(rows):
            s = {"cp": cps[k]}
            if not (k == 0 and (cps[k] == e0 or cps[k] == "OTT")):
                s["arr"] = r["arrival_time"]
            if not (k == len(rows) - 1 and (cps[k] == e0 or cps[k] == "OTT")):
                s["dep"] = r["departure_time"]
            stops.append(s)
        if e0 not in cps:                           # passes the boundary stop: its time is estimated
            ref = rows[0] if up else rows[-1]
            x = stop_cp[ref["stop_id"]]
            if x not in run_e0:
                continue
            if up:
                stops.insert(0, {"cp": e0, "dep": hms(secs(ref["arrival_time"]) - run_e0[x]), "estimated": True, "estimated_from": x})
            else:
                stops.append({"cp": e0, "arr": hms(secs(ref["departure_time"]) + run_e0[x]), "estimated": True, "estimated_from": x})
        stops[0].pop("arr", None)
        stops[-1].pop("dep", None)
        if (stops[0]["cp"], stops[-1]["cp"]) not in ((e0, "OTT"), ("OTT", e0)):
            continue
        trains.append({"id": trip.get("trip_short_name") or tid, "direction": "up" if up else "down", "stops": stops})
    first = min(secs(t["stops"][0]["dep"]) for t in trains)
    origin = max(0, (first - 600) // 3600 * 3600)
    trains.sort(key=lambda t: secs(t["stops"][0]["dep"]))
    est = sum(1 for t in trains for s in t["stops"] if s.get("estimated"))
    desc = (f"VIA's published schedule for {day.strftime('%A %d %b %Y')} (GTFS): {len(trains)} trains between Ottawa and {NAMES[e0]}. "
            f"Times sourced; {est} {NAMES[e0]} pass times estimated.")
    doc = {"schema": "corridor-timetable/0.1", "line": line, "status": "sourced", "source": "via-rail-gtfs-2026-11", "description": desc,
           "attribution": "Contains information licensed under the Open Government Licence - Canada. VIA Rail Canada GTFS schedule.",
           "service_date": date, "feed_start_date": feed["feed_start_date"], "feed_end_date": feed["feed_end_date"],
           "time_origin": hms(origin),
           "notes": ["Times are VIA's published schedule, not actual running.",
                     f"{NAMES[e0]} times marked estimated (trains that do not stop there): time at the nearest stop +/- the shortest scheduled time from {e0} to that stop in the feed ({', '.join(f'{k} {v // 60} min' for k, v in run_e0.items())}).",
                     "Platform tracks, consist and passenger counts are not in the feed.",
                     "Each trip is modelled on its own: trains appear at their first modelled stop and leave the model at the last."],
           "trains": trains}
    json.dump(doc, open(out, "w"), indent=1)
    print(len(trains), "trains;", "origin", hms(origin), "; shortest runs from", e0, run_e0, ";", est, "estimated")


if __name__ == "__main__":
    main(*sys.argv[1:5])
