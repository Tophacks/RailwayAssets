# BiLevel coach doors variant: review renders

Status: **AWAITING VISUAL REVIEW** (only the founder sets FOUNDER APPROVED).

Made with `scripts/render_go_bilevel_doors.py --samples 24` (Cycles CPU) from
`exports/glb/go-transit.bilevel-coach.doors.lod{0,2}.glb`. The panels are posed with the metadata doors contract
v1.1.0 (`p` is door phase: 0 closed, 0.2 end of the outward plug step, 1 fully open).

| File | Shows |
|---|---|
| side_L_p0.0 / p0.2 / p1.0 | left side, LOD0, closed, plugged out, open |
| door1_L_close_p0.0 / p1.0 | doorway L1 close-up, closed and open |
| door2_R_close_p1.0 | doorway R2 close-up, open |
| side_L_lod2_p1.0 | left side, LOD2, open |

## What I looked at (all eight images were viewed)
- Closed (p 0): panels sit flush in the body skin and the closed renders look like the base coach.
- p 0.2: no visible difference from p 0 at this side-on distance; a 50 mm outward step is too small to see here.
- Open (p 1), LOD0: both panels slide clear of the opening along the outside of the body, the opening shows the
  dark door-well interior, and the sill bar and grab rails stay on the body. Same for R2.
- The side shots are framed tightly: the outer panel of each end doorway slides partly out of frame.

## Known differences and open points
- Doorway positions and widths (1.21 m and 1.40 m) are estimated from photographs; plug travel and timing are ASSUMED.
- The modelled doorway's bottom edge is 0.16 m above the documented lower-level floor (0.457 m); unresolved.
- The door well is a plain dark box: no stairs, vestibule or floor detail.
- **LOD2 open:** the lower and upper window glass reads as see-through with fragments of interior geometry behind it,
  and the door wells show triangular dark shapes. I have not checked whether the base LOD2 looks the same at this
  camera, so the cause is not established. LOD0 does not show this.
- The open close-ups show the panels' outer faces carrying the livery stripes cut from the body, so the stripes
  shift with the panels. This is intended.
