# Ottawa station rev2: track-spanning roofs (review renders)

Rendered with `scripts/render_station_ottawa.py --spec specifications/stations/via-rail.ottawa-station-generic-rev2.json --shots 11_roofs_aerial,12_under_roof,13_roof_section --samples 24 --out renders/ottawa-station-rev2`. All three images were viewed after rendering.

Status: AWAITING VISUAL REVIEW (rev2 is not founder approved; v1 exports and approval are unchanged).

What changed (from the founder's photo and aerial view, 2026-12-08)
- The roofs now reach over the tracks: each platform roof runs out 1.7 m beyond the centre of every track the platform serves, so a standing train is under the roof (`12_under_roof`).
- The three island roofs overlap over the shared tracks, so they merge into one continuous roof over tracks 2 to 5. The building-side roof (track 1) stays separate (`11_roofs_aerial`, `13_roof_section`).
- Island roofs are 450 m long and the side roof is 260 m. These are ratios read from the unscaled aerial view, scaled by the founder's 500 m estimate. Nothing was measured; all values are ESTIMATED.
- Columns stand on the platform centrelines only. Steel cross-girders span the roof at each 12 m column line. The roof underside clears the Venture's height by at least 0.3 m (tested).

What I saw in the renders
- 11: the island roof is one wide slab; the side roof is shorter. The building sits well off the platforms. That is v1 geometry: in the aerial view the building meets the side platform. Not changed here.
- 12: train on track 3 under the roof, the roof continuing over the tracks on both sides. No lighting under the roof, so it renders dark.
- 13: from beyond the platform ends, one roof covers all three islands and their tracks; the side platform is uncovered at this end.

Open question
- The aerial view shows two long island roofs plus the building-side roof. The model keeps three islands (Wikipedia). It is unresolved whether one "island" is really just roof over track.
