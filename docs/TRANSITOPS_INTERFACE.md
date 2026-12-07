# TransitOps interface (consumer contract)

TransitOps vendors an allow-list of RailwayAssets files verbatim and checks them by hash. This page lists what each
request added, which files to import, the schema/contract versions, and compatibility notes. Rule kept throughout:
**existing files, schemas and GLB node names stay as they were**; new capability arrives in new files or as optional,
additive JSON keys. Validation labels: *mathematically verified* (closed-form checks), *software validated*
(automated consistency and cross-language tests), *not empirically validated* (no measured data).

## 1. Vehicle doors (Venture coach and cab car)
* Files: `exports/glb/via-rail.siemens-venture-{coach,cab-car}.doors.lod{0,1,2}.glb` (new), `viewer/js/doors.js` (new),
  `assets/vehicles/via-rail.siemens-venture-{coach,cab-car}/metadata.json` (additive keys `doors`, `variants`,
  components of kind `door_leaf`), specs `specifications/vehicles/via-rail.siemens-venture-{coach,cab-car}.json`
  (additive group `doors`), `schemas/vehicle-spec.schema.json` (optional `doors` group).
* The approved `.lod*.glb` files are byte-identical (approval digests unchanged). The doors GLBs contain every node of the
  approved GLB plus `VCOACH_door_L_1`, `VCOACH_door_R_1` (`VCAB_…` for the cab car), each with a `_trim` child.
* Contract `doors.contract_version` 1.0.0: animate the leaf node's **translation only**:
  `t(p) = rest + plug_delta·min(p/f,1) + (open_delta − plug_delta)·max(0,(p−f)/(1−f))`, p ∈ [0,1], f = `plug_phase_fraction`.
  All vectors are given in glTF (`*_gltf`) and Blender (`*_blender`) frames. `doorTranslation()` and `stepDoor()` in
  `viewer/js/doors.js` implement it; `nominal_open_time_s` 3.0 / `nominal_close_time_s` 3.5 are ASSUMED.
* Passenger door sides: both (`L` = left facing the No. 1 / +X end = glTF −Z; `R` = glTF +Z). One leaf per side at the
  No. 2 (−X) end. Clear width 0.864 m and sill (floor) height 1.296 m are data-sheet values; leaf height, plug travel,
  slide direction and timings are estimated/assumed (spec `doors` group carries status per value).
* SCV-42: not done (optional; it has crew doors only).
* Labels: software validated (tests/assets/test_doors.py); kinematics not empirically validated; visual status of the
  doors variant AWAITING VISUAL REVIEW (renders/venture-doors/).
