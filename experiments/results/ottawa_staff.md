# Ottawa station staff needs per simulator run (generated)

ASSUMED roles and durations; VIA Rail's real Ottawa staffing and procedures are BLOCKED.

Tasks are generated from each run's Ottawa events; the roster assigns them greedily to the fewest people per role
(posts = the largest number of that role's tasks running at once). Times are seconds from the run start.

## Roles (ASSUMED)

| Role | Work |
|---|---|
| signaller | sets the routes at the station throat (from a control office) |
| platform_aid | stands outside a car's door at a low-level face while the Venture's automatic steps are out; usually one per car (founder) |
| dispatcher | checks doors and platform, gives the departure signal |
| car_cleaner | turn servicing (cleaning) of a train that ends its trip at Ottawa |

## Assumed durations

route set 60 s · aid after arrival 600 s · aid before departure 900 s · dispatch 300 s before to 60 s after · turn servicing 2 people x 1200 s · shift 8 h

## Posts and task hours per run

| Run | signaller | platform_aid | dispatcher | car_cleaner | tasks |
|---|---|---|---|---|---|
| boarding | 1 (0.03 h) | 5 (0.83 h) | 0 (0.0 h) | 4 (1.33 h) | 11 |
| follow | 1 (0.05 h) | 10 (1.67 h) | 0 (0.0 h) | 6 (2.0 h) | 19 |
| meet | 1 (0.03 h) | 0 (0.0 h) | 1 (0.02 h) | 2 (0.67 h) | 5 |
| ottawa-double-berth | 1 (0.03 h) | 0 (0.0 h) | 1 (0.1 h) | 0 (0.0 h) | 3 |
| ottawa-staging | 1 (0.03 h) | 5 (1.67 h) | 0 (0.0 h) | 4 (1.33 h) | 16 |
| service-4 | 1 (0.07 h) | 0 (0.0 h) | 1 (0.12 h) | 2 (1.33 h) | 10 |
| single-train | 1 (0.03 h) | 0 (0.0 h) | 1 (0.1 h) | 0 (0.0 h) | 3 |
| via-2026-12-09 | 1 (0.25 h) | 5 (0.83 h) | 1 (0.8 h) | 2 (2.67 h) | 36 |
| via-2026-12-12 | 1 (0.2 h) | 5 (2.08 h) | 1 (0.6 h) | 2 (2.0 h) | 34 |
| via-2026-12-13 | 1 (0.23 h) | 5 (2.08 h) | 1 (0.8 h) | 2 (2.0 h) | 38 |

Cell: posts (task hours). The signaller is one continuous post while Ottawa routes are being set; the other
roles are counted only while they have tasks. Station agents, ticket office and baggage staff are not modelled.
