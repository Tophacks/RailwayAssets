# Geographic reconstruction (phase 5.1, branch `phase5/geospatial`)

Replaces schematic alignments with geographically grounded geometry where a permitted source could be reached, and labels everything
else as fallback. **Not survey-grade.** NRWN declares a 10 m horizontal accuracy; nothing here is empirically validated.
Code: `geospatial/` (crs, pipeline, terrain, layers, export, segments). Scripts: `scripts/build_geospatial.py`, `scripts/verify_geospatial.py`,
`scripts/fetch_osm_demo_tile.py`. Export: `exports/geospatial/1.0.0/` (`railwayassets.geo-export/1.0.0`). Tests: `tests/geospatial/`.
Install: `pip install -e .[geospatial]` (pyproj, pillow). Rolling-stock coordinate conventions (docs/COORDINATES.md) are unchanged; no vehicle, physics,
simulation, `corridor/`, `railnet/` or `geometry/` file was modified.

## 1. Status at a glance

| # | segment (route order Ottawa -> Sarnia) | geometry | length | evidence |
|---|---|---|---|---|
| 1 | Ottawa - Fallowfield - Smiths Falls | **NRWN centreline, fitted** | 65.73 km | committed NRWN extract; 21 junction/siding/yard attachments; terrain context |
| 2 | Smiths Falls - Brockville | **NRWN centreline, fitted** | 44.91 km | committed NRWN extract; 17 attachments; terrain context |
| 3 | Brockville - Kingston - Belleville | fallback station polyline | 145.11 km (sourced 153) | BLOCKED: NRWN `brockville-toronto` preset not run |
| 4 | Belleville - Oshawa - Toronto Union | fallback station polyline | 173.81 km (sourced 182) | BLOCKED: same |
| 5 | Toronto Union - Bramalea - Georgetown | fallback station polyline | 45.18 km (sourced 47) | BLOCKED: `toronto-sarnia` preset; Bramalea has no coordinates in the sources (not invented) |
| 6 | Georgetown - Guelph - Kitchener | fallback station polyline | 51.43 km (sourced 54.37) | BLOCKED: same |
| 7 | Kitchener - Stratford - St. Marys - London | fallback station polyline | 90.21 km (sourced 93.63) | BLOCKED: same |
| 8 | London - Strathroy - Sarnia | fallback station polyline | 93.40 km (sourced 95.0) | BLOCKED: same |

Route 709.78 km: 110.64 km real (NRWN), 599.14 km fallback. A fallback segment is straight chords between sourced station coordinates
(`railnet/data/lines.json`); it has **no curvature, no elevation, no junctions** (null, never zero), and chords are always shorter than the track
(3.8-5.7 % on the long segments; the verifier asserts the physical lower bound). **The six fallback segments are placeholders for continuity,
not railway geometry.** They become `nrwn-centreline-fitted` by running the two prepared presets once NRWN is reachable; ids, the export schema and
the joint stations do not change.

## 2. Coordinate transformation contract (`geospatial/crs.py`, `manifest.contract`)

| frame | definition | use |
|---|---|---|
| geographic | WGS 84 lon/lat (EPSG:4326); NRWN is NAD83(CSRS) and treated as identical (about 1-2 m; carried as a 2 m uncertainty term) | storage, interchange |
| engineering | **per-segment local transverse Mercator** on GRS80, central meridian/latitude at the segment bounding-box centre (6 decimals, stored in `segment.frame`), k0 = 1, x east / y north in metres | all chainage, curvature, fitting |
| network | NAD83 / Ontario MNR Lambert (EPSG:3161), one continuous grid; scale 0.9989-1.0024 across the corridor | joining/display only, never lengths |
| utm | NAD83(CSRS) UTM 17N / 18N (EPSG:2958 / 2959), recorded for reference | cross-checks |
| vertical | terrain tiles on an unspecified mean-sea-level-like datum; CGVD2013 NOT certified | context only |

* **Why not one UTM zone or one metres-per-degree constant.** The corridor crosses the 78 degrees W zone boundary (Trenton / Cobourg) and spans 6 degrees
  of longitude; a UTM grid also carries a 0.9996 scale (400 m per 100 km). The per-segment frame keeps grid scale within 1e-4 on the longest
  segments (8 m per 100 km) and 3e-6 on the NRWN segments. Verified: exported chainage equals the independent GRS80 geodesic of the samples to 0.001-0.005 %.
* Chainage: **segment** (m along the fitted centreline from its first station), **route** (sum of segment lengths from Ottawa, in the manifest) and
  **sourced** (VIA timetable / milepost km from lines.json, never derived from geometry).
