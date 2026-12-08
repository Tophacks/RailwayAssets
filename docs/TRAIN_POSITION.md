# Train position system

Where a train is on the track, vehicle by vehicle, and where each passenger door is against the platform.
Python `geometry/train_position.py` (`railwayassets.geometry.train_position`), JS port `viewer/js/train_position.js`
(identical results, tests/geometry/test_train_position.py). Status: GENERATED; software validated; mathematically
verified for the straight and circular cases tested; not empirically validated.

## Data
`viewer/data/<consist>.positioning.json` (schema `railwayassets.train-positioning/1.0.0`, written by
`scripts/export_train_positioning.py`) for `via-rail.venture-standard-6` and `-cab-leading`. Per vehicle: length, truck
centres, `reversed`, `front_offset` / `centre_offset` (the physics' own offsets, checked against the lab data) and,
for vehicles with a doors contract (Venture coach and cab car), each door leaf's `x_range`, side and closed-surface
`y_surface`, the sill height and clear width. The SCV-42 has no passenger doors in the contract, so it has none here.
`go-transit.mp40-bilevel-10` (MP40PH-3C + 10 BiLevel coaches, an illustrative composition: the BiLevel cab car is not
modelled) adds GO trains: each BiLevel doorway is one door entry (its two panels open together). On T1 of the generic
terminal the 279.8 m set fits the 315 m faces and all 20 doorways per side are `at_platform`, with a 0.33 m step down
(0.457 m floor against 127 mm) and a 0.14 m gap to the closed doors.

## Conventions
* **`s_front`** = chainage of vehicle 0's outer coupler face = `TrainL1.position` / `TrainL1JS.position`. So a
  running physics model gives the train position directly: `placeTrain(track, pos, tr.position)`.
* **`orientation`** +1 (physics): vehicle 0 at the high-chainage end; vehicle i centre at `s_front + centre_offset[i]`.
  −1: the consist turned round (vehicle 0 at the low end), e.g. a push-pull set entering a terminal cab car first.
* A vehicle's `reversed` flag combines with the orientation; door side on the track follows (vehicle-left = track-left
  unless the vehicle is reversed on the track).
* Body on the chord between bogie pivots at s_c ± tc/2 (as `vehiclePose`), so curves are exact.
* Faces are platform faces in the chainage of the track the train is on: terminal layout `faces`, or
  `faces_on_route(route, layout)` / `facesOnRoute` for a throat route.

## API (same names in JS, camelCase)
| function | gives |
|---|---|
| `place_train(track, pos, s_front, orientation)` | per vehicle: centre chainage, x, y, yaw of its +X axis, bogie pivots and chainages, No. 1 / No. 2 end chainages; train extent |
| `door_positions(track, pos, s_front, faces, orientation)` | per door leaf: chainage range and middle, track side, face, status `at_platform` / `partly_at_platform` / `no_platform`, lateral gap (edge offset − closed door surface), step height (sill − platform) |
| `platform_summary(track, pos, s_front, face, orientation)` | fits or not, overhang at each end, doors on that side at / partly at / off the platform |
| `s_front_for_leading_end(pos, s_lead, travel, orientation)` | stop with the leading end at a chainage (e.g. a stop mark) |
| `s_front_centred_on(pos, face, orientation)` | stop centred on a face |
| `s_front_for_door(track, pos, vehicle, leaf, s_target, orientation)` | stop with a chosen door at a chainage (exact on curves) |

## Example
`assets/stations/terminal.generic-union-style/stops.n6.json` puts each consist on T1 of the generic terminal,
both orientations, centred and with the leading end 5 m before the platform end. In each case the 151.3 m set fits
the 315 m faces and all 5 doors on each side are `at_platform`. The closed-door gap is 0.077 m to the 1.632 m edge, and
the step down is 1.169 m (the 1.296 m floor against a 127 mm platform). These are illustrative stopping rules, not
an operator's stop marks.

## Viewer
`viewer/js/station.js` puts this on screen (`viewer/index.html`, section "Platform & doors"):
* `stationTracks(layout, throat)`: each throat route of `terminal.generic-union-style.n6` becomes a "Terminal: ..."
  track, with its platform faces moved into route chainage (`facesOnRoute`). The viewer draws every route (the throat
  ladder) and the terminal platform GLB, which share the world frame.
* `stopAtPlatform(pos, faces)`: s_front centring the train on the longest face; the lab starts and resets there.
* `doorStates(track, pos, sFront, faces, speed)`: `doorPositions` plus `highlight` = `board` (at_platform) or
  `partial` (partly_at_platform) when |speed| <= 0.05 m/s, else none. Highlighted doorways glow green / amber; "Open
  doors" opens only `board` doors (doors.js contract; v1.1.0 panels for the BiLevel) and they close once the train moves.
* Both sides' doors are highlighted where both face a platform (T1 has the side platform and an island). Choosing
  the side to open is an operating decision and stays in TransitOps. No traction interlock is modelled.
* Cross-checked against the Python in `tests/viewer/test_js_station.py`.

## Limits
Kinematic only: suspension, sway, cant and tolerances are not included in gaps (as docs/STATIONS.md). Door positions
use the doors variant's leaf geometry (one leaf per side per Venture car, positions estimated, see the doors contract).
No dwell, boarding or dispatching logic (TransitOps).
