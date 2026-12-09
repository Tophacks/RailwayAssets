# Smiths Falls – Ottawa corridor simulation (software-simulated, not validated)

Branch `claude/corridor-ottawa`. Everything here runs the existing Venture stock, physics, interlocking and signalling; nothing was rebuilt.

## What was built
| Piece | Where |
|---|---|
| Alignment importer (NRWN → fitted piecewise-circular alignment, quality report) | `corridor/georef.py`, `corridor/smiths_falls_ottawa.py`, `scripts/extract_corridor_nrwn.py`, `docs/CORRIDOR_DATA.md` |
| Connected network (SF, loops L1/L2, Fallowfield, Ottawa ladder) on existing `geometry.network.TrackNetwork` | `corridor/network.py` |
| Autonomous multi-train engine | `corridor/engine.py`, scenarios `corridor/scenarios.py` |
| Exporter (geometry + recorded runs) | `corridor/export.py`, `scripts/run_corridor_sim.py` |
| 3D browser demo | `corridor_demo/` (three.js vendored, MIT) |
| Stations | Ottawa rev2 (500 m provisional), Smiths Falls, Fallowfield |

## Engine in one paragraph
Control points (CPs) own a section each. A train asks for a *hop*: a route from its current edge to a hold or berth point at the next CP. The interlocking grants it only if no edge on it is occupied or locked in either direction (single track). Movement authority ends at the end of the last granted hop; the controller brakes to that point on a braking-curve speed profile with a creep floor, and requests the next hop early so unobstructed trains run through. Meets therefore happen at loops or Fallowfield, because the opposing hop is refused until the train clears. Terminals (SF, OTT) reverse the set (cab car leads) after the turn-around dwell. Arrivals at Ottawa take the first free platform track. Invariant checked every step: no two trains share an edge (`overlaps` must be 0).

## Results (experiments/results/corridor_sim.md)
`single-train`, `meet`, `service-4` and `ottawa-staging` all complete with 0 edge overlaps; max stop error ≈ 2–3 m. These are *software* results; no real operation was compared.

## Sourced / estimated / assumed / blocked
| Item | Status |
|---|---|
| Centre-line geometry (65.7 km) | SOURCED NRWN Ontario v2.0 (2016/17, ±10 m); fit p95 deviation 1.4 m, max 7.2 m |
| Station positions on the line | ESTIMATED from NRWN station points / Wikipedia coordinates |
| Number of tracks, loops, loop lengths and positions (loops at NRWN siding attach points ≈ 22.4 and 35.9 km) | ASSUMED – NRWN classification only, not verified track layout |
| Line top speed 160 km/h (founder; unverified), curve cap √(0.8 R) (assumed), diverging 25 km/h, station 40 km/h (estimated) | real speed restrictions BLOCKED |
| Elevation / gradient | BLOCKED (NRWN Z = 0); flat assumed |
| Ottawa platform length 500 m | ESTIMATED – founder visual estimate, unsurveyed, imagery predates renovations, per-platform lengths may differ; elevated platform is next to Track 1, others low-level; level boarding NOT assumed |
| Ottawa tracks east of the NRWN end | ASSUMED straight extension of 1.1 km |
| Signalling, aspects, block layout | ASSUMED: intermediate automatic block signals about every 3 km (19 block CPs B01–B19, 60 m windows), direction locked per single-line territory between passing places. Since 2026-12 the aspects drive the trains (generic four-aspect cascade, see "Train control" below). Real signal locations and VIA/CN rules BLOCKED |
| Timetable, dwell, turn-around | Timetable SOURCED for one day: VIA GTFS, Wed 9 Dec 2026 (`via-2026-12-09`); Smiths Falls pass times of non-stopping trains ESTIMATED. Dwell: fixed per call, or a passenger model with ASSUMED seconds per passenger (below) |
| Doors / boarding | Doors per side from vehicle specs (1 per coach and cab car, ESTIMATED → 5 per set); door opening time 3.0 s (ESTIMATED, coach spec); 2.0 s per passenger per door level, 3.5 s step (ASSUMED placeholders); passenger counts in scenarios ASSUMED |
| Ottawa double berthing | OBSERVED by the founder ("they do it all the time"); no document found. The RULE is ASSUMED: a joint at mid-platform makes two berths per track (240+ m each); a free full track is always preferred; the shared near-half berth is the last resort. When and where VIA really does it is BLOCKED (no operating documents) |

