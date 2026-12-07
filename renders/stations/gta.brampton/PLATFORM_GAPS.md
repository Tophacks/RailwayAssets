# Platform-edge gaps: Brampton platforms against the approved vehicles

Status: **GENERATED**. KINEMATIC ONLY: suspension travel, wheel/rail play, cant lean, dynamic sway and platform construction tolerance are **not** included. gap = platform edge offset from the track centreline minus the furthest lateral reach of any rigid vehicle part lower than the platform top (outline of the founder-approved LOD0 GLBs, `geometry/clearance.py`). A negative gap means the standard offset would be struck.

Platform values: height 127 mm ATR and edge offset 1632 mm are Metrolinx standards (sources in `specifications/stations/gta.brampton.json`); the as-built Brampton values are not known. The 610 mm / 1753 mm rows are the Metrolinx future level-boarding values, shown for comparison. The VIA/Venture floor is 1.296 m above rail, so neither height is level boarding for these cars.

Method: the vehicle outline is placed on the alignment (body on the chord between its pivots, bogies at the pivots with the track heading) and measured with `lateral_offset`; `gap_closed_form` is the existing closed form in `geometry.clearance.platform_extent` (which keeps bogies rigid with the body, so it is conservative where bogie parts set the reach). The two agree within 1 mm where body parts set the reach (checked in tests).

## Straight track, per track and per platform

| case | track | platform | vehicle | gap | gap_closed_form |
|---|---|---|---|---|---|
| 127 mm ATR (Metrolinx GO standard, as modelled) | track 1 (north) | north platform | SCV-42 | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | track 1 (north) | north platform | Venture coach | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | track 1 (north) | north platform | Venture cab car | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | track 2 (south) | south platform | SCV-42 | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | track 2 (south) | south platform | Venture coach | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | track 2 (south) | south platform | Venture cab car | 0.815 | 0.815 |
| 610 mm ATR (Metrolinx future level boarding) | track 1 (north) | north platform | SCV-42 | 0.274 | 0.274 |
| 610 mm ATR (Metrolinx future level boarding) | track 1 (north) | north platform | Venture coach | 0.262 | 0.262 |
| 610 mm ATR (Metrolinx future level boarding) | track 1 (north) | north platform | Venture cab car | 0.262 | 0.262 |
| 610 mm ATR (Metrolinx future level boarding) | track 2 (south) | south platform | SCV-42 | 0.274 | 0.274 |
| 610 mm ATR (Metrolinx future level boarding) | track 2 (south) | south platform | Venture coach | 0.262 | 0.262 |
| 610 mm ATR (Metrolinx future level boarding) | track 2 (south) | south platform | Venture cab car | 0.262 | 0.262 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | track 1 (north) | north platform | SCV-42 | 0.272 | 0.272 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | track 1 (north) | north platform | Venture coach | 0.815 | 0.815 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | track 1 (north) | north platform | Venture cab car | 0.272 | 0.272 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | track 2 (south) | south platform | SCV-42 | 0.272 | 0.272 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | track 2 (south) | south platform | Venture coach | 0.815 | 0.815 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | track 2 (south) | south platform | Venture cab car | 0.272 | 0.272 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | track 1 (north) | north platform | SCV-42 | 0.508 | 0.508 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | track 1 (north) | north platform | Venture coach | 0.768 | 0.768 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | track 1 (north) | north platform | Venture cab car | 0.628 | 0.628 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | track 2 (south) | south platform | SCV-42 | 0.508 | 0.508 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | track 2 (south) | south platform | Venture coach | 0.768 | 0.768 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | track 2 (south) | south platform | Venture cab car | 0.628 | 0.628 |

## Curved platforms (left curve; inside = platform on the inside of the curve)

