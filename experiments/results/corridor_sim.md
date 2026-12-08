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

* completed: True; end 71745 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 313.0 s; wall 114 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 3973 | +1.96 |
| 41 | arrive | SF | 1 | 5888 | +2.01 |
| 643 | arrive | FF | 1 | 16753 | +1.96 |
| 643 | arrive | SF | 1 | 18788 | +2.01 |
| 45 | arrive | FF | 1 | 23653 | +1.96 |
| 50 | arrive | FF | 1 | 25249 | +1.67 |
| 45 | arrive | SF | 1 | 25718 | +1.63 |
| 50 | arrive | OTT | 1 | 26025 | +2.63 |
| 53 | arrive | FF | 1 | 28393 | +1.96 |
| 53 | arrive | SF | 1 | 30488 | +2.01 |
| 47 | arrive | FF | 1 | 31993 | +1.96 |
| 52 | arrive | FF | 2 | 32387 | -1.41 |
| 52 | arrive | OTT | 1 | 33602 | -1.41 |
| 47 | arrive | SF | 1 | 34028 | +2.01 |
| 645 | arrive | FF | 1 | 38353 | +1.96 |
| 40 | arrive | FF | 2 | 38507 | -1.41 |
| 40 | arrive | OTT | 1 | 39482 | -1.41 |
| 645 | arrive | SF | 1 | 40508 | +2.01 |
| 55 | arrive | FF | 1 | 41713 | +1.96 |
| 55 | arrive | SF | 1 | 43688 | +2.01 |
| 644 | arrive | FF | 1 | 48817 | +1.65 |
| 644 | arrive | OTT | 1 | 49785 | +2.63 |
| 59 | arrive | FF | 1 | 51193 | +1.96 |
| 59 | arrive | SF | 1 | 53168 | +2.01 |
| 46 | arrive | FF | 1 | 56617 | +1.65 |
| 46 | arrive | OTT | 1 | 57525 | +2.63 |
| 54 | arrive | FF | 1 | 64537 | +1.65 |
| 54 | arrive | OTT | 1 | 65445 | +2.63 |
| 48 | arrive | FF | 1 | 70777 | +1.65 |
| 48 | arrive | OTT | 1 | 71685 | +2.63 |

## via-2026-12-13
VIA's published schedule for Sunday 13 Dec 2026 (GTFS): 14 trains between Ottawa and Smiths Falls. Times sourced; 8 Smiths Falls pass times estimated.

* completed: True; end 57345 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 313.0 s; wall 106 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 643 | arrive | FF | 1 | 2353 | +1.96 |
| 643 | arrive | SF | 1 | 4388 | +2.01 |
| 43 | arrive | FF | 1 | 6313 | +1.96 |
| 43 | arrive | SF | 1 | 8348 | +2.01 |
| 45 | arrive | FF | 1 | 9253 | +1.96 |
| 50 | arrive | FF | 1 | 10849 | +1.67 |
| 45 | arrive | SF | 1 | 11318 | +1.63 |
| 50 | arrive | OTT | 1 | 11625 | +2.63 |
| 53 | arrive | FF | 1 | 13993 | +1.96 |
| 53 | arrive | SF | 1 | 16088 | +2.01 |
| 47 | arrive | FF | 1 | 17593 | +1.96 |
| 52 | arrive | FF | 2 | 17987 | -1.41 |
| 52 | arrive | OTT | 1 | 19202 | -1.41 |
| 47 | arrive | SF | 1 | 19628 | +2.01 |
| 40 | arrive | FF | 1 | 24097 | +1.65 |
| 40 | arrive | OTT | 1 | 25065 | +2.63 |
| 55 | arrive | FF | 1 | 27313 | +1.96 |
| 55 | arrive | SF | 1 | 29288 | +2.01 |
| 647 | arrive | FF | 1 | 31573 | +1.96 |
| 647 | arrive | SF | 1 | 33608 | +2.01 |
| 59 | arrive | FF | 1 | 36793 | +1.96 |
| 59 | arrive | SF | 1 | 38768 | +2.01 |
| 46 | arrive | FF | 1 | 42217 | +1.65 |
| 46 | arrive | OTT | 1 | 43125 | +2.63 |
| 646 | arrive | FF | 1 | 44797 | +1.65 |
| 646 | arrive | OTT | 1 | 45705 | +2.63 |
| 48 | arrive | FF | 1 | 56377 | +1.65 |
| 48 | arrive | OTT | 1 | 57285 | +2.63 |

