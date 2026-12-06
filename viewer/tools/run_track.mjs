// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// Evaluate viewer/js/track.js for the cross-check test: node run_track.mjs tracks.json queries.json
import { readFileSync } from "node:fs";
import { Track, vehiclePose } from "../js/track.js";
const tracks = JSON.parse(readFileSync(process.argv[2], "utf8")).tracks;
const q = JSON.parse(readFileSync(process.argv[3], "utf8"));
const out = q.map(({ track, s, tc }) => {
  const t = new Track(tracks[track]);
  return { point: t.at(s), pose: tc ? vehiclePose(t, s, tc) : null };
});
process.stdout.write(JSON.stringify(out));
