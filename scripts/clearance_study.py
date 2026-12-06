# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Clearance study of the approved models (SCV-42, Venture coach, Venture cab car) and the standard set.

Usage: .venv/bin/python scripts/clearance_study.py

Writes experiments/results/clearance.json, clearance.md and clearance_*.png. All geometry is read from the
exported LOD0 GLBs (the founder-approved content), so the study follows the approved shapes exactly.
Kinematic outline only (see geometry/clearance.py): no suspension, wheel/rail play or sway allowances.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src")]

import numpy as np  # noqa: E402

from railwayassets.geometry.clearance import (ConsistVehicle, VehicleGeometry, consist_clearance,  # noqa: E402
                                              curve_alignment, platform_extent, reverse_curve_alignment,
                                              throw_on_radius)

CONSIST = "via-rail.venture-standard-6"
RADII = [math.inf, 1000.0, 600.0, 300.0, 200.0, 150.0, 120.0, 90.0]
CONSIST_RADII = [300.0, 150.0, 90.0]
PLATFORM_HEIGHTS = [round(h, 2) for h in np.arange(0.20, 1.301, 0.05)]
OUT = REPO / "experiments" / "results"


def load():
    data = json.loads((REPO / "viewer" / "data" / f"{CONSIST}.json").read_text())
    geoms, specs, veh = {}, {}, []
    for v in data["vehicles"]:
        a = v["spec"]
        if a not in geoms:
            geoms[a] = VehicleGeometry.from_glb(REPO / "exports" / "glb" / f"{a}.lod0.glb")
            specs[a] = json.loads((REPO / "specifications" / "vehicles" / f"{a}.json").read_text())["geometry"]
        g = specs[a]
        veh.append(ConsistVehicle(a, g["length_over_couplers"]["value"], g["truck_centres"]["value"], geoms[a], v["reversed"]))
    return data, geoms, specs, veh


def r_label(r):
    return "tangent" if not math.isfinite(r) else f"{r:g}"


def contact_radius(pair: list[ConsistVehicle], lo=5.0, hi=90.0) -> float | None:
    """Smallest constant radius (bisection, 0.5 m) at which the rigid outlines of a coupled pair stay apart."""
    def gap(R):
        al = curve_alignment(R, arc_length=max(120.0, 3 * sum(v.length for v in pair)), tangent=120.0)
        L = sum(v.length for v in pair)
        s = np.linspace(120.0 + L, 120.0 + L + 60.0, 4)          # pair fully on the arc
        return consist_clearance(pair, al, s)["min_gap"][0]
    if gap(lo) > 0:
        return None
    while hi - lo > 0.5:
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if gap(mid) <= 0 else (lo, mid)
    return hi