* Round trips are exact to export rounding: lon/lat <-> x/y 12 mm worst case (0.01 m and 1e-7 degree rounding), EPSG:3161 round trip < 1 micrometre.
* **GEO-D1 (finding).** `corridor.georef.LocalPlane`, used for the existing validated alignments in `corridor/data/`, is an equirectangular
  approximation. Against the GRS80 geodesic its lengths are 0.085 % short (Smiths Falls - Ottawa 65 678 m vs 65 734 m; Smiths Falls - Brockville
  44 950 m vs 44 909 m after the new fit) and the lon/lat positions derived from it are displaced by up to ~12 m at 65 km from its origin, i.e. a systematic error
  of the same size as NRWN's declared accuracy. Those alignments were **not modified** (the network model, signal positions and run-time fits depend on them);
  the new export is the corrected reference. Decide with the corridor owner whether to rebuild `corridor/data` in the new frame.

## 3. Sources, licences, blocked sources

| source | status | licence / attribution |
|---|---|---|
| NRCan NRWN Ontario v2.0, committed extracts (`references/corridor/`) | used for segments 1-2; declared accuracy 10 m (GEOACCURA), Z = 0 | Open Government Licence - Canada |
| `railnet/data/lines.json` station coordinates and sourced chainage | used for segments 3-8 | per `references/sources.json` entries |
| AWS Terrain Tiles (Terrarium) zoom 12 | used as terrain context (`z_terrain_m`) | AWS registry; upstream licences and per-tile source **unverified** |
| OSM API `/map`, one 0.9 km tile at Smiths Falls | demonstration layers + independent cross-check | ODbL 1.0, attribution and share-alike |
| NRWN for Brockville - Toronto and Toronto - Sarnia (NRCan hosts) | **BLOCKED** (proxy 403) | - |
| OSM Overpass | **BLOCKED** (connection reset during TLS) | - |
| OSM API at corridor scale | **not used**: 50 000-node cap, a 2 km urban tile was 6.6 MB, bulk use is against the API policy | - |
| Ontario GeoHub / Ontario Railway Network, municipal portals, Transport Canada crossing inventory | not on the session allow-list; not attempted | - |
| NRCan HRDEM / CDEM (railhead-quality, CGVD2013) | **BLOCKED** (same hosts) | - |
| New railway infrastructure documents / timetables | none retrievable in this session | - |

Unblock: allow the NRCan hosts, download `NRWN_ON_2_0_TRACK/STATION`, then

```bash
python -I scripts/extract_nrwn_segment.py brockville-toronto <dir> references/corridor/nrwn_brockville_toronto.geojson
python -I scripts/extract_nrwn_segment.py toronto-sarnia     <dir> references/corridor/nrwn_toronto_sarnia.geojson
```

and add the extracts to the segment specs (`geospatial/segments.py`: switch `source` to `nrwn`, list the extract, `from`/`to`, station names; the Toronto Union junction needs
a split of `toronto-sarnia` at Union). The subdivision list in the presets was never executed against the real attribute values and may need adjusting.

## 4. Pipeline (`geospatial/pipeline.py`, reuses `corridor.georef`)

1. **Clean**: drop non-finite/out-of-range points, consecutive duplicates (< 1e-7 degree), degenerate and duplicate (including reversed) segments; counts are reported, coordinates are never edited.
2. **Connect**: segment graph in the engineering frame, 3 m endpoint snap, shortest path over main-line classes between the two station nodes (order is correct by construction).
3. **Ambiguity**: connected components, length outside the route component, endpoint connectivity, and an edge-disjoint alternate route (flagged if < 2 % longer).
   Both NRWN segments: one component, no alternate route.
4. **Fit**: piecewise-circular alignment (knot 40 m, smoothing window 120 m) preserving end positions; fit deviation, p95, end gap and heading jump are measured and reported.
   Max fit deviation 7.2 m / 7.8 m, p95 1.4 / 1.6 m, against NRWN's declared 10 m; the verifier re-measures it from the raw extracts (3.6 m / 8.0 m).
5. **Chainage and curvature**: 25 m samples (`s, lon, lat, x, y, heading, curvature`); curvature is ESTIMATED from the smoothed centreline and under-represents curves tighter than the window (min fitted radius ~243 m).
6. **Associate**: stations snapped to the centreline (offsets 0-5 m); junction records at path nodes with the branch class: `junction` (Main/Connecting), `siding-connection`,
   `crossover`, `yard-connection`, `spur`. These are **NRWN classifications, not a verified track layout**.
7. **Terrain**: bilinear terrain elevation at each sample; per-segment min/max/relief and a 1 km terrain slope marked "not a track gradient".

**Mapped centreline vs individual tracks.** NRWN has one centreline per route (`NUMTRACKS` = 1 here even on double-track sections). `track_model` says so; no individual
track is surveyed, and parallel tracks, platforms and crossovers inside stations are not located by this data.

