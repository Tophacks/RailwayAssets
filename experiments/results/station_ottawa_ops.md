# Generic Ottawa station: operations sandbox

Status: **GENERATED**. Generic crossover ladder, ESTIMATED speeds and gaps, generated arrivals. No operating documents, real layout or timetable were
available (BLOCKED); results compare scenarios and do not describe real operations. Braking uses the longitudinal model (claude/physics-advanced) with a simple
stop-at-berth controller; routes use the turnout network and interlocking (claude/turnouts-signalling).

| scenario | trains | completed | stuck at horizon | mean wait [s] | max wait [s] |
|---|---|---|---|---|---|
| baseline | 5 | 5 | False | 0.0 | 0.0 |
| parked-back-to-back | 5 | 5 | False | 0.0 | 0.0 |
| platforms-full-wait | 6 | 6 | False | 230.2 | 1351.0 |
| stabled-ahead-blocks | 2 | 0 | True | 0.0 | 0.0 |

## baseline

Five generated arrivals 5 min apart, 10 min dwell, no parked trains.

```
      0 s  G1: route to T3 granted after waiting 0 s
    123 s  G1: stopped on T3 (-0.26 m from berth; negative = past it)
    300 s  G2: route to T2 granted after waiting 0 s
    423 s  G2: stopped on T2 (-0.56 m from berth; negative = past it)
    600 s  G3: route to T4 granted after waiting 0 s
    723 s  G1: departs T3
    723 s  G3: stopped on T4 (+0.03 m from berth; negative = past it)
    900 s  G4: route to T3 granted after waiting 0 s
   1023 s  G2: departs T2
   1023 s  G4: stopped on T3 (-0.26 m from berth; negative = past it)
   1200 s  G5: route to T2 granted after waiting 0 s
   1323 s  G3: departs T4
   1323 s  G5: stopped on T2 (-0.56 m from berth; negative = past it)
   1623 s  G4: departs T3
   1923 s  G5: departs T2
```

| train | track | wait [s] | stop error [m] | berth head x [m] |
|---|---|---|---|---|
| G1 | T3 | 0 | -0.26 | 76.0 |
| G2 | T2 | 0 | -0.56 | 76.0 |
| G3 | T4 | 0 | +0.03 | 76.0 |
| G4 | T3 | 0 | -0.26 | 76.0 |
| G5 | T2 | 0 | -0.56 | 76.0 |

## parked-back-to-back

As baseline, but track 3 holds two stabled sets standing back to back (the platform face is unusable) and track 5 holds one set at the platform's east end.

```
      0 s  G1: route to T2 granted after waiting 0 s
    123 s  G1: stopped on T2 (-0.56 m from berth; negative = past it)
    300 s  G2: route to T4 granted after waiting 0 s
    423 s  G2: stopped on T4 (+0.03 m from berth; negative = past it)
    600 s  G3: route to T1 granted after waiting 0 s
    704 s  G3: stopped on T1 (+0.96 m from berth; negative = past it)
    723 s  G1: departs T2
    900 s  G4: route to T2 granted after waiting 0 s
   1023 s  G2: departs T4
   1023 s  G4: stopped on T2 (-0.56 m from berth; negative = past it)
   1200 s  G5: route to T4 granted after waiting 0 s
   1304 s  G3: departs T1
   1323 s  G5: stopped on T4 (+0.03 m from berth; negative = past it)
   1623 s  G4: departs T2
   1923 s  G5: departs T4
```

| train | track | wait [s] | stop error [m] | berth head x [m] |
|---|---|---|---|---|
| G1 | T2 | 0 | -0.56 | 76.0 |
| G2 | T4 | 0 | +0.03 | 76.0 |
| G3 | T1 | 0 | +0.96 | 76.0 |
| G4 | T2 | 0 | -0.56 | 76.0 |
| G5 | T4 | 0 | +0.03 | 76.0 |

## platforms-full-wait

Six arrivals 2 min apart with 30 min dwell: all five platform tracks fill and the sixth train waits outside.

```
      0 s  G1: route to T3 granted after waiting 0 s
    120 s  G2: waiting outside: no usable track/route
    123 s  G1: stopped on T3 (-0.26 m from berth; negative = past it)
    123 s  G2: route to T2 granted after waiting 3 s
    240 s  G3: waiting outside: no usable track/route
    246 s  G2: stopped on T2 (-0.56 m from berth; negative = past it)
    246 s  G3: route to T4 granted after waiting 6 s
    360 s  G4: waiting outside: no usable track/route
    369 s  G3: stopped on T4 (+0.03 m from berth; negative = past it)
    369 s  G4: route to T5 granted after waiting 9 s
    480 s  G5: waiting outside: no usable track/route
    492 s  G4: stopped on T5 (+0.32 m from berth; negative = past it)
    492 s  G5: route to T1 granted after waiting 12 s
    596 s  G5: stopped on T1 (+0.96 m from berth; negative = past it)
    600 s  G6: waiting outside: no usable track/route
   1923 s  G1: departs T3
   1951 s  G6: route to T3 granted after waiting 1351 s
   2046 s  G2: departs T2
   2074 s  G6: stopped on T3 (-2.25 m from berth; negative = past it)
   2169 s  G3: departs T4
   2292 s  G4: departs T5
   2396 s  G5: departs T1
   3874 s  G6: departs T3
```

| train | track | wait [s] | stop error [m] | berth head x [m] |
|---|---|---|---|---|
| G1 | T3 | 0 | -0.26 | 76.0 |
| G2 | T2 | 3 | -0.56 | 76.0 |
| G3 | T4 | 6 | +0.03 | 76.0 |
| G4 | T5 | 9 | +0.32 | 76.0 |
| G5 | T1 | 12 | +0.96 | 76.0 |
| G6 | T3 | 1351 | -2.25 | 74.0 |

## stabled-ahead-blocks

One short set is stabled ahead of the berth on track 3 (a through track, so a train that stops behind it cannot leave until it moves); two arrivals ask for track 3. Expected result: G1 stops, G2 waits, nothing moves.

```
      0 s  G1: route to T3 granted after waiting 0 s
    120 s  G2: waiting outside: no usable track/route
    123 s  G1: stopped on T3 (-0.26 m from berth; negative = past it)
    723 s  G1: ready to depart T3, blocked by a train ahead
```
