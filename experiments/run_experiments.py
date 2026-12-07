# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Reproducible physics experiments A, B, D, E, G and H (mandate §43), plus the model experiments M1-M3.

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

from railwayassets.geometry.alignment import Alignment, AlignmentBuilder  # noqa: E402
from railwayassets.geometry.kinematics import vehicle_pose  # noqa: E402
from railwayassets.physics.lateral import curving as cv  # noqa: E402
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


# --------------------------------------------------------------------------- E
SCENARIO_DEFICIENCIES_MM = (50, 75, 100, 150)      # scenario sweep values, NOT limits (no source; BLOCKED for any operator)


def curve_alignment(radius, cant, trans=120.0, straight=800.0, limits=None, name="curve"):
    """Straight - clothoid - arc (to a 180 deg turn) - clothoid - straight, with linear cant ramps along the transitions."""
    arc = math.pi * radius - trans
    b = AlignmentBuilder(name).straight(straight).clothoid(trans, to_radius=radius).arc(arc).clothoid(trans, to_radius=math.inf).straight(straight)
    s1, s2, s3, s4 = straight, straight + trans, straight + trans + arc, straight + 2 * trans + arc
    b.cant(s1, 0.0).cant(s2, cant).cant(s3, cant).cant(s4, 0.0)
    for s_, v_ in (limits or []):
        b.speed_limit(s_, v_)
    return b.build()


def _lap_controller(al, decel=0.4, vcap=120 * KMH, look=1500.0):
    """Speed-profile follower: target speed = min over the look-ahead of sqrt(limit^2 + 2 b d) (b = scenario braking rate)."""
    xs = np.arange(0.0, look, 10.0)

    def ctrl(tr):
        s = tr.position
        vt = min(min(al.speed_limit(s + d), vcap) ** 2 + 2.0 * decel * d for d in xs) ** 0.5
        tr.set_reverser(1)
        err = vt - tr.velocity
        tr.set_throttle(max(0.0, min(1.0, err / 3.0)))
        tr.set_train_brake(max(0.0, min(0.6, (-err - 0.5) / 4.0)))
    return ctrl


def _run_curve(al, curve_model="rockl", curve_scale=1.0, dt=0.1):
    c = consist(4, 1)
    tr = TrainL1(c, al, Environment(), s0=0.0, dt=dt, integrator="rk4", curve_model=curve_model, curve_scale=curve_scale)
    ctrl = _lap_controller(al)
    vmax_curve = 0.0
    a_lat_max = 0.0
    end = al.length - 1.0
    while tr.position < end and tr.t < 3000.0:
        ctrl(tr)
        tr.step()
        p = al.at(tr.position)
        if abs(p.curvature) > 0:
            vmax_curve = max(vmax_curve, tr.velocity)
            a_lat_max = max(a_lat_max, abs(cv.passenger_lateral_acceleration(tr.velocity, 1.0 / abs(p.curvature), p.cant)))
    e = tr.energy()
    return dict(time_s=round(tr.t, 1), fuel_L=round(e["fuel_mass"] / DIESEL_DENSITY * 1000, 2),
                curve_resistance_energy_MJ=round(e["curve_resistance"] / 1e6, 2), wheel_energy_MJ=round(e["traction"] / 1e6, 1),
                max_speed_in_curve_kmh=round(vmax_curve * 3.6, 1), max_lateral_acc_m_s2=round(a_lat_max, 3))


