# Visual standards

## Acceptance process (per major asset)
1. Generate the review set with `scripts/render_charger.py` (or the asset's equivalent): front, side, rear and top
   orthographic; front and rear three-quarter; bogie, cab/nose and undercarriage close-ups; one environment render.
2. Render reference-matched viewpoints and build comparison sheets (`scripts/make_comparisons.py`).
3. Inspect the actual images. Record silhouette, proportion, material, continuity and component-placement
   findings in the asset's review notes.
4. Set status **AWAITING VISUAL REVIEW**. Only the founder sets **FOUNDER APPROVED**.
5. Fleet expansion based on an asset waits for its approval.

## Rendering setup (consistent across assets)
* Cycles CPU, OpenImageDenoise, AgX "Medium High Contrast", exposure −0.5.
* Studio set: physical sky (multiple scattering, sun elevation 38°) + sun lamp + large soft area fill,
  neutral grey floor, short track section.
* Environment set: same sky, 160 m ballasted track, grass ground, render-only weathering.
* Orthographic scales: side/top 23.4 m, front/rear 5.4 m.

## Geometry
* Real-world scale in metres; origin at top of rail, vehicle centre; +X to the No. 1 end (docs/COORDINATES.md).
* Verified dimensions are hard constraints (automated checks in `build_*.py`): length over couplers,
  body width, height, truck centres, wheel diameter, coupler height.
* Smooth carbodies come from analytic surfaces (no hand sculpting); hard edges via angle-based sharp
  edges, which export to glTF as split normals.
* Livery boundaries are exact planar region cuts (no textures needed); every face carries a material role.

## Materials
PBR metallic–roughness only (exports to glTF 2.0 core + clearcoat/transmission/emissive-strength extensions).
Roles map to finishes in `generators/materials/library.py`; liveries remap roles. Weathering is render-only.

## Credit
Every exported model carries `asset.copyright` naming Tophacks and the licence; asset metadata repeats the
licence, copyright and attribution text.

## Branding
No operator or manufacturer logos, wordmarks or registered graphics. Operator colour schemes are allowed
as "inspired" liveries; an unbranded generic livery must always exist.

## Performance budgets (guidance)
| LOD | use | triangle budget (locomotive) |
|---|---|---|
| 0 | close-up / renders | ≤ 250 k |
| 1 | 20–150 m | ≤ 60 k |
| 2 | > 150 m | ≤ 15 k |
SCV-42 v0.1: 134.8 k / 49.6 k / 13.2 k.
