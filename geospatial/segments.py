# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""The eight corridor segments, in route order from Ottawa to Sarnia, and where each one's geometry comes from.

``nrwn``      reconstructed from a committed NRWN Ontario v2.0 extract (real mapped centreline).
``fallback``  NOT geographic: straight chords between sourced station coordinates (railnet/data/lines.json). Present only so the route is
              continuous; labelled ``fallback-station-polyline`` everywhere. Becomes ``nrwn`` when the extract exists
              (``scripts/extract_nrwn_segment.py`` presets ``brockville-toronto`` and ``toronto-sarnia``; blocked: NRCan hosts unreachable).
"""
from __future__ import annotations

SEGMENTS = [
    {"id": "ottawa-smiths-falls", "name": "Ottawa - Fallowfield - Smiths Falls", "source": "nrwn",
     "extracts": ["references/corridor/nrwn_smiths_falls_ottawa.geojson"], "from": "Ottawa", "to": "Smiths Falls",
     "stations": ["Ottawa", "Fallowfield", "Smiths Falls"], "path_classes": ["Main", "Connecting", "Crossover", "Siding"],
     "reference_alignment": "corridor/data/smiths_falls_ottawa.alignment.json", "reference_reversed": True,
     "line": None},
    {"id": "smiths-falls-brockville", "name": "Smiths Falls - Brockville", "source": "nrwn",
     "extracts": ["references/corridor/nrwn_smiths_falls_brockville.geojson"], "from": "Smiths Falls", "to": "Brockville",
     "stations": ["Smiths Falls", "Brockville"], "path_classes": ["Main", "Connecting", "Crossover"],
     "reference_alignment": "corridor/data/smiths_falls_brockville.alignment.json", "reference_reversed": False,
     "line": None},
    {"id": "brockville-belleville", "name": "Brockville - Kingston - Belleville", "source": "fallback", "line": "brockville-toronto",
     "stations": ["Brockville", "Gananoque", "Kingston", "Napanee", "Belleville"], "preset": "brockville-toronto"},
    {"id": "belleville-union", "name": "Belleville - Oshawa - Toronto Union", "source": "fallback", "line": "brockville-toronto",
     "stations": ["Belleville", "Trenton Junction", "Cobourg", "Port Hope", "Oshawa", "Guildwood", "Toronto Union"], "preset": "brockville-toronto"},
    {"id": "union-georgetown", "name": "Toronto Union - Bramalea - Georgetown", "source": "fallback", "line": "toronto-sarnia",
     "stations": ["Toronto Union", "Malton", "Brampton", "Georgetown"], "preset": "toronto-sarnia",
     "missing": ["Bramalea: no coordinates in the gathered sources (not a VIA stop); not invented"]},
    {"id": "georgetown-kitchener", "name": "Georgetown - Guelph - Kitchener", "source": "fallback", "line": "toronto-sarnia",
     "stations": ["Georgetown", "Guelph", "Kitchener"], "preset": "toronto-sarnia"},
    {"id": "kitchener-london", "name": "Kitchener - Stratford - St. Marys - London", "source": "fallback", "line": "toronto-sarnia",
     "stations": ["Kitchener", "Stratford", "St. Marys", "London"], "preset": "toronto-sarnia"},
    {"id": "london-sarnia", "name": "London - Strathroy - Sarnia", "source": "fallback", "line": "toronto-sarnia",
     "stations": ["London", "Strathroy", "Wyoming", "Sarnia"], "preset": "toronto-sarnia"},
]

# independent length references (kilometres), from the VIA timetables recorded in railnet/data/lines.json and docs/RAILNET.md
REFERENCES = {
    "via-timetable-ottawa-union-km": 446.0,
    "via-timetable-union-sarnia-km": 290.0,
}
