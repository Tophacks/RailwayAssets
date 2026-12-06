// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// RailwayAssets viewer + physics lab. Serve the repository root (python -m http.server) and open /viewer/.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { TrainL1JS } from "./physics_l1.js";

const ROOT = "..";
const CONSIST = "via-rail.venture-standard-6";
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
Object.assign(sun.shadow.camera, { left: -150, right: 30, top: 40, bottom: -40, near: 1, far: 200 });
scene.add(sun, sun.target);
scene.add(new THREE.HemisphereLight(0xdfe8f0, 0x4a4a40, 0.6));
const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 2000);
camera.position.set(12, 5, 17);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(-6, 2, 0);

// track: rails + ties (glTF frame: x along track, y up, z = -Blender y), top of rail y = 0
const trackGroup = new THREE.Group(); scene.add(trackGroup);
const TRACK_LEN = 2400, GAUGE = 1.435;
{
  const railMat = new THREE.MeshStandardMaterial({ color: 0x6b5a4c, metalness: 0.6, roughness: 0.6 });
  for (const s of [1, -1]) {
    const r = new THREE.Mesh(new THREE.BoxGeometry(TRACK_LEN, 0.17, 0.07), railMat);
    r.position.set(TRACK_LEN / 2 - 200, -0.085, s * (GAUGE / 2 + 0.035)); r.receiveShadow = true; trackGroup.add(r);
  }
  const tieGeo = new THREE.BoxGeometry(0.28, 0.23, 2.59);
  const tieMat = new THREE.MeshStandardMaterial({ color: 0x8d8a84, roughness: 0.9 });
  const n = Math.floor(TRACK_LEN / 0.61);
  const ties = new THREE.InstancedMesh(tieGeo, tieMat, n);
  const m = new THREE.Matrix4();
  for (let i = 0; i < n; i++) { m.makeTranslation(-200 + i * 0.61, -0.3, 0); ties.setMatrixAt(i, m); }
  ties.receiveShadow = true; trackGroup.add(ties);
  const ballast = new THREE.Mesh(new THREE.BoxGeometry(TRACK_LEN, 0.4, 3.4), new THREE.MeshStandardMaterial({ color: 0x5c5955, roughness: 1 }));
  ballast.position.set(TRACK_LEN / 2 - 200, -0.62, 0); ballast.receiveShadow = true; trackGroup.add(ballast);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(6000, 6000), new THREE.MeshStandardMaterial({ color: 0x55603f, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -0.8; ground.receiveShadow = true; scene.add(ground);
  // kilometre posts
  for (let k = 0; k <= TRACK_LEN; k += 100) {
    const p = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1.2, 0.1), new THREE.MeshStandardMaterial({ color: k % 1000 ? 0xdddddd : 0xe0a400 }));
    p.position.set(k, -0.2, -3.2); trackGroup.add(p);
  }
}

// ------------------------------------------------------------------ assets (whole consist)
// One glTF per vehicle type and LOD; each vehicle is a clone (shared geometry + role materials),
// placed at its centre relative to the front coupler face (viewer/data/<consist>.json, from the
// same consist specification the physics uses) and turned 180 deg when the consist marks it reversed.
let trainGroup = null, finishes = null, wheelNodes = [], metas = {};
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
    scenes[id] = (await loader.loadAsync(`${ROOT}/exports/glb/${id}.lod${lod}.glb`)).scene;
  }));
  if (trainGroup) scene.remove(trainGroup);
  trainGroup = new THREE.Group();
  roleMaterials.clear(); wheelNodes = [];
  for (const v of vehicles) {
    const veh = scenes[v.spec].clone();
    veh.position.x = v.centre;
    if (v.reversed) veh.rotation.y = Math.PI;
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
  trainGroup.position.x = train ? train.position : 0;
  scene.add(trainGroup);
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
$("reset").onclick = () => newTrain();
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
    if (trainGroup) {
      // train position = front coupler face of vehicle 0; vehicle centres are offsets from it
      const x = train.position;
      const dx = x - trainGroup.position.x;
      trainGroup.position.x = x;
      camera.position.x += dx; controls.target.x += dx;
      sun.position.x += dx; sun.target.position.x += dx;
    }
    readout(); chart();
  }
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}

async function main() {
  resize();
  [finishes, data] = await Promise.all([loadJSON("data/finishes.json"), loadJSON(`data/${CONSIST}.json`)]);
  for (const id of new Set(data.vehicles.map((v) => v.spec))) metas[id] = await loadJSON(`${ROOT}/assets/vehicles/${id}/metadata.json`);
  $("consistname").textContent = data.name;
  await loadLOD(0);
  $("lod").onchange = () => loadLOD(Number($("lod").value));
  $("show").onchange = () => loadLOD(Number($("lod").value));
  $("livery").onchange = () => applyLivery($("livery").value);
  newTrain();
  frame();
}
main().catch((e) => { $("assetinfo").textContent = "Error: " + e.message; console.error(e); });
