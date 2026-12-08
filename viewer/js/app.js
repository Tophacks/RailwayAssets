// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// RailwayAssets viewer + physics lab. Serve the repository root (python -m http.server) and open /viewer/.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { TrainL1JS } from "./physics_l1.js";
import { Track, vehiclePose, drawStations } from "./track.js";
import { stationTracks, stopAtPlatform, doorStates } from "./station.js";
import { doorTranslation, stepDoor } from "./doors.js";

const ROOT = "..";
const TERMINAL = "../assets/stations/terminal.generic-union-style";
let consistId = "via-rail.venture-standard-6", pos = null;
const $ = (id) => document.getElementById(id);

// ------------------------------------------------------------------ scene
const host = $("scene");
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.AgXToneMapping;
renderer.shadowMap.enabled = true;
host.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc9d3dc);
scene.fog = new THREE.Fog(0xc9d3dc, 120, 600);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
const sun = new THREE.DirectionalLight(0xffffff, 2.2);
sun.position.set(30, 40, 20); sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -170, right: 170, top: 170, bottom: -170, near: 1, far: 300 });
scene.add(sun, sun.target);
scene.add(new THREE.HemisphereLight(0xdfe8f0, 0x4a4a40, 0.6));
const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 2000);
camera.position.set(12, 5, 17);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(-6, 2, 0);