def experiment_e():
    c = consist(4, 1)
    m_set = c.mass
    # E1: curve resistance of the standard set vs radius, models and uncertainty envelope
    e1 = []
    for R in (76.0, 190.0, 300.0, 600.0, 1000.0, 2000.0):
        env = cv.curve_resistance_envelope(m_set, R)
        e1.append(dict(radius_m=R, rockl_kN=env["rockl"] / 1e3, arema_kN=env["arema"] / 1e3,
                       envelope_low_kN=env["low"] / 1e3, envelope_high_kN=env["high"] / 1e3,
                       rockl_N_per_kN=1000 * env["rockl"] / (m_set * 9.80665),
                       pct_of_locomotive_te_max=100 * env["rockl"] / 290e3))
    # E2: speed limits from cant (scenario cant deficiency values)
    e2 = []
    for R in (190.0, 600.0, 1000.0, 2000.0):
        for cant in (0.05, 0.10, 0.15):
            row = dict(radius_m=R, cant_mm=int(cant * 1000), balance_speed_kmh=round(cv.balance_speed_exact(R, cant) * 3.6, 1))
            for d in SCENARIO_DEFICIENCIES_MM:
                v = cv.speed_for_deficiency(R, cant, d / 1000)
                row[f"v_at_def_{d}mm_kmh"] = round(v * 3.6, 1)
            v100 = cv.speed_for_deficiency(R, cant, 0.1)
            row["lateral_acc_at_def_100mm_m_s2"] = round(cv.passenger_lateral_acceleration(v100, R, cant), 3)
            e2.append(row)
    # E3: articulation through vehicle_pose
    e3 = []
    for vname, spec_id in (("SCV-42", "via-rail.siemens-scv42"), ("Venture coach / cab car", "via-rail.siemens-venture-coach")):
        from railwayassets.registry import load_vehicle_spec
        sp = load_vehicle_spec(spec_id)
        tc = sp.get("geometry.truck_centres")
        for R in (76.0, 190.0, 600.0):
            if sp.has("geometry.minimum_curve_radius") and R < sp.get("geometry.minimum_curve_radius"):
                continue
            al = AlignmentBuilder("a").straight(50).clothoid(60, to_radius=R).arc(1500).build()
            s = 50 + 60 + 400.0
            pose = vehicle_pose(al, s, tc, 0.5)
            e3.append(dict(vehicle=vname, truck_centres_m=tc, radius_m=R,
                           bogie_yaw_deg=round(math.degrees(abs(pose.bogie_yaw_relative[0])), 4),
                           bogie_yaw_closed_form_deg=round(math.degrees(cv.bogie_yaw_on_arc(R, tc)), 4),
                           mid_chord_offset_mm=round(cv.mid_chord_offset(R, tc) * 1000, 1)))
    # E4: a run through a 600 m curve with cant-derived speed limits (deficiency 100 mm = scenario value)
    base = curve_alignment(600.0, 0.10)
    lim = cv.cant_speed_limits(base, 0.10, v_cap=120 * KMH, step=5.0)
    al = curve_alignment(600.0, 0.10, limits=lim)
    e4 = []
    for label, kw in (("no curve resistance", dict(curve_model="none")), ("Rockl (default)", dict()),
                      ("AREMA", dict(curve_model="arema")), ("Rockl x0.5 (low bound)", dict(curve_scale=0.5)),
                      ("Rockl x1.5 (high bound)", dict(curve_scale=1.5))):
        r = _run_curve(al, **kw)
        e4.append(dict(case=label, **r))
    note = ("Curving and ride, quasi-static. E1: curve resistance of the standard set by two published empirical formulae and an "
            "envelope of +/-50 % (literature scatter; an indication of how weakly they constrain the answer, not a confidence interval). "
            "E2: speed from cant for a SWEEP of cant deficiency values (50-150 mm). These are scenario values, not limits: "
            "no regulatory or operator limit has been sourced, so the real limit for any line is BLOCKED. Centre of gravity height, "
            "roll stiffness and any tilt capability of the Venture are unknown, so no rollover or comfort-index claim is made. "
            "E3: bogie yaw relative to the body and mid-chord offset from geometry.kinematics.vehicle_pose compared with closed forms "
            "(pivots at +/- truck_centres/2 in chainage). E4: one 180-degree turn (R 600 m, 120 m transitions, 100 mm cant, ramped "
            "linearly along the transitions) driven by a speed follower that respects speed limits derived from cant at a 100 mm "
            "deficiency (scenario) with a 0.4 m/s^2 braking look-ahead (scenario); limits apply to the front of the train. "
            "Curve resistance bounds use curve_scale 0.5/1.5 on the Rockl formula.")
    return dict(id="E", title="Curving and ride", note=note, results_curve_resistance=e1, results_speed_from_cant=e2,
                results_articulation=e3, results_curve_run=e4, speed_limit_profile=[(round(a, 1), round(v * 3.6, 1)) for a, v in lim],
                meta=meta())


