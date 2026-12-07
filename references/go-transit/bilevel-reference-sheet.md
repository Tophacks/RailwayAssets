# GO Transit BiLevel coach reference sheet

Photograph: `commons-go-bl1` (My-wiki-photos, CC BY-SA 4.0, linked in `photos.json`, not stored). It is an
oblique view of Series III coach 2200 from one end, so lengths along the car are strongly foreshortened.

## Dimensions from data (not the photograph)
| quantity | value | status | source |
|---|---|---|---|
| length | 25.908 m (85 ft) | independently documented | wikipedia-bombardier-bilevel |
| width | 3.000 m | independently documented | same |
| height | 4.851 m (15 ft 11 in) | independently documented (two figures agree) | same |
| lower floor / vestibule floor | 18 in / 51 in | independently documented | same |
| truck wheelbase | 2.59 m | independently documented | same |
| mass | 49,450 kg (range to 61,000 kg) | independently documented, conflict GO-2 | same, transit-toronto-bilevel (snippet) |
| truck centres | 19.5 m (range 18-21) | ESTIMATED from the photograph | no source gives it |
| wheel diameter | 0.914 m | ESTIMATED (36 in assumed) | none |

## Perspective correction (method)
Along-car pixel positions were converted with a projective model for a line along the car axis:
`u = d / (K - (r-1) d)`, with `d` the pixel distance from the near end face (x = 1700 px), `K = 3816 px` and
`r = 2.4` (ratio of far-end to near-end car depth, from the roof-to-sill height of the car at the far end 320 px versus
the near end 755 px), calibrated so the far end maps to u = 1. Distance from the near end is `u x 25.1 m`.
Heights use the roof-to-sill span at each position (4.85 m to about 0.40 m) and a mid-car scale.
The near end is taken as +X. Measurements are eye-picked from a 1920 px image; expect +-0.3 m on window edges
and more at the far end.

## Layout used (p = metres from the +X end wall; z above rail)
| feature | model value |
|---|---|
| upper-level windows (9 + vent panel) | p 4.33-18.71 at pitch about 1.6 m, z 3.68-4.28; roof vent panel p 1.54-2.60 |
| lower-level windows (5) | p 7.50-15.41, z 1.68-2.25 |
| intermediate-level windows (3 per end) | p 0.59-3.78 and 19.84-24.36, z 2.45-2.82 |
| doors (bi-parting) | p 5.11-6.32 and 16.59-17.99, z 0.62-2.78 |
| livery bands | white 2.45-3.08 m, white roof edge above 4.35 m, white sill below 0.95 m |
| lowered belly (18 in floor) | p 3.6-19.4 at the top, 4.5-18.5 at the bottom, z 0.40-1.28 |
| roof HVAC units | two, p 2.2-5.4 and 21.0-24.2 (low confidence) |

The measured layout is not symmetric end to end (as on the real asymmetric Series III cars), and it is kept
asymmetric. Not modelled: rivets (only panel joints), GO roundel, wordmark and car numbers, washroom window
differences, CEM end changes.
