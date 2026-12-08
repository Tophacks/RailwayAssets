# Corridor simulation results (software-simulated; not validated against real operations)

## single-train
One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.

* completed: True; end 5448 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 1.0 s; wall 16 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U1 | arrive | OTT | 1 | 2089 | -1.39 |
| U1 | arrive | FF | 1 | 3332 | +1.40 |
| U1 | arrive | SF | 1 | 4848 | +1.00 |

## meet
Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.

* completed: True; end 3060 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 254.0 s; wall 16 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 614 | +1.10 |
| U1 | arrive | FF | 1 | 1744 | +1.67 |
| D1 | arrive | SF | 1 | 2221 | +1.01 |
| U1 | arrive | OTT | 1 | 2460 | -1.39 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 5759 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 385.0 s; wall 33 s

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

* completed: True; end 3587 s; edge overlaps (must be 0): 0; max stop error 2.26 m; total departure delay 1.0 s; wall 19 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U1 | arrive | OTT | 4 | 2088 | -2.26 |
| U2 | arrive | FF | 1 | 2272 | +1.67 |
| U2 | arrive | OTT | 4 | 2987 | -2.26 |

## follow
Three sets Smiths Falls to Ottawa five minutes apart: exercises the intermediate block signals (following moves).

* completed: True; end 3286 s; edge overlaps (must be 0): 0; max stop error 2.02 m; total departure delay 1.0 s; wall 25 s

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

* completed: True; end 2809 s; edge overlaps (must be 0): 0; max stop error 1.98 m; total departure delay 1.0 s; wall 17 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U2 | arrive | FF | 1 | 1972 | +1.67 |
| U1 | arrive | OTT | 1 | 2020 | -1.39 |
| U2 | arrive | OTT | 3 | 2618 | -1.98 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 5403 s; edge overlaps (must be 0): 0; max stop error 1.67 m; total departure delay 1.0 s; wall 19 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1373 | +1.67 |
| U1 | arrive | OTT | 1 | 2068 | -0.20 |
| U1 | arrive | FF | 1 | 3287 | +1.07 |
| U1 | arrive | SF | 1 | 4803 | +1.07 |

## via-2026-12-09
VIA's published schedule for Wednesday 09 Dec 2026 (GTFS): 15 trains between Ottawa and Brockville. Times sourced; 4 Brockville pass times estimated.

* completed: True; end 72151 s; edge overlaps (must be 0): 0; max stop error 2.17 m; total departure delay 3494.0 s; wall 242 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4320 | -2.13 |
| 41 | arrive | SF | 1 | 6024 | -0.98 |
| 41 | arrive | BRK | 1 | 8043 | -1.62 |
| 643 | arrive | FF | 1 | 17100 | -2.13 |
| 643 | arrive | SF | 1 | 18924 | -0.98 |
| 643 | arrive | BRK | 1 | 20943 | -1.62 |
| 50/53 | arrive | SF | 1 | 23344 | -1.93 |
| 45 | arrive | FF | 1 | 24000 | -2.13 |
| 50/53 | arrive | FF | 1 | 25255 | +1.66 |
| 50/53 | arrive | OTT | 1 | 26423 | -1.37 |
| 45 | arrive | BRK | 1 | 27532 | -1.53 |
| 50/53 | arrive | FF | 1 | 28770 | -2.14 |
| 52/645 | arrive | SF | 1 | 30544 | -1.93 |
| 50/53 | arrive | BRK | 1 | 32302 | -1.61 |
| 47 | arrive | FF | 1 | 32340 | -2.13 |
| 52/645 | arrive | FF | 2 | 32524 | +1.68 |
| 52/645 | arrive | OTT | 1 | 33988 | -1.47 |
| 47 | arrive | SF | 1 | 34164 | -0.98 |
| 47 | arrive | BRK | 2 | 36543 | -1.73 |
| 52/645 | arrive | FF | 1 | 38730 | -2.17 |
| 40/55 | arrive | FF | 1 | 40134 | +1.66 |
| 40/55 | arrive | OTT | 1 | 41357 | -1.37 |
| 52/645 | arrive | BRK | 1 | 42411 | -1.27 |
| 40/55 | arrive | FF | 1 | 43247 | -2.14 |
| 40/55 | arrive | BRK | 2 | 46650 | -1.22 |
| 644 | arrive | FF | 1 | 49861 | +1.68 |
| 644 | arrive | OTT | 2 | 51080 | -1.66 |
| 59 | arrive | FF | 1 | 52040 | -2.13 |
| 59 | arrive | SF | 1 | 53744 | -0.98 |
| 59 | arrive | BRK | 1 | 55880 | -1.25 |
| 46 | arrive | FF | 1 | 56521 | +1.68 |
| 46 | arrive | OTT | 1 | 57923 | -1.37 |
| 54 | arrive | SF | 1 | 63064 | -1.93 |
| 54 | arrive | FF | 1 | 64688 | +1.68 |
| 54 | arrive | OTT | 1 | 65851 | -1.39 |
| 48 | arrive | SF | 1 | 69304 | -1.93 |
| 48 | arrive | FF | 1 | 70928 | +1.68 |
| 48 | arrive | OTT | 1 | 72091 | -1.39 |

## via-2026-12-13
VIA's published schedule for Sunday 13 Dec 2026 (GTFS): 14 trains between Ottawa and Brockville. Times sourced; 5 Brockville pass times estimated.

