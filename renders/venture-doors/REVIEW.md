# Review — Venture doors variant (coach and cab car)

Status: **AWAITING VISUAL REVIEW**. The founder-approved Venture exports are unchanged (byte-identical); this is an
additional export, `exports/glb/<asset>.doors.lod{0,1,2}.glb`, in which each passenger door leaf is its own node
(`VCOACH_door_L_1`, `VCOACH_door_R_1`, `VCAB_door_L_1`, `VCAB_door_R_1`) cut out of the body along exact planes.

Renders (Cycles CPU, `scripts/render_venture_doors.py`, settings in render_manifest.json), viewed by the generating agent:
* `coach_L_p0.0` closed, `coach_L_p0.2` end of plug-out, `coach_L_p1.0` fully open (left side);
* `coach_R_p1.0`, `cab_car_R_p1.0` fully open (right side); `cab_car_R_p0.0` closed;
* `coach_L_lod2_p1.0` LOD2 fully open.

Known differences / limitations
1. Door kinematics are ASSUMED: plug out 50 mm, then slide by the leaf width toward the car centre (+X), over the
   adjacent body side. The real mechanism, direction and timings are not published (spec `doors` group).
2. The opening shows a dark door well / interior proxy; no vestibule, steps or floor detail.
3. The leaf is a 30 mm shell cut from the body surface; the leaf edge seam is visible when closed.
4. LOD2 has no interior proxy (unchanged from the approved LOD2), so windows are see-through at LOD2.
5. One leaf per side at the No. 2 end, as in the approved model (inferred from photographs).
