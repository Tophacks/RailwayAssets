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
c = s["groups"]["canopy"]
PHOTOS = "founder-ottawa-photos-2026-12-08"
s["prototype"]["sources"] = s["prototype"]["sources"] + [PHOTOS]
c["canopy_exists_in_prototype"] = {
    "value": True, "status": "estimated", "sources": [PHOTOS],
    "notes": ("Founder-supplied platform photo and aerial view (2026-12-08) show long roofs over the platforms. Founder clarification "
              "(2026-12-09): one roof covers tracks 1 and 2 (the building-side roof); the island platforms have their own long, separate roofs. "
              "Form, length and structure below are read from those images and statements, not measured.")}
c["roof_form"] = {
    "value": "per_platform", "status": "estimated", "sources": [PHOTOS],
    "method": ("One roof per platform. A platform's roof reaches over the tracks listed in roof_covers_tracks (out to roof_overhang_beyond_track_centre "
               "past the furthest one); a platform with no listed tracks is roofed over its own width only. Roofs never merge. Columns on platform "
               "centrelines only; steel cross-girders span each roof at its column lines."),
    "confidence": "low"}
c["roof_covers_tracks"] = {
    "value": {"S1": [1, 2], "I1": [], "I2": [], "I3": []}, "status": "estimated", "sources": [PHOTOS],
    "method": ("Founder statement (2026-12-09): the one roof covers tracks 1 and 2; the rest are long separate roofs. Which island roofs, if any, "
               "overhang their tracks is not stated, so island roofs cover the platform only. The roof over track 2 is carried from the side "
               "platform as a cantilever; its real support is not known."),
    "confidence": "low"}
c["roof_overhang_beyond_track_centre"] = {
    "value": 1.7, "unit": "m", "status": "estimated", "sources": [PHOTOS, "siemens-via-venture-datasheet-2024"],
    "method": "Half the sourced Venture car width (3.201 m) plus ~0.1 m, so the car body is under the roof as in the founder's photo. Not measured.",
    "confidence": "low"}
c["canopy_length"] = {
    "value": 450.0, "unit": "m", "status": "estimated", "sources": [PHOTOS, "founder-ottawa-platform-length-estimate"],
    "method": ("Island roofs. In the founder-supplied aerial view the two long dark island roofs measure about 1100 and 1335 px; taking the longer as "
               "the founder's ~500 m platform estimate gives ~410-500 m. One value (450 m) is used for all islands. Image has no scale bar; "
               "not measured."),
    "confidence": "low"}
c["side_canopy_length"] = {
    "value": 260.0, "unit": "m", "status": "estimated", "sources": [PHOTOS, "founder-ottawa-platform-length-estimate"],
    "method": ("Building-side (side platform) roof: about 700 px in the same aerial view, including where it meets the main building, scaled as "
               "canopy_length. Not measured."),
    "confidence": "low"}
REWORD = {
    "Canopies, benches, lamps, stair/elevator cores are generic kit parts and are not claimed to exist at the real station.":
        "Benches, lamps and stair/elevator cores are generic kit parts and are not claimed to exist at the real station. The roofs follow the founder's images in form only.",
    "Photographs were listed but not used for scaling; no dimension was measured from any image.":
        "No dimension was measured from any image. Roof lengths are ratios read from an unscaled aerial view and scaled by the founder's 500 m estimate.",
}
s["limitations"] = [REWORD.get(l, l) for l in s["limitations"] if "canopies/walkway are not scaled" not in l] + [
    "Platform length 500 m is a founder visual estimate (provisional, ESTIMATED, unverified); real lengths may differ per platform.",
    "The building-side roof covers tracks 1 and 2; the islands have separate long roofs (founder photo, aerial and statement, 2026-12-08/09). Roof lengths are read from an unscaled aerial image, ESTIMATED. The walkway is not scaled to the platforms.",
    "The aerial view shows two long island roofs plus the building-side roof; the model keeps three islands (Wikipedia). Which reading is right is unresolved."]
V2.write_text(json.dumps(s, indent=2) + "\n")
print(V2)