| case | radius | platform | vehicle | gap | gap_closed_form |
|---|---|---|---|---|---|
| 127 mm ATR (Metrolinx GO standard, as modelled) | 300.0 | inside of curve | SCV-42 | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 300.0 | outside of curve | SCV-42 | 0.810 | 0.810 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 300.0 | inside of curve | Venture coach | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 300.0 | outside of curve | Venture coach | 0.811 | 0.811 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 300.0 | inside of curve | Venture cab car | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 300.0 | outside of curve | Venture cab car | 0.811 | 0.811 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 150.0 | inside of curve | SCV-42 | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 150.0 | outside of curve | SCV-42 | 0.804 | 0.804 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 150.0 | inside of curve | Venture coach | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 150.0 | outside of curve | Venture coach | 0.807 | 0.807 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 150.0 | inside of curve | Venture cab car | 0.815 | 0.815 |
| 127 mm ATR (Metrolinx GO standard, as modelled) | 150.0 | outside of curve | Venture cab car | 0.807 | 0.807 |
| 610 mm ATR (Metrolinx future level boarding) | 300.0 | inside of curve | SCV-42 | 0.252 | 0.252 |
| 610 mm ATR (Metrolinx future level boarding) | 300.0 | outside of curve | SCV-42 | 0.229 | 0.229 |
| 610 mm ATR (Metrolinx future level boarding) | 300.0 | inside of curve | Venture coach | 0.124 | 0.124 |
| 610 mm ATR (Metrolinx future level boarding) | 300.0 | outside of curve | Venture coach | 0.316 | 0.316 |
| 610 mm ATR (Metrolinx future level boarding) | 300.0 | inside of curve | Venture cab car | 0.124 | 0.124 |
| 610 mm ATR (Metrolinx future level boarding) | 300.0 | outside of curve | Venture cab car | 0.269 | 0.269 |
| 610 mm ATR (Metrolinx future level boarding) | 150.0 | inside of curve | SCV-42 | 0.191 | 0.191 |
| 610 mm ATR (Metrolinx future level boarding) | 150.0 | outside of curve | SCV-42 | 0.160 | 0.160 |
| 610 mm ATR (Metrolinx future level boarding) | 150.0 | inside of curve | Venture coach | -0.013 | -0.013 |
| 610 mm ATR (Metrolinx future level boarding) | 150.0 | outside of curve | Venture coach | 0.370 | 0.371 |
| 610 mm ATR (Metrolinx future level boarding) | 150.0 | inside of curve | Venture cab car | -0.013 | -0.013 |
| 610 mm ATR (Metrolinx future level boarding) | 150.0 | outside of curve | Venture cab car | 0.148 | 0.148 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 300.0 | inside of curve | SCV-42 | 0.207 | 0.207 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 300.0 | outside of curve | SCV-42 | 0.154 | 0.154 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 300.0 | inside of curve | Venture coach | 0.815 | 0.815 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 300.0 | outside of curve | Venture coach | 0.810 | 0.810 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 300.0 | inside of curve | Venture cab car | 0.397 | 0.397 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 300.0 | outside of curve | Venture cab car | 0.148 | 0.148 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 150.0 | inside of curve | SCV-42 | 0.143 | 0.143 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 150.0 | outside of curve | SCV-42 | 0.038 | 0.039 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 150.0 | inside of curve | Venture coach | 0.815 | 0.815 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 150.0 | outside of curve | Venture coach | 0.805 | 0.805 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 150.0 | inside of curve | Venture cab car | 0.524 | 0.524 |
| 254 mm ATR (founder baseline, Metrolinx-only corridor; UNVERIFIED) | 150.0 | outside of curve | Venture cab car | 0.027 | 0.027 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 300.0 | inside of curve | SCV-42 | 0.487 | 0.487 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 300.0 | outside of curve | SCV-42 | 0.464 | 0.464 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 300.0 | inside of curve | Venture coach | 0.768 | 0.768 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 300.0 | outside of curve | Venture coach | 0.765 | 0.765 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 300.0 | inside of curve | Venture cab car | 0.753 | 0.753 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 300.0 | outside of curve | Venture cab car | 0.504 | 0.504 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 150.0 | inside of curve | SCV-42 | 0.426 | 0.426 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 150.0 | outside of curve | SCV-42 | 0.395 | 0.395 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 150.0 | inside of curve | Venture coach | 0.768 | 0.768 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 150.0 | outside of curve | Venture coach | 0.761 | 0.761 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 150.0 | inside of curve | Venture cab car | 0.768 | 0.768 |
| 533 mm ATR (founder baseline, accessibility mini-platform; UNVERIFIED) | 150.0 | outside of curve | Venture cab car | 0.383 | 0.383 |

## 610 mm sensitivity

The Venture body-side lower edge sits at exactly z = 0.610 m in the approved model, so a platform of exactly 0.610 m reaches it with no vertical clearance. Gap with and without those parts:

| vehicle | parts up to z [m] | offset [m] | gap [m] | note |
|---|---|---|---|---|
| SCV-42 | 0.610 | 1.753 | 0.274 | parts at or below 0.610 m (includes the lower skirt edge) |
| SCV-42 | 0.600 | 1.753 | 0.274 | parts below 0.600 m (skirt edge excluded) |
| Venture coach | 0.610 | 1.753 | 0.262 | parts at or below 0.610 m (includes the lower skirt edge) |
| Venture coach | 0.600 | 1.753 | 0.533 | parts below 0.600 m (skirt edge excluded) |
| Venture cab car | 0.610 | 1.753 | 0.262 | parts at or below 0.610 m (includes the lower skirt edge) |
| Venture cab car | 0.600 | 1.753 | 0.393 | parts below 0.600 m (skirt edge excluded) |
