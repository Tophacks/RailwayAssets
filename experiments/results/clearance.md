# Clearance study — standard Venture set (SCV-42 + 4 coaches + cab car)

Status: **GENERATED** (model geometry; not compared with a published vehicle gauge or with measured data).

Geometry is read from the founder-approved LOD0 GLB exports. Kinematic outline only: bodies sit on the chord
between their bogie pivots; suspension travel, wheel/rail lateral play, cant lean and dynamic sway are NOT
included and must be added by a real gauging study. Distances are lateral, from the track centreline, in metres.
Rigid outline = everything except gangway bellows, couplers and hoses (materials `rubber`, `coupler`, `hose`).

## 1. Swept envelope on constant-radius curves

`inside` / `outside` = furthest point of the body (0.5–4.6 m above rail) inside / outside the curve.

| radius [m] | SCV-42 inside | SCV-42 outside | coach inside | coach outside | cab car inside | cab car outside |
|---|---|---|---|---|---|---|
| tangent | 1.565 | 1.565 | 1.627 | 1.627 | 1.637 | 1.637 |
| 1000 | 1.563 | 1.580 | 1.640 | 1.658 | 1.673 | 1.658 |
| 600 | 1.573 | 1.590 | 1.665 | 1.678 | 1.701 | 1.678 |
| 300 | 1.603 | 1.614 | 1.732 | 1.728 | 1.769 | 1.728 |
| 200 | 1.634 | 1.650 | 1.800 | 1.777 | 1.838 | 1.777 |
| 150 | 1.666 | 1.706 | 1.869 | 1.826 | 1.907 | 1.826 |
| 120 | 1.698 | 1.761 | 1.938 | 1.874 | 1.975 | 1.874 |
| 90 | 1.752 | 1.854 | 2.052 | 1.952 | 2.090 | 1.952 |

Centre throw (pivot chord sag) R − √(R² − (tc/2)²): SCV-42 0.215 m at R 90 m, coach 0.458 m at R 90 m, cab car 0.458 m at R 90 m.

## 2. Whole set through curves and S-curves

The set is pulled through each alignment in 5 m steps (no transition spirals: the worst case at tangent points;
S-curves reverse directly with no tangent between). Joints in order from the locomotive.

| alignment | R [m] | min rigid gap per joint [m] | max relative yaw [°] | max coupler-face offset [m] |
|---|---|---|---|---|
| curve | 300 | 0.535, 0.652, 0.652, 0.652, 0.652 | 4.6, 4.9, 4.9, 4.9, 4.9 | 0.137, 0.134, 0.139, 0.142, 0.142 |
| curve | 150 | 0.507, 0.561, 0.561, 0.561, 0.561 | 9.1, 9.9, 9.9, 9.9, 9.9 | 0.275, 0.268, 0.279, 0.285, 0.285 |
| curve | 90 | 0.425, 0.451, 0.451, 0.451, 0.451 | 15.2, 16.5, 16.5, 16.5, 16.5 | 0.459, 0.447, 0.466, 0.475, 0.475 |
| s_curve | 300 | 0.535, 0.652, 0.652, 0.652, 0.652 | 4.6, 4.9, 4.9, 4.9, 4.9 | 0.265, 0.268, 0.279, 0.284, 0.285 |
| s_curve | 150 | 0.503, 0.561, 0.561, 0.561, 0.561 | 9.1, 9.9, 9.9, 9.9, 9.9 | 0.531, 0.536, 0.558, 0.569, 0.570 |
| s_curve | 90 | 0.425, 0.451, 0.451, 0.451, 0.451 | 15.2, 16.5, 16.5, 16.5, 16.5 | 0.885, 0.894, 0.931, 0.950, 0.951 |

On tangent track the rigid outlines are 0.565 m apart (locomotive–coach) and 0.75 m apart (Venture–Venture);
see tests/geometry/test_clearance.py.

The contact radii below are far smaller than any running line and are reported only to show that the rigid
bodies are not the limiting item: coupler swing, draft gear and gangway articulation (not modelled) limit first.

**Radius at which a joint's rigid outlines would first touch** (constant curve, bisection to 0.5 m):

- SCV-42 + coach: 7.0 m
- coach + coach: 8.0 m
- coach + cab car: 8.0 m

The coupler and gangway must also accommodate the relative yaw and coupler-face offset above; their
articulation limits are not documented in the specifications, so no pass/fail is asserted for them.

