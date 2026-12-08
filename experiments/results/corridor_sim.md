# Corridor simulation results (software-simulated; not validated against real operations)

## single-train
One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.

* completed: True; end 5448 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 1.0 s; wall 16 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U1 | arrive | OTT | 1 | 2089 | -1.39 |
| U1 | arrive | FF | 1 | 3332 | +1.35 |
| U1 | arrive | SF | 1 | 4848 | +1.00 |

## meet
Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.

* completed: True; end 3060 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 254.0 s; wall 17 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 614 | +1.10 |
| U1 | arrive | FF | 1 | 1744 | +1.67 |
| D1 | arrive | SF | 1 | 2221 | +1.01 |
| U1 | arrive | OTT | 1 | 2460 | -1.39 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 5759 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 385.0 s; wall 34 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 614 | +1.10 |
| U1 | arrive | FF | 1 | 1744 | +1.67 |
| D1 | arrive | SF | 1 | 2221 | +1.01 |
| U1 | arrive | OTT | 1 | 2460 | -1.39 |
| D2 | arrive | FF | 1 | 3313 | +1.10 |
| U2 | arrive | FF | 1 | 4443 | +1.67 |
| D2 | arrive | SF | 1 | 4920 | +1.01 |
| U2 | arrive | OTT | 1 | 5159 | -1.39 |

## ottawa-staging
Ottawa yard tracks 6-8 and platform tracks 1-3 hold stabled sets; two arrivals must take the free platform tracks (fleet staging).

* completed: True; end 3587 s; edge overlaps (must be 0): 0; max stop error 2.26 m; total departure delay 1.0 s; wall 20 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U1 | arrive | OTT | 4 | 2088 | -2.26 |
| U2 | arrive | FF | 1 | 2272 | +1.67 |
| U2 | arrive | OTT | 4 | 2987 | -2.26 |

## follow
Three sets Smiths Falls to Ottawa five minutes apart: exercises the intermediate block signals (following moves).

* completed: True; end 3286 s; edge overlaps (must be 0): 0; max stop error 2.02 m; total departure delay 1.0 s; wall 27 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U2 | arrive | FF | 2 | 1682 | -1.30 |
| U3 | arrive | FF | 1 | 1972 | +1.67 |
| U1 | arrive | OTT | 1 | 2089 | -1.39 |
| U2 | arrive | OTT | 2 | 2403 | -1.81 |
| U3 | arrive | OTT | 3 | 2686 | -2.02 |

## boarding
Two sets arrive at Ottawa with 250 passengers each (ASSUMED counts): one on the level-boarding platform (track 1), one at a low-level island (track 3). Dwell comes from the passenger model, not a fixed time.

* completed: True; end 2809 s; edge overlaps (must be 0): 0; max stop error 2.41 m; total departure delay 1.0 s; wall 18 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U2 | arrive | FF | 1 | 1972 | +1.67 |
| U1 | arrive | OTT | 1 | 2020 | -1.39 |
| U2 | arrive | OTT | 3 | 2618 | -2.41 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 5403 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 1.0 s; wall 20 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U1 | arrive | OTT | 1 | 2068 | -0.20 |
| U1 | arrive | FF | 1 | 3287 | +1.07 |
| U1 | arrive | SF | 1 | 4803 | +1.07 |

## via-2026-12-09
VIA's published schedule for Wednesday 09 Dec 2026 (GTFS): 15 trains between Ottawa and Brockville. Times sourced; 4 Brockville pass times estimated.