# --------------------------------------------------------------------------- G
#: PARAMETRIC duty cycles (not timetables): station spacing, line-speed cap and dwell are free parameters.
DUTY_CYCLES = {
    "short-hop (8 km, 100 km/h cap, 120 s dwell)": dict(distance=8000.0, vcap=100 * KMH, dwell=120.0),
    "regional (30 km, 130 km/h cap, 180 s dwell)": dict(distance=30000.0, vcap=130 * KMH, dwell=180.0),
    "intercity (90 km, 160 km/h cap, 300 s dwell)": dict(distance=90000.0, vcap=160 * KMH, dwell=300.0),
}
G_BRAKE_RATE = 0.4       # m/s^2, scenario: braking rate of the speed profile follower (below the ESTIMATED 0.9 service rate)

#: ESTIMATED inputs varied in the sensitivity analysis: (spec group.key, label). Bounds are the spec's own uncertainty records.
G_PARAMS = [("energy.bsfc_rated", "brake specific fuel consumption"), ("energy.idle_fuel_rate", "idle fuel rate"),
            ("propulsion.transmission_efficiency", "transmission efficiency"), ("propulsion.auxiliary_power", "engine auxiliary power"),
            ("propulsion.hep_demand_per_car", "head-end power per car"), ("resistance.davis_a", "Davis A (all vehicles)"),
            ("resistance.davis_b", "Davis B (all vehicles)"), ("resistance.davis_c_lead", "Davis C lead"),
            ("resistance.davis_c_trailing", "Davis C trailing")]


def _bounded_consist(overrides: dict | None, payload=0.0):
    """Standard set with some spec parameters replaced. ``overrides`` maps 'group.key' -> multiplier of the nominal value
    (applied to every vehicle spec that has the parameter, e.g. Davis terms on all vehicles)."""
    c = consist(4, 1, payload)
    if overrides:
        for v in c.vehicles:
            ov = {k.replace(".", "__"): v.spec.get(k) * f for k, f in overrides.items() if v.spec.has(k)}
            if ov:
                v.spec = v.spec.with_overrides(**ov)
    return c


def _duty_run(cyc, overrides=None, payload=0.0, dynamic_brake=False, dt=0.2):
    c = _bounded_consist(overrides, payload)
    D, vcap, dwell = cyc["distance"], cyc["vcap"], cyc["dwell"]
    tr = TrainL1(c, Alignment.straight(D + 5000.0), Environment(), dt=dt, integrator="rk4")
    tr.set_reverser(1)
    t_move = None
    while tr.t < 20000.0:
        d_left = max(D - tr.position, 0.0)
        vt = min(vcap, (2.0 * G_BRAKE_RATE * d_left) ** 0.5)
        err = vt - tr.velocity
        tr.set_throttle(max(0.0, min(1.0, err / 2.0)))
        braking = err < -0.3 or (d_left < 30.0 and tr.velocity > 0.05)
        tr.set_train_brake(max(0.0, min(1.0, (-err) / 1.5)) if braking else 0.0)
        tr.set_dynamic_brake(1.0 if (dynamic_brake and braking) else 0.0)
        tr.step()
        if tr.velocity < 0.05 and d_left < 60.0:
            t_move = tr.t
            break
    e1 = tr.energy()
    stop_err = D - tr.position
    tr.set_throttle(0.0); tr.set_dynamic_brake(0.0); tr.set_train_brake(1.0)
    n = int(round(dwell / dt))
    for _ in range(n):
        tr.step()
    e2 = tr.energy()
    mt = c.mass / 1000.0
    fuel_L = lambda m: m / DIESEL_DENSITY * 1000
    leg_km = D / 1000.0
    return dict(move_time_s=round(t_move or tr.t, 1), stop_error_m=round(stop_err, 1), fuel_move_L=fuel_L(e1["fuel_mass"]),
                fuel_dwell_L=fuel_L(e2["fuel_mass"] - e1["fuel_mass"]), fuel_total_L=fuel_L(e2["fuel_mass"]),
                fuel_L_per_100_train_km=100 * fuel_L(e2["fuel_mass"]) / leg_km, fuel_MJ_per_tonne_km=e2["fuel_mass"] * 42.8 / (mt * leg_km),
                wheel_energy_MJ=e2["traction"] / 1e6, dynamic_brake_energy_MJ=e2["dynamic_brake"] / 1e6,
                db_energy_reused_MJ=e2["db_to_hotel"] / 1e6, friction_brake_energy_MJ=e2["friction_brake"] / 1e6)


