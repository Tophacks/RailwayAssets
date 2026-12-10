# Corridor simulation results (software-simulated; not validated against real operations)

## single-train
One set Smiths Falls - Fallowfield - Ottawa and back; no opposing traffic.

* completed: True; end 5885 s; edge overlaps (must be 0): 0; max stop error 0.66 m; total departure delay 1.0 s; wall 18 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1480 | -0.55 |
| U1 | arrive | OTT | 1 | 2342 | +0.07 |
| U1 | arrive | FF | 1 | 3673 | +0.66 |
| U1 | arrive | SF | 1 | 5285 | -0.66 |

## meet
Two sets leave opposite ends together on the single track and must meet at a loop or Fallowfield.

* completed: True; end 3511 s; edge overlaps (must be 0): 0; max stop error 2.83 m; total departure delay 341.0 s; wall 19 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 699 | +0.61 |
| U1 | arrive | FF | 1 | 2048 | -0.50 |
| D1 | arrive | SF | 1 | 2548 | +2.83 |
| U1 | arrive | OTT | 1 | 2911 | +0.57 |

## service-4
Two sets each way, staggered; exercises repeated meets, Fallowfield stops and terminal reversals.

* completed: True; end 6422 s; edge overlaps (must be 0): 0; max stop error 2.99 m; total departure delay 445.0 s; wall 39 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| D1 | arrive | FF | 1 | 699 | +0.61 |
| U1 | arrive | FF | 1 | 2048 | -0.50 |
| D1 | arrive | SF | 1 | 2548 | +2.83 |
| U1 | arrive | OTT | 1 | 2911 | +0.57 |
| D2 | arrive | FF | 1 | 3610 | +0.61 |
| U2 | arrive | FF | 1 | 4959 | -0.50 |
| D2 | arrive | SF | 1 | 5456 | +2.99 |
| U2 | arrive | OTT | 1 | 5822 | +0.57 |

## ottawa-staging
Ottawa yard tracks 6-8 and platform tracks 1-3 hold stabled sets; two arrivals must take the free platform tracks (fleet staging).

* completed: True; end 3810 s; edge overlaps (must be 0): 0; max stop error 0.55 m; total departure delay 1.0 s; wall 22 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1480 | -0.55 |
| U1 | arrive | OTT | 4 | 2319 | -0.49 |
| U2 | arrive | FF | 1 | 2379 | -0.55 |
| U2 | arrive | OTT | 5 | 3210 | +0.35 |

## follow
Three sets Smiths Falls to Ottawa five minutes apart: exercises the intermediate block signals (following moves).

* completed: True; end 4156 s; edge overlaps (must be 0): 0; max stop error 0.71 m; total departure delay 64.0 s; wall 34 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1480 | -0.55 |
| U2 | arrive | FF | 2 | 1974 | +0.24 |
| U1 | arrive | OTT | 1 | 2342 | +0.07 |
| U3 | arrive | FF | 1 | 2537 | -0.71 |
| U2 | arrive | OTT | 2 | 2948 | +0.24 |
| U3 | arrive | OTT | 1 | 3556 | +0.22 |

## boarding
Two sets arrive at Ottawa with 250 passengers each (ASSUMED counts): one on the level-boarding platform (track 1), one at a low-level island (track 3). Dwell comes from the passenger model, not a fixed time.

* completed: True; end 3107 s; edge overlaps (must be 0): 0; max stop error 0.55 m; total departure delay 1.0 s; wall 20 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1480 | -0.55 |
| U2 | arrive | FF | 2 | 2096 | +0.31 |
| U1 | arrive | OTT | 1 | 2273 | +0.07 |
| U2 | arrive | OTT | 3 | 2916 | -0.30 |

## ottawa-double-berth
All five Ottawa tracks hold a stabled set at the far end; an arrival must double-berth in the near half of a platform track, then leave first.

* completed: True; end 5833 s; edge overlaps (must be 0): 0; max stop error 0.71 m; total departure delay 1.0 s; wall 21 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| U1 | arrive | FF | 1 | 1480 | -0.55 |
| U1 | arrive | OTT | 1 | 2311 | -0.06 |
| U1 | arrive | FF | 1 | 3621 | +0.71 |
| U1 | arrive | SF | 1 | 5233 | -0.66 |