## Known limitations
- Following trains are spaced by the ASSUMED 3 km blocks (B-signals), not by real signal positions (BLOCKED).
- Occupancy is per edge: one train per piece. Double berthing exists only at Ottawa (below); elsewhere one train per track.
- Cab-leading running reuses forward physics with mirrored poses.
- SF platform sits on a gently curved fitted alignment; the straight station model is a chord.
- ORWN could not be downloaded; the NRWN vs ORWN comparison is open.

## Run it
```bash
.venv/bin/python scripts/run_corridor_sim.py meet service-4 ottawa-staging single-train
.venv/bin/python -m pytest tests/corridor -q
```
Demo: serve the repository root with any static file server (for example `python -m http.server 8000`) and open `/corridor_demo/index.html`. The page lists WebGL, asset and render problems in its Diagnostics panel instead of a black screen; the schematic and event timeline keep working without WebGL. **Browser check (headless Chromium, software GL, files served by request interception):** the `meet` run loads, WebGL initialises, 12/12 GLBs load, 0 page errors, and the free, overhead, trackside and follow cameras plus schematic and timeline render. Not tested: real GPU performance, other browsers, long-session memory, the `service-4`/`ottawa-staging` runs in the UI.

## Requests to other sessions
- **TransitOps**: see `docs/CORRIDOR_INTEGRATION.md`.
- **Founder**: review Ottawa rev2 (per-platform lengths, which platforms are low-level); supply real track plan or operational documents if available.
- **Anyone with access**: obtain ORWN and compare; widen the NRWN extract east of Ottawa station; open `corridor_demo/index.html` in a browser and report diagnostics.

## Update: Ottawa boarding (founder, 2026-12)
The founder states the platform nearest the main building (Track 1) is level-boarding and the other platforms are not. Sources agree in kind: Wikipedia lists one standard-level side platform and three low-level island platforms; VIA (2019) describes a heated boarding platform "at level with the train door". No source gives the deck height, platform lengths or which rolling stock it matches, so the modelled height stays a placeholder and no level-boarding result is claimed. Row changed from "NOT assumed" to ESTIMATED (founder + VIA + Wikipedia) in `specifications/stations/via-rail.ottawa-station-generic-rev2.json`. Unconfirmed forum posts mention further platform work in 2025-26; not used.

## Copying the demo into another site
`python scripts/bundle_corridor_demo.py` writes `site/corridor-demo/` (about 11 MB, static files, only the 12 GLBs it loads). Copy that folder under any web root and open `index.html` over http(s). Tested standalone in headless Chromium from a sub-path: all GLBs load, no errors.

## Update: Ottawa double berthing
Founder-observed practice, implemented as an assumed rule (`cp.berth2`, `corridor/engine.py` `track_candidates`). A set at the far end blocks the one behind it from leaving first: the rear (near) set can leave, the front set waits. Scenario `ottawa-double-berth`: five stabled sets fill every track, the arrival stands about 248 m behind one of them (near half), 0 overlaps. Which tracks and times VIA really uses are not modelled.

## Ottawa ladder and yard: what NRWN shows (no model change yet)
`scripts/extract_ottawa_terminal_nrwn.py` extracts every NRWN track within 2.5 km of the station into `references/corridor/nrwn_ottawa_terminal.geojson` (OGL-Canada, ±10 m, 2016/17). Overlay with the modelled tracks: `docs/ottawa_nrwn_overlay.png` (black = model, red = Yard, blue = Siding, green = Main).
- Features: 8 "Yard / Ottawa Terminal" fragments, 1 "Siding / Ottawa Terminal" (about 1.3 km, running alongside), 8 Main fragments; every segment has NUMTRACKS = 1, so the number of parallel tracks cannot be read from NRWN.
- The yard fan starts about 280 m west of the station point and spreads over roughly 600 m, about the same place as the modelled throat (window starts 300 m west). Its lateral spread (about 60 m) is wider than the five modelled platform tracks (about 33 m), so NRWN suggests more tracks than the five platform tracks (yard / stabling), count unknown.
- Beyond about 600 m east of the station the real main line curves away to the south-east; the modelled tracks stay straight (the ASSUMED extension), so they drift about 150 m from NRWN at their east end. This only affects the empty tail east of the platforms.
- The model's platforms start about 180 m east of the station point; where the real platforms lie relative to the building is not sourced.
Not changed because nothing here gives a track count, positions or switch layout. Needed from the founder: how many yard/stabling tracks exist and which platform tracks they continue from; where the platforms sit relative to the building; where the double berths are.

