# Corridor simulation results (software-simulated; not validated against real operations)

## single-train
One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.

* completed: True; end 5388 s; edge overlaps (must be 0): 0; max stop error 2.97 m; total departure delay 1.0 s; wall 24 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1351 | +1.01 |
| U1 | arrive | OTT | 1 | 2057 | -1.52 |
| U1 | arrive | FF | 1 | 3293 | +2.97 |
| U1 | arrive | SF | 1 | 4788 | +1.98 |

## meet
Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.

* completed: True; end 3045 s; edge overlaps (must be 0): 0; max stop error 2.07 m; total departure delay 263.0 s; wall 25 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 618 | -1.70 |
| U1 | arrive | FF | 1 | 1737 | +1.08 |
| D1 | arrive | SF | 1 | 2199 | +1.98 |
| U1 | arrive | OTT | 1 | 2445 | -2.07 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 5744 s; edge overlaps (must be 0): 0; max stop error 2.07 m; total departure delay 425.0 s; wall 50 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 618 | -1.70 |
| U1 | arrive | FF | 1 | 1737 | +1.08 |
| D1 | arrive | SF | 1 | 2199 | +1.98 |
| U1 | arrive | OTT | 1 | 2445 | -2.07 |
| D2 | arrive | FF | 1 | 3317 | -1.70 |
| U2 | arrive | FF | 1 | 4436 | +1.08 |
| D2 | arrive | SF | 1 | 4898 | +1.98 |
| U2 | arrive | OTT | 1 | 5144 | -2.07 |

## ottawa-staging
Ottawa yard tracks 6-8 and platform tracks 1-3 hold stabled sets; two arrivals must take the free platform tracks (fleet staging).

* completed: True; end 3561 s; edge overlaps (must be 0): 0; max stop error 2.26 m; total departure delay 1.0 s; wall 27 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1351 | +1.01 |
| U1 | arrive | OTT | 4 | 2059 | -2.26 |
| U2 | arrive | FF | 2 | 2249 | +2.02 |
| U2 | arrive | OTT | 5 | 2961 | -1.85 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 5347 s; edge overlaps (must be 0): 0; max stop error 2.24 m; total departure delay 1.0 s; wall 27 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1351 | +1.01 |
| U1 | arrive | OTT | 1 | 2039 | -0.56 |
| U1 | arrive | FF | 1 | 3252 | +2.24 |
| U1 | arrive | SF | 1 | 4747 | +1.98 |