## via-2026-12-09
VIA's published schedule for Wednesday 09 Dec 2026 (GTFS): 15 trains between Ottawa and Brockville. Times sourced; 4 Brockville pass times estimated.

* completed: True; end 72176 s; edge overlaps (must be 0): 0; max stop error 0.81 m; total departure delay 4336.0 s; wall 259 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4320 | +0.54 |
| 41 | arrive | SF | 1 | 6010 | -0.77 |
| 41 | arrive | BRK | 1 | 8042 | +0.74 |
| 643 | arrive | FF | 1 | 17100 | +0.54 |
| 643 | arrive | SF | 1 | 18910 | -0.77 |
| 643 | arrive | BRK | 1 | 20942 | +0.74 |
| 50/53 | arrive | SF | 1 | 23355 | +0.74 |
| 45 | arrive | FF | 1 | 24000 | +0.54 |
| 50/53 | arrive | FF | 1 | 25470 | -0.50 |
| 50/53 | arrive | OTT | 1 | 26644 | +0.64 |
| 45 | arrive | BRK | 1 | 27799 | +0.66 |
| 50/53 | arrive | FF | 1 | 28773 | +0.67 |
| 52/645 | arrive | SF | 1 | 30555 | +0.74 |
| 47 | arrive | FF | 1 | 32340 | +0.54 |
| 50/53 | arrive | BRK | 1 | 32504 | +0.75 |
| 52/645 | arrive | FF | 2 | 32687 | +0.23 |
| 52/645 | arrive | OTT | 1 | 34021 | +0.06 |
| 47 | arrive | SF | 1 | 34197 | -0.77 |
| 47 | arrive | BRK | 2 | 36562 | +0.30 |
| 52/645 | arrive | FF | 1 | 38733 | +0.52 |
| 40/55 | arrive | FF | 1 | 40348 | -0.50 |
| 40/55 | arrive | OTT | 1 | 41582 | +0.64 |
| 52/645 | arrive | BRK | 1 | 42679 | +0.72 |
| 40/55 | arrive | FF | 1 | 43475 | +0.67 |
| 40/55 | arrive | BRK | 2 | 46991 | +0.34 |
| 644 | arrive | FF | 1 | 50269 | -0.65 |
| 644 | arrive | OTT | 2 | 51501 | +0.81 |
| 59 | arrive | FF | 1 | 52461 | +0.54 |
| 59 | arrive | SF | 1 | 54151 | -0.77 |
| 59 | arrive | BRK | 1 | 56203 | +0.63 |
| 46 | arrive | FF | 1 | 56896 | -0.56 |
| 46 | arrive | OTT | 1 | 58077 | +0.50 |
| 54 | arrive | SF | 1 | 63075 | +0.74 |
| 54 | arrive | FF | 1 | 64695 | -0.76 |
| 54 | arrive | OTT | 1 | 65876 | +0.13 |
| 48 | arrive | SF | 1 | 69315 | +0.74 |
| 48 | arrive | FF | 1 | 70935 | -0.76 |
| 48 | arrive | OTT | 1 | 72116 | +0.13 |

## via-2026-12-13
VIA's published schedule for Sunday 13 Dec 2026 (GTFS): 14 trains between Ottawa and Brockville. Times sourced; 5 Brockville pass times estimated.

