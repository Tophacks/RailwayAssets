# Corridor simulation results (software-simulated; not validated against real operations)

## single-train
One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.

* completed: True; end 5412 s; edge overlaps (must be 0): 0; max stop error 2.69 m; total departure delay 1.0 s; wall 16 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U1 | arrive | OTT | 1 | 2063 | +2.63 |
| U1 | arrive | FF | 1 | 3305 | +1.12 |
| U1 | arrive | SF | 1 | 4812 | +2.69 |

## meet
Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.

* completed: True; end 3049 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 269.0 s; wall 16 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 614 | +1.96 |
| U1 | arrive | FF | 1 | 1744 | +1.67 |
| D1 | arrive | SF | 1 | 2212 | +1.63 |
| U1 | arrive | OTT | 1 | 2449 | +2.63 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 5748 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 424.0 s; wall 32 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 614 | +1.96 |
| U1 | arrive | FF | 1 | 1744 | +1.67 |
| D1 | arrive | SF | 1 | 2212 | +1.63 |
| U1 | arrive | OTT | 1 | 2449 | +2.63 |
| D2 | arrive | FF | 1 | 3313 | +1.96 |
| U2 | arrive | FF | 1 | 4443 | +1.67 |
| D2 | arrive | SF | 1 | 4911 | +1.63 |
| U2 | arrive | OTT | 1 | 5148 | +2.63 |

## ottawa-staging
Ottawa yard tracks 6-8 and platform tracks 1-3 hold stabled sets; two arrivals must take the free platform tracks (fleet staging).

* completed: True; end 3572 s; edge overlaps (must be 0): 0; max stop error 2.33 m; total departure delay 1.0 s; wall 19 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U1 | arrive | OTT | 4 | 2073 | -2.33 |
| U2 | arrive | FF | 1 | 2257 | +1.65 |
| U2 | arrive | OTT | 4 | 2972 | -2.33 |

## follow
Three sets Smiths Falls to Ottawa five minutes apart: exercises the intermediate block signals (following moves).

* completed: True; end 3272 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 1.0 s; wall 25 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U2 | arrive | FF | 2 | 1667 | -1.41 |
| U3 | arrive | FF | 1 | 1957 | +1.65 |
| U1 | arrive | OTT | 1 | 2063 | +2.63 |
| U2 | arrive | OTT | 2 | 2389 | -1.61 |
| U3 | arrive | OTT | 3 | 2672 | -2.04 |

## boarding
Two sets arrive at Ottawa with 250 passengers each (ASSUMED counts): one on the level-boarding platform (track 1), one at a low-level island (track 3). Dwell comes from the passenger model, not a fixed time.

* completed: True; end 2793 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 1.0 s; wall 16 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U2 | arrive | FF | 1 | 1957 | +1.65 |
| U1 | arrive | OTT | 1 | 1994 | +2.63 |
| U2 | arrive | OTT | 3 | 2602 | -1.69 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 5380 s; edge overlaps (must be 0): 0; max stop error 2.01 m; total departure delay 1.0 s; wall 18 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U1 | arrive | OTT | 1 | 2054 | -0.24 |
| U1 | arrive | FF | 1 | 3272 | +1.99 |
| U1 | arrive | SF | 1 | 4780 | +2.01 |

## via-2026-12-09
VIA's published schedule for Wednesday 09 Dec 2026 (GTFS): 15 trains between Ottawa and Smiths Falls. Times sourced; 7 Smiths Falls pass times estimated.

* completed: True; end 72144 s; edge overlaps (must be 0): 0; max stop error 2.65 m; total departure delay 189.0 s; wall 142 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4321 | -2.12 |
| 41 | arrive | SF | 1 | 6026 | -0.79 |
| 643 | arrive | FF | 1 | 17101 | -2.12 |
| 643 | arrive | SF | 1 | 18927 | -0.79 |
| 45 | arrive | FF | 1 | 24001 | -2.12 |
| 50/53 | arrive | FF | 1 | 25257 | +1.67 |
| 45 | arrive | SF | 1 | 25837 | -1.84 |
| 50/53 | arrive | OTT | 1 | 26423 | -1.39 |
| 50/53 | arrive | FF | 1 | 28760 | +2.61 |
| 50/53 | arrive | SF | 1 | 30626 | -0.53 |
| 47 | arrive | FF | 1 | 32341 | -2.12 |
| 52/645 | arrive | FF | 2 | 32521 | +1.88 |
| 52/645 | arrive | OTT | 1 | 33988 | -1.60 |
| 47 | arrive | SF | 1 | 34166 | -0.79 |
| 40/55 | arrive | FF | 2 | 38641 | +1.88 |
| 52/645 | arrive | FF | 1 | 38719 | +2.65 |
| 40/55 | arrive | OTT | 1 | 39869 | -1.60 |
| 52/645 | arrive | SF | 1 | 40646 | -0.53 |
| 40/55 | arrive | FF | 1 | 42079 | +2.65 |
| 40/55 | arrive | SF | 1 | 43826 | -0.53 |
| 644 | arrive | FF | 1 | 48961 | +1.58 |
| 644 | arrive | OTT | 1 | 50184 | -1.60 |
| 59 | arrive | FF | 1 | 51541 | -2.12 |
| 59 | arrive | SF | 1 | 53306 | -0.79 |
| 46 | arrive | FF | 1 | 56761 | +1.58 |
| 46 | arrive | OTT | 1 | 57924 | -1.60 |
| 54 | arrive | FF | 1 | 64681 | +1.58 |
| 54 | arrive | OTT | 1 | 65844 | -1.60 |
| 48 | arrive | FF | 1 | 70921 | +1.58 |
| 48 | arrive | OTT | 1 | 72084 | -1.60 |

