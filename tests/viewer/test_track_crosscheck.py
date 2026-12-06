# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Cross-check: viewer track port (viewer/js/track.js) vs railwayassets.geometry alignment + vehicle_pose."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from railwayassets.geometry import vehicle_pose  # noqa: E402


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_js_track_matches_python(tmp_path):
    from export_tracks import export, tracks
    tj = tmp_path / "tracks.json"
    tj.write_text(json.dumps(export()))
    py = tracks()
    q = []
    for key, (al, closed) in py.items():
        for s in np.linspace(0.0, al.length, 157):
            q.append(dict(track=key, s=float(s), tc=19.0))
        q.append(dict(track=key, s=al.length + 37.0, tc=0))           # wrap (closed) or tangent extension (open)
    qj = tmp_path / "q.json"
    qj.write_text(json.dumps(q))
    js = json.loads(subprocess.run(["node", str(REPO / "viewer/tools/run_track.mjs"), str(tj), str(qj)],
                                   check=True, capture_output=True, text=True).stdout)
    assert len(js) == len(q)
    for qq, r in zip(q, js):
        al, closed = py[qq["track"]]
        s = qq["s"] % al.length if closed and qq["s"] > al.length else qq["s"]
        p = al.at(s)
        assert r["point"]["x"] == pytest.approx(p.x, abs=1e-7) and r["point"]["y"] == pytest.approx(p.y, abs=1e-7)
        dh = (r["point"]["heading"] - p.heading + math.pi) % (2 * math.pi) - math.pi   # closed tracks wrap 2*pi
        assert dh == pytest.approx(0.0, abs=1e-10)
        assert r["point"]["curvature"] == pytest.approx(p.curvature, abs=1e-12)
        if qq["tc"] and 10.0 <= s <= al.length - 10.0:
            vp = vehicle_pose(al, s, qq["tc"], 1.0)
            assert r["pose"]["x"] == pytest.approx(vp.centre[0], abs=1e-7)
            assert r["pose"]["y"] == pytest.approx(vp.centre[1], abs=1e-7)
            assert r["pose"]["yaw"] == pytest.approx(vp.yaw, abs=1e-10)
            assert r["pose"]["bogieYaw"] == pytest.approx(list(vp.bogie_yaw_relative), abs=1e-10)


def test_ovals_close():
    from export_tracks import tracks
    for key, (al, closed) in tracks().items():
        if closed:
            e = al.at(al.length)
            assert math.hypot(e.x, e.y) < 1e-9 and math.cos(e.heading) == pytest.approx(1.0)
