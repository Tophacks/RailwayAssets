// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// node run_payload.mjs '<lab data json>' '<payload array json>' -> withPayload(data, payload)
import { withPayload } from "../js/physics_l1.js";
process.stdout.write(JSON.stringify(withPayload(JSON.parse(process.argv[2]), JSON.parse(process.argv[3]))));