## via-2026-12-13
VIA's published schedule for Sunday 13 Dec 2026 (GTFS): 14 trains between Ottawa and Smiths Falls. Times sourced; 8 Smiths Falls pass times estimated.

* completed: True; end 57744 s; edge overlaps (must be 0): 0; max stop error 2.65 m; total departure delay 189.0 s; wall 133 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 643 | arrive | FF | 1 | 2701 | -2.12 |
| 643 | arrive | SF | 1 | 4527 | -0.79 |
| 43 | arrive | FF | 1 | 6661 | -2.12 |
| 43 | arrive | SF | 1 | 8486 | -0.79 |
| 45 | arrive | FF | 1 | 9601 | -2.12 |
| 50/53 | arrive | FF | 1 | 10857 | +1.67 |
| 45 | arrive | SF | 1 | 11437 | -1.84 |
| 50/53 | arrive | OTT | 1 | 12023 | -1.39 |
| 50/53 | arrive | FF | 1 | 14360 | +2.61 |
| 50/53 | arrive | SF | 1 | 16226 | -0.53 |
| 47 | arrive | FF | 1 | 17941 | -2.12 |
| 52/55 | arrive | FF | 2 | 18121 | +1.88 |
| 52/55 | arrive | OTT | 1 | 19588 | -1.60 |
| 47 | arrive | SF | 1 | 19766 | -0.79 |
| 40/647 | arrive | FF | 1 | 24241 | +1.58 |
| 40/647 | arrive | OTT | 2 | 25461 | -1.39 |
| 52/55 | arrive | FF | 1 | 27679 | +2.65 |
| 52/55 | arrive | SF | 1 | 29426 | -0.53 |
| 40/647 | arrive | FF | 1 | 31948 | -2.13 |
| 40/647 | arrive | SF | 1 | 33746 | -0.79 |
| 59 | arrive | FF | 1 | 37141 | -2.12 |
| 59 | arrive | SF | 1 | 38906 | -0.79 |
| 46 | arrive | FF | 1 | 42361 | +1.58 |
| 46 | arrive | OTT | 1 | 43524 | -1.60 |
| 646 | arrive | FF | 1 | 44941 | +1.58 |
| 646 | arrive | OTT | 1 | 46104 | -1.60 |
| 48 | arrive | FF | 1 | 56521 | +1.58 |
| 48 | arrive | OTT | 1 | 57684 | -1.60 |

## via-2026-12-12
VIA's published schedule for Saturday 12 Dec 2026 (GTFS): 12 trains between Ottawa and Smiths Falls. Times sourced; 5 Smiths Falls pass times estimated.

* completed: True; end 65904 s; edge overlaps (must be 0): 0; max stop error 2.65 m; total departure delay 189.0 s; wall 116 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4321 | -2.12 |
| 41 | arrive | SF | 1 | 6026 | -0.79 |
| 643 | arrive | FF | 1 | 17101 | -2.12 |
| 643 | arrive | SF | 1 | 18927 | -0.79 |
| 45 | arrive | FF | 1 | 24001 | -2.12 |
| 50/47 | arrive | FF | 1 | 25257 | +1.67 |
| 45 | arrive | SF | 1 | 25837 | -1.84 |
| 50/47 | arrive | OTT | 1 | 26423 | -1.39 |
| 50/47 | arrive | FF | 1 | 32360 | +2.61 |
| 52/55 | arrive | FF | 2 | 32521 | +1.88 |
| 52/55 | arrive | OTT | 1 | 33988 | -1.60 |
| 50/47 | arrive | SF | 1 | 34166 | -0.53 |
| 40/59 | arrive | FF | 1 | 38641 | +1.58 |
| 40/59 | arrive | OTT | 2 | 39861 | -1.39 |
| 52/55 | arrive | FF | 1 | 42079 | +2.65 |
| 52/55 | arrive | SF | 1 | 43826 | -0.53 |
| 644 | arrive | FF | 1 | 48961 | +1.58 |
| 644 | arrive | OTT | 1 | 50184 | -1.60 |
| 40/59 | arrive | FF | 1 | 51568 | -2.13 |
| 40/59 | arrive | SF | 1 | 53306 | -0.79 |
| 46 | arrive | FF | 1 | 56761 | +1.58 |
| 46 | arrive | OTT | 1 | 57924 | -1.60 |
| 54 | arrive | FF | 1 | 64681 | +1.58 |
| 54 | arrive | OTT | 1 | 65844 | -1.60 |