## Founder input on Ottawa (2026-12): yard has 3 tracks; platforms centred on the building
Checked against the fitted alignment before building:
- The building (Wikipedia coordinates) projects to about 200 m WEST of the alignment end, about 40 m north of track 1. The modelled platforms (centre about 430 m east of the alignment end) are therefore about 630 m east of the building.
- The fitted line is straight only for the last 300 m before its end (straightness check: 0.17 m over 300 m, 4.8 m over 400 m, 25 m over 500 m). Centring 500 m platforms on the building needs the throat ladder on the curve west of the station.
- The track library (`geometry.network.insert_crossover`) builds crossovers on straight track only. A compact No. 8 ladder on the straight part moves the platforms only about 60 m west, so it does not meet the request.
Decision pending (H-028): extend the library to curved-track crossovers, or accept an offset.

## Update: Ottawa rebuilt on a curved ladder (founder option 1, 2026-12)
- **Library:** `geometry.network` gained `offset_alignment` and `offset_chainage` (exact parallels of straight and arc track) and `bent_diagonal`. `insert_crossover(..., s_pb=...)` now lays a crossover on curved track by curvilinear mapping of the standard straight-frame diagonal. Straight-track calls take the unchanged code path, so existing results are identical. Tests: `tests/geometry/test_curved_crossover.py`. Status: a curvilinear approximation of a curved crossover, not a manufacturer's curved-turnout design.
- **Ottawa:** eight tracks numbered from the building side. T1 is the elevated side platform track, T2–T5 are the low-level island tracks, and T6–T8 are the yard (3 tracks, founder). T8 is the fitted NRWN line and the approach. A No. 8 ladder (ASSUMED type; 20 m lead-in and 10 m gaps ASSUMED) runs T8→T7→…→T1 on the curve west of the station. Platforms are centred on the building's chainage (Wikipedia coordinates), within 1 m (test). Yard track spacing is 4.5 m (ASSUMED). Yard tracks have stabling points only, and arrivals never use them. Tracks end 150 m past the platforms (ASSUMED), so the 1.1 km straight extension is gone. Parallel tracks start 30 m before their first crossover.
- **Check against NRWN** (`docs/ottawa_nrwn_overlay.png`): the tracks now fan out on the curve where the NRWN yard does, and their east end no longer drifts from NRWN. Known misfit: the 8 tracks span 46.6 m north of the fitted line, while the building point is about 40 m north of it, so with the platform and the model building the station sits about 15–25 m further north than the Wikipedia point. That is within NRWN's ±10 m plus the uncertainty of a single building coordinate, but it is not verified.
- **Scenarios:** `ottawa-staging` now stables sets in yard tracks 6–8 and platform tracks 1–3; the arrivals take 4 and 5. Every scenario completes with 0 overlaps.

## Update: intermediate block signals (2026-12)
* Between passing places the single line is now split into blocks of about 3 km (`BLOCK_SPACING`, ASSUMED). Each block signal is a one-track control point (`kind: "block"`, ids B01–B19) with hold points 2 m inside each end of a 60 m window.
* A train needs a movement authority only to the next free block, so following trains run on the same single line. Opposing moves are still prevented: the engine locks the direction of the whole territory between two passing places (SF, L1, L2, FF, OTT) while any train holds it (`Engine.opposing_in_territory`). A request is refused with "single line X is in use by Y in the opposite direction".
* Effect (`follow` scenario, three up trains 300 s apart): total departure delay 613 s → 1 s; Ottawa arrivals 2057/2924/3777 s → 2063/2389/2672 s. `meet` and `service-4` are unchanged, as expected for opposing traffic.
* `network.build(blocks=False)` gives the previous layout.
* Real signal positions, aspects and approach control are BLOCKED (no signalling plan for the Smiths Falls Subdivision has been found). The demo draws block signals as small ticks on the schematic and leaves them out of the station list.

