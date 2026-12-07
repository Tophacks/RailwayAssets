# Expansion plan: Toronto Union – Sarnia (plan only; nothing built)

Order of work, reusing the existing importer, network builder and engine unchanged:
1. **Data**: NRWN extract along Union – Kitchener – Stratford – London – Sarnia (Open Government Licence – Canada). Extend `scripts/extract_corridor_nrwn.py` with a path list; run `corridor.georef.fit_alignment`. Verify what NRWN gives (centre-lines only; number of tracks, speeds, elevation are NOT provided). Compare with ORWN once obtainable.
2. **Stations**: Union already exists as schematic only (`gta.toronto-union`, no metadata). Platform lengths in all GTA specs are the placeholder 315 m (ASSUMED – see audit below). Intermediate stops (Bloor … Kitchener, Stratford, London, Sarnia) use the generic kit from counts only; real layouts BLOCKED until sourced plans exist.
3. **Network**: replace the hard-coded CP table in `corridor/network.py` with a table loaded from JSON so a new corridor is data, not code.
4. **Operations**: shared GO/VIA territory and freight are out of scope until timetable/ownership data is sourced; multi-operator conflicts need block signalling (currently one section per CP pair).
5. **Demo**: tile size and LOD already scale; the schematic needs a scrollable scale for >200 km.

## Dimension audit (stations)
- All 16 GTA station specs (Toronto Union and the 15 kit stations) carry `platform_length = 315 m` with status **assumed**: it is a placeholder, not a measurement. Do not use for platform-gap, dwell or train-length fit conclusions. Request: per-station platform lengths from public Metrolinx material (HANDOFFS).
- Toronto Union is a schematic; GO terminal dimensions are unverified.
- Ottawa rev2 is 500 m ESTIMATED (founder visual); Smiths Falls and Fallowfield 160 m ESTIMATED (no survey). The original Ottawa generic v1 export is preserved untouched.
