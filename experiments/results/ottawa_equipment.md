# Ottawa station equipment inventory (generated)

GENERATED from the assumed layout and stated rules; the real Ottawa equipment list is BLOCKED.

Basis: **layout** = counted from the assumed track layout; **model** = counted in the generic station model (kit parts);
**sourced** = stated by the station source (Wikipedia); **rule** = an ASSUMED rule applied to a counted quantity.


## Signalling & track

| Item | Count | Basis | Note |
|---|---|---|---|
| Switches (turnouts) | 14 | layout | 7 crossovers in the west ladder, two switches each |
| Point machines | 14 | rule | one per switch |
| Switch heaters | 14 | rule | one set per switch (winter operation) |
| Signals | 9 | layout | home H + departure D1-D8 (generic plan) |
| Train-detection sections | 42 | layout | one per modelled track piece in the station (track circuits or axle-counter sections) |
| Buffer stops | 8 | layout | east end of every track (Ottawa is a terminal in the model) |
| Interlocking routes | 16 | layout | see experiments/results/ottawa_route_table.md |

## Platforms & access

| Item | Count | Basis | Note |
|---|---|---|---|
| Platforms | 4 | sourced | one side platform and three islands (Wikipedia) |
| Platform faces | 7 | layout | faces that serve a track |
| Level-boarding faces | 1 | sourced | the side platform is standard level |
| Stair heads | 4 | model | one per platform in the station model |
| Elevators | 3 | model | the source says elevators exist at the ramp and at tracks 3 and 4; the model places them on the islands |
| Canopy columns | 24 | model | generic kit canopies (whether the real platforms have canopies is BLOCKED) |
| Lamp posts | 16 | model | kit lamp posts (LOD0) |
| Benches | 16 | model | kit benches (LOD0) |

## Operating equipment

| Item | Count | Basis | Note |
|---|---|---|---|
| Passenger information displays | 7 | rule | one per platform face |
| Portable boarding aids (step / lift) | 6 | rule | one per low-level face: 1.146 m step-up from the placeholder 0.15 m platform top to the Venture floor |
| Platform CCTV cameras | 14 | rule | two per face (both ends) |

## ASSUMED rules

| Rule | Value |
|---|---|
| point_machine_per_switch | 1 |
| switch_heater_per_switch | 1 |
| pids_per_platform_face | 1 |
| boarding_aid_per_low_level_face | 1 |
| cctv_per_platform_face | 2 |

## Switch moves per run (point-machine operations)

A move is one change of position (normal to reverse or back) recorded by the Ottawa signal-box recorder.
The modelled interlocking does not return switches to normal after a route is released, so a real station would see more moves.

| Switch | boarding | follow | meet | ottawa-double-berth | ottawa-staging | service-4 | single-train | via-2026-12-09 | via-2026-12-12 | via-2026-12-13 |
|---|---|---|---|---|---|---|---|---|---|---|
| XW21.A | 1 | 2 | 1 | 1 | 0 | 1 | 1 | 3 | 5 | 5 |
| XW21.B | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 |
| XW32.A | 2 | 2 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 |
| XW32.B | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 |
| XW43.A | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 |
| XW43.B | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 |
| XW54.A | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW54.B | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW65.A | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW65.B | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW76.A | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW76.B | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW87.A | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| XW87.B | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| **total** | 15 | 16 | 14 | 14 | 8 | 14 | 14 | 16 | 18 | 18 |