## Update: dwell model (2026-12)
* A call can carry passenger counts (`Call(board=, alight=)`). Then dwell = door-open delay + door opening time + (board + alight) × seconds per passenger ÷ doors + door-close lead, and never less than the call's own `dwell` (the scheduled minimum or turn-around). Without counts nothing changes.
* Boarding is "level" when a standard-height platform serves the track (Ottawa S1, track 1, per the founder) and "step" otherwise (all other Ottawa platforms, Fallowfield, Smiths Falls).
* Seconds per passenger (`pax_s_level` 2.0, `pax_s_step` 3.5) are ASSUMED placeholders with no source; only the ordering (level faster than steps) is meant. All doors are assumed to be used evenly, which flatters the result.
* `boarding` scenario: 250 alighting at Ottawa take 116 s on track 1 (level) and 191 s on track 3 (low-level).

## Update: timetable loader (2026-12)
* `corridor/timetable.py` turns a `corridor-timetable/0.1` JSON file into a scenario: trains do not leave before their timetabled departure, arrivals get `late_s`, and optional passenger counts feed the dwell model. Every file must state its `status` and `source`.
* No timetable ships. The only public time found is a news report that train 41 leaves Ottawa at 04:56 from 25 Oct 2026. It came from a search snippet; the article hosts were unreachable from here, so it was not verified and is not used. The test fixture (`tests/corridor/data/timetable_synthetic.json`) has invented round times and is marked `synthetic-test`.
* Timetables belong to TransitOps (docs/CORRIDOR_INTEGRATION.md); this loader is the hand-over point.

## Update: VIA's published timetable (GTFS, 2026-12)
* VIA publishes its whole schedule as a GTFS file (`references/sources.json`: `via-rail-gtfs-2026-11`, feed valid 2 Nov 2026 – 3 Mar 2027, Open Government Licence – Canada). There is no official real-time API.
* `scripts/gtfs_to_corridor_timetable.py <gtfs dir> <YYYYMMDD> <out>` writes one service day for Ottawa, Fallowfield and Smiths Falls. Committed: `corridor/data/timetables/via_2026-12-09.json` (Wednesday; 15 trains). It confirms train 41 leaves Ottawa at 04:56 (Monday–Saturday).
* 7 of the 15 trains pass Smiths Falls without stopping, so the feed has no time there. Smiths Falls is the edge of the model, so those times are ESTIMATED as the Fallowfield time ± 25 min (the shortest scheduled Smiths Falls – Fallowfield time in the feed) and flagged `"estimated": true`.
* Each trip is modelled on its own: sets appear at their first stop and leave at the last. How VIA turns sets at Ottawa, and which platform each train uses, are not in the feed (ASSUMED: first free track).
* Result (`via-2026-12-09`): all 15 trains complete, no overlaps, one meet wait (train 50 holds 313 s at Loop 2 for train 45). Every modelled arrival is EARLY, by 0.2–12 min. This is a gap between model and schedule, not a finding about VIA: the schedule includes recovery time, and the model lacks the real speed restrictions (BLOCKED) and uses 160 km/h wherever curves allow. Treat lateness numbers as a check on the model, not on VIA.
* Weekend day added (2026-12): `corridor/data/timetables/via_2026-12-13.json`, Sunday 13 Dec 2026, 14 trains (8 Smiths Falls pass times ESTIMATED). No train 41 on Sundays; 43, 647 and 646 run. Result: all complete, no overlaps, the same 313 s meet wait (train 50 for train 45 at Loop 2). Saturday has 12 trains and can be generated with the same script.

