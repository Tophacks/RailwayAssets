# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Export resolved per-vehicle physics parameters for the browser physics lab (viewer/data/*.json).

The browser model (viewer/js/physics_l1.js) is a port of railwayassets.physics TrainL1 restricted
to a gradient (constant or a chainage profile), optional horizontal curvature (curve resistance), speed limits and
per-vehicle payload (optional keys payload / davis_a_per_kg), and no wind. It consumes exactly these numbers, so the
JS and Python models can be cross-checked (tests/viewer/test_js_crosscheck.py).
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src")]

from railwayassets.physics import Environment, TrainL1  # noqa: E402
from railwayassets.geometry.alignment import Alignment  # noqa: E402
from railwayassets.registry import load_consist  # noqa: E402
from railwayassets.physics.adhesion.models import RAIL_CONDITIONS  # noqa: E402


def export(consist_id: str) -> dict:
    c = load_consist(consist_id)
    tr = TrainL1(c, Alignment.straight(1000.0), Environment())
    units = []
    for i, u in tr.units:
        p = u.params
        units.append(dict(index=i, rated_power=p.rated_power, te_max=p.te_max, eta_trans=p.eta_trans,
                          aux_power=p.aux_power, hep_demand=p.hep_demand, tau_engine=p.tau_engine, bsfc=p.bsfc,
                          idle_fuel_rate=p.idle_fuel_rate, db_force_max=p.db_force_max, db_power_max=p.db_power_max,
                          db_fade_speed=p.db_fade_speed, max_speed=p.max_speed, driven_N=tr._driven_N[i]))
    return {
        "schema": "railwayassets.lab-consist/0.1.0",
        "consist_id": consist_id,
        "name": c.name,
        "generated_by": "scripts/export_lab_data.py",
        "vehicles": [dict(label=v.label, spec=v.spec.id, reversed=bool(v.reversed), mass=float(m), meq=float(me), length=float(L), centre=float(x),
                          davis_a=d.a, davis_b=d.b, c_lead=d.c_lead, c_trailing=d.c_trailing, braked_N=float(bn),
                          emergency_force=b.emergency_force, tau_apply=b.tau_apply, tau_release=b.tau_release,
                          holding_force=b.holding_force, brake_distance=float(dist),
                          payload=float(v.payload), davis_a_per_kg=float(v.spec.get("resistance.davis_a_per_kg")))
                     for v, m, me, L, x, d, bn, b, dist in zip(c.vehicles, tr._mass, tr._meq, tr._len, tr._centre, tr._davis,
                                                                tr._braked_N, tr.brakes.vehicles, tr.brakes.distances)],
        "units": units,
        "brake_system": dict(propagation_speed=tr.brakes.propagation_speed, initial_delay=tr.brakes.initial_delay,
                             service_ratio=tr._service_ratio),
        "adhesion": dict(utilisation=tr.adhesion_utilisation, conditions={k: v[0] for k, v in RAIL_CONDITIONS.items()}),
        "length": c.length, "mass": c.mass,
    }


if __name__ == "__main__":
    ids = sys.argv[1:] or ["via-rail.venture-standard-6"]
    for cid in ids:
        out = REPO / "viewer" / "data" / f"{cid}.json"
        out.write_text(json.dumps(export(cid), indent=1))
        print("wrote", out.relative_to(REPO))