def _param_bounds():
    from railwayassets.registry import load_vehicle_spec
    sp = load_vehicle_spec("via-rail.siemens-scv42")
    out = {}
    for key, label in G_PARAMS:
        p = sp.param(key)
        lo, hi = p.bounds()
        out[key] = (label, lo / p.value, hi / p.value, p.status)
    return out


def experiment_g(n_mc=24, seed=2026):
    rng = np.random.default_rng(seed)
    bounds = _param_bounds()
    tables, sens, mc = [], [], []
    for name, cyc in DUTY_CYCLES.items():
        base = _duty_run(cyc)
        full = _duty_run(cyc, payload=COACH_SEATS * PAX_MASS)
        dbk = _duty_run(cyc, dynamic_brake=True)
        for case, r in (("tare, friction braking", base), ("full load (66 x 80 kg per car, assumption)", full),
                        ("tare, dynamic brake blended", dbk)):
            tables.append(dict(cycle=name, case=case, **{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()}))
        # one-at-a-time sensitivity (tare, friction braking): each estimated input at its low / high bound
        for key, (label, flo, fhi, status) in bounds.items():
            lo = _duty_run(cyc, {key: flo})["fuel_total_L"]
            hi = _duty_run(cyc, {key: fhi})["fuel_total_L"]
            sens.append(dict(cycle=name, parameter=key, label=label, status=status, factor_low=round(flo, 3), factor_high=round(fhi, 3),
                             fuel_total_L_low_input=round(lo, 2), fuel_total_L_high_input=round(hi, 2),
                             delta_pct_low=round(100 * (lo / base["fuel_total_L"] - 1), 2),
                             delta_pct_high=round(100 * (hi / base["fuel_total_L"] - 1), 2)))
        # seeded Monte Carlo: every input uniform within its recorded range, independent
        vals = []
        for _ in range(n_mc):
            ov = {k: float(rng.uniform(v[1], v[2])) for k, v in bounds.items()}
            vals.append(_duty_run(cyc, ov)["fuel_total_L"])
        vals = np.array(vals)
        mc.append(dict(cycle=name, nominal_L=round(base["fuel_total_L"], 2), samples=n_mc, seed=seed, min_L=round(float(vals.min()), 2),
                       p05_L=round(float(np.percentile(vals, 5)), 2), median_L=round(float(np.median(vals)), 2),
                       p95_L=round(float(np.percentile(vals, 95)), 2), max_L=round(float(vals.max()), 2)))
    note = ("Fuel and energy of the standard set (1 SCV-42 + 4 Venture coaches + cab car, level tangent track, dry rail) over three "
            "PARAMETRIC duty cycles: one station-to-station leg (full-throttle acceleration to a speed cap, speed-profile follower "
            "braking at a scenario 0.4 m/s^2) followed by a dwell with the engine supplying head-end power. These are free parameters "
            "chosen to span short-hop to intercity running; they are NOT timetables and no operator service is represented. The speed cap "
            "is a parameter, not a stated line speed. Sensitivity: each ESTIMATED / literature-derived input is moved alone to the lower "
            "and upper bound recorded in its specification (Parameter.uncertainty); the Monte Carlo draws all inputs together, uniformly and "
            "independently within those ranges (seeded; a spread, not a confidence interval - the ranges are themselves estimates). Fuel "
            "uses the ESTIMATED Willans line (the prototype engine's fuel map is unpublished), so absolute litres are indicative only. "
            "Load case uses 66 seats x 80 kg per car (assumed, not verified).")
    return dict(id="G", title="Fleet energy and fuel over parametric duty cycles", note=note, results=tables, results_sensitivity=sens,
                results_monte_carlo=mc, meta=meta())


# --------------------------------------------------------------------------- M1: brake-pipe pressure model
def _brake_times(sys_, cmd, t_end=60.0, dt=0.01):
    """Time for each vehicle's cylinder to reach 50 % and 90 % of its final value after a command at t = 0."""
    sys_.command(0.0, cmd)
    t, hit50, hit90 = 0.0, {}, {}
    # final value: 1.0 for emergency, the commanded fraction for service
    final = cmd
    while t < t_end:
        sys_.update(t, dt)
        t += dt
        for i, c in enumerate(sys_.cylinder):
            if i not in hit50 and c >= 0.5 * final: hit50[i] = t
            if i not in hit90 and c >= 0.9 * final: hit90[i] = t
        if len(hit90) == len(sys_.cylinder):
            break
    n = len(sys_.cylinder)
    return [round(hit50.get(i, float("nan")), 2) for i in range(n)], [round(hit90.get(i, float("nan")), 2) for i in range(n)]


