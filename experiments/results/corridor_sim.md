# Corridor simulation results (software-simulated; not validated against real operations)

## single-train
One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.

* completed: True; end 6652 s; edge overlaps (must be 0): 0; max stop error 2.89 m; total departure delay 1.0 s; wall 30 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1906 | -1.44 |
| U1 | arrive | OTT | 1 | 2718 | -1.86 |
| U1 | arrive | FF | 1 | 4022 | +2.89 |
| U1 | arrive | SF | 1 | 6052 | +2.82 |

## meet
Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.

* completed: True; end 3404 s; edge overlaps (must be 0): 0; max stop error 2.85 m; total departure delay 3.0 s; wall 31 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 676 | +2.85 |
| U1 | arrive | FF | 1 | 1992 | -1.57 |
| D1 | arrive | SF | 1 | 2740 | +2.79 |
| U1 | arrive | OTT | 1 | 2804 | -1.85 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 7160 s; edge overlaps (must be 0): 0; max stop error 2.85 m; total departure delay 439.0 s; wall 63 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 676 | +2.85 |
| U1 | arrive | FF | 1 | 1992 | -1.57 |
| D1 | arrive | SF | 1 | 2740 | +2.79 |
| U1 | arrive | OTT | 1 | 2804 | -1.85 |
| D2 | arrive | FF | 1 | 3480 | +2.85 |
| D2 | arrive | SF | 1 | 5544 | +2.05 |
| U2 | arrive | FF | 1 | 5747 | -1.63 |
| U2 | arrive | OTT | 1 | 6560 | -1.92 |

## ottawa-staging
Ottawa yard tracks 6-8 and platform tracks 1-3 hold stabled sets; two arrivals must take the free platform tracks (fleet staging).

* completed: True; end 4595 s; edge overlaps (must be 0): 0; max stop error 2.85 m; total departure delay 389.0 s; wall 35 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1906 | -1.44 |
| U1 | arrive | OTT | 4 | 2711 | -2.12 |
| U2 | arrive | FF | 2 | 3185 | +2.85 |
| U2 | arrive | OTT | 5 | 3995 | -2.07 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 6593 s; edge overlaps (must be 0): 0; max stop error 2.85 m; total departure delay 1.0 s; wall 35 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1906 | -1.44 |
| U1 | arrive | OTT | 1 | 2682 | +2.02 |
| U1 | arrive | FF | 1 | 3963 | +2.85 |
| U1 | arrive | SF | 1 | 5993 | +1.94 |

