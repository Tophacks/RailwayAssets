# Ottawa station rev2: roofs and main building (review renders)

Rendered with `scripts/render_station_ottawa.py --spec specifications/stations/via-rail.ottawa-station-generic-rev2.json --samples 24 --out renders/ottawa-station-rev2`
(shots 11-16). All images were viewed after rendering.

Status: AWAITING VISUAL REVIEW (rev2 is not founder approved; the v1 exports and approval are unchanged).

## Sources
- Founder photo and aerial view, 2026-12-08: roof form; roof lengths and building footprint as ratios of the unscaled aerial view.
- Founder statement, 2026-12-09: one roof covers tracks 1 and 2; the islands have long separate roofs.
- Founder photos, 2026-12-09: inside the hall (circular ramp, elevator, trains seen through the glass) and the side platform
  under the building trusses (apron, steps, concrete piers, trusses with diagonals).
Nothing was measured. Every dimension is ESTIMATED.

## What the model now shows
- **Main building at the platform.** A glass hall fronts the side platform across a 6 m apron and 3 steps (4 risers
  counted in the photos, 175 mm each assumed). v1 put the building 40 m back from the platforms.
- **Trusses are the roof over tracks 1 and 2.** Deep steel trusses at 9 m spacing run across the tracks. They cantilever
  about 19 m from a row of concrete piers by the glass, over the apron, the side platform and tracks 1-2. They continue
  along the platform for 260 m, beyond the hall. One pier per three trusses, joined by a girder. The photos show
  diagonals, so the trusses have them, although the text source says Vierendeel. Unresolved.
- **Circular ramp inside the hall.** It starts at the hall floor and goes down to the underground walkway.
- **Plan (aerial view).** Behind the hall a main block (54 x 100 m) runs away from the tracks, with a wing on each side.
  Sizes are scaled from the aerial view at about 0.375 m/px, so they are +/- 20 % at best.
- **Island roofs.** Three separate 450 m roofs over the island platforms only.

## What I saw in the renders
- 11, 16: the truss roof covers the side platform and tracks 1-2 for 260 m. The hall and wings sit behind it, and the
  three island roofs run separately.
- 14 (from the apron, as in the founder's platform photos): piers by the glass, trusses with diagonals overhead, steps
  down from the side platform, train on track 1 under the truss roof.
- 15 (inside the hall): the circular ramp well, trusses overhead and platforms through the glass. No interior lighting is
  modelled, so this shot uses a review-only area light; the floor is over-exposed because of it.
- 12, 13: island roofs, unchanged from the previous review.

## Open
- The aerial view shows two long island roofs; the model keeps three islands (Wikipedia).
- Storeys, the interior, the real footprint, and what the wings are used for are unknown.
- No step-free route from the hall to the side platform is modelled. The photos may show one beside the steps; not added.