def _stop_l2(v0_kmh, mode, brake_model, dt=0.01, pipe_params=None):
    from railwayassets.physics import TrainL2
    c = consist(4, 1)
    tr = TrainL2(c, Alignment.straight(100000.0), Environment(), v0=v0_kmh * KMH, dt=dt, brake_model=brake_model,
                 brake_pipe_params=pipe_params)
    if mode == "emergency":
        tr.emergency_brake(True)
    else:
        tr.set_train_brake(1.0)
    fmax = 0.0
    while not tr.stationary and tr.t < 300.0:
        tr.step()
        fmax = max(fmax, max((abs(f) for f in tr.coupler_forces()), default=0.0))
    return dict(distance_m=round(tr.odometer, 1), time_s=round(tr.t, 1), max_coupler_force_kN=round(fmax / 1e3, 1))


def experiment_m1():
    import dataclasses
    from railwayassets.physics import TrainL2
    from railwayassets.physics.braking.brake_pipe import BrakePipeParams, BrakePipeSystem
    c = consist(4, 1)
    labels = [v.label for v in c.vehicles]
    rows_t = []
    for cmd_name, cmd in (("service 70 %", 0.7), ("emergency", 1.0)):
        simple = TrainL2(c, Alignment.straight(1000.0), Environment(), brake_model="simple").brakes
        pipe = TrainL2(c, Alignment.straight(1000.0), Environment(), brake_model="pipe").brakes
        t50s, t90s = _brake_times(simple, cmd)
        t50p, t90p = _brake_times(pipe, cmd)
        for i, lab in enumerate(labels):
            rows_t.append(dict(command=cmd_name, vehicle=lab, t50_simple_s=t50s[i], t50_pipe_s=t50p[i], t90_simple_s=t90s[i], t90_pipe_s=t90p[i]))
    rows_n = []
    for n in (6, 12, 24, 36):
        for cmd_name, cmd in (("service 70 %", 0.7), ("emergency", 1.0)):
            from railwayassets.physics.braking.pneumatic import BrakeVehicleParams, PneumaticBrakeSystem
            vp = [BrakeVehicleParams(1e5, 0.7, 2.0, 4.0, 0.0)] * n
            dist = [25.0 * i for i in range(n)]
            pipe = BrakePipeSystem(vp, dist, 250.0, 0.5, spacing=[25.0] * (n - 1))
            simple = PneumaticBrakeSystem(vp, dist, 250.0, 0.5)
            a50, a90 = _brake_times(pipe, cmd, 400.0)
            b50, b90 = _brake_times(simple, cmd, 400.0)
            rows_n.append(dict(vehicles=n, command=cmd_name, head_t50_pipe_s=a50[0], rear_t50_pipe_s=a50[-1], rear_t90_pipe_s=a90[-1],
                               rear_t50_simple_s=b50[-1], rear_t90_simple_s=b90[-1], rear_minus_head_t50_pipe_s=round(a50[-1] - a50[0], 2),
                               rear_minus_head_t50_simple_s=round(b50[-1] - b50[0], 2)))
    rows_s = []
    for v0 in (100, 160):
        for mode in ("service", "emergency"):
            for bm in ("simple", "pipe"):
                rows_s.append(dict(v0_kmh=v0, mode=mode, brake_model=bm, **_stop_l2(v0, mode, bm)))
    base = BrakePipeParams()
    rows_u = []
    for label, ch in (("nominal", {}), ("damping ratio 0.2", dict(zeta=0.2)), ("damping ratio 0.6", dict(zeta=0.6)),
                      ("head conductance x0.5", dict(head_conductance=base.head_conductance * 0.5)),
                      ("head conductance x2", dict(head_conductance=base.head_conductance * 2)),
                      ("emergency vent x0.5", dict(emergency_vent=base.emergency_vent * 0.5)),
                      ("emergency vent x2", dict(emergency_vent=base.emergency_vent * 2))):
        pp = dataclasses.replace(base, **ch)
        re_ = _stop_l2(160, "emergency", "pipe", pipe_params=pp)
        rs = _stop_l2(160, "service", "pipe", pipe_params=pp)
        rows_u.append(dict(case=label, emergency_stop_160_kmh_m=re_["distance_m"], emergency_max_coupler_kN=re_["max_coupler_force_kN"],
                           service_stop_160_kmh_m=rs["distance_m"], service_max_coupler_kN=rs["max_coupler_force_kN"]))
    note = ("Brake-pipe pressure model (physics/braking/brake_pipe.py) against the simple fixed-delay model. All pipe, reservoir, "
            "cylinder and valve parameters are ESTIMATED generic values (BrakePipeParams) tuned to give the same order of "
            "application time as the simple model; neither model is validated. Table 1: time to 50 % / 90 % of final cylinder "
            "pressure per vehicle of the standard set. Table 2: how head-to-rear delay scales with train length (25 m vehicles; "
            "the simple model's delay is d/c = 0.1 s per vehicle; the pipe model's front is attenuated by the pipe damping and "
            "the finite head-end flow, so its apparent speed is lower). Table 3: L2 stops with each model. Table 4: sensitivity of the "
            "pipe-model emergency and service stops from 160 km/h to its ESTIMATED parameters (one at a time, factor 2 / damping 0.2-0.6). "
            "Findings: with these parameters the pipe model's SERVICE application is slower than the simple model's (t90 about 11.5 s vs 5.1 s at the "
            "head) and its head-to-rear delay grows much faster with length (the head-end orifice has to drain a volume proportional to the "
            "length; delays of tens of seconds for 24-36 vehicles are an artefact of keeping the ESTIMATED head conductance fixed - a real "
            "brake valve and its settings are not modelled and the long-train rows must not be read as predictions); its EMERGENCY application is faster (the vent and quick action are quick). Emergency stops are insensitive to the pipe "
            "parameters because the application completes in about 2 s of a 40 s stop. The service-brake parameters are therefore the ones "
            "a calibration would have to fix first.")
    return dict(id="M1", title="Brake-pipe pressure model", note=note, results_per_vehicle=rows_t, results_length_scaling=rows_n,
                results_stops=rows_s, results_sensitivity=rows_u, meta=meta())


