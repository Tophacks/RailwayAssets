# Geometry engineering audit (phase 5.2)

Independent checks (`geometry/validate.py`) on the built connected network including the two attached yards, and the transition-curve
retrofit (`geometry/engineering.py`) of the sourced NRWN-fitted Ottawa - Brockville alignment. Mathematical checks only; nothing here is a survey.

## Network

* 1254 edges, 416 switches; 571 ordinary joints, 118 open ends.
* Joint defects (gap > 5 cm or heading kink > 0.05 deg): **0**; max joint gap 0.0230 m; max heading kink 2.54e-14 deg.
* Curvature steps over 1e-4 /m at edge joints: 66 (edge boundaries of the sourced fit and of the yard S-curves; these are not heading defects).
* Minimum radius 96.4 m (SF.XW12.diag); edges below 90 m: 0.
* Track-centre spacing: max error 6.4e-11 m over 37 windows.
* Neighbouring windows traversable both ways: 36/36.

## Sourced alignment (Ottawa - Brockville, NRWN fit) and the engineered alignment

* The sourced alignment has 989 curvature steps (0 -> 1/R at every tangent point) and 1684 joints with a heading kink
  (max 0.7991 deg) because each fitted element carries its own start pose.
* Retrofit: 1698 clothoid pairs (366 shortened because the neighbouring element was short); remaining curvature step 0.0e+00; heading kink 0.00057 deg;
  max joint gap 0.0679 m (source 0.04 m); **max lateral shift from the sourced centreline 0.0652 m**; end drift 0.0 m; length unchanged.
* Design parameters (ESTIMATED): speed 160 km/h, lateral jerk 0.35 m/s^3, minimum bridge 20.0 m.
* Estimated cant (equilibrium relation at 100 km/h, 75 mm unbalance, cap 125 mm; ESTIMATED): max 125 mm. Gradients remain BLOCKED (no elevation data).

The export keeps the sourced geometry; the engineered alignment is derived on request (`geometry.engineering.with_transitions`).