def main():
    data, geoms, specs, veh = load()
    res = {"consist": CONSIST, "method": "geometry/clearance.py (kinematic outline from approved LOD0 GLBs)",
           "vehicles": {}, "consist_curves": [], "joint_contact_radius": {}, "platform": {}}
    # 1. per-vehicle swept envelope on constant-radius curves (closed form)
    for a, g in geoms.items():
        tc = specs[a]["truck_centres"]["value"]
        h = g.hull(0.5, 4.6)
        rows = []
        for R in RADII:
            if math.isfinite(R):
                t = throw_on_radius(h, tc, R)
                rows.append(dict(radius=r_label(R), inside=round(t["inside"], 4), outside=round(t["outside"], 4),
                                 centre_throw=round(t["centre_throw"], 4)))
            else:
                hw = float(np.abs(h[:, 1]).max())
                rows.append(dict(radius="tangent", inside=round(hw, 4), outside=round(hw, 4), centre_throw=0.0))
        res["vehicles"][a] = dict(truck_centres=tc, length=specs[a]["length_over_couplers"]["value"],
                                  half_width_tangent=rows[0]["inside"], envelope=rows)
    # 2. consist through curves and S-curves
    for kind, make in (("curve", lambda R: curve_alignment(R, arc_length=300.0, tangent=200.0)),
                       ("s_curve", lambda R: reverse_curve_alignment(R, arc_length=150.0, tangent=200.0))):
        for R in CONSIST_RADII:
            al = make(R)
            s = np.arange(200.0, al.length - 40.0, 5.0)
            r = consist_clearance(veh, al, s)
            res["consist_curves"].append(dict(alignment=kind, radius=R, **{k: [round(x, 4) for x in v] for k, v in r.items()}))
    # 3. radius at which each kind of joint would make rigid contact
    pairs = {}
    for i in range(len(veh) - 1):
        key = f"{veh[i].spec_id} + {veh[i + 1].spec_id}"
        pairs.setdefault(key, [veh[i], veh[i + 1]])
    for key, pr in pairs.items():
        c = contact_radius(pr)
        res["joint_contact_radius"][key] = c
    # 4. platform edge: required offset from track centre so nothing below the platform height reaches it
    for a, g in geoms.items():
        tc = specs[a]["truck_centres"]["value"]
        tab = {}
        for label, R, side in (("tangent", math.inf, "inside"), ("R300_inside", 300.0, "inside"), ("R300_outside", 300.0, "outside"),
                               ("R150_inside", 150.0, "inside"), ("R150_outside", 150.0, "outside")):
            tab[label] = [round(platform_extent(g, tc, z, R, side), 4) for z in PLATFORM_HEIGHTS]
        res["platform"][a] = dict(heights=PLATFORM_HEIGHTS, required_edge_offset=tab)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "clearance.json").write_text(json.dumps(res, indent=1) + "\n")
    write_md(res, veh)
    plots(res)
    print("wrote", (OUT / "clearance.md").relative_to(REPO))


def short(a):
    return {"via-rail.siemens-scv42": "SCV-42", "via-rail.siemens-venture-coach": "coach",
            "via-rail.siemens-venture-cab-car": "cab car"}.get(a, a)