# --------------------------------------------------------------------------- M2: wheel slip and slide
def experiment_m2():
    from railwayassets.physics.adhesion.creep import WheelsetParams, WspController, run_braking, run_traction, curtius_kniffler
    rows_t, rows_b = [], []
    for cond in ("dry", "wet", "leaves"):
        for J in (60.0, 120.0, 240.0):
            for dem in (0.7, 0.95, 1.2):
                p = WheelsetParams(condition=cond, inertia=J)
                free = run_traction(p, 10.0, dem, 15.0)
                held = run_traction(p, 10.0, dem, 15.0, WspController())
                rows_t.append(dict(condition=cond, wheelset_inertia_kgm2=J, torque_demand_over_peak=dem,
                                   mean_F_over_peak_unprotected=round(free["mean_F_over_mu_max_N"], 3), max_creep_unprotected=round(free["max_abs_creep"], 3),
                                   mean_F_over_peak_protected=round(held["mean_F_over_mu_max_N"], 3), max_creep_protected=round(held["max_abs_creep"], 3)))
    for cond in ("dry", "wet", "leaves"):
        p = WheelsetParams(condition=cond, mass=1e4)
        v0 = 100 * KMH
        for dec in (0.8, 1.5, 3.0):
            free = run_braking(p, v0, dec, t_max=200.0)
            held = run_braking(p, v0, dec, WspController(), t_max=200.0)
            a_peak = p.mu_max(v0) * 9.80665          # peak adhesion deceleration at the initial speed (speed dependence ignored)
            ideal = v0 ** 2 / (2 * min(dec, a_peak))
            rows_b.append(dict(condition=cond, demand_decel_m_s2=dec, peak_adhesion_decel_at_100_kmh_m_s2=round(a_peak, 2),
                               stop_m_unprotected=round(free["stop_distance_m"], 0), locked_s_unprotected=round(free["locked_time_s"], 1),
                               stop_m_protected=round(held["stop_distance_m"], 0), locked_s_protected=round(held["locked_time_s"], 1),
                               stop_m_ideal_const_decel=round(ideal, 0)))
    util = [r["mean_F_over_peak_protected"] for r in rows_t if r["torque_demand_over_peak"] >= 0.95]
    note = ("One wheelset (rational creep law, critical creep 2 %, ESTIMATED) with and without a ramp-limited slip/slide protection "
            "controller (scenario tuning). Wheelset inertia is UNKNOWN in the vehicle specification: it is swept (60-240 kg m^2, scenario). "
            "Traction: torque demand held at 0.7, 0.95 and 1.2 times the adhesion peak at 10 m/s on an axle carrying 10 t; the "
            "unprotected axle runs away once the demand passes the peak (the peak falls with speed, so a demand just below it at 10 m/s "
            "can pass it as the vehicle accelerates). Braking: single braked axle carrying 10 t of train mass (brake "
            "torque demands the stated deceleration), from 100 km/h; 'ideal' = constant deceleration at the lower of the demand and the "
            "peak adhesion value. Mean realised fraction of the adhesion peak with protection when the demand is at or above it: "
            f"{min(util):.2f} to {max(util):.2f} (the L1/L2 models assume 0.95 'utilisation', an ESTIMATED figure; this supports the "
            "order of magnitude only). Speed dependence of mu follows Curtius-Kniffler and condition factors are the model's ESTIMATES.")
    return dict(id="M2", title="Wheel slip and slide dynamics", note=note, results_traction=rows_t, results_braking=rows_b, meta=meta())


