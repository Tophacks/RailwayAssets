// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// node viewer/tools/run_scenario.mjs <consist.json> <scenario.json> [tracks.json]  -> JSON trace on stdout
// A scenario may name a track ("track": key in tracks.json) to run on its curvature, with "curve_model"
// ("rockl" | "arema" | "none"), "curve_scale" and "s0" (front chainage). Alignment semantics: no wrap, tangent outside.
import { readFileSync } from "node:fs";
import { TrainL1JS } from "../js/physics_l1.js";
import { Track } from "../js/track.js";
import { piecewiseLinear, stepLimits } from "../js/profile.js";

const data = JSON.parse(readFileSync(process.argv[2], "utf8"));
const sc = JSON.parse(readFileSync(process.argv[3], "utf8"));
let curvature = null;
if (sc.track) {
  const def = JSON.parse(readFileSync(process.argv[4], "utf8")).tracks[sc.track];
  const track = new Track({ ...def, closed: false });
  curvature = (x) => (x <= 0 || x > track.length ? 0 : track.at(x).curvature);
}
// optional: "grade_profile" [[s, grade]...], "speed_limits" [[s, m/s or null]...], "payload" [kg per vehicle], "reverser" (+1/-1)
const gradient = sc.grade_profile ? piecewiseLinear(sc.grade_profile) : sc.gradient;
const tr = new TrainL1JS(data, { gradient, rail: sc.rail, dt: sc.dt, v0: sc.v0 || 0, s0: sc.s0 || 0,
  curvature, curveModel: sc.curve_model || "rockl", curveScale: sc.curve_scale ?? 1.0,
  speedLimit: sc.speed_limits ? stepLimits(sc.speed_limits) : null, payload: sc.payload || null });
const out = [];
for (const ph of sc.phases) {
  tr.setReverser(sc.reverser ?? 1);
  tr.setThrottle(ph.throttle || 0);
  if (ph.emergency) tr.emergency(true); else tr.setBrake(ph.brake || 0);
  tr.setDynamicBrake(ph.dynamic_brake || 0);
  const n = Math.round(ph.duration / sc.dt);
  for (let k = 0; k < n; k++) {
    tr.step();
    if (Math.round(tr.t / sc.dt) % Math.round(sc.sample / sc.dt) === 0)
      out.push({ t: tr.t, s: tr.position, v: tr.velocity, fuel: tr.energy().fuel_mass, curve_energy: tr.energy().curve_resistance, curve: tr.last.curve,
                gravity: tr.last.gravity, speed_limit: Number.isFinite(tr.speedLimit) ? tr.speedLimit : null });
  }
}
process.stdout.write(JSON.stringify(out));