* completed: True; end 72148 s; edge overlaps (must be 0): 0; max stop error 2.8 m; total departure delay 3470.0 s; wall 255 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4320 | -2.13 |
| 41 | arrive | SF | 1 | 6021 | -1.62 |
| 41 | arrive | BRK | 1 | 8040 | -1.69 |
| 643 | arrive | FF | 1 | 17100 | -2.13 |
| 643 | arrive | SF | 1 | 18921 | -1.62 |
| 643 | arrive | BRK | 1 | 20940 | -1.69 |
| 50/53 | arrive | SF | 1 | 23345 | -1.34 |
| 45 | arrive | FF | 1 | 24000 | -2.13 |
| 50/53 | arrive | FF | 1 | 25255 | +1.67 |
| 50/53 | arrive | OTT | 1 | 26423 | -1.37 |
| 45 | arrive | BRK | 1 | 27526 | -1.62 |
| 50/53 | arrive | FF | 1 | 28759 | +2.65 |
| 52/645 | arrive | SF | 1 | 30545 | -1.34 |
| 50/53 | arrive | BRK | 1 | 32299 | -1.68 |
| 47 | arrive | FF | 1 | 32340 | -2.13 |
| 52/645 | arrive | FF | 2 | 32520 | +2.10 |
| 52/645 | arrive | OTT | 1 | 33987 | -1.61 |
| 47 | arrive | SF | 1 | 34161 | -1.62 |
| 47 | arrive | BRK | 2 | 36532 | +2.80 |
| 52/645 | arrive | FF | 1 | 38719 | +2.65 |
| 40/55 | arrive | FF | 1 | 40134 | +1.67 |
| 40/55 | arrive | OTT | 1 | 41357 | -1.37 |
| 52/645 | arrive | BRK | 1 | 42406 | -1.64 |
| 40/55 | arrive | FF | 1 | 43236 | +2.65 |
| 40/55 | arrive | BRK | 2 | 46625 | +2.80 |
| 644 | arrive | FF | 1 | 49833 | +1.67 |
| 644 | arrive | OTT | 2 | 51052 | -1.65 |
| 59 | arrive | FF | 1 | 52012 | -2.13 |
| 59 | arrive | SF | 1 | 53713 | -1.62 |
| 59 | arrive | BRK | 1 | 55881 | -1.64 |
| 46 | arrive | FF | 1 | 56519 | +1.67 |
| 46 | arrive | OTT | 1 | 57923 | -1.37 |
| 54 | arrive | SF | 1 | 63065 | -1.34 |
| 54 | arrive | FF | 1 | 64685 | +1.58 |
| 54 | arrive | OTT | 1 | 65848 | -1.36 |
| 48 | arrive | SF | 1 | 69305 | -1.34 |
| 48 | arrive | FF | 1 | 70925 | +1.58 |
| 48 | arrive | OTT | 1 | 72088 | -1.36 |

## via-2026-12-13
VIA's published schedule for Sunday 13 Dec 2026 (GTFS): 14 trains between Ottawa and Brockville. Times sourced; 5 Brockville pass times estimated.

