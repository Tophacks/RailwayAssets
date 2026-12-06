# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Reproducible physics experiments A, B, D and H (mandate §43).

    .venv/bin/python experiments/run_experiments.py [A B D H]

Each experiment writes experiments/results/<id>.json (all numbers + exact inputs),
experiments/results/<id>.md (tables) and PNG plots. The results are outputs of the
RailwayAssets physics model with its documented (partly ESTIMATED) parameters; they are
NOT measurements and NOT calibrated against VIA Rail operations. See VALIDATION.md.
"""
from __future__ import annotations

import copy
import itertools
import json
import math
import platform
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO)]

import numpy as np  # noqa: E402

from railwayassets.geometry.alignment import Alignment  # noqa: E402
from railwayassets.physics import Consist, Environment, TrainL1, TrainL2  # noqa: E402
from railwayassets.physics.core.constants import DIESEL_DENSITY  # noqa: E402
from railwayassets.registry import load_consist  # noqa: E402

OUT = REPO / "experiments" / "results"
KMH = 1 / 3.6
PAX_MASS = 80.0          # kg per passenger incl. luggage (assumption, stated in results)
COACH_SEATS = 66         # assumption for the 'loaded' case (Venture economy coach seat count not verified)


def consist(n_coaches=4, n_locos=1, payload_per_coach=0.0, rail="dry"):
    vehicles = [{"spec": "via-rail.siemens-scv42", "label": f"SCV-42-{i + 1}"} for i in range(n_locos)]
    vehicles += [{"spec": "via-rail.siemens-venture-coach", "label": "coach", "count": n_coaches, "payload": payload_per_coach}]
    vehicles += [{"spec": "via-rail.siemens-venture-cab-car", "label": "cab-car", "reversed": True, "payload": payload_per_coach}]
    return Consist.from_dict({"name": f"{n_locos}L+{n_coaches}C+CC", "vehicles": vehicles})


def meta():
    return {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
            "model": "railwayassets.physics L1 (aggregated) unless stated", "disclaimer":
            "Model output with documented and ESTIMATED parameters; not validated against operational data."}


def run_until(tr, cond, t_max, dt_check=None):
    while tr.t < t_max:
        tr.step()
        if cond(tr):
            return True
    return False


# --------------------------------------------------------------------------- A
def experiment_a():
    track = Alignment.straight(200000.0)
    configs = [("1 loco + 3 coaches + cab car", 1, 3), ("1 loco + 4 coaches + cab car (standard set)", 1, 4),
               ("1 loco + 6 coaches + cab car", 1, 6), ("2 locos + 8 coaches + cab car (hypothetical)", 2, 8)]
    targets = [100 * KMH, 160 * KMH]
    rows, traces = [], {}
    for name, nl, nc in configs:
        c = consist(nc, nl)
        tr = TrainL1(c, track, Environment(), dt=0.1, integrator="rk4")
        tr.set_reverser(1); tr.set_throttle(1.0)
        res = {"config": name, "vehicles": c.n, "mass_t": c.mass / 1000, "length_m": c.length}
        amax, tt, vv = 0.0, [], []
        hit = {}
        while tr.t < 1800.0:
            tr.step()
            amax = max(amax, tr.acceleration)
            if int(round(tr.t / tr.dt)) % 10 == 0:
                tt.append(tr.t); vv.append(tr.velocity * 3.6)
            for vt in targets:
                if vt not in hit and tr.velocity >= vt:
                    e = tr.energy()
                    hit[vt] = dict(time_s=round(tr.t, 1), distance_m=round(tr.odometer, 0),
                                   fuel_L=round(e["fuel_mass"] / DIESEL_DENSITY * 1000, 2),
                                   wheel_energy_MJ=round(e["traction"] / 1e6, 1))
        for vt in targets:
            res[f"to_{round(vt / KMH)}_kmh"] = hit.get(vt, "not reached in 1800 s")
        res["max_acceleration_m_s2"] = round(amax, 3)
        res["speed_at_1800s_kmh"] = round(tr.velocity * 3.6, 1)
        res["residual_acceleration_at_1800s_m_s2"] = round(tr.acceleration, 5)
        rows.append(res); traces[name] = (tt, vv)
    note = ("Level tangent track, dry rail, tare mass with reference fuel, full throttle from rest, HEP load per spec. "
            "Traction cuts out at the locomotive's design maximum speed "
            "(propulsion.max_operating_speed = 201 km/h), so a train reaching that value is speed-capped, not in force "
            "balance; trains below it after 1800 s are near their balancing speed (see residual acceleration). Canadian "
            "line speeds are lower (160 km/h); speeds above that are shown only as model capability.")
    return dict(id="A", title="Passenger train acceleration", note=note, results=rows, meta=meta()), traces


# --------------------------------------------------------------------------- B
def experiment_b():
    rows = []
    loads = {"tare": 0.0, "full (66 pax x 80 kg per car)": COACH_SEATS * PAX_MASS}
    for v0k in (80, 130, 160):
        for lname, pl in loads.items():
            for g in (0.0, -0.01, 0.01):
                for rail in ("dry", "wet"):
                    for mode in ("service", "emergency"):
                        c = consist(4, 1, pl)
                        track = Alignment.straight(100000.0, gradient=g)
                        tr = TrainL1(c, track, Environment(rail_condition=rail), v0=v0k * KMH, dt=0.05, integrator="rk4")
                        if mode == "service":
                            tr.set_train_brake(1.0)
                        else:
                            tr.emergency_brake(True)
                        ok = run_until(tr, lambda t: t.stationary or t.velocity <= 0.0, 400.0)
                        rows.append(dict(v0_kmh=v0k, load=lname, gradient=g, rail=rail, mode=mode,
                                         stopped=ok, distance_m=round(tr.odometer, 1), time_s=round(tr.t, 1),
                                         mean_decel=round(v0k * KMH / tr.t, 3) if ok else None))
    note = ("Standard set (1+4+CC). Friction brakes only (dynamic brake not commanded). Gradient sign: negative = "
            "descending in the direction of travel. Brake-rate parameters are ESTIMATED (see spec); results show the "
            "model's sensitivities, not certified braking distances. Brake force is proportional to vehicle mass "
            "(load-compensated braking assumed), so load mainly changes the result through resistance and gradient terms. "
            "Wet rail does not limit braking at these deceleration demands under the adhesion model used (required "
            "adhesion ~0.13 vs available wet adhesion); low-adhesion conditions are explored in Experiment D.")
    return dict(id="B", title="Braking performance", note=note, results=rows, meta=meta())


# --------------------------------------------------------------------------- D
def experiment_d():
    rows = []
    for rail in ("dry", "wet", "snow", "leaves", "ice"):
        c = consist(4, 1)
        track = Alignment.straight(100000.0)
        tr = TrainL1(c, track, Environment(rail_condition=rail), dt=0.05, integrator="rk4")
        tr.set_reverser(1); tr.set_throttle(1.0)
        f_low, lim_low = 0.0, 0.0
        while tr.t < 30.0:
            tr.step()
            if tr.last.traction > f_low:
                f_low, lim_low = tr.last.traction, tr.last.adhesion_limit
        ok = run_until(tr, lambda t: t.velocity >= 100 * KMH, 1200.0)
        e = tr.energy()
        acc = dict(time_s=round(tr.t, 1), distance_m=round(tr.odometer), fuel_L=round(e["fuel_mass"] / DIESEL_DENSITY * 1000, 2)) if ok else "not reached"
        tr2 = TrainL1(consist(4, 1), track, Environment(rail_condition=rail), v0=100 * KMH, dt=0.05, integrator="rk4")
        tr2.emergency_brake(True)
        run_until(tr2, lambda t: t.stationary or t.velocity <= 0, 400.0)
        slid = tr2.last.wheel_slide
        rows.append(dict(rail=rail, max_traction_first_30s_kN=round(f_low / 1e3, 1), adhesion_limit_at_that_instant_kN=round(lim_low / 1e3, 1),
                         to_100_kmh=acc, emergency_stop_from_100_kmh_m=round(tr2.odometer, 1),
                         emergency_stop_time_s=round(tr2.t, 1)))
    note = ("Curtius-Kniffler adhesion scaled by literature-derived condition factors (wet 0.65, snow 0.5, leaves 0.3, "
            "ice 0.35); environment variability disabled (deterministic). Standard set, level track.")
    return dict(id="D", title="Environmental effects (rail condition)", note=note, results=rows, meta=meta())


# --------------------------------------------------------------------------- H
def _scenario_l1(dt, integrator, splitting="strang"):
    c = consist(4, 1)
    track = Alignment.straight(100000.0, gradient=0.004)
    tr = TrainL1(c, track, Environment(), dt=dt, integrator=integrator, splitting=splitting)
    ke0 = tr.kinetic_energy()
    tr.set_reverser(1); tr.set_throttle(1.0)
    t0 = time.perf_counter()
    tr.run(240.0)
    tr.set_throttle(0.0); tr.set_train_brake(0.7)
    tr.run(60.0)
    wall = time.perf_counter() - t0
    e = tr.energy()
    return dict(s=tr.position, v=tr.velocity, energy_err_rel=tr.energy_balance_error(ke0) / max(e["traction"], 1.0),
                wall_s=wall, steps=int(round(300 / dt)))


def _scenario_l2(dt):
    c = consist(4, 1)
    track = Alignment.straight(100000.0)
    tr = TrainL2(c, track, Environment(), dt=dt)
    ke0 = tr.kinetic_energy(); pe0 = tr.coupler_potential()
    tr.set_reverser(1); tr.set_throttle(1.0)
    t0 = time.perf_counter()
    fmax = 0.0
    n1 = int(round(60.0 / dt))
    for _ in range(n1):
        tr.step(); fmax = max(fmax, max(abs(f) for f in tr.coupler_forces()))
    tr.set_throttle(0.0); tr.emergency_brake(True)
    for _ in range(int(round(20.0 / dt))):
        tr.step(); fmax = max(fmax, max(abs(f) for f in tr.coupler_forces()))
    wall = time.perf_counter() - t0
    e = tr.energy()
    finite = all(math.isfinite(x) for x in [tr.position, tr.velocity, fmax])
    return dict(s=tr.position, v=tr.velocity, max_coupler_force_kN=fmax / 1e3, finite=finite,
                energy_err_rel=tr.energy_balance_error(ke0, pe0) / max(e["traction"], 1.0), wall_s=wall)


def experiment_h():
    rows = []
    ref = _scenario_l1(0.005, "rk4")
    for split, integ, dt in itertools.product(("lie", "strang"), ("euler", "heun", "rk4"), (1.0, 0.5, 0.2, 0.1, 0.05)):
        r = _scenario_l1(dt, integ, split)
        rows.append(dict(level=1, splitting=split, integrator=integ, dt=dt, position_error_m=abs(r["s"] - ref["s"]),
                         velocity_error_m_s=abs(r["v"] - ref["v"]), energy_closure_rel=r["energy_err_rel"],
                         wall_s=round(r["wall_s"], 3)))
    rows2 = []
    ref2 = _scenario_l2(0.0005)
    for dt in (0.02, 0.01, 0.005, 0.002, 0.001):
        try:
            r = _scenario_l2(dt)
        except Exception as exc:  # report instability instead of hiding it
            rows2.append(dict(level=2, integrator="semi_implicit_euler", dt=dt, error=repr(exc)))
            continue
        rows2.append(dict(level=2, integrator="semi_implicit_euler", dt=dt, finite=r["finite"],
                          position_error_m=abs(r["s"] - ref2["s"]), velocity_error_m_s=abs(r["v"] - ref2["v"]),
                          max_coupler_force_kN=round(r["max_coupler_force_kN"], 2),
                          max_coupler_force_ref_kN=round(ref2["max_coupler_force_kN"], 2),
                          energy_closure_rel=r["energy_err_rel"], wall_s=round(r["wall_s"], 2)))
    note = ("L1: standard set, +0.4 % grade, 240 s full throttle then 60 s at 70 % service brake; reference = RK4 with Strang "
            "splitting, dt = 0.005 s. 'lie' = actuators then mechanics each step (first order); 'strang' = actuators "
            "dt/2, mechanics dt, actuators dt/2 (the default since 0.1.0-dev). L2: 60 s full throttle then 20 s emergency, coupler forces; reference = dt 0.0005 s. "
            "Wall times are single-threaded CPython on this machine and indicative only.")
    return dict(id="H", title="Numerical convergence", note=note, results_l1=rows, results_l2=rows2,
                reference_l1=ref, reference_l2=ref2, meta=meta())


# --------------------------------------------------------------------------- output
def _md_table(rows):
    if not rows:
        return ""
    keys = list(rows[0].keys())
    def fmt(v):
        if isinstance(v, float):
            return f"{v:.4g}"
        if isinstance(v, dict):
            return ", ".join(f"{k}={fmt(x)}" for k, x in v.items())
        return str(v)
    out = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    for r in rows:
        out.append("| " + " | ".join(fmt(r.get(k, "")) for k in keys) + " |")
    return "\n".join(out)


def write(res, plots=None):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"experiment_{res['id']}.json").write_text(json.dumps(res, indent=2, default=float))
    md = [f"# Experiment {res['id']} — {res['title']}", "", f"_Generated by `experiments/run_experiments.py`._", "",
          res["note"], ""]
    for k in ("results", "results_l1", "results_l2"):
        if k in res:
            md += [f"## {k}", "", _md_table(res[k]), ""]
    md += ["", "> " + res["meta"]["disclaimer"]]
    (OUT / f"experiment_{res['id']}.md").write_text("\n".join(md))


def plot_a(traces):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=130)
    for name, (t, v) in traces.items():
        ax.plot(t, v, label=name, lw=1.6)
    ax.set_xlabel("time [s]"); ax.set_ylabel("speed [km/h]"); ax.set_xlim(0, 900); ax.grid(alpha=0.3)
    ax.set_title("Experiment A — full-throttle acceleration (model output)")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout(); fig.savefig(OUT / "experiment_A_speed_time.png"); plt.close(fig)


def plot_h(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=130)
    for integ in ("euler", "heun", "rk4"):
        r = [x for x in res["results_l1"] if x["integrator"] == integ]
        ax.loglog([x["dt"] for x in r], [max(x["position_error_m"], 1e-12) for x in r], "o-", label=integ)
    ax.set_xlabel("dt [s]"); ax.set_ylabel("position error after 300 s [m]"); ax.grid(alpha=0.3, which="both")
    ax.set_title("Experiment H — L1 time-step convergence"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(OUT / "experiment_H_convergence.png"); plt.close(fig)


def main(which):
    t0 = time.time()
    if "A" in which:
        res, traces = experiment_a(); write(res); plot_a(traces); print("A done", round(time.time() - t0, 1))
    if "B" in which:
        write(experiment_b()); print("B done", round(time.time() - t0, 1))
    if "D" in which:
        write(experiment_d()); print("D done", round(time.time() - t0, 1))
    if "H" in which:
        r = experiment_h(); write(r); plot_h(r); print("H done", round(time.time() - t0, 1))


if __name__ == "__main__":
    main(sys.argv[1:] or ["A", "B", "D", "H"])