* completed: True; end 57776 s; edge overlaps (must be 0): 0; max stop error 0.81 m; total departure delay 3351.0 s; wall 247 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 643 | arrive | FF | 1 | 2700 | +0.54 |
| 643 | arrive | SF | 1 | 4510 | -0.77 |
| 643 | arrive | BRK | 1 | 6542 | +0.74 |
| 43 | arrive | FF | 1 | 6660 | +0.54 |
| 45 | arrive | FF | 1 | 9600 | +0.54 |
| 50/53 | arrive | SF | 1 | 9632 | +0.15 |
| 43 | arrive | BRK | 1 | 10467 | +0.67 |
| 50/53 | arrive | FF | 1 | 11883 | -0.45 |
| 50/53 | arrive | OTT | 1 | 13056 | +0.61 |
| 45 | arrive | BRK | 1 | 13551 | +0.68 |
| 50/53 | arrive | FF | 1 | 14949 | +0.60 |
| 52/55 | arrive | SF | 1 | 16155 | +0.74 |
| 47 | arrive | FF | 1 | 17940 | +0.54 |
| 52/55 | arrive | FF | 2 | 18587 | +0.23 |
| 50/53 | arrive | BRK | 1 | 18655 | +0.74 |
| 52/55 | arrive | OTT | 1 | 19848 | +0.06 |
| 47 | arrive | SF | 1 | 20097 | -0.77 |
| 47 | arrive | BRK | 2 | 22162 | +0.30 |
| 40/647 | arrive | FF | 1 | 25440 | -0.65 |
| 40/647 | arrive | OTT | 2 | 26672 | +0.81 |
| 52/55 | arrive | FF | 1 | 27693 | +0.52 |
| 52/55 | arrive | BRK | 1 | 31215 | +0.68 |
| 40/647 | arrive | FF | 1 | 31949 | +0.64 |
| 40/647 | arrive | BRK | 1 | 35535 | +0.80 |
| 59 | arrive | FF | 1 | 37140 | +0.54 |
| 59 | arrive | SF | 1 | 38890 | -0.77 |
| 59 | arrive | BRK | 1 | 41604 | +0.74 |
| 46 | arrive | FF | 1 | 42368 | -0.69 |
| 46 | arrive | OTT | 1 | 43542 | +0.66 |
| 646 | arrive | FF | 1 | 44943 | -0.65 |
| 646 | arrive | OTT | 1 | 46117 | +0.66 |
| 48 | arrive | SF | 1 | 54915 | +0.74 |
| 48 | arrive | FF | 1 | 56535 | -0.76 |
| 48 | arrive | OTT | 1 | 57716 | +0.13 |

## via-2026-12-12
VIA's published schedule for Saturday 12 Dec 2026 (GTFS): 12 trains between Ottawa and Brockville. Times sourced; 3 Brockville pass times estimated.

* completed: True; end 65936 s; edge overlaps (must be 0): 0; max stop error 2.99 m; total departure delay 2162.0 s; wall 211 s

| train | arrival | CP | track | t [s] | stop err [m] |
|---|---|---|---|---|---|
| 41 | arrive | FF | 1 | 4320 | +0.54 |
| 41 | arrive | SF | 1 | 6010 | -0.77 |
| 41 | arrive | BRK | 1 | 8042 | +0.74 |
| 643 | arrive | FF | 1 | 17100 | +0.54 |
| 643 | arrive | SF | 1 | 18910 | -0.77 |
| 643 | arrive | BRK | 1 | 20942 | +0.74 |
| 50/47 | arrive | SF | 1 | 23355 | +0.74 |
| 45 | arrive | FF | 1 | 24000 | +0.54 |
| 50/47 | arrive | FF | 1 | 25470 | -0.50 |
| 50/47 | arrive | OTT | 1 | 26644 | +0.64 |
| 45 | arrive | BRK | 1 | 27799 | +0.66 |
| 52/55 | arrive | SF | 1 | 30555 | +0.74 |
| 50/47 | arrive | FF | 1 | 32373 | +0.67 |
| 52/55 | arrive | FF | 2 | 32687 | +0.23 |
| 52/55 | arrive | OTT | 1 | 34021 | +0.06 |
| 50/47 | arrive | SF | 1 | 34188 | +2.99 |
| 50/47 | arrive | BRK | 2 | 36562 | +0.37 |
| 40/59 | arrive | FF | 1 | 39840 | -0.65 |
| 40/59 | arrive | OTT | 2 | 41072 | +0.81 |
| 52/55 | arrive | FF | 1 | 42093 | +0.52 |
| 52/55 | arrive | BRK | 1 | 45615 | +0.68 |
| 644 | arrive | FF | 1 | 48954 | -0.65 |
| 644 | arrive | OTT | 1 | 50194 | +0.66 |
| 40/59 | arrive | FF | 1 | 51569 | +0.64 |
| 40/59 | arrive | SF | 1 | 53290 | -0.77 |
| 40/59 | arrive | BRK | 1 | 56004 | +0.74 |
| 46 | arrive | FF | 1 | 56768 | -0.69 |
| 46 | arrive | OTT | 1 | 57942 | +0.66 |
| 54 | arrive | SF | 1 | 63075 | +0.74 |
| 54 | arrive | FF | 1 | 64695 | -0.76 |
| 54 | arrive | OTT | 1 | 65876 | +0.13 |

