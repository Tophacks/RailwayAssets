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

* completed: True; end 3049 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 269.0 s; wall 17 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 614 | +1.96 |
| U1 | arrive | FF | 1 | 1744 | +1.67 |
| D1 | arrive | SF | 1 | 2212 | +1.63 |
| U1 | arrive | OTT | 1 | 2449 | +2.63 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 5748 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 424.0 s; wall 34 s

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

* completed: True; end 3572 s; edge overlaps (must be 0): 0; max stop error 2.33 m; total departure delay 1.0 s; wall 20 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U1 | arrive | OTT | 4 | 2073 | -2.33 |
| U2 | arrive | FF | 1 | 2257 | +1.65 |
| U2 | arrive | OTT | 4 | 2972 | -2.33 |

## follow
Three sets Smiths Falls to Ottawa five minutes apart: exercises the intermediate block signals (following moves).

* completed: True; end 3272 s; edge overlaps (must be 0): 0; max stop error 2.63 m; total departure delay 1.0 s; wall 26 s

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

* completed: True; end 5380 s; edge overlaps (must be 0): 0; max stop error 2.01 m; total departure delay 1.0 s; wall 19 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1358 | +1.65 |
| U1 | arrive | OTT | 1 | 2054 | -0.24 |
| U1 | arrive | FF | 1 | 3272 | +1.99 |
| U1 | arrive | SF | 1 | 4780 | +2.01 |

