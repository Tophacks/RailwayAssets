# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Phase 5.2: independent geometry checks on the connected network and on the engineered (transition-curve) alignment."""
import math

import pytest

from geometry import validate as V
from geometry.engineering import TransitionParams, estimate_cant, with_transitions


@pytest.fixture(scope="module")
def rn():
    from railnet import build as B
    return B.build()


def test_joints_are_continuous_in_position_and_heading(rn):
    rep = V.joint_audit(rn.net)
    assert rep["defects"] == []
    assert rep["max_gap_m"] < 0.05
    assert math.radians(rep["max_heading_deg"]) < V.TOL_HEADING_RAD
    assert rep["joints"] > 400 and rep["switches"] > 300


def test_brockville_link_has_no_heading_kink(rn):
    """The schematic axis leaves the Brockville station point on the reverse tangent of the existing alignment (was ~5 deg)."""
    assert rn.frame["heading_kink_removed_deg"] > 1.0          # recorded: the old kink was real
    rep = V.joint_audit(rn.net)
    assert "KGS.brockville" not in " ".join(rep["defects"])


def test_track_centre_spacing_is_exact(rn):
    rep = V.parallel_spacing_audit(rn)
    assert rep["defects"] == [] and rep["max_error_m"] < 1e-6 and rep["windows"] >= 30


def test_every_neighbouring_window_pair_is_traversable_both_ways(rn):
    rep = V.traversal_audit(rn)
    assert rep["unreachable"] == [] and rep["pairs"] >= 30


def test_radii_are_physically_reasonable(rn):
    rep = V.radius_audit(rn.net, min_radius_m=90.0)
    assert rep["edges_below_min_radius"] == []            # crossover diagonals ~96 m are No. 8 yard-lead class (documented)
    assert rep["min_radius_m"] > 90.0


def test_transition_retrofit_closes_sourced_alignment_defects(rn):
    al = rn.corridor.al
    eng, rep = with_transitions(al)
    assert rep["source_heading_kinks_over_1e5_rad"] > 1000      # the sourced NRWN fit is not tangent-continuous
    assert rep["max_curvature_step"] < 1e-9                      # continuous curvature
    assert rep["max_heading_kink_deg"] < 0.01
    assert rep["max_lateral_shift_m"] < 0.25                     # sourced centreline preserved to decimetres
    assert rep["end_drift_m"] < 0.05
    assert abs(rep["total_length_after_m"] - rep["total_length_before_m"]) < 1e-3
    assert al.elements[0].x0 == eng.elements[0].x0               # original not modified


def test_transition_length_follows_jerk_limit():
    from geometry.alignment import AlignmentBuilder
    b = AlignmentBuilder("t").straight(2000)
    b._k = 1 / 800.0                                             # force an abrupt curvature step (what the NRWN fit produces)
    al = b.arc(1500).force_straight(2000).build()
    p = TransitionParams(design_speed_ms=40.0, max_jerk_ms3=0.35)
    eng, rep = with_transitions(al, p)
    assert rep["bridges_inserted"] == 2 and rep["bridges_length_limited"] == 0
    cl = [e for e in eng.elements if e.kind == "clothoid"]
    assert len(cl) == 4 and all(abs(e.k1 - e.k0) / e.length * 40.0 ** 3 / 40.0 ** 2 <= 0.35 + 1e-6 for e in cl)


def test_estimated_cant_is_bounded_and_follows_curvature(rn):
    eng, _ = with_transitions(rn.corridor.al)
    c = estimate_cant(eng, speed_ms=100 / 3.6)
    assert max(abs(v) for v in c.cant_fn.v) <= 0.125 + 1e-9
    assert c.metadata["cant"]["status"] == "ESTIMATED"
    for e in c.elements[:400]:
        mid = c.cant(e.s0 + e.length / 2)
        assert mid * (e.k0 + e.k1) >= -1e-12                      # same sign as curvature