**Elevation and gradient.** Raw terrain is *not* railhead elevation, so **no gradient is exported**. Terrain along a line crosses valleys on bridges, runs in cuttings and
on embankments; the largest terrain change between two 25 m samples on segment 1 is 7.5 m (a valley, not a 30 % grade). Bridges, tunnels, embankments and cuttings are
**not identified** by the sources used and are therefore not separated; the layers carry OSM bridge/tunnel ways only for the demonstration tile. A defensible gradient needs a railhead
survey or lidar-derived profile with structures masked.

## 5. Optional surroundings layers (`geospatial/layers.py`)

Plain GeoJSON with a fixed property schema: `roads`, `level_crossings`, `bridges`, `tunnels`, `buildings`, `waterways`, `landuse`, `facility_boundaries`.
`osm_xml_to_layers` converts any OSM XML. Only the Smiths Falls demonstration tile exists (167 roads, 6 level crossings, 4 bridges, 3 tunnels/culverts, 794 buildings, 10 land-use areas,
1 facility boundary; no waterways in the tile); every other layer is `blocked` in the manifest with its source plan. Station and maintenance-facility boundaries elsewhere are
not available. These are data only: no Three.js or MapLibre interface was built.

## 6. Export (`exports/geospatial/1.0.0/`)

`manifest.json` (contract, sources, blocked sources, segment index with sha256, joints, route totals, layer index, id scheme), `segments/<id>.json`
(frame, stations, junctions, quality, provenance, samples), `corridor.geojson` (centrelines, stations, junctions), `layers/*.geojson`. Ids: `geo.seg.<id>`, `geo.stn.<segment>.<name>`; stable when
fallback geometry is later replaced. Deterministic: `verify_geospatial.py --rebuild` reproduces every segment byte for byte offline from the repository and the terrain cache.
Every sample is `[s_m, lon, lat, x_m, y_m, heading_deg, curvature_1pm]` with a parallel `z_terrain_m` array; fields that are unknown are `null`, never `0`.
Quality classes: `nrwn-centreline-fitted` (mapped centreline, 10 m source accuracy), `fallback-station-polyline` (placeholder).

## 7. Verification (`scripts/verify_geospatial.py`, 141 pass, 7 warn, 0 fail, 20 info)

Independent of the pipeline (reads the export, raw extracts, lines.json and the OSM tile; uses pyproj directly). Checks: licence/provenance and labelling honesty (fallback claims no
curvature or elevation); round trip in every frame; grid scale; chainage monotonicity and agreement with the GRS80 geodesic; heading continuity; zero joint gaps; fit error against
the raw NRWN geometry; station offsets and coordinates; chords not longer than sourced track chainage; route lengths against VIA timetable km; independent NRWN-OSM separation
(48 samples: median 1.4 m, max 5.0 m: agreement of two ~10 m datasets, not an accuracy proof); terrain plausibility; missing and ambiguous data; sha256 and rebuild.

The 7 warnings are the expected fallback shortfalls: Ottawa -> Union 429.6 km vs 446 km timetable (-3.7 %), Union -> Sarnia 280.2 km vs 290 km (-3.4 %), and five segments more than 2 % shorter than sourced chainage.

## 8. Discrepancies and remaining work

| id | item |
|---|---|
| GEO-D1 | existing `LocalPlane` alignments 0.085 % short, positions up to ~12 m displaced (section 2); not modified |
| GEO-D2 | Brockville: the fitted centreline ends at the nearest NRWN node, 85 m beyond the station point (the station snaps to it at a 5.0 m offset, chainage 44 825 of 44 910 m); segment 3 starts at that end point so the route is continuous. The real CN/CPKC junction is east of the station (RAILNET.md) and is not in these extracts |
| GEO-D3 | fallback segments 3-8: 3.8-5.7 % shorter than sourced chainage (RN-D7); curvature, junctions, elevation null |
| GEO-D4 | Bramalea: no coordinates in the gathered sources; segment 5 is Union - Malton - Brampton - Georgetown |
| GEO-D5 | station coordinates for segments 3-8 are encyclopedic (about 1-100 m), not track locations |
| GEO-D6 | terrain upstream source, datum and licence per tile unverified; ~28 m resolution |
| GEO-D7 | Smiths Falls - Ottawa: NRWN has a through route; how VIA trains actually run there is not verified (inherited) |

Remaining: NRWN for six segments (then re-run, verify, review junctions and Brockville/Union joins); railhead elevation and structures; the surroundings layers corridor-wide; provincial and
municipal cross-checks; survey of individual tracks in stations and yards.

## 9. Handoff

Agent 2 and Agent 3 were not reachable from this session, so the schema is **proposed, not agreed**: HANDOFFS.md H-049 (consumers) and H-050 (corridor owner: GEO-D1). Integration into `railnet`
(replacing the schematic axis with `segments/*.json` samples) has not been done and must not happen before those agree.
