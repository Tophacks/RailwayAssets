# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Station kit geometry (Blender): dimensions against the parameters passed in, on straight and curved alignments."""
import math

import numpy as np
import pytest

pytest.importorskip("bpy")
import bpy  # noqa: E402,F401

from generators.core.builder import PartBuilder  # noqa: E402
from generators.infrastructure import station_kit as kit  # noqa: E402
from generators.infrastructure.station_layout import PlatformSpec  # noqa: E402
from geometry.alignment import AlignmentBuilder  # noqa: E402

H, E, W, STRIP = 0.127, 1.632, 4.9, 0.610


def verts(pb, role):
    idx = pb.roles.index(role)
    return np.array([tuple(v.co) for f in pb.bm.faces if f.material_index == idx for v in f.verts])


def straight():
    return AlignmentBuilder("s").straight(200.0).build()


def left_arc(R):
    return AlignmentBuilder("c").arc(300.0, R, left=True).build()


def plat(side=1, s0=20.0, length=100.0):
    return PlatformSpec("p", side, s0, length, H, E, W, STRIP)


@pytest.mark.parametrize("side", [1, -1])
def test_platform_height_edge_offset_and_strip_on_straight(side):
    pb = PartBuilder("t")
    kit.platform(pb, straight(), plat(side), ds=10.0)
    body, tac = verts(pb, "platform_concrete"), verts(pb, "tactile_yellow")
    deck = body[np.isclose(body[:, 2], H)]
    assert np.allclose(np.abs(deck[:, 1]).min(), E) and np.allclose(np.abs(deck[:, 1]).max(), E + W)
    assert np.allclose(tac[:, 2], H + 0.004)
    assert np.abs(tac[:, 1]).max() - np.abs(tac[:, 1]).min() == pytest.approx(STRIP)
    assert deck[:, 0].min() == pytest.approx(20.0) and deck[:, 0].max() == pytest.approx(120.0)
    assert body[:, 2].min() == pytest.approx(kit.GROUND_Z)


@pytest.mark.parametrize("R", [150.0, 300.0])
def test_platform_on_a_curve_stays_concentric_with_the_track(R):
    """Left arc: platform on the left (inside) has its edge at R - 1.632 from the centre; the right platform at R + 1.632."""
    for side in (1, -1):
        pb = PartBuilder("t")
        kit.platform(pb, left_arc(R), plat(side, 10.0, 120.0), ds=5.0)
        deck = verts(pb, "platform_concrete")
        deck = deck[np.isclose(deck[:, 2], H)]
        r = np.hypot(deck[:, 0], deck[:, 1] - R)
        edge_r = R - side * E
        back_r = R - side * (E + W)
        assert r.min() == pytest.approx(min(edge_r, back_r), abs=1e-4)
        assert r.max() == pytest.approx(max(edge_r, back_r), abs=1e-4)
        tac = verts(pb, "tactile_yellow")
        rt = np.hypot(tac[:, 0], tac[:, 1] - R)
        assert abs(edge_r - rt).min() < 1e-4 and abs(edge_r - rt).max() == pytest.approx(STRIP, abs=1e-4)


def test_canopy_underside_height_and_column_clearance():
    pb = PartBuilder("t")
    kit.canopy(pb, straight(), plat(1), 30.0, 90.0, underside_atr=3.483)
    roof = verts(pb, "canopy_roof")
    assert roof[:, 2].min() == pytest.approx(H + 3.483)
    cols = verts(pb, "steel_dark")
    assert np.abs(cols[:, 1]).min() >= E + 2.44 - 0.12   # DS-04 minimum edge-to-structure clearance (column radius 0.11)


def test_shelter_stands_behind_the_clearance_line_and_has_glazing():
    pb = PartBuilder("t")
    kit.shelter(pb, straight(), plat(-1), 60.0, (3.0, 1.8, 2.5), back_clear=2.44)
    allv = np.vstack([verts(pb, r) for r in pb.roles])
    assert np.abs(allv[:, 1]).min() >= E + 2.44 - 0.2 and allv[:, 2].min() >= H - 1e-5
    assert allv[:, 2].max() == pytest.approx(H + 2.5 + 0.1, abs=0.01) and len(verts(pb, "glass")) > 0


def test_stair_flight_riser_count_and_drop():
    pb = PartBuilder("t")
    kit.stair_flight(pb, straight(), 50.0, 3.0, 0.127, n_steps=5, riser=0.15, tread=0.30, width=2.0, handrails=False)
    v = verts(pb, "platform_concrete")
    tops = sorted({round(float(z), 4) for z in v[:, 2] if z > kit.GROUND_Z + 0.01})
    assert len(tops) == 5 and tops[-1] == pytest.approx(0.127 - 0.15)
    assert np.diff(tops) == pytest.approx(0.15)
    assert v[:, 0].max() - v[:, 0].min() == pytest.approx(5 * 0.30)