* completed: True; end 57751 s; edge overlaps (must be 0): 0; max stop error 2.17 m; total departure delay 2463.0 s; wall 231 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 643 | arrive | FF | 1 | 2700 | -2.13 |
| 643 | arrive | SF | 1 | 4524 | -0.98 |
| 643 | arrive | BRK | 1 | 6543 | -1.62 |
| 43 | arrive | FF | 1 | 6660 | -2.13 |
| 50/53 | arrive | SF | 2 | 8943 | -1.59 |
| 45 | arrive | FF | 1 | 9600 | -2.13 |
| 43 | arrive | BRK | 1 | 10679 | -1.53 |
| 50/53 | arrive | FF | 1 | 10855 | +1.66 |
| 50/53 | arrive | OTT | 1 | 12023 | -1.37 |
| 45 | arrive | BRK | 1 | 13132 | -1.53 |
| 50/53 | arrive | FF | 1 | 14370 | -2.14 |
| 52/55 | arrive | SF | 1 | 16144 | -1.93 |
| 50/53 | arrive | BRK | 1 | 17902 | -1.61 |
| 47 | arrive | FF | 1 | 17940 | -2.13 |
| 52/55 | arrive | FF | 2 | 18124 | +1.68 |
| 52/55 | arrive | OTT | 1 | 19588 | -1.47 |
| 47 | arrive | SF | 1 | 19764 | -0.98 |
| 47 | arrive | BRK | 2 | 22143 | -1.73 |
| 40/647 | arrive | FF | 1 | 25354 | +1.68 |
| 40/647 | arrive | OTT | 2 | 26573 | -1.66 |
| 52/55 | arrive | FF | 1 | 27690 | -2.17 |
| 52/55 | arrive | BRK | 1 | 31124 | -1.62 |
| 40/647 | arrive | FF | 1 | 31948 | -2.13 |
| 40/647 | arrive | BRK | 1 | 35444 | -1.61 |
| 59 | arrive | FF | 1 | 37140 | -2.13 |
| 59 | arrive | SF | 1 | 38904 | -0.98 |
| 59 | arrive | BRK | 1 | 41480 | -1.25 |
| 46 | arrive | FF | 1 | 42121 | +1.68 |
| 46 | arrive | OTT | 1 | 43523 | -1.37 |
| 646 | arrive | FF | 1 | 44791 | +1.68 |
| 646 | arrive | OTT | 1 | 46103 | -1.37 |
| 48 | arrive | SF | 1 | 54904 | -1.93 |
| 48 | arrive | FF | 1 | 56528 | +1.68 |
| 48 | arrive | OTT | 1 | 57691 | -1.39 |

## via-2026-12-12
VIA's published schedule for Saturday 12 Dec 2026 (GTFS): 12 trains between Ottawa and Brockville. Times sourced; 3 Brockville pass times estimated.

* completed: True; end 65911 s; edge overlaps (must be 0): 0; max stop error 2.17 m; total departure delay 2006.0 s; wall 196 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4320 | -2.13 |
| 41 | arrive | SF | 1 | 6024 | -0.98 |
| 41 | arrive | BRK | 1 | 8043 | -1.62 |
| 643 | arrive | FF | 1 | 17100 | -2.13 |
| 643 | arrive | SF | 1 | 18924 | -0.98 |
| 643 | arrive | BRK | 1 | 20943 | -1.62 |
| 50/47 | arrive | SF | 1 | 23344 | -1.93 |
| 45 | arrive | FF | 1 | 24000 | -2.13 |
| 50/47 | arrive | FF | 1 | 25255 | +1.66 |
| 50/47 | arrive | OTT | 1 | 26423 | -1.37 |
| 45 | arrive | BRK | 1 | 27532 | -1.53 |
| 52/55 | arrive | SF | 1 | 30544 | -1.93 |
| 50/47 | arrive | FF | 1 | 32370 | -2.14 |
| 52/55 | arrive | FF | 2 | 32524 | +1.68 |
| 52/55 | arrive | OTT | 1 | 33988 | -1.47 |
| 50/47 | arrive | SF | 1 | 34164 | -0.98 |
| 50/47 | arrive | BRK | 2 | 36543 | -1.73 |
| 40/59 | arrive | FF | 1 | 39754 | +1.68 |
| 40/59 | arrive | OTT | 2 | 40973 | -1.66 |
| 52/55 | arrive | FF | 1 | 42090 | -2.17 |
| 52/55 | arrive | BRK | 1 | 45524 | -1.62 |
| 644 | arrive | FF | 1 | 48811 | +1.68 |
| 644 | arrive | OTT | 1 | 50183 | -1.37 |
| 40/59 | arrive | FF | 1 | 51568 | -2.13 |
| 40/59 | arrive | SF | 1 | 53304 | -0.98 |
| 40/59 | arrive | BRK | 1 | 55880 | -1.25 |
| 46 | arrive | FF | 1 | 56521 | +1.68 |
| 46 | arrive | OTT | 1 | 57923 | -1.37 |
| 54 | arrive | SF | 1 | 63064 | -1.93 |
| 54 | arrive | FF | 1 | 64688 | +1.68 |
| 54 | arrive | OTT | 1 | 65851 | -1.39 |