// track: rails, ties, ballast swept along the selected alignment (viewer/data/tracks.json, js/track.js).
// World (x east, y north, z up) -> three.js (x, z, -y), the glTF frame; top of rail at height 0.
let sStart = 200;                          // chainage of the front coupler face when the lab position is 0
const GAUGE = 1.435;
let trackGroup = null, track = null, trackDef = null, tracksData = null, stationDefs = {}, terminalScene = null;
const W3 = (x, y, h = 0) => new THREE.Vector3(x, h, -y);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(12000, 12000), new THREE.MeshStandardMaterial({ color: 0x55603f, roughness: 1 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = -0.8; ground.receiveShadow = true; scene.add(ground);

// a prism swept along the track: cross-section given as [lateral, height] pairs (left of track = +lateral)
function sweep(stations, section, material, tr = track) {
  const pos = [], idx = [], m = section.length;
  for (const s of stations) {
    const p = tr.at(s), nx = -Math.sin(p.heading), ny = Math.cos(p.heading);
    for (const [l, h] of section) pos.push(p.x + nx * l, h, -(p.y + ny * l));
  }
  for (let i = 0; i < stations.length - 1; i++)
    for (let j = 0; j < m - 1; j++) {
      const a = i * m + j, b = a + 1, c = a + m, d = c + 1;
      idx.push(a, c, b, b, c, d);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const mesh = new THREE.Mesh(g, material); mesh.receiveShadow = true; return mesh;
}

const railMat = new THREE.MeshStandardMaterial({ color: 0x6b5a4c, metalness: 0.6, roughness: 0.6, side: THREE.DoubleSide });
const ballastMat = new THREE.MeshStandardMaterial({ color: 0x5c5955, roughness: 1 });
function railsAndBallast(tr) {
  const st = drawStations(tr);
  for (const sg of [1, -1]) {
    const c = sg * (GAUGE / 2 + 0.035);
    trackGroup.add(sweep(st, [[c + 0.035, -0.17], [c + 0.035, 0], [c - 0.035, 0], [c - 0.035, -0.17]], railMat, tr));
  }
  trackGroup.add(sweep(st, [[2.6, -0.82], [1.55, -0.42], [-1.55, -0.42], [-2.6, -0.82]], ballastMat, tr));
}

async function buildTrack(key) {
  trackDef = tracksData.tracks[key] || stationDefs[key];
  track = new Track(trackDef);
  if (trackGroup) scene.remove(trackGroup);
  trackGroup = new THREE.Group(); scene.add(trackGroup);
  railsAndBallast(track);
  if (trackDef.faces) {
    // terminal: every throat route (they share the approach and the platform tracks) and the platform GLB, which
    // is in the same world frame as the routes (assets/stations/terminal.generic-union-style/layout.n6.json)
    for (const d of Object.values(stationDefs)) if (d !== trackDef) railsAndBallast(new Track(d));
    if (!terminalScene) terminalScene = (await loader.loadAsync(`${ROOT}/${layout.glb.file}`)).scene;
    const t = terminalScene.clone();
    t.traverse((o) => { if (o.isMesh) { o.receiveShadow = true; o.castShadow = true; } });
    trackGroup.add(t);
  }
  sStart = (trackDef.faces && pos && stopAtPlatform(pos, trackDef.faces)) ?? 200;
  if (train) newTrain();
  const n = Math.floor(track.length / 0.61);
  const ties = new THREE.InstancedMesh(new THREE.BoxGeometry(0.28, 0.23, 2.59), new THREE.MeshStandardMaterial({ color: 0x8d8a84, roughness: 0.9 }), n);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), up = new THREE.Vector3(0, 1, 0);
  for (let i = 0; i < n; i++) {
    const p = track.at(i * 0.61);
    ties.setMatrixAt(i, m.compose(W3(p.x, p.y, -0.3), q.setFromAxisAngle(up, p.heading), one));
  }
  ties.receiveShadow = true; trackGroup.add(ties);
  const postGeo = new THREE.BoxGeometry(0.1, 1.2, 0.1);
  for (let k = 0; k <= track.length; k += 100) {
    const p = track.at(k);
    const post = new THREE.Mesh(postGeo, new THREE.MeshStandardMaterial({ color: k % 1000 ? 0xdddddd : 0xe0a400 }));
    post.position.copy(W3(p.x - 3.2 * Math.sin(p.heading), p.y + 3.2 * Math.cos(p.heading), -0.2)); trackGroup.add(post);
  }
  $("trackinfo").textContent = `${track.name} · ${(track.length / 1000).toFixed(3)} km${track.closed ? " loop" : ""}` +
    (trackDef.faces ? `\nplatform faces ${trackDef.faces.map((f) => f.id).join(", ")} · s ${trackDef.faces[0].s0.toFixed(1)}–${trackDef.faces[0].s1.toFixed(1)} m` : "");
  placeTrain(true);
}

// ------------------------------------------------------------------ assets (whole consist)
// One glTF per vehicle type and LOD; each vehicle is a clone (shared geometry + role materials),
// placed at its centre relative to the front coupler face (viewer/data/<consist>.json, from the
// same consist specification the physics uses) and turned 180 deg when the consist marks it reversed.
let trainGroup = null, finishes = null, wheelNodes = [], metas = {}, placed = [], lastLead = null;
const loader = new GLTFLoader();
const roleMaterials = new Map();

async function loadJSON(p) { const r = await fetch(p); if (!r.ok) throw new Error(`${p}: ${r.status}`); return r.json(); }

function linearColor(c) { return new THREE.Color().setRGB(c[0], c[1], c[2], THREE.LinearSRGBColorSpace); }

async function applyLivery(id) {
  const liv = await loadJSON(`${ROOT}/specifications/liveries/${id}.json`);
  for (const [role, mats] of roleMaterials) {
    const fin = liv.roles?.[role] || finishes.default_role_finish[role];
    const f = fin && finishes.finishes[fin];
    if (!f) continue;
    for (const m of mats) {
      m.color = linearColor(f.color);
      m.metalness = f.metallic ?? 0; m.roughness = f.roughness ?? 0.5;
      if ("clearcoat" in m) { m.clearcoat = f.coat ?? 0; m.clearcoatRoughness = f.coat_roughness ?? 0.1; }
      m.needsUpdate = true;
    }
  }
}

async function loadLOD(lod) {
  const only = $("show").value === "loco";
  const vehicles = only ? data.vehicles.slice(0, 1) : data.vehicles;
  const ids = [...new Set(vehicles.map((v) => v.spec))];
  const scenes = {};
  await Promise.all(ids.map(async (id) => {
    // the doors variant where there is one (door leaves / panels as nodes), otherwise the base GLB
    const dv = metas[id].variants?.find((x) => x.id === "doors")?.lods.find((x) => x.level === lod);
    scenes[id] = (await loader.loadAsync(`${ROOT}/${dv ? dv.file : `exports/glb/${id}.lod${lod}.glb`}`)).scene;
  }));
  if (trainGroup) scene.remove(trainGroup);
  trainGroup = new THREE.Group();
  roleMaterials.clear(); wheelNodes = []; placed = [];
  for (const v of vehicles) {
    const veh = scenes[v.spec].clone();
    const sk = Object.fromEntries(metas[v.spec].sockets.map((k) => [k.id, k.position]));
    const bogies = {}, doors = {}, md = metas[v.spec].doors;
    if (md) for (const leaf of md.leaves) {
      const node = veh.getObjectByName(leaf.node);
      if (!node) continue;
      const mats = [];
      node.traverse((o) => {                      // own materials, so a highlight touches only this doorway
        if (!o.isMesh) return;
        o.material = Array.isArray(o.material) ? o.material.map((m) => m.clone()) : o.material.clone();
        for (const m of [o.material].flat()) if (m.emissive) mats.push(m);
      });
      const anim = (leaf.panels && leaf.panels.length ? leaf.panels : [leaf])
        .map((n) => ({ spec: n, node: veh.getObjectByName(n.node) })).filter((a) => a.node);
      doors[leaf.node] = { leaf, mats, anim, p: 0, hl: null };
    }
    veh.traverse((o) => { const b = /_bogie_([AB])$/.exec(o.name); if (b) bogies[b[1]] = { node: o, y0: o.rotation.y }; });
    placed.push({ v, veh, tc: sk.bogie_A_pivot[0] - sk.bogie_B_pivot[0], bogies, doors, md });
    const r = metas[v.spec].components.find((c) => c.kind === "wheelset_pivot").rolling_radius;
    veh.traverse((o) => {
      if (o.isMesh) {
        o.castShadow = true; o.receiveShadow = true;
        const ms = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of ms) { if (!roleMaterials.has(m.name)) roleMaterials.set(m.name, new Set()); roleMaterials.get(m.name).add(m); }
      }
      if (/_axle\d$/.test(o.name)) wheelNodes.push({ node: o, r, sgn: v.reversed ? -1 : 1 });
    });
    trainGroup.add(veh);
  }
  scene.add(trainGroup);
  placeTrain(true);
  await applyLivery($("livery").value);
  $("assetinfo").innerHTML = ids.map((id) => {
    const m = metas[id], L = m.lods.find((x) => x.level === lod);
    const n = vehicles.filter((v) => v.spec === id).length;
    return `<span class="badge">${m.status}</span> ${n > 1 ? n + " × " : ""}${m.name}\n` +
      `  LOD${lod}: ${L.triangles.toLocaleString()} triangles · ${m.dimensions.length.toFixed(3)} × ${m.dimensions.width.toFixed(3)} × ${m.dimensions.height.toFixed(2)} m`;
  }).join("\n");
}

// ------------------------------------------------------------------ physics
let data, train, trace = [], running = true;
function newTrain() {
  train = new TrainL1JS(data, { gradient: Number($("grade").value) / 1000, rail: $("rail").value, dt: 0.1 });
  trace = []; $("emerg").classList.remove("on");
  applyControls();
}
function applyControls() {
  train.rail = $("rail").value;
  train.gradient = Number($("grade").value) / 1000;
  train.setThrottle(Number($("throttle").value));
  if (!$("emerg").classList.contains("on")) train.setBrake(Number($("brake").value));
  train.setDynamicBrake(Number($("dynbrake").value));
  for (const id of ["throttle", "brake", "dynbrake"]) $(id + "_o").textContent = Math.round(Number($(id).value) * 100) + "%";
}
for (const id of ["throttle", "brake", "dynbrake", "rail", "grade"]) $(id).addEventListener("input", applyControls);
$("emerg").onclick = () => { const on = !$("emerg").classList.contains("on"); $("emerg").classList.toggle("on", on); train.emergency(on); if (!on) applyControls(); };
$("reset").onclick = () => { newTrain(); placeTrain(true); };
$("csv").onclick = () => {
  const head = "t_s,s_m,v_m_s,a_m_s2,traction_N,friction_brake_N,dynamic_brake_N,fuel_kg\n";
  const blob = new Blob([head + trace.map((r) => r.join(",")).join("\n")], { type: "text/csv" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "railwayassets_lab.csv"; a.click();
};

function readout() {
  const f = train.last, e = train.energy();
  const rows = [
    ["Time", `${train.t.toFixed(1)} s`], ["Speed", `${(train.velocity * 3.6).toFixed(1)} km/h`],
    ["Acceleration", `${train.acc.toFixed(3)} m/s²`], ["Distance", `${(train.position / 1000).toFixed(3)} km`],
    ["Traction / demand", `${(f.traction / 1e3).toFixed(0)} / ${(f.traction_demand / 1e3).toFixed(0)} kN`],
    ["Adhesion limit", `${(f.adhesion_limit / 1e3).toFixed(0)} kN${f.slip ? " · SLIP" : ""}`],
    ["Friction brake", `${(f.friction_brake / 1e3).toFixed(0)} kN${f.slide ? " · WSP" : ""}`],
    ["Dynamic brake", `${(f.dynamic_brake / 1e3).toFixed(0)} kN`],
    ["Resistance", `${((f.mechanical + f.aero) / 1e3).toFixed(1)} kN`], ["Gradient force", `${(f.gravity / 1e3).toFixed(1)} kN`],
    ["Engine power", `${(f.engine_power / 1e6).toFixed(2)} MW`], ["Fuel used", `${(e.fuel_mass / 0.835).toFixed(1)} L`],
  ];
  $("readout").innerHTML = rows.map(([a, b]) => `<tr><td>${a}</td><td>${b}</td></tr>`).join("");
}

function chart() {
  const c = $("chart"), g = c.getContext("2d"), W = c.width, H = c.height;
  g.clearRect(0, 0, W, H);
  g.strokeStyle = "#2a2f36"; g.fillStyle = "#9aa3ad"; g.font = "10px system-ui";
  for (let v = 0; v <= 200; v += 50) { const y = H - 14 - (v / 210) * (H - 24); g.beginPath(); g.moveTo(28, y); g.lineTo(W, y); g.stroke(); g.fillText(v, 4, y + 3); }
  if (trace.length < 2) return;
  const t0 = Math.max(0, train.t - 600), span = Math.max(60, train.t - t0);
  g.strokeStyle = "#e0a400"; g.lineWidth = 1.5; g.beginPath();
  let first = true;
  for (const r of trace) {
    if (r[0] < t0) continue;
    const x = 28 + ((r[0] - t0) / span) * (W - 30), y = H - 14 - (r[2] * 3.6 / 210) * (H - 24);
    first ? g.moveTo(x, y) : g.lineTo(x, y); first = false;
  }
  g.stroke(); g.fillText("speed [km/h], last 10 min", 32, 10);
}

// Each vehicle body sits on the chord between its bogie pivots (vehiclePose), bogies follow the track tangent.
// The lab position is the front coupler face of vehicle 0; vehicle centres are offsets from it (consist data).
function placeTrain(jump) {
  if (!track || !trainGroup) return;
  const sFront = sStart + (train ? train.position : 0);
  for (const { v, veh, tc, bogies } of placed) {
    const p = vehiclePose(track, sFront + v.centre, tc);
    veh.position.copy(W3(p.x, p.y));
    veh.rotation.y = p.yaw + (v.reversed ? Math.PI : 0);
    // bogie A is at the vehicle's local +x: the leading pivot unless the vehicle runs reversed
    if (bogies.A) bogies.A.node.rotation.y = bogies.A.y0 + p.bogieYaw[v.reversed ? 1 : 0];
    if (bogies.B) bogies.B.node.rotation.y = bogies.B.y0 + p.bogieYaw[v.reversed ? 0 : 1];
  }
  const lead = placed[0].veh.position.clone();
  if (!jump && lastLead) {
    const d = lead.clone().sub(lastLead);
    camera.position.add(d); controls.target.add(d);
  } else {
    // frame the train from its outside, a little ahead of the leading cab
    const h = track.at(sFront).heading;
    controls.target.copy(lead).add(new THREE.Vector3(-6 * Math.cos(h), 2, 6 * Math.sin(h)));
    camera.position.copy(lead).add(new THREE.Vector3(12 * Math.cos(h) + 17 * Math.sin(h), 5, -12 * Math.sin(h) + 17 * Math.cos(h)));
  }
  sun.target.position.copy(lead); sun.position.copy(lead).add(new THREE.Vector3(60, 80, 40));
  lastLead = lead;
}

// Door highlighting (station.js): doors alongside a platform face while the train is stopped; "Open doors" opens
// only those (doors.js contract), and every door closes once the train moves.
const HL = { board: new THREE.Color(0x1f9d4a), partial: new THREE.Color(0xd08a00) };
function updateDoors(dt) {
  if (!track || !placed.length || !pos) return;
  const faces = trackDef?.faces || [];
  const sFront = sStart + (train ? train.position : 0);
  const st = doorStates(track, pos, sFront, faces, train ? train.velocity : 0);
  const want = $("opendoors").checked;
  const byKey = new Map(st.doors.map((d) => [`${d.vehicle}|${d.leaf}`, d]));
  placed.forEach(({ doors, md }, i) => {            // placed[i] is consist vehicle i (same order as pos.vehicles)
    for (const [name, D] of Object.entries(doors)) {
      const d = byKey.get(`${i}|${name}`);
      const hl = d ? d.highlight : null;
      if (hl !== D.hl) {
        for (const m of D.mats) { m.emissive = hl ? HL[hl] : new THREE.Color(0); m.emissiveIntensity = hl ? 0.6 : 1; }
        D.hl = hl;
      }
      const target = want && hl === "board" ? 1 : 0;
      if (D.p !== target) {
        D.p = stepDoor(md, D.p, target, dt);
        for (const a of D.anim) a.node.position.fromArray(doorTranslation(md, a.spec, D.p));
      }
    }
  });
  const sel = st.doors.filter((d) => d.highlight);
  const gap = sel.map((d) => d.lateral_gap), step = sel.map((d) => d.step_height);
  const rng = (a) => (a.length ? `${Math.min(...a).toFixed(3)}–${Math.max(...a).toFixed(3)} m` : "–");
  $("doorinfo").textContent = !faces.length ? "No platforms on this track."
    : !st.stopped ? `Moving: no doors highlighted (${st.doors.filter((d) => d.status === "at_platform").length} doorways currently alongside a platform).`
    : `Stopped. Doors at platform: ${st.board}` + (st.partial ? ` · partly: ${st.partial}` : "") +
      ` · off platform: ${st.doors.length - st.board - st.partial}\nfaces ${st.faces.join(", ") || "–"}\n` +
      `gap to edge ${rng(gap)} · step down ${rng(step)}`;
}

// ------------------------------------------------------------------ loop
const clock = new THREE.Clock();
let acc = 0, lastSample = -1;
function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
}
addEventListener("resize", resize);

function frame() {
  const dtw = Math.min(clock.getDelta(), 0.1);
  if (train && running) {
    acc += dtw * Number($("speedup").value);
    let n = 0;
    while (acc >= train.dt && n < 400) {
      const v0 = train.velocity;
      train.step(); acc -= train.dt; n++;
      const ds = (train.velocity + v0) * 0.5 * train.dt;
      for (const w of wheelNodes) w.node.rotateZ(-w.sgn * ds / w.r);
      if (Math.floor(train.t) !== lastSample) {
        lastSample = Math.floor(train.t);
        const f = train.last;
        trace.push([train.t.toFixed(1), train.position.toFixed(3), train.velocity.toFixed(4), train.acc.toFixed(4),
          f.traction.toFixed(0), f.friction_brake.toFixed(0), f.dynamic_brake.toFixed(0), train.energy().fuel_mass.toFixed(3)]);
      }
    }
    placeTrain(false);
    readout(); chart();
  }
  updateDoors(dtw);
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}

let layout = null, throat = null;
async function loadConsist(id) {
  consistId = id;
  [data, pos] = await Promise.all([loadJSON(`data/${id}.json`), loadJSON(`data/${id}.positioning.json`)]);
  for (const s of new Set(data.vehicles.map((v) => v.spec)))
    metas[s] = metas[s] || await loadJSON(`${ROOT}/assets/vehicles/${s}/metadata.json`);
  $("consistname").textContent = data.name;
  await loadLOD(Number($("lod").value));
}

async function main() {
  resize();
  [finishes, tracksData, layout, throat] = await Promise.all([loadJSON("data/finishes.json"), loadJSON("data/tracks.json"),
    loadJSON(`${TERMINAL}/layout.n6.json`), loadJSON(`${TERMINAL}/throat.n6.json`)]);
  stationDefs = stationTracks(layout, throat);
  $("track").innerHTML = [...Object.entries(tracksData.tracks), ...Object.entries(stationDefs)]
    .map(([k, t]) => `<option value="${k}">${t.name}</option>`).join("");
  $("track").value = "oval600";
  await loadConsist($("consist").value);
  await buildTrack($("track").value);
  $("track").onchange = () => buildTrack($("track").value);
  $("lod").onchange = () => loadLOD(Number($("lod").value));
  $("show").onchange = () => loadLOD(Number($("lod").value));
  $("consist").onchange = async () => { await loadConsist($("consist").value); await buildTrack($("track").value); };
  $("livery").onchange = () => applyLivery($("livery").value);
  newTrain();
  frame();
}
main().catch((e) => { $("assetinfo").textContent = "Error: " + e.message; console.error(e); });
