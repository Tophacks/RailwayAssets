// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// node run_train_position.mjs queries.json -> for each {track, pos, s_front, orientation, faces, door?}: place, doors, summaries
import { readFileSync } from "node:fs";
import { Track } from "../js/track.js";
import * as tp from "../js/train_position.js";
const q = JSON.parse(readFileSync(process.argv[2], "utf8"));
process.stdout.write(JSON.stringify(q.map((r) => {
  const t = new Track(r.track);
  return { place: tp.placeTrain(t, r.pos, r.s_front, r.orientation), doors: tp.doorPositions(t, r.pos, r.s_front, r.faces, r.orientation),
           summary: r.faces.map((f) => tp.platformSummary(t, r.pos, r.s_front, f, r.orientation)),
           lead: tp.sFrontForLeadingEnd(r.pos, 400, 1, r.orientation), centred: tp.sFrontCentredOn(r.pos, r.faces[0], r.orientation),
           door: r.door ? tp.sFrontForDoor(t, r.pos, r.door[0], r.door[1], r.door[2], r.orientation) : null };
})));
