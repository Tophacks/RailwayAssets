// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// Test runner: node run_station.mjs <query.json>; query = {layout, throat, pos, cases: [{route, s_front | null, speed}]}.
import { readFileSync } from "node:fs";
import { Track } from "../js/track.js";
import { stationTracks, stopAtPlatform, doorStates } from "../js/station.js";

const q = JSON.parse(readFileSync(process.argv[2], "utf8"));
const tracks = stationTracks(q.layout, q.throat);
const out = q.cases.map((c) => {
  const def = Object.values(tracks).find((t) => t.route === c.route), track = new Track(def);
  const sFront = c.s_front ?? stopAtPlatform(q.pos, def.faces);
  return { s_front: sFront, route_faces: def.faces.map((f) => [f.id, f.s0, f.s1]), ...doorStates(track, q.pos, sFront, def.faces, c.speed) };
});
process.stdout.write(JSON.stringify(out));
