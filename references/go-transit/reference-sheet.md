# GO Transit MP40PH-3C reference sheet

Photographs are linked in `photos.json` (Wikimedia Commons, Milan Suvajac, CC BY-SA 4.0) and are not stored here.
Photo ids below are the ids in that file. All photo-derived values are ESTIMATED: the photographs are oblique
perspective views, not drawings, so lengths along the car were corrected for perspective by eye and then tuned by
rendering the same viewpoint (`renders/go-comparisons/`).

## Dimensions that come from data (not photographs)
| quantity | value | status | source |
|---|---|---|---|
| length (68 ft) | 20.726 m | independently documented (family value) | wikipedia-mpi-mpxpress, loco-info-mp40ph-3c |
| width (10 ft 7.5 in) | 3.2385 m | independently documented (family value) | wikipedia-mpi-mpxpress |
| height (15 ft 6 in) | 4.724 m | independently documented (family value) | wikipedia-mpi-mpxpress |
| wheel diameter (40 in) | 1.016 m | independently documented | wikipedia-mpi-mpxpress |
| truck wheelbase (9 ft 4 in) | 2.845 m | independently documented (two sources agree) | wikipedia-mpi-mpxpress, dieselshop-mp40ph-3c-datasheet |
| truck centres (42 ft 10 in) | 13.056 m | estimated (single fan-compiled sheet) | dieselshop-mp40ph-3c-datasheet |

## Layout estimated from photographs
`n` = distance behind the nose tip; `r` = distance ahead of the rear wall (carbody 19.7 m long).
| feature | model value | photos | confidence |
|---|---|---|---|
| side wall vertical to | z = 3.50 m, then a louvred chamfer to a flat roof at z = 4.58 m | 014, 001, 010 | medium |
| white side band | z = 1.90-2.80 m, tapering to the nose from the cab door | 009, 010, 015 | medium |
| cab door | n = 3.60-2.72 m, z = 1.45-3.92 m | 009, 015 | low-medium (perspective) |
| cab side window | n = 2.60-1.20 m, z = 3.34-3.92 m | 009, 015 | low-medium |
| windshield | four panes in one band, z = 3.40-3.96 m, half-width 1.26 m at the base | 005, 006 | medium |
| number boards / headlight | boards at y = +-0.66 m, z = 3.20 m; headlight centred, z = 3.20 m | 006 | medium |
| lower head and marker lamps | y = +-1.15 m and +-0.82 m, z = 2.25 m | 006, 005 | medium |
| bumper plate | z = 1.78 m, across |y| < 1.42 m | 006 | medium |
| nose V (white shield) | apex (0, 1.95), shoulders (+-1.62, 3.30) | 005, 006, 016 | medium |
| roof louvre pods (chamfer) | r = 0.45-2.4, 2.6-3.7, 3.9-6.6, 6.9-9.4, 10.0-13.3 m | 010, 001 | low-medium |
| engine-room double doors | r = 2.6-5.1 and 10.7-12.7 m | 010, 001 | low-medium |
| rear-end door window | y = 0.55-0.95 m, z = 2.55-3.35 m | 010 | low |
| fuel tank | 6.4 m long, between the trucks, z = 0.49-1.15 m | 001, 010 | low-medium |

## Not modelled
GO roundel logo, "Ontario" wordmark and trillium, unit numerals, safety decals, ditch lights below the bumper,
cab interior detail, roof-mounted camera and other post-delivery fittings. The Tier 3 body differences (units
657-666) are not documented in the sources read.
