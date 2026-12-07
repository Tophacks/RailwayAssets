# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""TransitOps item 4: the standard track segment GLB agrees with the published cross-section spec."""
import json
import struct
from pathlib import Path

import numpy as np
import pytest

from railwayassets.glb import content_digest, read_glb_bytes

REPO = Path(__file__).resolve().parents[2]
SPEC = json.loads((REPO / "specifications/track/standard_track_section.json").read_text())
META = json.loads((REPO / "assets/infrastructure/track.standard-ballasted/metadata.json").read_text())


def positions():
    g, bin_ = read_glb_bytes((REPO / META["glb"]["file"]).read_bytes())
    nd = next(n for n in g["nodes"] if n.get("name") == "track_standard")
    assert "rotation" not in nd and "scale" not in nd
    t = np.array(nd.get("translation", [0, 0, 0]))
    out = []
    for p in g["meshes"][nd["mesh"]]["primitives"]:
        a = g["accessors"][p["attributes"]["POSITION"]]
        bv = g["bufferViews"][a["bufferView"]]
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        v = np.frombuffer(bin_[o:o + 12 * a["count"]], np.float32).reshape(-1, 3) + t
        out.append(v)
    v = np.concatenate(out)
    return np.c_[v[:, 0], -v[:, 2], v[:, 1]]                  # glTF -> Blender (x, y, z)


def test_digest_and_node():
    assert content_digest((REPO / META["glb"]["file"]).read_bytes()) == META["glb"]["content_digest"]
    assert META["node"] == "track_standard"


def test_segment_matches_section_spec():
    P = positions()
    L = SPEC["tile"]["value"]["length"]
    assert L == pytest.approx(SPEC["tile"]["value"]["ties"] * SPEC["tie"]["value"]["spacing"])
    assert P[:, 0].min() == pytest.approx(0.0, abs=1e-5) and P[:, 0].max() == pytest.approx(L, abs=1e-4)
    assert P[:, 2].max() == pytest.approx(0.0, abs=1e-5)                       # top of rail z = 0
    assert P[:, 2].min() == pytest.approx(SPEC["ground_z"]["value"], abs=1e-5)
    assert np.abs(P[:, 1]).max() == pytest.approx(2.9, abs=1e-5)                # ballast toe
    top = P[np.abs(P[:, 2]) < 1e-6]                                             # rail-head top edges
    yc = SPEC["rail_centre_offset"]["value"]
    for side in (1, -1):
        ys = top[np.sign(top[:, 1]) == side][:, 1]
        assert 0.5 * (ys.min() + ys.max()) == pytest.approx(side * yc, abs=1e-5)
    # running edges: gauge between the inner head faces (widest head point 0.0349 from the rail centre)
    assert 2 * (yc - 0.0349) == pytest.approx(SPEC["gauge"]["value"], abs=1e-9)
    tie = SPEC["tie"]["value"]
    ties = P[(P[:, 2] > tie["bottom_z"] - 1e-4) & (P[:, 2] < tie["top_z"] + 1e-4) & (np.abs(P[:, 1]) > 1.2) & (np.abs(P[:, 1]) <= tie["length"] / 2 + 1e-4)]
    assert np.abs(ties[:, 1]).max() == pytest.approx(tie["length"] / 2, abs=1e-4)
    xs = np.unique(np.round(ties[:, 0], 3))
    centres = np.arange(SPEC["tile"]["value"]["ties"]) * tie["spacing"] + tie["first_tie_centre_x"]
    assert all(np.any(np.abs(xs - (c - tie["width"] / 2)) < 0.03) for c in centres)   # a tie's near face (bevelled) at every pitch