## Update: running times fitted to the timetable (2026-12)
* `scripts/fit_section_speeds.py` fits one speed cap per stretch between stations so that a single simulated set, stop to stop, matches the SHORTEST scheduled time for that stretch on the committed timetable days. Result (`corridor/data/section_speeds.json`): Fallowfield – Ottawa 63.5 km/h (scheduled 16 min, train 643; 10.2 min without a cap), Smiths Falls – Fallowfield 133 km/h (scheduled 25 min, train 54; 22.6 min without a cap).
* ESTIMATED, not speed limits: the caps absorb schedule padding and every restriction the model lacks (real limits are BLOCKED). The low Ottawa figure most likely reflects slow running near Ottawa (junctions, curves, station approach) plus recovery time; the model cannot tell these apart.
* Applied only to timetable scenarios (`Scenario.params`); the synthetic scenarios still use 160 km/h with curve and station limits.
* Effect (Wednesday): arrivals were 0.2–12 min early; now most are within 2 min, with the largest differences at Ottawa arrivals (up to 5.5 min early) and one Smiths Falls arrival 8.6 min early (train 47, which has a long scheduled run).

## Update: sets turn at Ottawa (2026-12)
* Timetable scenarios now reuse sets at Ottawa (`timetable.pair_turns`). ASSUMED rule, because VIA's set rotations are not in GTFS: each departure takes the set that arrived earliest among those that arrived at least 15 min before it (first in, first out). Departures with no such set start from a staged set; arrivals not reused leave the model.
* Wednesday 9 Dec: 50→53 (22 min), 52→645 (57 min), 40→55 (17 min). Sunday 13 Dec: 50→53, 52→55, 40→647. A late arrival now delays the paired departure.
* Real pairings, minimum turn time and which Ottawa platform each set uses are BLOCKED (founder input welcome).

## Update: Saturday and timetable comparison (2026-12)
* Third timetable day: `via-2026-12-12`, Saturday, 12 trains.
* The demo shows a "Timetable vs simulation" table for timetable runs (scheduled vs simulated arrival per train and stop).

## Update: the line now runs Brockville – Smiths Falls – Ottawa (expansion phase 2, 2026-12)
* Alignment: `corridor/brockville_ottawa.py` → `corridor/data/brockville_ottawa.alignment.json`, 110.6 km, fitted from both NRWN extracts (p95 deviation 1.5 m, max 7.2 m). Same coordinate origin (Smiths Falls station point) as before. The Smiths Falls – Ottawa part matches the old alignment within 1.04 m (p95 0.01 m); chainage is shifted by 44 943.5 m.
* NRWN has a through route at Smiths Falls (largest bend between vertices 10.5°, no reversal), so trains run through. How VIA actually routes there is not verified.
* `network.build()` now builds this line by default; `build(line="smiths-falls-ottawa")` gives the old one. New or changed control points (all ASSUMED layouts):
  * **BRK**, Brockville model boundary: two tracks with an island platform on the first straight about 2 km north of the Brockville station point (the line has 260 m curves before it). The last ~2 km and the junction with the CN Kingston Subdivision are not modelled.
  * **L0**, loop at the NRWN siding about 10.4–10.9 km south of Smiths Falls (same method as L1/L2).
  * **SF**, Smiths Falls, now a through station on a curve: two tracks with bent crossovers, each with a platform. Evidence for a passing place: NRWN shows a 292 m siding at Smiths Falls, and the timetable has train 52 standing at Smiths Falls while train 53 runs through. The second platform (on the passing track) is ASSUMED because with one platform, stopping trains from both directions can lock each other out (this happened on the Sunday timetable). It is not drawn in the 3D station model. The real layout is unknown.