## 3. Platform edge

Smallest platform-edge offset from the track centre that no rigid part below the platform height reaches
(any offset larger than this leaves a positive gap; gap = offset − value). Compare with the applicable platform
standard; none is assumed here.

**SCV-42**

| platform height [m] | 0.20 | 0.25 | 0.30 | 0.40 | 0.50 | 0.60 | 0.70 | 0.80 | 0.90 | 1.00 | 1.10 | 1.20 | 1.25 | 1.30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tangent | 1.360 | 1.360 | 1.480 | 1.480 | 1.480 | 1.480 | 1.480 | 1.480 | 1.480 | 1.480 | 1.480 | 1.484 | 1.484 | 1.484 |
| R300 inside | 1.425 | 1.425 | 1.501 | 1.501 | 1.501 | 1.501 | 1.501 | 1.501 | 1.501 | 1.501 | 1.501 | 1.548 | 1.548 | 1.548 |
| R300 outside | 1.478 | 1.478 | 1.524 | 1.524 | 1.524 | 1.524 | 1.524 | 1.524 | 1.524 | 1.524 | 1.524 | 1.573 | 1.577 | 1.577 |
| R150 inside | 1.489 | 1.489 | 1.562 | 1.562 | 1.562 | 1.562 | 1.562 | 1.562 | 1.562 | 1.562 | 1.562 | 1.613 | 1.613 | 1.613 |
| R150 outside | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.593 | 1.685 | 1.689 | 1.689 |

**coach**

| platform height [m] | 0.20 | 0.25 | 0.30 | 0.40 | 0.50 | 0.60 | 0.70 | 0.80 | 0.90 | 1.00 | 1.10 | 1.20 | 1.25 | 1.30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tangent | 0.817 | 0.817 | 0.817 | 1.220 | 1.220 | 1.220 | 1.492 | 1.542 | 1.542 | 1.556 | 1.556 | 1.559 | 1.559 | 1.559 |
| R300 inside | 0.954 | 0.954 | 0.954 | 1.357 | 1.357 | 1.357 | 1.629 | 1.679 | 1.679 | 1.684 | 1.684 | 1.696 | 1.696 | 1.696 |
| R300 outside | 0.871 | 0.872 | 0.873 | 1.264 | 1.265 | 1.265 | 1.437 | 1.481 | 1.481 | 1.656 | 1.656 | 1.656 | 1.656 | 1.656 |
| R150 inside | 1.091 | 1.091 | 1.091 | 1.494 | 1.494 | 1.494 | 1.766 | 1.816 | 1.816 | 1.822 | 1.822 | 1.834 | 1.834 | 1.834 |
| R150 outside | 0.923 | 0.927 | 0.928 | 1.307 | 1.308 | 1.308 | 1.382 | 1.420 | 1.420 | 1.752 | 1.752 | 1.758 | 1.762 | 1.766 |

**cab car**

| platform height [m] | 0.20 | 0.25 | 0.30 | 0.40 | 0.50 | 0.60 | 0.70 | 0.80 | 0.90 | 1.00 | 1.10 | 1.20 | 1.25 | 1.30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tangent | 1.360 | 1.360 | 1.360 | 1.360 | 1.360 | 1.360 | 1.492 | 1.542 | 1.542 | 1.556 | 1.556 | 1.559 | 1.559 | 1.559 |
| R300 inside | 1.286 | 1.286 | 1.287 | 1.426 | 1.426 | 1.426 | 1.629 | 1.679 | 1.679 | 1.684 | 1.684 | 1.696 | 1.696 | 1.696 |
| R300 outside | 1.484 | 1.484 | 1.484 | 1.484 | 1.484 | 1.484 | 1.484 | 1.484 | 1.484 | 1.656 | 1.656 | 1.656 | 1.656 | 1.656 |
| R150 inside | 1.383 | 1.383 | 1.383 | 1.561 | 1.561 | 1.561 | 1.766 | 1.816 | 1.816 | 1.822 | 1.822 | 1.834 | 1.834 | 1.834 |
| R150 outside | 1.605 | 1.605 | 1.605 | 1.605 | 1.605 | 1.605 | 1.605 | 1.605 | 1.605 | 1.752 | 1.752 | 1.758 | 1.762 | 1.766 |

![envelope](clearance_envelope.png)

![platform](clearance_platform.png)
