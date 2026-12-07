# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
import math
import numpy as np
import pytest
from corridor import georef as g


def _arc_polyline(R=1000.0, ang=0.6, straight=1500.0):
    pts = [(x, 0.0) for x in np.arange(0, straight, 5.0)]
    for a in np.arange(0, ang, 5.0 / R):
        pts.append((straight + R * math.sin(a), R * (1 - math.cos(a))))
    x, y = pts[-1]; h = ang
    for d in np.arange(5.0, 1500.0, 5.0):
        pts.append((x + d * math.cos(h), y + d * math.sin(h)))
    return np.array(pts)


def test_plane_roundtrip_and_scale():
    pl = g.LocalPlane(-75.9, 45.1)
    x, y = pl.fwd(-75.9, 45.2)
    assert abs(y - 11120) < 30                      # ~111.2 km per degree latitude
    lon, lat = pl.inv(*pl.fwd(-75.7, 45.3))
    assert abs(lon + 75.7) < 1e-9 and abs(lat - 45.3) < 1e-9


def test_fit_recovers_curve_and_length():
    poly = _arc_polyline()
    al, rep = g.fit_alignment(poly, knot=40, window=100)
    assert abs(al.length - rep["source_polyline_length_m"]) < 6
    assert rep["max_dev_m"] < 2.0 and rep["end_gap_m"] < 5.0
    assert 700 < rep["min_radius_m"] < 1400         # true R = 1000, smoothing widens/softens
    assert "ESTIMATED" in rep["method"] and "flat" in rep["elevation"]


def test_graph_shortest_and_filter():
    pl = g.LocalPlane(-76.0, 45.0)
    def seg(a, b, cls): return g.Segment([a, b], {"cls": cls})
    segs = [seg((-76.0, 45.0), (-75.99, 45.0), "Main"), seg((-75.99, 45.0), (-75.98, 45.0), "Main"),
            seg((-76.0, 45.0), (-75.98, 45.0), "Spur")]
    gr = g.SegmentGraph(segs, pl)
    a, _ = gr.nearest_node(-76.0, 45.0); b, d = gr.nearest_node(-75.98, 45.0)
    L1, p1 = gr.shortest(a, b)
    L2, p2 = gr.shortest(a, b, allow=lambda p: p["cls"] == "Main")
    assert len(p1) == 1 and len(p2) == 2 and abs(L1 - L2) < 1
    with pytest.raises(ValueError):
        gr.shortest(a, b, allow=lambda p: p["cls"] == "Nope")


def test_real_z_is_only_used_when_declared():
    poly = _arc_polyline()
    z = np.linspace(80, 100, 50)
    al0, r0 = g.fit_alignment(poly, z=z, z_is_real=False)
    al1, r1 = g.fit_alignment(poly, z=z, z_is_real=True)
    assert al0.elevation(al0.length) == 0 and al1.elevation(al1.length) > 5