* Dispatching rule added (deadlock avoidance, a standard practice): a train may not take the last free track of a passing place while an opposing train is already on the single line beyond it, unless a train standing there faces the other way and can leave onto the line just vacated (`Engine.would_block_passing_place`). Without it, two following trains filled both Smiths Falls tracks while an opposing train was approaching.
* Timetables are converted for the whole line (`scripts/gtfs_to_corridor_timetable.py`, default `brockville-ottawa`). Brockville is the model edge, so only trains that pass Brockville without stopping need an estimated time there (4 on Wednesday; estimated from their nearest stop and the shortest scheduled time to it). Trains running through Smiths Falls no longer need estimates. Express trains that run non-stop between Fallowfield and Kingston are ASSUMED to use the Brockville line.
* Section speeds refitted: Brockville – Smiths Falls 94.2 km/h, Smiths Falls – Fallowfield 134.4 km/h, Fallowfield – Ottawa 63.5 km/h (ESTIMATED, include schedule padding).
* Finding (Wednesday): trains 40 (Toronto → Ottawa, non-stop past Brockville) and 47 (Ottawa → Toronto, Smiths Falls 13:40 → Brockville 14:14) must cross between Brockville and Smiths Falls around 13:50–14:14. With only L0 there, train 40 waits about 21 min at Brockville in the model, and the delay spreads to 55, 644 and 59. Either there is a passing place between Brockville and L0 that the data does not show, or train 40 runs faster or later past Brockville than the estimate. Not resolved; see H-031.
* Results on the whole line (all complete, no overlaps; arrivals vs timetable): Wednesday 21 of 38 within 2 min, Saturday 18 of 31, Sunday 19 of 34. Range −8.6 to +25 min. The late tail comes almost entirely from the train 40 / train 47 crossing between Brockville and L0 (above), which costs train 40 about 21 min at Brockville every day and spreads to the trains it meets later or turns into at Ottawa.

## Founder input: Brockville has 3 tracks, trains wait there to pass (2026-12)
* The Brockville model boundary now has 3 tracks (founder) with a two-crossover ladder towards Smiths Falls; spacing and platforms are ASSUMED, and it still sits about 2 km north of the station point because the line curves tightly before that (window lengthened to 520 m).
* This confirms the model's behaviour in the train 40 / train 47 case: train 40 waits at Brockville for train 47 to arrive. The wait itself is real, not a model error. What remains is that, after the wait, train 40 reaches Fallowfield late in the model because the section speeds were fitted to stopping trains (whose schedules include padding); a non-stopping express must run faster than that to keep its time. There is no sourced time at Brockville for those trains to fit to.
* Google Maps could not be used: its data and imagery are not openly licensed and need a paid API. OpenStreetMap (ODbL) would show sidings; the Overpass host was added to the environment, but the query was refused by this session's permission check, so no OSM data was used.

## Founder input: Smiths Falls Sub passing sidings (2026-12-08)
The founder lists the passing sidings between Smiths Falls and Ottawa as Smiths Falls East, Dwyer Hill and Fallowfield. They give the Smiths Falls Subdivision as 34.4 mi (55.4 km) of single track, with mile 0 at Federal Junction and Fallowfield at mile 3.37. I checked each point against NRWN (stations, mileposts, road crossings and track classes; distances snapped to the fitted alignment).

| Founder | NRWN | Model |
|---|---|---|
| Federal Junction, mile 0.0 | Mile post 0 and the "Federal" station point, both 56.07 km from Smiths Falls station | Line edge before Ottawa (Beachburg Sub to the station) |
| 34.4 mi sub | Federal to Smiths Falls station is 56.07 km = 34.8 mi, so mile 34.4 is about 0.7 km northeast of the station | Consistent |
| Smiths Falls East | "Siding" piece 0.87–1.0 km northeast of the station (mile ~34.2) | Not separate: length unknown, and the 2-track SF station already lets trains pass (noted in the SF status) |
| Dwyer Hill, primary meeting point | "Siding" at 22.4–22.8 km (mile ~20.7–20.9); Dwyer Hill Road crossing at 22.0 km | **L1, renamed "Dwyer Hill"**: existence now founder + NRWN; length ASSUMED |
| Richmond, Twin Elm (line passes through) | "Siding" in Richmond at 35.4–35.9 km (between the McBean St and Ottawa St crossings); nothing at Twin Elm Road (40.2 km) | **L2, renamed "Richmond (NRWN siding)"**: kept, marked UNCONFIRMED because the founder's list does not include it |
| Fallowfield, mile 3.37, siding beside the platforms | Station point at about mile 3.5 (0.27 km apart, within NRWN accuracy plus station-point placement) | FF already has 2 tracks, with the island platform serving both, so trains can meet while boarding. Status now cites the founder |

Mile values use 1 mi = 1.609344 km, measured from the NRWN mile-0 post, and are ESTIMATED. The founder's list says "most notably", so it may not be exhaustive. That is why Richmond stays as a passing place rather than being removed.

### Where the model's trains meet (2026-12-08 runs)
Method: opposing trains' sampled positions are checked for where they cross. The scratch scripts were not committed and the method is described here.

