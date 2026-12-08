// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// Test runner: node run_passengers.mjs <query.json>; query = {nav, scenario, params}; prints the event list.
import { readFileSync } from "node:fs";
import { PassengerSim, Rng } from "../js/passengers.js";

const q = JSON.parse(readFileSync(process.argv[2], "utf8"));
const r = new Rng(1);
const sim = new PassengerSim(q.nav, q.scenario, q.params);
const events = sim.run();
process.stdout.write(JSON.stringify({ rng1: [r.next(), r.next(), r.next()], events,
  final: sim.agents.map((a) => [a.id, a.state, a.x, a.y, a.z]) }));
