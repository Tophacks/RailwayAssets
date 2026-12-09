# Stations (GTA infrastructure for VIA Rail and GO Transit)

Status: Brampton baseline (`gta.brampton`) **FOUNDER APPROVED 2026-12-07** (digest-bound,
`assets/stations/gta.brampton/approval.json`). The other stations are AWAITING VISUAL REVIEW. Nothing here is
EMPIRICALLY VALIDATED or compared with a survey.

## Layout of the work
| path | contents |
|---|---|
| `generators/infrastructure/station_layout.py` | placement maths on an alignment (no Blender) |
| `generators/infrastructure/station_kit.py` | Blender kit: platform, canopy, shelter, stairs, ramp, elevator, entrance building, tunnel, footbridge, fence, light pole, blank sign, parking edge |
| `generators/infrastructure/station_brampton.py` | the baseline station assembled from the kit and the spec |
| `generators/infrastructure/platform_gap.py` | kinematic platform-edge gap against the approved vehicles |
| `specifications/stations/gta.brampton.json` | every value with unit, status (sourced / estimated / assumed / blocked) and sources |
| `references/stations/` | candidate research, linked photo list (nothing is bundled) |
| `scripts/build_station.py`, `build_station_gaps.py`, `render_station.py`, `render_station_comparison.py` | export, gap report, renders, comparison sheet |
| `exports/glb/stations/`, `assets/stations/gta.brampton/`, `renders/stations/gta.brampton/` | outputs |
| `tests/infrastructure/` | spec rules, layout and gap closed forms, kit geometry, exported assets |

## Coordinates
Blender frame as in docs/COORDINATES.md: +X along the tracks, +Y left, +Z up, top of rail z = 0. For Brampton the
platform middle is x = 0 and y = 0 lies midway between the two tracks (north track y = +spacing/2). The kit places
every element by (chainage s, lateral offset d from the track centreline, + left, height z) on a
`geometry.Alignment`, so platforms, fences and poles follow curves; cant is ignored (Metrolinx GTS-3004 does not
place platforms on superelevated track without its adjustment tables, which are not implemented).

## Why Brampton
See `references/stations/candidates.md`. Malton lost its VIA service on 2026-10-25 and Guildwood's is under review.
Correction to that note: it says no rebuild is in progress at Brampton. That was not established. Photographs
from July 2026 show construction near the station (scope unknown, platforms not visible), so the model follows the
2022-2025 photographs and may differ from the station today.

## Sourced vs estimated (summary; the spec is authoritative)
* **Sourced (Metrolinx documents, read in full text):** platform height 127 mm ATR; edge offset 1632 mm at 127 mm and
  1753 mm at 610 mm; tactile strip 610 mm; planning width 4.9 m (side platform) and 315 m length; edge-to-structure
  clearance 2.44 m; canopy underside 3483 mm above a 127 mm platform. These are Metrolinx standards; the as-built
  Brampton values were not available, and the CN-owned track may carry other clearance rules.
* **Estimated from the station map and photographs:** positions of tunnels, entrance buildings and the VIA boarding
  area (fractions of platform length), building, shelter, stair-width, pole and fence sizes (about +-30%, no scale reference).
* **Assumed (no source, placeholders):** track spacing 4.5 m, stair riser/tread, tunnel height and depth, elevator size.
* **Not modelled:** (see the 2026-12-07 update below for the raised pad) the heritage station building, bus terminal, signals, overhead wires.
* The Metrolinx documents are copyrighted ("may be used solely as required for services performed on behalf of Metrolinx").
  Only cited numeric values are recorded; the documents are not redistributed.

## Platform-edge check (kinematic only)
`scripts/build_station_gaps.py` -> `renders/stations/gta.brampton/PLATFORM_GAPS.md` and `assets/stations/gta.brampton/platform_gaps.json`.
gap = platform edge offset - furthest lateral reach of any rigid part of the approved LOD0 vehicle lower than the platform top.
Suspension travel, wheel/rail play, cant lean, sway and construction tolerance are **not** included.
The VIA Venture floor is 1.296 m above rail, so a 127 mm or 610 mm platform is not level boarding for these cars.

## Requests to the vehicle/physics session
1. RESOLVED 2026-12-07 (bogies now stay on the track; both methods agree). Was: `geometry.clearance.platform_extent` keeps bogie outlines rigid with the carbody. At platform heights where only
   bogie parts are below the platform (e.g. 127 mm) this swings the wheels with the carbody on curves and understates the
   gap by up to 0.27 m (coach, R150, inside). `platform_gap.gap_by_placement` places bogies on the track instead and is
   used as the primary result here. A fix or a flag in `platform_extent` would remove the discrepancy; nothing was changed.
2. The Venture coach and cab car have their body-side lower edge at exactly z = 0.610 m. A platform at exactly 610 mm
   therefore reaches that edge with no vertical clearance (gap 0.262 m, against 0.533 m with it excluded). If the real
   skirt is higher, the approved model is conservative here; the founder may want to confirm the skirt height.
