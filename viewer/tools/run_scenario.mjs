// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// node viewer/tools/run_scenario.mjs <consist.json> <scenario.json>  -> JSON trace on stdout
import { readFileSync } from "node:fs";
import { TrainL1JS } from "../js/physics_l1.js";

const data = JSON.parse(readFileSync(process.argv[2], "utf8"));
const sc = JSON.parse(readFileSync(process.argv[3], "utf8"));
const tr = new TrainL1JS(data, { gradient: sc.gradient, rail: sc.rail, dt: sc.dt, v0: sc.v0 || 0 });
const out = [];
for (const ph of sc.phases) {
  tr.setReverser(1);
  tr.setThrottle(ph.throttle || 0);
  if (ph.emergency) tr.emergency(true); else tr.setBrake(ph.brake || 0);
  tr.setDynamicBrake(ph.dynamic_brake || 0);
  const n = Math.round(ph.duration / sc.dt);
  for (let k = 0; k < n; k++) {
    tr.step();
    if (Math.round(tr.t / sc.dt) % Math.round(sc.sample / sc.dt) === 0)
      out.push({ t: tr.t, s: tr.position, v: tr.velocity, fuel: tr.energy().fuel_mass });
  }
}
process.stdout.write(JSON.stringify(out));
