# Ottawa station rev2: track-spanning roofs (review renders)

Rendered with `scripts/render_station_ottawa.py --spec specifications/stations/via-rail.ottawa-station-generic-rev2.json --shots 11_roofs_aerial,12_under_roof,13_roof_section --samples 24 --out renders/ottawa-station-rev2`. All three images were viewed after rendering.

Status: AWAITING VISUAL REVIEW (rev2 is not founder approved; v1 exports and approval are unchanged).

What changed (founder's photo and aerial view 2026-12-08, and founder correction 2026-12-09)
- One roof covers tracks 1 and 2: the building-side roof runs from the side platform out 1.7 m past the centre of track 2. It is carried from the side platform as a cantilever; its real support is not known.
- The three island platforms each have their own long, separate roof over the platform width only. The roofs do not join.
- Island roofs are 450 m long and the building-side roof is 260 m. These are ratios read from the unscaled aerial view, scaled by the founder's 500 m estimate. Nothing was measured; all values are ESTIMATED.
- Columns stand on platform centrelines only. Steel cross-girders span each roof at its 12 m column lines. The roof underside clears the Venture's height by at least 0.3 m (tested).
- Superseded: commit 6ecb6ef merged the island roofs into one roof over tracks 2-5. That was wrong per the founder and has been replaced.

What I saw in the renders
- 11 (aerial): the wide building-side roof covers the side platform and tracks 1-2; three narrower, longer island roofs run separately beside it. The building sits well off the platforms. That is v1 geometry: in the aerial view the building meets the side platform. Not changed here.
- 12 (on island I2): separate island roofs on both sides, open sky over the tracks between them; train on track 3 is not under a roof.
- 13 (from beyond the platform ends): three separate island roofs. The 260 m side roof is shorter, so it is out of frame at this end.

Open question
- The aerial view shows two long island roofs plus the building-side roof. The model keeps three islands (Wikipedia). It is unresolved whether one "island" is really just roof over track.