| Case | Meets between SF and FF | Arrivals within 2 min (Wed / Sat / Sun) |
|---|---|---|
| Model as committed (Richmond is a passing place) | Wed: Richmond ×2 (50/53 × 45; 52/645 × 40/55). Sat: Richmond ×1. Sun: Richmond ×1. Never Dwyer Hill | 21/38, 18/31, 19/34 |
| Test only, not committed: Richmond single track | The same meets move to Fallowfield (Wed ×3, Sat ×2). Sun: one at Dwyer Hill, one at Fallowfield | 20/38, 16/31, 17/34; all complete, no overlaps |

* VIA's schedule, interpolated linearly between stops (ESTIMATED), puts the 50 × 45 crossing about 36 km from Smiths Falls, which is at Richmond, not Dwyer Hill (22.6 km).
* So the model does not yet reproduce the founder's statement that trains frequently meet at Dwyer Hill. Likely causes, none of them resolved:
  * one fitted speed cap for the whole Smiths Falls – Fallowfield section, when real speeds vary along it (BLOCKED);
  * Richmond may not be a usable passing siding;
  * the founder's remark may refer to other trains or other days.
* No change to the model was made on this basis.

### Where the schedule wants trains to meet (`scripts/natural_meets.py`, 2026-12-08)
Method: each timetable train is simulated ALONE, keeping its scheduled stops, and opposing pairs are intersected where both are moving. This gives the place they would cross if neither had to wait. Two speed assumptions bound the result:
* "fitted": the fitted section caps;
* "fast": no caps, so the train runs at line speed and waits at its next stop.

All values are ESTIMATED. Results were the same on all three days (Saturday and Sunday have the same pairs under other train numbers, and Sunday adds 43 × 50 near Smiths Falls).

| Pair | Natural crossing (km from Smiths Falls) | Nearest passing place |
|---|---|---|
| 50 × 45 (Smiths Falls – Ottawa) | 40.1 to 42.4 | Richmond, 4–6 km away; Fallowfield, 8–10 km away; Dwyer Hill, 17+ km away |
| 47 × 40 (Brockville Sub) | −27.6 to −31.4 | Brockville, 11–15 km away; L0, 17–21 km away |
| 59 × 46 (Brockville Sub) | −16.2 to −18.3 | L0, 5.5–7.7 km away |

Reading:
* The schedule does not need Richmond. Without it, 50 × 45 meets at Fallowfield instead, at a small punctuality cost (above).
* None of these timetabled pairs naturally meets near Dwyer Hill.
* The largest gap is on the Brockville Sub, where 47 × 40 wants to cross 27–31 km south of Smiths Falls, far from any passing place the data shows. Either a passing siding exists there, or train 40's estimated Brockville time is wrong.

## Demo view update (2026-12-08)
These are presentation changes only. The recorded runs and the model are unchanged.
* **3D view:** sky gradient, softer lighting and a generic patchwork of fields. These are decoration and are labelled on the page as illustrative; no terrain or land-use data is used.
* **Floating labels:** each train shows its id and km/h; click a label to follow that train.
* **Status overlay:** clock, number of trains running, and the selected train's speed, position (at / between named places), direction and km.
* **Cameras:**
  * The follow camera chases from behind the direction of travel (worked out from motion, not from car heading) and switches to a running train when the selected one leaves the line.
  * The free camera starts around the current train.
  * The page now starts in follow mode at the first moment two trains are on the line.
* **"Line now" track diagram:** passing places are drawn with their number of tracks; platforms are marked. Train chips sit above the line for trains heading to Ottawa and below it for trains heading to Brockville. Labels stack instead of overlapping on narrow screens.
* **"Train graph":** distance against time for every train over the whole run, with VIA's scheduled arrivals as circles (timetable runs) and the selected train highlighted. Click or drag to jump in time.
* **Event list:** a colour dot per train; waits, holds and late departures are highlighted; it scrolls with playback; there is a "selected train" filter.
* `scripts/bundle_corridor_demo.py` rebuilt `site/corridor-demo`. Its data had been stale since the Brockville extension and is now current.

## Update: train control (2026-12-09)
Everything below is a GENERIC model (ASSUMED rules, labelled in `corridor/engine.py` `PARAMS`). It is not VIA's or CN's signalling, rulebook or train protection, which remain BLOCKED.

