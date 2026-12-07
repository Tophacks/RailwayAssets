# Stations (GTA infrastructure for VIA Rail and GO Transit)

Status: **AWAITING VISUAL REVIEW** for the Brampton baseline (`gta.brampton`). Nothing here is FOUNDER APPROVED,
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
* **Not modelled:** the raised blue mini-platform, the heritage station building, bus terminal, signals, overhead wires.
* The Metrolinx documents are copyrighted ("may be used solely as required for services performed on behalf of Metrolinx").
  Only cited numeric values are recorded; the documents are not redistributed.

## Platform-edge check (kinematic only)
`scripts/build_station_gaps.py` -> `renders/stations/gta.brampton/PLATFORM_GAPS.md` and `assets/stations/gta.brampton/platform_gaps.json`.
gap = platform edge offset - furthest lateral reach of any rigid part of the approved LOD0 vehicle lower than the platform top.
Suspension travel, wheel/rail play, cant lean, sway and construction tolerance are **not** included.
The VIA Venture floor is 1.296 m above rail, so a 127 mm or 610 mm platform is not level boarding for these cars.

## Requests to the vehicle/physics session
1. `geometry.clearance.platform_extent` keeps bogie outlines rigid with the carbody. At platform heights where only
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
