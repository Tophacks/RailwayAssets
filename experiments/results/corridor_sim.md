# Corridor simulation results (software-simulated; not validated against real operations)

## ottawa-staging
Ottawa tracks 1-3 hold stabled sets; two arrivals must take free platform tracks (fleet staging).

* completed: True; end 4673 s; edge overlaps (must be 0): 0; max stop error 2.85 m; total departure delay 389.0 s; wall 35 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1906 | -1.44 |
| U1 | arrive | OTT | 4 | 2778 | -2.11 |
| U2 | arrive | FF | 2 | 3185 | +2.85 |
| U2 | arrive | OTT | 5 | 4073 | -2.40 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 6689 s; edge overlaps (must be 0): 0; max stop error 2.87 m; total departure delay 1.0 s; wall 35 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1906 | -1.44 |
| U1 | arrive | OTT | 1 | 2744 | -2.34 |
| U1 | arrive | FF | 1 | 4060 | -1.54 |
| U1 | arrive | SF | 1 | 6089 | +2.87 |

