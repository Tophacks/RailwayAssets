// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// node run_doors.mjs metadata.json  -> translations of every leaf at p = 0, 0.1, ..., 1 (JSON)
import { readFileSync } from "node:fs";
import { doorTranslation, stepDoor } from "../js/doors.js";
const d = JSON.parse(readFileSync(process.argv[2], "utf8")).doors;
const ps = Array.from({ length: 11 }, (_, i) => i / 10);
let p = 0, t = 0; while (p < 1) { p = stepDoor(d, p, 1, 0.1); t += 0.1; }
let q = 1, tc = 0; while (q > 0) { q = stepDoor(d, q, 0, 0.1); tc += 0.1; }
process.stdout.write(JSON.stringify({ ps, leaves: d.leaves.map((l) => ps.map((x) => doorTranslation(d, l, x))), t_open: t, t_close: tc }));