# --------------------------------------------------------------------------- M3: traction motor thermal limit
def experiment_m3():
    from railwayassets.physics.traction.thermal import ThermalParams
    rows = []
    for grade in (0.01, 0.02, 0.03):
        base = TrainL1(consist(4, 1), Alignment.straight(100000.0, gradient=grade), Environment(), dt=0.5, integrator="rk4")
        base.set_reverser(1); base.set_throttle(1.0)
        base.run(2400.0)
        row0 = dict(grade_pct=grade * 100, continuous_fraction="no thermal model", speed_kmh_at_40min=round(base.velocity * 3.6, 1),
                    motor_temp_degC=None, derate=1.0, time_to_derate_start_min=None)
        rows.append(row0)
        for frac in (0.35, 0.5, 0.65):
            tp = ThermalParams(continuous_fraction=frac)
            tr = TrainL1(consist(4, 1), Alignment.straight(100000.0, gradient=grade), Environment(), dt=0.5, integrator="rk4", motor_thermal=tp)
            tr.set_reverser(1); tr.set_throttle(1.0)
            t_start = None
            while tr.t < 2400.0:
                tr.step()
                if t_start is None and tr.units[0][1].state.motor_temp >= tp.t_start:
                    t_start = tr.t
            tel = tr.telemetry()
            rows.append(dict(grade_pct=grade * 100, continuous_fraction=frac, speed_kmh_at_40min=round(tr.velocity * 3.6, 1),
                             motor_temp_degC=round(tel["motor_temp_k"] - 273.15, 1), derate=round(tel["derate"], 3),
                             time_to_derate_start_min=None if t_start is None else round(t_start / 60, 1)))
    note = ("Traction-motor thermal derating (physics/traction/thermal.py): full throttle on a constant grade for 40 minutes, standard "
            "set. The continuous tractive effort of the SCV-42 is UNKNOWN, so the continuous rating is a SCENARIO parameter "
            "(F_cont / F_max = 0.35, 0.5, 0.65); thermal constants (time constant 25 min, 40 degC cooling air, derating "
            "160-190 degC, cooling ratio 0.35, 15 m/s) are ESTIMATED. Grades up to 3 % are a stress test of the model, not a statement about "
            "any line. 'time_to_derate_start' is when the winding first reaches 160 degC; None = never within 40 min. The experiment "
            "shows the mechanism and sensitivity, not the real locomotive's limit.")
    return dict(id="M3", title="Traction motor thermal limit", note=note, results=rows, meta=meta())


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
    for k in [k for k in res if k.startswith("results")]:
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
    if "E" in which:
        write(experiment_e()); print("E done", round(time.time() - t0, 1))
    if "G" in which:
        write(experiment_g()); print("G done", round(time.time() - t0, 1))
    for key, fn in (("M1", experiment_m1), ("M2", experiment_m2), ("M3", experiment_m3)):
        if key in which:
            write(fn()); print(key, "done", round(time.time() - t0, 1))
    if "H" in which:
        r = experiment_h(); write(r); plot_h(r); print("H done", round(time.time() - t0, 1))


if __name__ == "__main__":
    main(sys.argv[1:] or ["A", "B", "D", "E", "G", "H", "M1", "M2", "M3"])
