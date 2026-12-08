# Simple people: review renders

Status: **AWAITING VISUAL REVIEW** (only the founder sets FOUNDER APPROVED).
Made with `scripts/render_passengers.py --samples 32 --scale 0.6` (Cycles CPU) from `generators/people/person.py`, the same
geometry as `exports/glb/people/*.glb`.

| File | Shows |
|---|---|
| 01_lineup / 02_lineup_back | 8 people, front and back: generic, suitcase, backpack, staff; heights 1.55–1.90 m; varied clothing and skin |
| 03_walk_phases | one walker with a suitcase at four phases of the walk cycle, side view |

## What I looked at (all three images were viewed)
- Figures read as people at station distances; heights and clothing vary; no faces, logos or text.
- Staff: plain hi-vis vest with two reflective bands over a navy top; the arms stay navy.
- Walk: legs and arms swing in opposition; the suitcase is pulled behind, tilted on its wheels.

## Known limits
- Very simple shapes (boxes, tapered cylinders, spheres); proportions ASSUMED; one body shape scaled for height.
- The suitcase handle does not quite meet the hand; the torso does not bob or twist when walking.
- The viewer draws people with its own instanced shapes of the same proportions (for hundreds at once), not these GLBs.
