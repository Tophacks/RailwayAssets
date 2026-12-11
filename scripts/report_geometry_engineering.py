# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Geometry engineering report (phase 5.2): audit of the sourced alignment and the transition-curve retrofit.
Writes experiments/results/geometry_engineering.{json,md}."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from geometry import validate as V  # noqa: E402
from geometry.engineering import estimate_cant, with_transitions  # noqa: E402
from railnet import build as B  # noqa: E402
from railnet import yards as Y  # noqa: E402


def main() -> None:
    rn = B.build()
    Y.attach_yards(rn)
    j = V.joint_audit(rn.net)
    rad = V.radius_audit(rn.net, min_radius_m=90.0)
    eng, rep = with_transitions(rn.corridor.al)
    cant = estimate_cant(eng, speed_ms=100 / 3.6)
    out = dict(network=dict(edges=len(rn.net.edges), switches=len(rn.net.switches), joint_audit={k: v for k, v in j.items() if k != "defects"},
                            joint_defects=j["defects"], radius=rad, spacing=V.parallel_spacing_audit(rn), traversal=V.traversal_audit(rn)),
               corridor_alignment_retrofit=rep,
               estimated_cant=dict(max_m=max(abs(v) for v in cant.cant_fn.v), params=cant.metadata["cant"]))
    (REPO / "experiments/results/geometry_engineering.json").write_text(json.dumps(out, indent=1) + "\n")
    md = ["# Geometry engineering audit (phase 5.2)", "",
          "Independent checks (`geometry/validate.py`) on the built connected network including the two attached yards, and the transition-curve",
          "retrofit (`geometry/engineering.py`) of the sourced NRWN-fitted Ottawa - Brockville alignment. Mathematical checks only; nothing here is a survey.", "",
          "## Network", "",
          f"* {len(rn.net.edges)} edges, {len(rn.net.switches)} switches; {j['joints']} ordinary joints, {j['open_ends']} open ends.",
          f"* Joint defects (gap > 5 cm or heading kink > 0.05 deg): **{len(j['defects'])}**; max joint gap {j['max_gap_m']:.4f} m; max heading kink {j['max_heading_deg']:.2e} deg.",
          f"* Curvature steps over 1e-4 /m at edge joints: {j['curvature_steps_over_1e4']} (edge boundaries of the sourced fit and of the yard S-curves; these are not heading defects).",
          f"* Minimum radius {rad['min_radius_m']:.1f} m ({rad['min_radius_edge']}); edges below 90 m: {len(rad['edges_below_min_radius'])}.",
          f"* Track-centre spacing: max error {out['network']['spacing']['max_error_m']:.1e} m over {out['network']['spacing']['windows']} windows.",
          f"* Neighbouring windows traversable both ways: {out['network']['traversal']['pairs'] - len(out['network']['traversal']['unreachable'])}/{out['network']['traversal']['pairs']}.",
          "", "## Sourced alignment (Ottawa - Brockville, NRWN fit) and the engineered alignment", "",
          f"* The sourced alignment has {rep['source_curvature_steps']} curvature steps (0 -> 1/R at every tangent point) and {rep['source_heading_kinks_over_1e5_rad']} joints with a heading kink",
          f"  (max {rep['source_max_heading_kink_deg']} deg) because each fitted element carries its own start pose.",
          f"* Retrofit: {rep['bridges_inserted']} clothoid pairs ({rep['bridges_length_limited']} shortened because the neighbouring element was short); remaining curvature step {rep['max_curvature_step']:.1e}; heading kink {rep['max_heading_kink_deg']} deg;",
          f"  max joint gap {rep['max_joint_gap_m']} m (source {rep['source_max_joint_gap_m']} m); **max lateral shift from the sourced centreline {rep['max_lateral_shift_m']} m**; end drift {rep['end_drift_m']} m; length unchanged.",
          f"* Design parameters (ESTIMATED): speed {rep['params']['design_speed_ms'] * 3.6:.0f} km/h, lateral jerk {rep['params']['max_jerk_ms3']} m/s^3, minimum bridge {rep['params']['min_length_m']} m.",
          f"* Estimated cant (equilibrium relation at 100 km/h, 75 mm unbalance, cap 125 mm; ESTIMATED): max {out['estimated_cant']['max_m'] * 1000:.0f} mm. Gradients remain BLOCKED (no elevation data).",
          "", "The export keeps the sourced geometry; the engineered alignment is derived on request (`geometry.engineering.with_transitions`)."]
    (REPO / "experiments/results/geometry_engineering.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