* completed: True; end 57748 s; edge overlaps (must be 0): 0; max stop error 2.8 m; total departure delay 2363.0 s; wall 236 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 643 | arrive | FF | 1 | 2700 | -2.13 |
| 643 | arrive | SF | 1 | 4521 | -1.62 |
| 643 | arrive | BRK | 1 | 6540 | -1.69 |
| 43 | arrive | FF | 1 | 6660 | -2.13 |
| 50/53 | arrive | SF | 1 | 9379 | -0.93 |
| 45 | arrive | FF | 1 | 9600 | -2.13 |
| 43 | arrive | BRK | 1 | 10205 | -1.38 |
| 50/53 | arrive | FF | 1 | 11066 | +1.57 |
| 50/53 | arrive | OTT | 1 | 12229 | -1.38 |
| 45 | arrive | BRK | 1 | 13337 | -1.57 |
| 50/53 | arrive | FF | 1 | 14359 | +2.66 |
| 52/55 | arrive | SF | 1 | 16145 | -1.34 |
| 50/53 | arrive | BRK | 1 | 17899 | -1.55 |
| 47 | arrive | FF | 1 | 17940 | -2.13 |
| 52/55 | arrive | FF | 2 | 18120 | +2.10 |
| 52/55 | arrive | OTT | 1 | 19587 | -1.61 |
| 47 | arrive | SF | 1 | 19761 | -1.62 |
| 47 | arrive | BRK | 2 | 22132 | +2.80 |
| 40/647 | arrive | FF | 1 | 25340 | +1.67 |
| 40/647 | arrive | OTT | 2 | 26559 | -1.65 |
| 52/55 | arrive | FF | 1 | 27679 | +2.65 |
| 52/55 | arrive | BRK | 1 | 31117 | -1.49 |
| 40/647 | arrive | FF | 1 | 31948 | -2.13 |
| 40/647 | arrive | BRK | 1 | 35437 | -1.65 |
| 59 | arrive | FF | 1 | 37140 | -2.13 |
| 59 | arrive | SF | 1 | 38901 | -1.62 |
| 59 | arrive | BRK | 1 | 41481 | -1.64 |
| 46 | arrive | FF | 1 | 42119 | +1.67 |
| 46 | arrive | OTT | 1 | 43523 | -1.37 |
| 646 | arrive | FF | 1 | 44788 | +1.67 |
| 646 | arrive | OTT | 1 | 46103 | -1.37 |
| 48 | arrive | SF | 1 | 54905 | -1.34 |
| 48 | arrive | FF | 1 | 56525 | +1.58 |
| 48 | arrive | OTT | 1 | 57688 | -1.36 |

## via-2026-12-12
VIA's published schedule for Saturday 12 Dec 2026 (GTFS): 12 trains between Ottawa and Brockville. Times sourced; 3 Brockville pass times estimated.

* completed: True; end 65908 s; edge overlaps (must be 0): 0; max stop error 2.65 m; total departure delay 2011.0 s; wall 211 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4320 | -2.13 |
| 41 | arrive | SF | 1 | 6021 | -1.62 |
| 41 | arrive | BRK | 1 | 8040 | -1.69 |
| 643 | arrive | FF | 1 | 17100 | -2.13 |
| 643 | arrive | SF | 1 | 18921 | -1.62 |
| 643 | arrive | BRK | 1 | 20940 | -1.69 |
| 50/47 | arrive | SF | 1 | 23345 | -1.34 |
| 45 | arrive | FF | 1 | 24000 | -2.13 |
| 50/47 | arrive | FF | 1 | 25255 | +1.67 |
| 50/47 | arrive | OTT | 1 | 26423 | -1.37 |
| 45 | arrive | BRK | 1 | 27526 | -1.62 |
| 52/55 | arrive | SF | 1 | 30545 | -1.34 |
| 50/47 | arrive | FF | 1 | 32359 | +2.65 |
| 52/55 | arrive | FF | 2 | 32520 | +2.10 |
| 52/55 | arrive | OTT | 1 | 33987 | -1.61 |
| 50/47 | arrive | SF | 1 | 34162 | -1.73 |
| 50/47 | arrive | BRK | 2 | 36541 | -1.51 |
| 40/59 | arrive | FF | 1 | 39749 | +1.67 |
| 40/59 | arrive | OTT | 2 | 40968 | -1.65 |
| 52/55 | arrive | FF | 1 | 42079 | +2.65 |
| 52/55 | arrive | BRK | 1 | 45517 | -1.49 |
| 644 | arrive | FF | 1 | 48808 | +1.67 |
| 644 | arrive | OTT | 1 | 50183 | -1.37 |
| 40/59 | arrive | FF | 1 | 51568 | -2.13 |
| 40/59 | arrive | SF | 1 | 53301 | -1.62 |
| 40/59 | arrive | BRK | 1 | 55881 | -1.64 |
| 46 | arrive | FF | 1 | 56519 | +1.67 |
| 46 | arrive | OTT | 1 | 57923 | -1.37 |
| 54 | arrive | SF | 1 | 63065 | -1.34 |
| 54 | arrive | FF | 1 | 64685 | +1.58 |
| 54 | arrive | OTT | 1 | 65848 | -1.36 |

