# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Curved-track platform alignment (integration defect D-P1): the optional best-fit placement of the straight station
GLBs must never be worse than the default placement, the default placement must stay unchanged (backward
compatibility), and the residual must be reported rather than hidden."""
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "corridor" / "data" / "transitops"


def doc(cp):
    return json.loads((DATA / f"{cp}.routes.json").read_text())


@pytest.mark.parametrize("cp", ["SF", "FF", "OTT"])
def test_best_fit_not_worse_and_default_kept(cp):
    st = doc(cp)["station"]
    bf = st["best_fit"]
    default_max = max(t["max_abs"] for t in st["fit"]["tracks"].values())
    assert bf["max_abs_misfit_before"] == pytest.approx(default_max, abs=1e-3)
    assert bf["max_abs_misfit"] <= bf["max_abs_misfit_before"] + 1e-9
    assert max(abs(v) for prof in bf["tracks"].values() for v in prof) == pytest.approx(bf["max_abs_misfit"], abs=1e-3)
    assert len(st["gltf_matrix"]) == 16 and len(bf["gltf_matrix"]) == 16
    assert "faces stay track-relative" in bf["status"]


def test_curved_stations_improve_and_residual_is_reported():
    sf, ott = doc("SF")["station"]["best_fit"], doc("OTT")["station"]["best_fit"]
    assert sf["max_abs_misfit"] < 0.6 * sf["max_abs_misfit_before"]
    assert ott["max_abs_misfit"] < 0.6 * ott["max_abs_misfit_before"]
    # Ottawa's track curves only at the west platform end: a rigid placement cannot remove it (OI-I2)
    assert ott["max_abs_misfit"] > 0.5


def test_best_fit_is_reproducible():
    import sys
    sys.path[:0] = [str(REPO), str(REPO / "src")]
    from corridor import network as N
    from corridor import transitops as T
    geom = json.loads((REPO / T.GEOMETRY_JSON).read_text())
    got = T.place(N.build(), "SF", geom)["station"]["best_fit"]
    assert got["max_abs_misfit"] == pytest.approx(doc("SF")["station"]["best_fit"]["max_abs_misfit"], abs=1e-4)
