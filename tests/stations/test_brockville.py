# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SID = "via-rail.brockville-station-generic"


def test_brockville_spec_labels_sources_honestly():
    s = json.loads((REPO / f"specifications/stations/{SID}.json").read_text())
    lay = s["layout"]
    assert lay["platform_counts"]["status"] == "sourced" and lay["platform_counts"]["value"] == {"side": 1}
    assert lay["platform_counts"]["sources"] == ["wikipedia-brockville-station"]
    assert lay["track_count"]["status"] == "estimated" and lay["track_count"]["value"] == 3   # founder, not a source
    assert lay["actual_platform_length"]["status"] == "blocked"
    src = json.loads((REPO / "references/sources.json").read_text())
    flat = {k for v in src.values() if isinstance(v, dict) for k in v}
    assert {"wikipedia-brockville-station", "founder-brockville-photos-2026-12-09"} <= flat


def test_brockville_asset_built_unapproved_and_not_placed_in_corridor():
    m = json.loads((REPO / f"assets/stations/{SID}/metadata.json").read_text())
    assert m["status"] == "AWAITING VISUAL REVIEW" and all(c["passed"] for c in m["dimension_checks"])
    assert not (REPO / f"assets/stations/{SID}/approval.json").exists()
    for lod in (0, 1, 2):
        assert (REPO / f"exports/glb/stations/{SID}.lod{lod}.glb").exists()
    routes = json.loads((REPO / "corridor/data/transitops/BRK.routes.json").read_text())
    assert not routes.get("station")                                 # BRK control point is a model boundary ~2 km away