3. `assets/manifest.json` and `ASSET_REGISTRY.md` have no row for `gta.brampton` (outside this session's write scope).
   Suggested row: kind `station`, spec `specifications/stations/gta.brampton.json`, metadata `assets/stations/gta.brampton/metadata.json`,
   glb `exports/glb/stations/gta.brampton.lod{0,1,2}.glb`, status AWAITING VISUAL REVIEW.
4. `schemas/asset-metadata.schema.json` is reused unchanged for stations (category `station`); a station-specific schema would be cleaner.

## Update 2026-12-07 (founder directive)
* **Baselines** per category: `specifications/stations/baselines.json` (evidence class per value). Only 127 mm / 1,632 mm, 4.9 m, 7.8 m, 10.67 m, 315 m,
  0.610 m strip were found in the documents read; 254 mm, UP Express and 533 mm / 1,988 mm are founder-provided (class 7). The 610 / 1,753 mm *full level-boarding
  platform* values (Level Boarding Part 1 Rev 01) are a different case from the 533 / 1,988 mm *mini-platform*.
* **Brampton**: raised boarding pad on the south platform (height/edge from the founder baseline, length 20 m, depth 3 m, 1:12 ramps: all placeholders),
  curved shelter roofs (rise 0.35 m estimated). Shelters keep clear of the pad. Gap report now includes 254 mm and 533 mm cases (UNVERIFIED values).
* **Toronto Union** (`specifications/stations/gta.toronto-union.json`, `generators/infrastructure/union_layout.py`, `station_union.py`): research notes and a
  schematic of five tracks (numbered 2-6), four islands with unequal faces (127 / 254 / 127 / 533 mm), one 9.4 m wide island, barrel-vault bays, stairs and
  elevators, and double berthing. It is a layout test bed with assumed dimensions, **not** the as-built shed. Facts used: tracks numbered 1-14 north to south,
  platform number rule (south of track n = 2n, north = 2n-1, track 1 north = 3), UP Express in a separate station. Not modelled: the real shed roof and columns,
  concourses, track curvature in the throat, platform-specific data. Renders: `renders/stations/gta.toronto-union/`.
* **Coordination**: requests to other sessions now live in `HANDOFFS.md`; the earlier "Requests to the vehicle/physics session" list above is superseded by H-001..H-006.

## Kitchener line and Lakeshore stations (2026-12-07, spec-driven)
`generators/infrastructure/station_generic.py` builds a station from `specifications/stations/<id>.json` (`layout.arrangement`: tracks and platforms north to south).
Fifteen stations are generated from the kit, **AWAITING VISUAL REVIEW**, none founder approved, none validated:

| line | stations |
|---|---|
| Kitchener | Bloor, Weston, Etobicoke North, Malton, Bramalea, Mount Pleasant, Georgetown, Guelph Central, Kitchener (+ Brampton, Union schematic) |
| Lakeshore | Guildwood, Oakville, Aldershot, Oshawa, Burlington, Pickering |

**What is sourced**: the number of tracks, number and kind of platforms, and a few stated features (pedestrian tunnel, elevators, canopies, UP Express high-level sections)
from each station's Wikipedia infobox and text (`wikipedia-<name>-go` in `references/sources.json`). Platform height 127 mm / edge 1,632 mm / strip 0.610 m are the Metrolinx standard
values (not verified as built). **What is assumed** (and says so in each spec): the order of tracks and platforms, track spacing 4.5 m, platform length 315 m, widths 4.9 m / 7.8 m
(DS-04 planning values), shelter/pole spacing, tunnel position, UP Express section length (90 m) and values (1,220 mm / 1,791 mm, founder-provided, unverified).
No photograph or map of these stations was used, so the geometry is a layout from counts, not a depiction. Station buildings, bridges, heritage buildings, parking and the real
platform lengths are not modelled. Not built: **Acton** (its infobox has no platform or track data). Georgetown's article text (north yard island platform) differs from its
infobox (2 side platforms); the infobox is used. Dimension checks measured on each mesh: platform height per face, platform and track counts. Renders: `renders/stations/<id>/` (plan + aerial).
Rebuild: `scripts/build_station_generic.py [ids]`, `scripts/render_station_generic.py [ids]`.

## More GTA stations (2026-12-07, same method)
Forty-two more stations are generated the same way (`scripts/build_station_generic.py`, spec `specifications/stations/gta.<key>.json`, sources `wikipedia-<key>-go`):
**Lakeshore** Exhibition, Mimico, Long Branch, Port Credit, Clarkson, Bronte, Appleby, Danforth, Scarborough, Eglinton, Rouge Hill, Ajax, Whitby; **Barrie** Downsview Park, Rutherford,
Maple, King City, Aurora, Newmarket, East Gwillimbury, Bradford; **Richmond Hill** Oriole, Old Cummer, Langstaff, Richmond Hill, Gormley; **Stouffville** Agincourt, Milliken, Unionville,
Centennial, Markham, Mount Joy, Stouffville, Old Elm; **Milton** Kipling, Dixie, Cooksville, Erindale, Streetsville, Meadowvale, Lisgar, Milton. All **AWAITING VISUAL REVIEW**, none
founder approved or validated; the same sourced/assumed split applies as above. Overview renders are at a lower scale (0.45) to limit repository size.
**Not built**: Kennedy, Acton, Courtice and Bowmanville (the infobox data needed was missing or not read). Counts and orders are listed in `evidence_registry.json`.

## Yards
See `docs/YARDS.md` (GO and VIA yards, what each does, and the planning model).
