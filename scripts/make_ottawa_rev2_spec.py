# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Derive the Ottawa rev2 (provisional 500 m platforms) spec from the approved v1 spec. v1 is never modified."""
import copy, json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
V1 = REPO / "specifications/stations/via-rail.ottawa-station-generic.json"
V2 = REPO / "specifications/stations/via-rail.ottawa-station-generic-rev2.json"

s = copy.deepcopy(json.loads(V1.read_text()))
s["id"] = "via-rail.ottawa-station-generic-rev2"
s["name"] = "Ottawa station (VIA Rail, Tremblay Road) - generic parametric model rev2, provisional 500 m platforms, unbranded"
s["supersedes_for_review"] = "via-rail.ottawa-station-generic (founder-approved v1 exports are preserved unchanged)"
s["prototype"]["sources"] = s["prototype"]["sources"] + ["founder-ottawa-platform-length-estimate"]
p = s["groups"]["platforms"]
p["modelled_length"] = {
    "value": 500.0, "unit": "m", "status": "estimated", "sources": ["founder-ottawa-platform-length-estimate"],
    "method": ("Founder-provided VISUAL estimate (~500 m) from aerial imagery (ottawaproject.wordpress.com, 2010-03-29). Not surveyed or verified; "
               "imagery predates later renovations; real platforms may differ in length from one another. All four platforms are modelled at the same "
               "provisional length. Replaces the v1 160 m modelling length, which only covered one six-unit consist."),
    "confidence": "low"}
p["standard_level_top_height"]["method"] = (
    "Placeholder for the elevated (standard-level) side platform at Track 1 nearest the main building, per founder description. Value derived from "
    "the sourced Venture floor height 1.296 m less an assumed 0.076 m. Convention assumed, not measured. It does NOT claim level boarding with any "
    "rolling stock: the step/gap is a computed output of the functional model, and the real height is BLOCKED (actual_heights).")
p["boarding_assumption"] = {
    "status": "estimated", "sources": ["founder-ottawa-platform-length-estimate", "via-ottawa-accessible-milestone-2019", "wikipedia-ottawa-station"],
    "notes": ("Founder statement (2026-12): the platform nearest the main building (Track 1 side platform) is level-boarding; the other three (island) platforms are not. "
              "VIA (2019) describes a heated boarding platform 'at level with the train door'; Wikipedia lists one standard-level side platform and three low-level island platforms. "
              "The exact deck height and the match with each rolling-stock type are NOT stated by any source (actual_heights BLOCKED); the modelled height is the placeholder above, "
              "so the model's step/gap output is not a verified level-boarding result.")}
s["limitations"] = [l for l in s["limitations"] if not l.startswith("Platform lengths")] + [
    "Platform length 500 m is a founder visual estimate (provisional, ESTIMATED, unverified); real lengths may differ per platform; canopies/walkway are not scaled to it.",
    "Platform lengths and heights (actual), building dimensions, storeys and ramp geometry remain BLOCKED."]
V2.write_text(json.dumps(s, indent=2) + "\n")
print(V2)