**Signals now drive the trains (`signal_mode: "lineside"`, the new default).**
* Every hold point is a signal (the B-block signals and the passing-place exits). Its aspect follows the repository's four-aspect cascade (`signalling/aspects.py`, rule R2), counted back from the end of the train's movement authority: STOP at the end, then APPROACH, then ADVANCE APPROACH, then CLEAR.
* The line is cleared up to 4 signals ahead when free (`signals_ahead`), so an unobstructed train sees CLEAR everywhere.
* Passing an APPROACH signal, the driver reduces at once to 48 km/h (`approach_kmh`, a placeholder) and is ready to stop at the next signal. The earlier model, braking exactly to the end of the authority (closer to cab signalling), is kept as `signal_mode: "cab"`.
* Dispatching rule: the road past a passing place into the next single-line stretch is set early only when no opposing train holds that stretch or the one after it. Otherwise it is set as late as in cab mode, so a train does not lock out an opposing train it will meet anyway.

**Driver model** (both modes):
* Holds each speed limit until the rear of the train clears it.
* Starts braking earlier to allow for brake build-up, and brakes harder the further it is over the braking curve.
* Cuts power early enough for the diesel's power response (`engine_response_s` 8 s, from the consist physics data, itself ESTIMATED).
* Before this change, the protection check (below) showed the driver running up to 14 km/h over curve limits and 35 km/h over the 25 km/h turnout limit.

**Protection check** (`protection`, on by default). Every second it compares the train with the modelled limit plus 5 km/h, and checks whether the train has passed a signal at STOP. If either happens, it applies the emergency brake and logs a `protection` event and an entry in the result's `protection` list. In every scenario and timetable day run on the final code, it never intervenes.

**Meet priority** (`meet_priority`, default `first_come`). With `late_first`, a train waits at its passing place when an opposing train that is more than 2 min later (`meet_priority_margin_s`) is already holding at the far end of the single line. On Wednesday 9 Dec it never applied, so the results are identical to `first_come`. VIA's real priorities are BLOCKED.

**Rail condition** (`rail_condition`: dry / wet / leaves). Scales the planned braking and the power used. The factors in `RAIL_CONDITION` are ASSUMED placeholders, not measured adhesion.

**Outputs.** Results and exports gain optional keys `signal_mode`, `aspects_seen` (per train) and `protection`. Events gain `signal` (a restrictive aspect passed) and `protection`. Existing keys are unchanged, and the demo describes the new events.

**Bug fixed.** A route signal was missing when two engines shared one corridor, so its interlocking routes already existed. Running several scenarios on one `network.build()` crashed with a KeyError.

**Section caps refitted** to the new driver (`corridor/data/section_speeds.json`, ESTIMATED): Fallowfield – Ottawa 66.4 km/h, Smiths Falls – Fallowfield 152.1 km/h, Brockville – Smiths Falls 96.5 km/h.

**Results** (all complete, 0 overlaps, 0 protection interventions; software only):

| Run | Before (5c451da) | Now, cab | Now, lineside |
|---|---|---|---|
| single-train, end time | 5448 s | 5882 s | 5885 s |
| follow (3 sets 5 min apart), end / total departure delay | 3286 s / 1 s | 3737 s / 93 s | 4160 s / 89 s |
| meet, total delay | 254 s | 350 s | 341 s |
| service-4, total delay | 385 s | 450 s | 448 s |
| Wed 9 Dec, arrivals within 2 min | 21/38 | 21/38 | 19/38 |
| Sat 12 Dec | 18/31 | – | 18/31 |
| Sun 13 Dec | 19/34 | – | 18/34 |

The Saturday and Sunday lineside rows come from the run just before the last small fix (2a16cff), which changed how passed signals are counted. All other rows were run on the final code.

* Trains are slower than before because each limit now holds until the rear has cleared it and braking starts earlier.
* In `follow`, the followers now see ADVANCE APPROACH and APPROACH aspects and slow down behind the leader, which spreads arrivals out.
* Timetable agreement is about the same; the late tail is still the train 40 / 47 crossing on the Brockville Sub (see above).
