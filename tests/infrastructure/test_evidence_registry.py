# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""The station evidence registry is complete, never claims as-built measurements, and is current."""
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIELDS = {"station", "parameter", "value", "unit", "evidence_class", "class_name", "status", "source_ids", "source_documents",
          "issuing_organization", "publication_year", "document_revision", "page_or_section", "applicable_corridor", "method",
          "known_limitations"}


def _gen():
    spec = importlib.util.spec_from_file_location("bse", REPO / "scripts" / "build_station_evidence.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_registry_is_current_and_complete():
    reg = json.loads((REPO / "specifications" / "stations" / "evidence_registry.json").read_text())
    assert reg == json.loads(json.dumps(_gen().build())), "run scripts/build_station_evidence.py"
    assert len(reg["entries"]) >= 55
    for e in reg["entries"]:
        assert FIELDS <= set(e)
        assert 1 <= e["evidence_class"] <= 7


def test_no_as_built_measurements_and_no_overclaiming():
    reg = json.loads((REPO / "specifications" / "stations" / "evidence_registry.json").read_text())
    assert all(e["evidence_class"] != 1 for e in reg["entries"])
    for e in reg["entries"]:
        if e["status"] in ("assumed", "estimated") or e["evidence_class"] >= 6:
            assert e["evidence_class"] >= 4
        if e["evidence_class"] == 2:
            assert all(s.startswith("metrolinx-") or s in ("founder-verification-2026-12-07", "founder-directive-2026-12-07") for s in e["source_ids"]) and e["source_ids"]
    by = {(e["station"], e["parameter"]): e for e in reg["entries"]}
    assert by[("baselines", "platform_categories.metrolinx_only.height_atr")]["evidence_class"] == 2   # founder-verified 2026-12-07
    assert by[("gta.brampton", "layout.tracks.centre_spacing")]["evidence_class"] == 6