def test_stair_flight_fit_to_ground_gives_equal_risers_ending_at_grade():
    pb = PartBuilder("t")
    r = kit.stair_flight(pb, straight(), 50.0, 3.0, 0.127, n_steps=6, riser=0.15, tread=0.30, width=2.0,
                         handrails=False, fit_to_ground=True)
    assert r == pytest.approx((0.127 - kit.GROUND_Z) / 6)
    tops = sorted({round(float(z), 4) for z in verts(pb, "platform_concrete")[:, 2] if z > kit.GROUND_Z + 0.01})
    assert len(tops) == 5 and tops[0] == pytest.approx(kit.GROUND_Z + r, abs=1e-4)
    assert np.diff(tops) == pytest.approx(r, abs=1e-4)


def test_ramp_slope_is_drop_over_length():
    pb = PartBuilder("t")
    slope = kit.ramp(pb, straight(), 50.0, 3.0, 0.127, length=10.54, width=1.8)
    assert slope == pytest.approx((0.127 - kit.GROUND_Z) / 10.54)
    v = verts(pb, "platform_concrete")
    assert v[:, 2].max() == pytest.approx(0.127) and v[:, 2].min() == pytest.approx(kit.GROUND_Z)


def test_tunnel_clear_height_and_footbridge_clearance():
    pb = PartBuilder("t")
    kit.tunnel(pb, straight(), 80.0, 5.0, -5.0, width=3.2, clear_height=2.7, floor_z=-3.2, wall=0.3)
    v = verts(pb, "tunnel_concrete")
    zs = sorted({round(float(z), 4) for z in v[:, 2]})
    assert zs[0] == pytest.approx(-3.5) and zs[-1] == pytest.approx(-3.2 + 2.7 + 0.3)
    assert v[:, 1].max() == pytest.approx(5.0) and v[:, 1].min() == pytest.approx(-5.0)
    pb2 = PartBuilder("f")
    kit.footbridge(pb2, straight(), 80.0, 6.0, -6.0, clearance=7.0)
    assert verts(pb2, "steel_dark")[:, 2].max() >= 7.0 + 1.1


def test_elevator_and_entrance_building_dimensions():
    pb = PartBuilder("t")
    kit.elevator_tower(pb, straight(), 60.0, 4.5, H, size=(2.2, 2.4), height=3.4)
    g = verts(pb, "glass")
    assert g[:, 2].max() - g[:, 2].min() == pytest.approx(3.4)
    pb2 = PartBuilder("b")
    kit.entrance_building(pb2, straight(), 40.0, 4.5, H, size=(3.2, 3.2, 3.6))
    allv = np.vstack([verts(pb2, r) for r in pb2.roles])
    assert allv[:, 2].max() - H == pytest.approx(3.6 - 3.6 * 0.62 + 3.6 * 0.62, abs=0.01)


@pytest.mark.parametrize("R", [150.0])
def test_fence_posts_follow_a_curve(R):
    pb = PartBuilder("t")
    d = 6.0
    kit.fence(pb, left_arc(R), 10.0, 100.0, d, height=1.1, post_spacing=3.0)
    v = verts(pb, "paint_white")
    posts = v[(v[:, 2] > 1.0) & (v[:, 2] <= 1.1 + 1e-6)]
    r = np.hypot(posts[:, 0], posts[:, 1] - R)
    assert r.min() == pytest.approx(R - d - 0.03 * 1.0, abs=0.05) and r.max() <= R - d + 0.05


def test_light_pole_blank_sign_and_parking_edge():
    pb = PartBuilder("t")
    kit.light_pole(pb, straight(), 30.0, 5.0, H, 7.0, 1.0, toward=-1)
    assert verts(pb, "pole_black")[:, 2].max() == pytest.approx(H + 7.0, abs=0.12)
    kit.blank_sign(pb, straight(), 40.0, 3.0, H, colour="dark_blue")
    kit.blank_sign(pb, straight(), 45.0, 3.0, H, colour="neutral")
    assert len(verts(pb, "sign_blank_dark_blue")) and len(verts(pb, "sign_blank_neutral"))
    assert set(pb.roles) <= {"pole_black", "lamp_white_off", "sign_blank_dark_blue", "sign_blank_neutral"}   # no logo/text roles
    pk = PartBuilder("p")
    kit.parking_edge(pk, straight(), 10.0, 60.0, 8.0, depth=18.0, side=1)
    a = verts(pk, "asphalt")
    assert a[:, 1].min() == pytest.approx(8.0) and a[:, 1].max() == pytest.approx(26.0)
