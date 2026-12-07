# Track and turnout references

Public railroad standard drawings are **linked, not committed** (copyright Union Pacific Railroad). Registered in
`references/sources.json`: `up-std-5008` (No. 8), `up-std-5015a` (No. 15), `up-std-5020a` (No. 20), and
`wikipedia-railroad-switch` (crossover terminology only).

Retrieved 2026-12-07 from `https://www.up.com/emp/engineering/mapcontent/standards/track%20standard%20drawings/<n>.pdf`
(n = 5008, 5015, 5020). The sheets are vector drawings whose text is partly garbled in extraction, so the tabulated
values were read from the rendered drawings and transcribed in `scripts/build_track_specs.py` (each value keeps its
printed string in `source_value`). Re-check against the sheets before relying on any digit.

No AREMA table was available (the AREMA manual is not openly published); these are one railroad's standards.
Canadian standards (CN, CP, Metrolinx GO Track Standards) were not found openly: see `docs/TRACK_AND_SIGNALLING.md`.
