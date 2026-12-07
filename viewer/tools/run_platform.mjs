// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// node run_platform.mjs queries.json -> doorAtPlatform for each {track, face, s, reversed, tc, leaf, sill}
import { readFileSync } from "node:fs";
import { Track } from "../js/track.js";
import { doorAtPlatform } from "../js/platform.js";
const q = JSON.parse(readFileSync(process.argv[2], "utf8"));
process.stdout.write(JSON.stringify(q.map((r) => doorAtPlatform(new Track(r.track), r.face, r.s, r.reversed, r.tc, r.leaf, r.sill))));
