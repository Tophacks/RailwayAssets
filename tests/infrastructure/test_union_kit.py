# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Kit elements added for raised boarding, curved roofs and terminal sheds (Blender)."""
import math

import numpy as np
import pytest

pytest.importorskip("bpy")

from generators.core.builder import PartBuilder  # noqa: E402
from generators.infrastructure import station_kit as kit  # noqa: E402
from generators.infrastructure import union_layout as ul  # noqa: E402
from generators.infrastructure.station_layout import PlatformSpec  # noqa: E402
from geometry.alignment import AlignmentBuilder  # noqa: E402


def verts(pb, role):
    i = pb.roles.index(role)
    return np.array([tuple(v.co) for f in pb.bm.faces if f.material_index == i for v in f.verts])


def straight(n=400.0, y0=0.0):
    return AlignmentBuilder("s", y0=y0).straight(n).build()


def test_arch_profile_chord_rise_and_thickness():
    p = np.array(kit.arch_profile(8.0, 2.0, 5.0, 0.1, 16))
    assert p[:, 0].min() == pytest.approx(-4.0, abs=1e-9) and p[:, 0].max() == pytest.approx(4.0, abs=1e-9)
    assert p[:, 1].max() == pytest.approx(7.0, abs=1e-9)             # crown = springing + rise
    assert p[:, 1].min() < 5.0 + 0.1                                    # inner edge near the springing
    with pytest.raises(ValueError):
        kit.arch_profile(8.0, 0.0, 5.0, 0.1)


def test_arched_roof_crown_and_lateral_extent_on_a_curve():
    al = AlignmentBuilder("c").arc(200.0, 300.0, left=True).build()
    pb = PartBuilder("t")
    kit.arched_roof(pb, al, 20, 120, 3.0, 4.0, 2.5, 0.4, 0.05, "roof_metal", ds=5.0)
    v = verts(pb, "roof_metal")
    assert v[:, 2].max() == pytest.approx(2.9, abs=1e-4)


def test_curved_shelter_crown_height():
    al = straight()
    plat = PlatformSpec("p", 1, 20, 100, 0.127, 1.632, 4.9, 0.61)
    pb = PartBuilder("t")
    kit.curved_shelter(pb, al, plat, 60.0, (3.0, 1.8, 2.5), rise=0.35)
    assert verts(pb, "roof_metal")[:, 2].max() == pytest.approx(0.127 + 2.5 + 0.35, abs=1e-4)


@pytest.mark.parametrize("side", [1, -1])
def test_raised_boarding_platform_height_edge_ramp(side):
    al = straight()
    plat = PlatformSpec("p", side, 20, 200, 0.127, 1.632, 4.9, 0.61)
    pb = PartBuilder("t")
    r = kit.raised_boarding_platform(pb, al, plat, 100, 120, 0.533, 1.988, depth=3.0, ramp_slope=1 / 12, detail=False)
    v = verts(pb, "platform_concrete")
    assert v[:, 2].max() == pytest.approx(0.533, abs=1e-4)
    lat = side * v[:, 1]
    assert lat[v[:, 2] > 0.5].min() == pytest.approx(1.988, abs=1e-4)       # pad edge offset
    assert r["ramp_length"] == pytest.approx((0.533 - 0.127) * 12)
    x = v[:, 0]
    assert x.min() == pytest.approx(100 - r["ramp_length"], abs=1e-4) and x.max() == pytest.approx(120 + r["ramp_length"], abs=1e-4)
    t = verts(pb, "tactile_yellow")
    assert t[:, 2].min() == pytest.approx(0.537, abs=1e-4)
    with pytest.raises(ValueError):
        kit.raised_boarding_platform(pb, al, plat, 100, 120, 0.1, 1.988)


def test_island_platform_faces_differ_and_meet_in_the_middle():
    isl = ul.make_island(3, 4, 7.8, 10.0, 200.0, "metrolinx_only", "mixed_use")
    y_n, y_s = 0.0, -isl.required_spacing
    an, as_ = straight(y0=y_n), straight(y0=y_s)
    pb = PartBuilder("t")
    span = kit.island_platform(pb, an, as_, isl, isl.required_spacing)
    assert span == pytest.approx(7.8)
    v = verts(pb, "platform_concrete")
    north = v[(v[:, 1] > y_s / 2 + 0.01)]
    south = v[(v[:, 1] < y_s / 2 - 0.01)]
    assert north[:, 2].max() == pytest.approx(0.254) and south[:, 2].max() == pytest.approx(0.127)
    assert (-north[:, 1]).min() == pytest.approx(1.632, abs=1e-4)
    with pytest.raises(ValueError):
        kit.island_platform(pb, an, as_, isl, 3.0)


def test_shed_bay_springing_and_crown():
    al = straight()
    pb = PartBuilder("t")
    kit.shed_bay(pb, al, 20, 100, 4.0, -8.0, 6.0, 2.0)
    assert verts(pb, "canopy_roof")[:, 2].max() == pytest.approx(8.0, abs=1e-4)
    c = verts(pb, "steel_dark")
    assert c[:, 2].max() == pytest.approx(6.1, abs=1e-4)


def test_union_schematic_has_unequal_faces():
    from generators.infrastructure import station_union as su
    spec, isl, y = su.layout()
    assert len({f.height for i in isl for f in (i.north_face, i.south_face)}) >= 3
    assert {i.width for i in isl} == {7.8, 9.4}
    assert [i.north_face.number for i in isl] == [4, 6, 8, 10]
    assert all(len(i.subdivisions) == 2 for i in isl)                   # double berthing everywhere
    ys = [y[t] for t in su.TRACKS]
    assert all(a > b for a, b in zip(ys, ys[1:]))
