# Venture coach: visual review

Status: **FOUNDER APPROVED** 2026-12-06. The founder accepted the known differences below as-is. The approval is bound to the exported content digests in `assets/vehicles/via-rail.siemens-venture-coach/approval.json`; any change to the geometry or materials needs re-approval.

Rendered by `scripts/render_venture.py --kind coach` (Cycles CPU, 64 samples, settings in
`render_manifest.json`). The generating agent inspected every image and compared `cmp_008` side by side
with Commons photograph 8 (`renders/venture-comparisons/compare_008.png`, CC BY-SA 4.0). The whole
trainset is in `renders/consist/`.

| Shot | Content |
|---|---|
| 01_side_ortho / 02_end_ortho / 03_top_ortho | orthographic views |
| 04_three_quarter | three-quarter view |
| 05_door_closeup | door, window gaskets, step, handrails |
| 06_bogie_closeup | passenger bogie and skirts |
| cmp_008 | approximate viewpoint of photograph 8 |

## Matches (data sheet or photo)
- Length 25.908 m over couplers, width 3.201 m, height 4.268 m, truck centres 18.136 m (dimension checks pass).
- Door sill at the 1.296 m floor height; 0.864 m door at the car end.
- Livery: silver lower body, yellow pinstripe, dark window band, yellow upper band, silver roof.

## Known differences (for the founder to accept or reject)
1. **Window size and pitch are estimates.** There are 13 windows a side at a 1.70 m pitch. Business and economy cars may differ, and the windows in photo 8 look slightly taller.
2. **The corners are chamfered, not rounded.** The windows in the photo have rounded corners.
3. **The gangway is a plain black bellows block.** The real diaphragm has visible folds and a frame.
4. **The roof is plain.** The lowered HVAC section over the door end is only flat grille panels.
5. **The bogie is generic.** It is the shared bogie with an air spring and disc brakes. The VIA Venture bogie type is unconfirmed.
6. **The skirt brackets are simple boxes.** The photo shows ribbed, triangular brackets.
7. **Door end and orientation are estimated.** Each car has one door per side at its No. 2 end. In the consist render the doors do not pair up at every car joint as they do in photos 15 and 17. Car orientation within the set is unverified.
8. **No branding.** Lettering, wordmarks and the maple leaf are intentionally omitted.