def write_md(res, veh):
    L = ["# Clearance study — standard Venture set (SCV-42 + 4 coaches + cab car)", "",
         "Status: **GENERATED** (model geometry; not compared with a published vehicle gauge or with measured data).", "",
         "Geometry is read from the founder-approved LOD0 GLB exports. Kinematic outline only: bodies sit on the chord",
         "between their bogie pivots; suspension travel, wheel/rail lateral play, cant lean and dynamic sway are NOT",
         "included and must be added by a real gauging study. Distances are lateral, from the track centreline, in metres.",
         "Rigid outline = everything except gangway bellows, couplers and hoses (materials `rubber`, `coupler`, `hose`).", "",
         "## 1. Swept envelope on constant-radius curves", "",
         "`inside` / `outside` = furthest point of the body (0.5–4.6 m above rail) inside / outside the curve.", ""]
    L.append("| radius [m] | " + " | ".join(f"{short(a)} inside | {short(a)} outside" for a in res["vehicles"]) + " |")
    L.append("|---|" + "---|---|" * len(res["vehicles"]))
    n = len(next(iter(res["vehicles"].values()))["envelope"])
    for i in range(n):
        row = [next(iter(res["vehicles"].values()))["envelope"][i]["radius"]]
        for a, v in res["vehicles"].items():
            e = v["envelope"][i]
            row += [f"{e['inside']:.3f}", f"{e['outside']:.3f}"]
        L.append("| " + " | ".join(row) + " |")
    L += ["", "Centre throw (pivot chord sag) R − √(R² − (tc/2)²): " + ", ".join(
        f"{short(a)} {v['envelope'][-1]['centre_throw']:.3f} m at R {v['envelope'][-1]['radius']} m" for a, v in res["vehicles"].items()) + ".", "",
          "## 2. Whole set through curves and S-curves", "",
          "The set is pulled through each alignment in 5 m steps (no transition spirals: the worst case at tangent points;",
          "S-curves reverse directly with no tangent between). Joints in order from the locomotive.", "",
          "| alignment | R [m] | min rigid gap per joint [m] | max relative yaw [°] | max coupler-face offset [m] |",
          "|---|---|---|---|---|"]
    for c in res["consist_curves"]:
        L.append(f"| {c['alignment']} | {c['radius']:g} | {', '.join(f'{x:.3f}' for x in c['min_gap'])} | "
                 f"{', '.join(f'{x:.1f}' for x in c['max_relative_yaw_deg'])} | {', '.join(f'{x:.3f}' for x in c['max_coupler_face_offset'])} |")
    L += ["", "On tangent track the rigid outlines are 0.565 m apart (locomotive–coach) and 0.75 m apart (Venture–Venture);",
          "see tests/geometry/test_clearance.py.", "",
          "The contact radii below are far smaller than any running line and are reported only to show that the rigid",
          "bodies are not the limiting item: coupler swing, draft gear and gangway articulation (not modelled) limit first.", "",
          "**Radius at which a joint's rigid outlines would first touch** (constant curve, bisection to 0.5 m):", ""]
    for k, v in res["joint_contact_radius"].items():
        a, b = k.split(" + ")
        L.append(f"- {short(a)} + {short(b)}: " + ("no contact down to 5 m" if v is None else f"{v:.1f} m"))
    L += ["", "The coupler and gangway must also accommodate the relative yaw and coupler-face offset above; their",
          "articulation limits are not documented in the specifications, so no pass/fail is asserted for them.", "",
          "## 3. Platform edge", "",
          "Smallest platform-edge offset from the track centre that no rigid part below the platform height reaches",
          "(any offset larger than this leaves a positive gap; gap = offset − value). Compare with the applicable platform",
          "standard; none is assumed here.", ""]
    for a, p in res["platform"].items():
        L.append(f"**{short(a)}**")
        L.append("")
        hs = p["heights"]
        pick = [i for i, h in enumerate(hs) if abs(h * 20 - round(h * 20)) < 1e-9 and round(h * 100) % 10 == 0 or h in (0.25, 1.25)]
        L.append("| platform height [m] | " + " | ".join(f"{hs[i]:.2f}" for i in pick) + " |")
        L.append("|---|" + "---|" * len(pick))
        for lab, vals in p["required_edge_offset"].items():
            L.append(f"| {lab.replace('_', ' ')} | " + " | ".join(f"{vals[i]:.3f}" for i in pick) + " |")
        L.append("")
    L += ["![envelope](clearance_envelope.png)", "", "![platform](clearance_platform.png)", ""]
    (OUT / "clearance.md").write_text("\n".join(L))


def plots(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=120)
    for a, v in res["vehicles"].items():
        rs = [float(e["radius"]) for e in v["envelope"] if e["radius"] != "tangent"]
        ax.plot(rs, [e["inside"] for e in v["envelope"] if e["radius"] != "tangent"], "-o", ms=3, label=f"{short(a)} inside")
        ax.plot(rs, [e["outside"] for e in v["envelope"] if e["radius"] != "tangent"], "--o", ms=3, label=f"{short(a)} outside")
    ax.set_xscale("log"); ax.invert_xaxis()
    ax.set_xlabel("curve radius [m]"); ax.set_ylabel("furthest body point from track centre [m]")
    ax.set_title("Swept envelope (kinematic, no suspension allowances)"); ax.grid(alpha=0.3); ax.legend(fontsize=7, ncol=2)
    fig.tight_layout(); fig.savefig(OUT / "clearance_envelope.png"); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=120)
    for a, p in res["platform"].items():
        ax.plot(p["heights"], p["required_edge_offset"]["tangent"], "-", label=f"{short(a)} tangent")
        ax.plot(p["heights"], p["required_edge_offset"]["R150_inside"], ":", label=f"{short(a)} R150 inside")
    ax.set_xlabel("platform height above rail [m]"); ax.set_ylabel("min. edge offset from track centre [m]")
    ax.set_title("Platform edge: smallest offset not reached by the vehicle"); ax.grid(alpha=0.3); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(OUT / "clearance_platform.png"); plt.close(fig)


if __name__ == "__main__":
    main()
