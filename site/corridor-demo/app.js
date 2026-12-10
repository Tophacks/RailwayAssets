// SPDX-License-Identifier: CC-BY-NC-SA-4.0
// Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
// Browser playback of a recorded autonomous corridor run (data/run-*.json from scripts/run_corridor_sim.py).
// Spatial chunking: track is built per 2 km tile (merged ribbons), sleepers are instanced lazily near the camera, tiles outside the
// view/distance are culled; stations and trains switch GLB LOD by distance and far trains become markers.
// Failures never produce a black screen: they are listed in the Diagnostics panel and the schematic/timeline keep working.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const $ = (id) => document.getElementById(id);
const diag = [];
const stats = { glb_ok: 0, glb_failed: 0, tiles: 0, tiles_visible: 0, sleeper_tiles: 0 };
function note(m) { diag.push(m); if (diag.length > 80) diag.shift(); $("diag").textContent = diag.join("\n"); }
function fail(m) { note("ERROR " + m); const f = $("fail"); f.hidden = false; f.textContent = (f.textContent ? f.textContent + "\n" : "") + m; }
addEventListener("error", (e) => fail("JS error: " + e.message));
addEventListener("unhandledrejection", (e) => fail("Unhandled: " + (e.reason && e.reason.message || e.reason)));

const ROOT = "./assets";                                  // repository root (serve it: python -m http.server from the repo root)
const W3 = (x, y, h = 0) => new THREE.Vector3(x, h, -y);
const TILE = 2000, GAUGE = 1.435;

// ---------------------------------------------------------------------------------------------- look (illustrative only: no terrain data)
function skyDome(horizon) {
  const g = new THREE.SphereGeometry(50000, 32, 16);
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color(0x6f9bc8) }, bottom: { value: new THREE.Color(horizon) } },
    vertexShader: "varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: "uniform vec3 top; uniform vec3 bottom; varying vec3 vP; void main(){ float h = clamp(vP.y * 2.2, 0.0, 1.0); gl_FragColor = vec4(mix(bottom, top, pow(h, 0.8)), 1.0); }" });
  const sky = new THREE.Mesh(g, m); sky.renderOrder = -1; sky.frustumCulled = false;
  sky.onBeforeRender = (r, s, cam) => sky.position.copy(cam.position);
  return sky;
}
function fieldTexture() {                     // generic patchwork of fields (decoration, not land-use data)
  const c = document.createElement("canvas"); c.width = c.height = 1024; const x = c.getContext("2d");
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const tones = ["#5f7046", "#687a4b", "#56683f", "#74814f", "#6b7445", "#5b6b44", "#7a8456"];
  x.fillStyle = tones[0]; x.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 70; i++) { x.fillStyle = tones[Math.floor(rnd() * tones.length)]; x.fillRect(rnd() * 1024, rnd() * 1024, 80 + rnd() * 260, 60 + rnd() * 220); }
  for (let i = 0; i < 9000; i++) { x.fillStyle = `rgba(30,40,20,${rnd() * 0.08})`; x.fillRect(rnd() * 1024, rnd() * 1024, 2, 2); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(130, 130); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return t;
}

// ---------------------------------------------------------------------------------------------- renderer (may fail: diagnostics only)
let renderer = null, scene = null, camera = null, controls = null;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  $("scene").appendChild(renderer.domElement);
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  scene = new THREE.Scene();
  const HORIZON = 0xd8e0e6;
  scene.background = new THREE.Color(HORIZON);
  scene.fog = new THREE.Fog(HORIZON, 2500, 16000);
  scene.add(skyDome(HORIZON));
  scene.add(new THREE.HemisphereLight(0xe4eef8, 0x55603f, 1.25));
  const sun = new THREE.DirectionalLight(0xfff4e0, 2.3); sun.position.set(-400, 600, 250); scene.add(sun);
  camera = new THREE.PerspectiveCamera(45, 1, 0.5, 60000);
  camera.position.set(0, 400, 600);
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.maxPolarAngle = Math.PI * 0.495;      // never look from below the ground
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(400000, 400000), new THREE.MeshStandardMaterial({ map: fieldTexture(), roughness: 1 }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -0.4; scene.add(ground);
  note("WebGL renderer created");
} catch (e) {
  fail("WebGL unavailable: " + e.message + " (schematic, timeline and event log still work)");
  renderer = null;
}

// ---------------------------------------------------------------------------------------------- data
let geom = null, runs = null, run = null;
async function getJSON(p) { const r = await fetch(p); if (!r.ok) throw new Error(`${p}: HTTP ${r.status}`); return r.json(); }

// ---------------------------------------------------------------------------------------------- track tiles
const trackTiles = new Map();
const matBallast = renderer && new THREE.MeshStandardMaterial({ color: 0x8a8378, roughness: 1 });
const matRail = renderer && new THREE.MeshStandardMaterial({ color: 0x3b3f44, metalness: 0.6, roughness: 0.5 });
const matTie = renderer && new THREE.MeshStandardMaterial({ color: 0x5a4a3a, roughness: 1 });
const tieGeom = renderer && new THREE.BoxGeometry(0.26, 0.18, 2.6);

function ribbon(poly, off, width, y, pos, idx) {
  const n = poly.length / 2; if (n < 2) return;
  const base = pos.length / 3;
  for (let i = 0; i < n; i++) {
    const i0 = Math.max(0, i - 1), i1 = Math.min(n - 1, i + 1);
    let dx = poly[2 * i1] - poly[2 * i0], dy = poly[2 * i1 + 1] - poly[2 * i0 + 1];
    const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
    const nx = -dy, ny = dx, x = poly[2 * i], yy = poly[2 * i + 1];
    for (const o of [off - width / 2, off + width / 2]) pos.push(x + nx * o, y, -(yy + ny * o));
  }
  for (let i = 0; i < n - 1; i++) { const a = base + 2 * i; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
}

function buildTracks() {
  const polysByTile = new Map();
  for (const e of Object.values(geom.edges)) {
    const p = e.pts; let cur = null, ck = null;
    for (let i = 0; i < p.length; i += 2) {
      const k = Math.floor(p[i] / TILE) + "," + Math.floor(p[i + 1] / TILE);
      if (k !== ck) {
        if (cur && i >= 2) cur.push(p[i], p[i + 1]);                 // close the old tile's polyline at the boundary
        ck = k; cur = i >= 2 ? [p[i - 2], p[i - 1]] : [];            // start the new one from the previous point
        if (!polysByTile.has(k)) polysByTile.set(k, []);
        polysByTile.get(k).push(cur);
      }
      cur.push(p[i], p[i + 1]);
    }
  }
  for (const [k, polys] of polysByTile) {
    const [tx, ty] = k.split(",").map(Number);
    const group = new THREE.Group(); group.userData = { cx: (tx + 0.5) * TILE, cy: (ty + 0.5) * TILE, polys };
    if (renderer) {
      const bp = [], bi = [], rp = [], ri = [];
      for (const poly of polys) {
        ribbon(poly, 0, 3.6, -0.3, bp, bi);
        ribbon(poly, GAUGE / 2 + 0.04, 0.11, 0.0, rp, ri); ribbon(poly, -(GAUGE / 2 + 0.04), 0.11, 0.0, rp, ri);
      }
      for (const [pos, idx, mat] of [[bp, bi, matBallast], [rp, ri, matRail]]) {
        if (!idx.length) continue;
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); g.computeBoundingSphere();
        const m = new THREE.Mesh(g, mat); group.add(m);
      }
      scene.add(group);
    }
    trackTiles.set(k, group);
  }
  stats.tiles = trackTiles.size;
  note(`track: ${Object.keys(geom.edges).length} edges in ${stats.tiles} tiles (${TILE} m)`);
}

function addSleepers(group) {
  if (group.userData.ties || !renderer) return;
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), s1 = new THREE.Vector3(1, 1, 1);
  const mats = [];
  for (const poly of group.userData.polys) {
    let carry = 0;
    for (let i = 0; i + 3 < poly.length; i += 2) {
      const dx = poly[i + 2] - poly[i], dy = poly[i + 3] - poly[i + 1], L = Math.hypot(dx, dy); if (L < 1e-6) continue;
      const h = Math.atan2(dy, dx); q.setFromAxisAngle(up, h);
      for (let d = carry; d < L; d += 0.65) { m4.compose(new THREE.Vector3(poly[i] + dx * d / L, -0.1, -(poly[i + 1] + dy * d / L)), q, s1); mats.push(m4.clone()); }
      carry = ((carry - L) % 0.65 + 0.65) % 0.65;
    }
  }
  const im = new THREE.InstancedMesh(tieGeom, matTie, mats.length);
  mats.forEach((m, i) => im.setMatrixAt(i, m)); im.instanceMatrix.needsUpdate = true; im.computeBoundingSphere();
  group.add(im); group.userData.ties = im; stats.sleeper_tiles++;
}

// ---------------------------------------------------------------------------------------------- assets (GLB with LOD + diagnostics)
const loader = new GLTFLoader();
const glbCache = new Map();
async function loadGLB(path) {
  if (glbCache.has(path)) return glbCache.get(path);
  const p = loader.loadAsync(path).then((g) => { stats.glb_ok++; return g.scene; }).catch((e) => {
    stats.glb_failed++; note(`GLB failed (${path}): ${e.message || e} -> placeholder box`);
    return new THREE.Mesh(new THREE.BoxGeometry(20, 4, 3), new THREE.MeshStandardMaterial({ color: 0xcc4444 }));
  });
  glbCache.set(path, p);
  return p;
}

const stationGroups = [];
async function buildStations() {
  if (!renderer) return;
  for (const [id, cp] of Object.entries(geom.cps)) {
    if (!cp.station) continue;
    const st = cp.station, lods = [];
    const outer = new THREE.Group();
    const c = Math.cos(cp.heading), s = Math.sin(cp.heading);
    const x = cp.origin[0] + c * st.u, y = cp.origin[1] + s * st.u;
    outer.position.copy(W3(x, y)); outer.rotation.y = cp.heading;
    for (const lod of [0, 2]) {
      const src = await loadGLB(`${ROOT}/${st.glb.replace("{lod}", lod)}`);
      const inner = new THREE.Group(); inner.position.set(0, 0, -st.v); if (st.mirror) inner.scale.z = -1;   // mirror: lateral = v - y_model
      inner.add(src.clone(true)); outer.add(inner); lods.push(inner);
    }
    scene.add(outer);
    stationGroups.push({ id, cp, outer, lods, x, y });
  }
  note(`stations placed: ${stationGroups.map((g) => g.id).join(", ")}`);
  buildSignals();
}

// Ottawa signals (generic, ASSUMED plan): a mast on the right of the track for its direction, lamp colour = recorded aspect
const ASPECT_COL = ["#e8433a", "#f2f2ff", "#f5c542", "#f5c542", "#4cd964"];      // STOP, RESTRICTING, APPROACH, ADV. APPROACH, CLEAR
const ASPECT_NAME = ["STOP", "RESTRICTING", "APPROACH", "ADVANCE APPROACH", "CLEAR"];
const signal3D = [];
let dotTex = null;
function roundDot() {                       // soft round sprite texture for signal lamps
  if (dotTex) return dotTex;
  const c = document.createElement("canvas"); c.width = c.height = 64; const x = c.getContext("2d");
  const gr = x.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "#fff"); gr.addColorStop(0.45, "#fff"); gr.addColorStop(0.6, "rgba(255,255,255,.55)"); gr.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = gr; x.fillRect(0, 0, 64, 64); dotTex = new THREE.CanvasTexture(c); return dotTex;
}
function buildSignals() {
  const sg = geom.cps.OTT && geom.cps.OTT.signalling; if (!sg || !renderer) return;
  const mastM = new THREE.MeshStandardMaterial({ color: 0x30343a, metalness: 0.4, roughness: 0.6 });
  const headM = new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.8 });
  for (const s of sg.signals) {
    const g = new THREE.Group(), h = s.heading, side = 2.9;                // right-hand side of the direction of travel
    g.position.copy(W3(s.xy[0] + Math.sin(h) * side, s.xy[1] - Math.cos(h) * side, 0)); g.rotation.y = h;
    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 5.2, 8), mastM); mast.position.y = 2.6; g.add(mast);
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.9, 0.5), headM); head.position.set(0, 5.0, 0); g.add(head);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.17, 12, 8), new THREE.MeshBasicMaterial({ color: ASPECT_COL[0] }));
    lamp.position.set(-0.16, 5.15, 0); g.add(lamp);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: roundDot(), color: ASPECT_COL[0], transparent: true, depthWrite: false, sizeAttenuation: false }));
    glow.scale.set(0.024, 0.024, 1);                                       // constant on-screen size so aspects stay readable from afar
    glow.position.copy(lamp.position); g.add(glow);
    scene.add(g); signal3D.push({ id: s.id, lamp, glow });
  }
  // point machines: one box beside each switch toe (ASSUMED one per switch; see the equipment inventory)
  const eq = geom.cps.OTT.equipment; if (!eq) return;
  const pmM = new THREE.MeshStandardMaterial({ color: 0x5b6168, metalness: 0.3, roughness: 0.6 }), capM = new THREE.MeshStandardMaterial({ color: 0xd9b23a, roughness: 0.7 });
  for (const m of eq.point_machines) {
    const h = m.heading, side = 1.9, g = new THREE.Group();
    g.position.copy(W3(m.xy[0] + Math.sin(h) * side, m.xy[1] - Math.cos(h) * side, 0)); g.rotation.y = h;
    const box = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.35, 0.5), pmM); box.position.y = 0.2; g.add(box);
    const cap = new THREE.Mesh(new THREE.BoxGeometry(1.32, 0.06, 0.52), capM); cap.position.y = 0.4; g.add(cap);
    scene.add(g);
  }
}
function ottFrame(t) {
  const fr = run && run.ottawa && run.ottawa.frames; if (!fr || !fr.length) return null;
  let lo = 0, hi = fr.length - 1; if (t < fr[0][0]) return fr[0];
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (fr[m][0] <= t) lo = m; else hi = m - 1; }
  return fr[lo];
}
function applySignals() {
  const f = ottFrame(T), ids = run && run.ottawa ? run.ottawa.signals : [];
  for (const s of signal3D) {
    const i = ids.indexOf(s.id), a = f && i >= 0 ? Number(f[2][i]) : 0;
    s.lamp.material.color.set(ASPECT_COL[a]); s.glow.material.color.set(ASPECT_COL[a]);
  }
}

const trainsView = new Map();
const COLORS = [0xf2b134, 0x4fa3e0, 0xe0605a, 0x6cc46a, 0xb27ae0, 0x4cc9c0, 0xf08a3c, 0xe07ab8, 0x9fb83a, 0x7a8cf0, 0xd9c84a, 0x48b090];
const css = (c) => "#" + c.toString(16).padStart(6, "0");
async function buildTrains() {
  trainsView.forEach((v) => { if (v.group && scene) scene.remove(v.group); if (v.label) v.label.remove(); }); trainsView.clear();
  let k = 0;
  for (const id of Object.keys(run.trains)) {
    const view = { id, color: COLORS[k++ % COLORS.length], cars: [], group: null, marker: null };
    if (renderer) {
      view.group = new THREE.Group();
      for (const car of run.consist.cars) {
        const lods = [];
        for (const lod of [1, 2]) { const src = await loadGLB(`${ROOT}/exports/glb/${car.spec}.lod${lod}.glb`); const o = src.clone(true); view.group.add(o); lods.push(o); }
        view.cars.push({ lods, rev: car.reversed });
      }
      view.marker = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: view.color, fog: false }));
      view.group.add(view.marker); scene.add(view.group);
    }
    view.label = document.createElement("div"); view.label.className = "tlabel"; view.label.style.setProperty("--c", css(view.color));
    view.label.onclick = () => { $("train").value = id; $("camera").value = "follow"; };
    $("labels").appendChild(view.label);
    trainsView.set(id, view);
  }
}

// ---------------------------------------------------------------------------------------------- playback
let T = 0, playing = true, lastWall = performance.now();
const pose = new Map();                                     // train -> {t, cars:[[x,y,yaw]...], v, ch} at T

function sampleTrain(tr, t) {
  const ts = tr.t; if (!ts.length || t < ts[0] || t > ts[ts.length - 1] + run.sample_dt_s) return null;
  let lo = 0, hi = ts.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (ts[m] <= t) lo = m; else hi = m - 1; }
  const j = Math.min(lo + 1, ts.length - 1), a = tr.cars[lo], b = tr.cars[j];
  const f = j === lo || ts[j] - ts[lo] > 3 * run.sample_dt_s ? 0 : (t - ts[lo]) / (ts[j] - ts[lo]);
  const cars = [];
  for (let i = 0; i < a.length; i += 3) {
    let dy = b[i + 2] - a[i + 2]; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    cars.push([a[i] + (b[i] - a[i]) * f, a[i + 1] + (b[i + 1] - a[i + 1]) * f, a[i + 2] + dy * f]);
  }
  const dch = tr.ch[j] - tr.ch[lo];
  if (Math.abs(dch) > 0.05) tr.dir = dch > 0 ? 1 : -1;               // +1 = towards Ottawa (chainage increases)
  return { cars, v: tr.v[lo], ch: tr.ch[lo] + dch * f, ph: tr.ph[lo], dir: tr.dir || 0 };
}

function applyTrains() {
  const camPos = camera ? camera.position : null;
  pose.clear();
  for (const [id, view] of trainsView) {
    const p = sampleTrain(run.trains[id], T);
    if (!p) { if (view.group) view.group.visible = false; view.label.style.display = "none"; continue; }
    pose.set(id, p);
    if (!view.group) continue;
    view.group.visible = true;
    const lead = p.cars[0], d = camPos ? Math.hypot(camPos.x - lead[0], -camPos.z - lead[1]) : 0;
    const far = d > 2500, mid = d > 600;
    view.marker.visible = far;
    if (far) {
      const first = p.cars[0], last = p.cars[p.cars.length - 1];
      const dx = first[0] - last[0], dy = first[1] - last[1], L = Math.hypot(dx, dy) + 25;
      view.marker.position.copy(W3((first[0] + last[0]) / 2, (first[1] + last[1]) / 2, 8));
      view.marker.scale.set(L, 10, 10); view.marker.rotation.set(0, Math.atan2(dy, dx), 0);
    }
    placeLabel(view, p, d);
    view.cars.forEach((c, i) => {
      const q = p.cars[i], o = c.lods;
      o[0].visible = !far && !mid; o[1].visible = !far && mid;
      for (const m of o) { m.position.copy(W3(q[0], q[1])); m.rotation.y = q[2] + (c.rev ? Math.PI : 0); }
    });
  }
}

const projV = new THREE.Vector3();
function placeLabel(view, p, d) {
  const el = view.label, mid = p.cars[Math.floor(p.cars.length / 2)];
  projV.copy(W3(mid[0], mid[1], d > 2500 ? 14 : 7)).project(camera);
  if (projV.z > 1 || Math.abs(projV.x) > 1.05 || Math.abs(projV.y) > 1.05) { el.style.display = "none"; return; }
  const w = $("scene").clientWidth, h = $("scene").clientHeight;
  el.style.display = ""; el.style.transform = `translate(${(projV.x + 1) / 2 * w}px, ${(1 - projV.y) / 2 * h}px) translate(-50%, -120%)`;
  const txt = `${view.id} · ${(p.v * 3.6).toFixed(0)} km/h`; if (el.textContent !== txt) el.textContent = txt;
  el.classList.toggle("sel", view.id === $("train").value);
}

function applyLOD() {
  if (!camera) return;
  stats.tiles_visible = 0;
  for (const g of trackTiles.values()) {
    const d = Math.hypot(camera.position.x - g.userData.cx, -camera.position.z - g.userData.cy);
    g.visible = d < 14000; if (g.visible) stats.tiles_visible++;
    if (d < 900) addSleepers(g);
    if (g.userData.ties) g.userData.ties.visible = d < 1100;
  }
  for (const s of stationGroups) {
    const d = Math.hypot(camera.position.x - s.x, -camera.position.z - s.y);
    s.lods[0].visible = d < 500; s.lods[1].visible = d >= 500;
  }
}

// ---------------------------------------------------------------------------------------------- cameras
const tmp = new THREE.Vector3();
function updateCamera(dt) {
  if (!camera) return;
  const mode = $("camera").value; controls.enabled = mode === "free";
  const st = geom.cps[$("station").value] || geom.cps.FF, tr = pose.get($("train").value) || [...pose.values()][0];
  if (mode === "follow" && tr) {
    // chase from behind the direction of travel: the leading end is whichever end car is further along the motion
    const a = tr.cars[0], b = tr.cars[tr.cars.length - 1], mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const prev = updateCamera.prev; let mv = prev && prev.id === $("train").value ? [mid[0] - prev.mid[0], mid[1] - prev.mid[1]] : [0, 0];
    if (Math.hypot(...mv) > 0.2) updateCamera.mv = mv; else mv = updateCamera.mv || [a[0] - b[0], a[1] - b[1]];
    updateCamera.prev = { id: $("train").value, mid };
    const lead = (a[0] - b[0]) * mv[0] + (a[1] - b[1]) * mv[1] >= 0 ? a : b, ml = Math.hypot(...mv) || 1;
    const dir = new THREE.Vector3(mv[0] / ml, 0, -mv[1] / ml), q = lead;
    const want = W3(q[0], q[1], 26).addScaledVector(dir, -150).add(new THREE.Vector3(-dir.z * 40, 0, dir.x * 40));
    if (camera.position.distanceTo(want) > 3000) camera.position.copy(want); else camera.position.lerp(want, Math.min(1, dt * 2.5));
    camera.up.set(0, 1, 0); camera.lookAt(W3(q[0], q[1], 3).addScaledVector(dir, 40));
  } else if (mode === "trackside") {
    const c = Math.cos(st.heading), s = Math.sin(st.heading), u = st.station ? st.station.u : st.length / 2;
    const px = st.origin[0] + c * u - s * (st.lateral[0] + 14), py = st.origin[1] + s * u + c * (st.lateral[0] + 14);
    camera.position.copy(W3(px, py, 3)); camera.up.set(0, 1, 0);
    camera.lookAt(W3(st.origin[0] + c * (u + 30) - s * st.lateral[0], st.origin[1] + s * (u + 30) + c * st.lateral[0], 2));
  } else if (mode === "overhead") {
    const c = Math.cos(st.heading), s = Math.sin(st.heading), u = st.station ? st.station.u : st.length / 2;
    const cx = st.origin[0] + c * u, cy = st.origin[1] + s * u, H = st.kind === "terminal-ladder" ? 520 : (st.kind === "loop" ? 300 : 160);
    camera.position.copy(W3(cx, cy, H)); camera.up.copy(new THREE.Vector3(Math.cos(st.heading), 0, -Math.sin(st.heading)));
    camera.lookAt(W3(cx, cy, 0));
  } else if (mode === "throat" && geom.cps.OTT && geom.cps.OTT.signalling) {
    // oblique view along the Ottawa ladder from beside the approach: home signal in front, departure signals beyond
    const sg = geom.cps.OTT.signalling.signals, H = sg.find((x) => x.id === "H"), ds = sg.filter((x) => x.kind === "departure");
    const D1 = ds[0], DN = ds[ds.length - 1];
    const cx = ds.reduce((a, x) => a + x.xy[0], 0) / ds.length, cy = ds.reduce((a, x) => a + x.xy[1], 0) / ds.length;
    let mx = 0, my = 0, n = 0;                                           // centre of the crossover diagonals (on the ladder itself)
    for (const [k, e] of Object.entries(geom.edges)) if (k.startsWith("OTT.XW")) { const q = e.pts, i = 2 * Math.floor(q.length / 4); mx += q[i]; my += q[i + 1]; n++; }
    mx = (mx / n * 2 + H.xy[0] + cx) / 4; my = (my / n * 2 + H.xy[1] + cy) / 4;   // between the ladder, the home and the departure signals
    let px = DN.xy[0] - D1.xy[0], py = DN.xy[1] - D1.xy[1]; const pl = Math.hypot(px, py) || 1; px /= pl; py /= pl;   // towards the yard side
    camera.position.copy(W3(mx + px * 330, my + py * 330, 420)); camera.up.set(0, 1, 0); camera.lookAt(W3(mx, my, 0));
  } else if (mode === "free") controls.update();
}

// ---------------------------------------------------------------------------------------------- schematic + events
const sch = $("schematic"), g2 = sch.getContext("2d");
const FONT = "'IBM Plex Mono', ui-monospace, monospace";
const isStop = (cp) => cp.platforms && cp.platforms.length > 0;
const cpMid = (cp) => cp.s0 + (cp.station ? cp.station.u : cp.length / 2);
const shortName = (id) => ({ OTT: "Ottawa", BRK: "Brockville", SF: "Smiths Falls", FF: "Fallowfield" }[id] || geom.cps[id].name.split(" (")[0]);
function fitCanvas(c, h) { const r = devicePixelRatio || 1, w = Math.max(300, c.clientWidth); if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); } return [w, h, r]; }

// Track diagram: the line squeezed to the width; passing places drawn with their real number of tracks.
function drawSchematic() {
  const [W, H, r] = fitCanvas(sch, 150); g2.setTransform(r, 0, 0, r, 0, 0);
  const ch0 = geom.cps[geom.order[0]].s0, L = geom.length_m - ch0, X = (ch) => 20 + ((ch - ch0) / L) * (W - 40), Y = 70;
  g2.clearRect(0, 0, W, H); g2.lineCap = "round";
  g2.strokeStyle = "#6f7d74"; g2.lineWidth = 2; g2.beginPath(); g2.moveTo(X(ch0), Y); g2.lineTo(X(geom.length_m), Y); g2.stroke();
  g2.font = `10px ${FONT}`; g2.textAlign = "center"; const nameRows = [[], [], []];
  const kmStep = [10, 20, 50].find((k) => (k * 1000 / L) * (W - 40) > 52) || 50;
  for (let km = Math.ceil(ch0 / (kmStep * 1000)) * kmStep; km * 1000 < geom.length_m; km += kmStep) { g2.fillStyle = "#56645c"; g2.fillText(`${km} km`, X(km * 1000), H - 6); }
  for (const id of geom.order) {
    const cp = geom.cps[id], x0 = X(cp.s0), x1 = Math.max(X(cp.s0 + cp.length), x0 + 16);
    if (cp.kind === "block") { g2.fillStyle = "#56645c"; g2.fillRect(X(cp.s0) - 0.5, Y + 6, 1, 6); continue; }
    const n = cp.tracks || cp.lateral.length;
    g2.strokeStyle = isStop(cp) ? "#9cc48a" : "#8fa6bd"; g2.lineWidth = 2;
    for (let k = 1; k < n; k++) {                                   // extra tracks as loops beside the main line
      const yy = Y - 6 * k; g2.beginPath(); g2.moveTo(x0 - 4, Y); g2.lineTo(x0 + 2, yy); g2.lineTo(x1 - 2, yy); g2.lineTo(x1 + 4, Y); g2.stroke();
    }
    if (isStop(cp)) { g2.fillStyle = "#9cc48a"; g2.fillRect(x0 + 1, Y + 3, x1 - x0 - 2, 3); }   // platform mark
    g2.fillStyle = isStop(cp) ? "#e8efe6" : "#a8b8c6"; g2.font = `${isStop(cp) ? "600 " : ""}11px ${FONT}`;
    const nm = shortName(id), nw = g2.measureText(nm).width, nx = Math.max(6 + nw / 2, Math.min(W - 6 - nw / 2, (x0 + x1) / 2));
    let row = isStop(cp) ? 0 : 1;                                   // stations on the top row, loops below; step down on overlap
    while (row < 2 && nameRows[row].some(([a, b]) => nx - nw / 2 - 6 < b && nx + nw / 2 + 6 > a)) row++;
    nameRows[row].push([nx - nw / 2, nx + nw / 2]); g2.fillText(nm, nx, 14 + 12 * row);
  }
  // trains: chips above the line run towards Ottawa, below towards Brockville
  const used = { "1": [], "-1": [] };
  for (const [id, p] of [...pose].sort((a, b) => a[1].ch - b[1].ch)) {
    const view = trainsView.get(id), col = view ? css(view.color) : "#fff", x = X(p.ch), up = p.dir >= 0 ? 1 : -1;
    const lbl = `${id} ${(p.v * 3.6).toFixed(0)}`; g2.font = `600 10px ${FONT}`; const w = g2.measureText(lbl).width + 16;
    const xc = Math.max(4 + w / 2, Math.min(W - 4 - w / 2, x));
    let row = 0; const lane = used[up]; while (lane.some(([rw, a, b]) => rw === row && xc - w / 2 < b && xc + w / 2 > a)) row++;
    lane.push([row, xc - w / 2, xc + w / 2]);
    const yc = up > 0 ? Y - 22 - row * 15 : Y + 24 + row * 15;
    g2.strokeStyle = col; g2.lineWidth = 1; g2.beginPath(); g2.moveTo(x, Y + (up > 0 ? -2 : 2)); g2.lineTo(xc, yc + (up > 0 ? 6 : -6)); g2.stroke();
    g2.fillStyle = col; g2.beginPath(); g2.roundRect(xc - w / 2, yc - 6, w, 12, 3); g2.fill();
    if (id === $("train").value) { g2.strokeStyle = "#fff"; g2.lineWidth = 1.5; g2.stroke(); }
    g2.fillStyle = "#14191a"; g2.textAlign = "left";
    g2.fillText((p.dir === 0 ? "■ " : up > 0 ? "▶ " : "◀ ") + lbl, xc - w / 2 + 4, yc + 3.5); g2.textAlign = "center";
    g2.beginPath(); g2.arc(x, Y, 3.5, 0, 7); g2.fillStyle = col; g2.fill();
  }
  g2.textAlign = "left"; g2.fillStyle = "#6f7d74"; g2.font = `10px ${FONT}`;
  g2.fillText("▶ above: to Ottawa · ◀ below: to Brockville", 8, H - 22); g2.textAlign = "left";
}

// Time-distance graph ("train graph"): every train's run over the whole scenario; click to jump.
const gr = $("graph"), g3 = gr.getContext("2d");
let graphImg = null, graphBox = null;
function graphGeometry(W, H) {
  const ch0 = geom.cps[geom.order[0]].s0, ch1 = geom.length_m, t1 = run.end_time_s;
  const box = { l: 92, r: W - 12, t: 10, b: H - 22 };
  box.X = (t) => box.l + (t / t1) * (box.r - box.l);
  box.Y = (ch) => box.b - ((ch - ch0) / (ch1 - ch0)) * (box.b - box.t);
  box.T = (x) => Math.max(0, Math.min(t1, ((x - box.l) / (box.r - box.l)) * t1));
  return box;
}
function buildGraph() {
  const [W, H, r] = fitCanvas(gr, 230), off = document.createElement("canvas"); off.width = W * r; off.height = H * r;
  const g = off.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); const B = graphGeometry(W, H); graphBox = B;
  g.font = `10px ${FONT}`;
  for (const id of geom.order) {                                     // passing places / stations as horizontal bands
    const cp = geom.cps[id]; if (cp.kind === "block") continue;
    const y0 = B.Y(cp.s0 + cp.length), y1 = B.Y(cp.s0);
    g.fillStyle = isStop(cp) ? "rgba(156,196,138,.16)" : "rgba(143,166,189,.14)"; g.fillRect(B.l, y0, B.r - B.l, Math.max(2, y1 - y0));
    g.fillStyle = isStop(cp) ? "#cfdcca" : "#93a5b5"; g.textAlign = "right"; g.fillText(shortName(id), B.l - 6, (y0 + y1) / 2 + 3);
  }
  const t1 = run.end_time_s, step = [300, 600, 900, 1800, 3600, 7200, 14400].find((st) => (st / t1) * (B.r - B.l) > 46) || 14400;
  g.textAlign = "center";
  for (let t = Math.ceil(CLOCK0 / step) * step - CLOCK0; t <= t1; t += step) {
    const x = B.X(t); g.strokeStyle = "rgba(255,255,255,.06)"; g.beginPath(); g.moveTo(x, B.t); g.lineTo(x, B.b); g.stroke();
    g.fillStyle = "#7d8b83"; g.fillText(fmt(t).replace(/:00$/, ""), x, H - 7);
  }
  for (const [id, view] of trainsView) {                            // simulated runs
    const tr = run.trains[id], col = css(view.color); g.strokeStyle = col; g.lineWidth = 1.6; g.beginPath();
    for (let i = 0; i < tr.t.length; i++) {
      const x = B.X(tr.t[i]), y = B.Y(tr.ch[i]);
      if (i === 0 || tr.t[i] - tr.t[i - 1] > 3 * run.sample_dt_s) g.moveTo(x, y); else g.lineTo(x, y);
    }
    g.stroke();
  }
  const sched = (runs[$("scenario").value] || {}).schedule || [];
  for (const x of sched) {                                           // VIA scheduled arrivals (timetable runs)
    const cp = geom.cps[x.cp], view = trainsView.get(x.train); if (!cp) continue;
    g.strokeStyle = view ? css(view.color) : "#fff"; g.lineWidth = 1.2; g.beginPath(); g.arc(B.X(x.sched), B.Y(cpMid(cp)), 3.2, 0, 7); g.stroke();
  }
  graphImg = off;
}
function drawGraph() {
  if (!graphImg) return;
  const [W, H, r] = fitCanvas(gr, 230);
  if (graphImg.width !== W * r) buildGraph();
  g3.setTransform(1, 0, 0, 1, 0, 0); g3.clearRect(0, 0, gr.width, gr.height); g3.drawImage(graphImg, 0, 0);
  g3.setTransform(r, 0, 0, r, 0, 0); const B = graphBox;
  const sel = run.trains[$("train").value], view = trainsView.get($("train").value);
  if (sel && view) {                                                 // highlight the selected train
    g3.strokeStyle = css(view.color); g3.lineWidth = 3.2; g3.beginPath();
    for (let i = 0; i < sel.t.length; i++) { const x = B.X(sel.t[i]), y = B.Y(sel.ch[i]); if (i === 0 || sel.t[i] - sel.t[i - 1] > 3 * run.sample_dt_s) g3.moveTo(x, y); else g3.lineTo(x, y); }
    g3.stroke();
  }
  const x = B.X(T); g3.strokeStyle = "#fff"; g3.lineWidth = 1; g3.beginPath(); g3.moveTo(x, B.t); g3.lineTo(x, B.b); g3.stroke();
  for (const [id, p] of pose) { const v = trainsView.get(id); g3.fillStyle = v ? css(v.color) : "#fff"; g3.beginPath(); g3.arc(x, B.Y(p.ch), 4, 0, 7); g3.fill(); g3.strokeStyle = "#14191a"; g3.stroke(); }
}
gr.addEventListener("pointerdown", (e) => { if (!graphBox) return; const seek = (ev) => { const rc = gr.getBoundingClientRect(); T = graphBox.T(ev.clientX - rc.left); };
  seek(e); gr.setPointerCapture(e.pointerId); gr.onpointermove = (ev) => ev.buttons && seek(ev); });

// Ottawa signal box: the station's tracks, crossovers, signals and occupancy at the current time (recorded by the run).
const bx = $("box"), g4 = bx.getContext("2d");
function drawBox() {
  const O = geom.cps.OTT, sg = O && O.signalling, rec = run && run.ottawa; if (!sg || !rec) { bx.parentElement.hidden = true; return; }
  bx.parentElement.hidden = false;
  const [W, H, r] = fitCanvas(bx, 256); g4.setTransform(r, 0, 0, r, 0, 0); g4.clearRect(0, 0, W, H);
  const nT = O.lateral.length, U1 = 1249, L = 44, R = W - 64, top = 44, dy = (H - top - 46) / (nT - 1);
  const X = (u) => L + (u / U1) * (R - L), Y = (t) => top + (t - 1) * dy;
  const f = ottFrame(T); if (!f) return;
  const swIdx = (id) => rec.switches.indexOf(id), rev = (id) => f[1][swIdx(id)] === "1";
  const west = { [nT]: -40 }; for (const l of sg.ladder) west[l.to] = l.u1 - 30;
  g4.font = `10px ${FONT}`; g4.lineCap = "round";
  // platforms
  for (const p of O.platforms) {
    const ts = p.serves, y0 = ts.length > 1 ? (Y(ts[0]) + Y(ts[1])) / 2 : Y(ts[0]) - dy * 0.45;
    g4.fillStyle = p.level === "standard" ? "#6d8f5e" : "#4f6150"; g4.fillRect(X(p.u0), y0 - 3, X(p.u1) - X(p.u0), 6);
    g4.fillStyle = "#cfdcca"; g4.textAlign = "left"; g4.fillText(`${p.id}${p.level === "standard" ? " (level)" : ""}`, X(p.u1) + 4, y0 + 3);
  }
  // tracks, coloured by the train occupying them
  for (let t = 1; t <= nT; t++) {
    const occ = f[3][t - 1], v = occ && trainsView.get(occ.split(",")[0]);
    g4.strokeStyle = v ? css(v.color) : (O.yard_tracks.includes(t) ? "#4b5651" : "#7b8a82"); g4.lineWidth = v ? 4 : 2;
    g4.beginPath(); g4.moveTo(X(Math.max(-40, west[t] ?? 0)), Y(t)); g4.lineTo(X(U1), Y(t)); g4.stroke();
    g4.fillStyle = "#3b4440"; g4.fillRect(X(U1) - 1, Y(t) - 5, 3, 10);                              // buffer stop
    g4.fillStyle = "#a9b8b0"; g4.textAlign = "right"; g4.fillText(`T${t}`, L - 8, Y(t) + 3);
  }
  g4.strokeStyle = "#7b8a82"; g4.lineWidth = 2; g4.beginPath(); g4.moveTo(4, Y(nT)); g4.lineTo(X(0), Y(nT)); g4.stroke();
  // crossovers: bright when both switches lie reverse (set across), dim otherwise
  for (const l of sg.ladder) {
    const id = `OTT.XW${l.from}${l.to}`, on = rev(id + ".A") && rev(id + ".B");
    g4.strokeStyle = on ? "#f2f2ff" : "#3f4a45"; g4.lineWidth = on ? 2.5 : 1.5;
    g4.beginPath(); g4.moveTo(X(l.u0), Y(l.from)); g4.lineTo(X(l.u1), Y(l.to)); g4.stroke();
  }
  // signals
  for (const [i, s] of sg.signals.entries()) {
    const a = Number(f[2][rec.signals.indexOf(s.id)] || 0), x = X(s.u), y = Y(s.track) + (s.direction > 0 ? 9 : -9), d = s.direction;
    g4.strokeStyle = "#c8d4de"; g4.lineWidth = 1; g4.beginPath(); g4.moveTo(x, Y(s.track)); g4.lineTo(x, y); g4.lineTo(x + 6 * d, y); g4.stroke();
    g4.fillStyle = ASPECT_COL[a]; g4.beginPath(); g4.arc(x + 10 * d, y, 4, 0, 7); g4.fill();
    g4.fillStyle = "#c8d4de"; g4.textAlign = "center"; g4.fillText(s.id, x + 10 * d, y + (d > 0 ? 13 : -7));
  }
  // last route events
  const last = rec.log.filter((x) => x[0] <= T).slice(-1)[0];
  g4.textAlign = "left"; g4.font = `11px ${FONT}`; g4.fillStyle = "#e8efe6";
  g4.fillText(last ? `${fmt(last[0])}  ${last[2].split("-")[0]} ${last[1] === "proceed" ? "cleared for" : "back to STOP after"} ${last[3]} (route ${last[2]})` : "no route set yet", 8, 14);
  g4.font = `10px ${FONT}`; g4.textAlign = "left"; let lx = 8;
  for (const k of [0, 1, 2, 4]) { g4.fillStyle = ASPECT_COL[k]; g4.fillText("●", lx, H - 6); g4.fillStyle = "#7d8b83"; g4.fillText(ASPECT_NAME[k], lx + 10, H - 6); lx += g4.measureText(`● ${ASPECT_NAME[k]}    `).width + 4; }
}

// Ottawa staff: one row per rostered person, tasks as bars over a one-hour window around the current time.
const sfc = $("staff"), g5 = sfc.getContext("2d");
const ROLE_COL = { signaller: "#4fa3e0", platform_aid: "#f2b134", dispatcher: "#6cc46a", car_cleaner: "#b27ae0" };
const ROLE_NAME = { signaller: "Signaller", platform_aid: "Platform aid", dispatcher: "Dispatcher", car_cleaner: "Car cleaner" };
const roleOf = (p) => p.replace(/-\d+$/, "");
function drawStaff() {
  const st = run && run.ottawa_staff; if (!st) { sfc.parentElement.hidden = true; return; }
  sfc.parentElement.hidden = false;
  const order = Object.keys(ROLE_COL);
  const people = [...new Set(st.tasks.map((x) => x.person))].sort((a, b) => order.indexOf(roleOf(a)) - order.indexOf(roleOf(b)) || a.localeCompare(b, undefined, { numeric: true }));
  const rowH = 16, top = 24, H = Math.max(70, top + people.length * rowH + 18);
  if (sfc.style.height !== H + "px") sfc.style.height = H + "px";
  const [W, , r] = fitCanvas(sfc, H); g5.setTransform(r, 0, 0, r, 0, 0); g5.clearRect(0, 0, W, H);
  const span = 3600, t0 = T - span / 2, L = 108, R = W - 12, X = (t) => L + ((t - t0) / span) * (R - L);
  g5.font = `10px ${FONT}`; g5.textAlign = "center";
  for (let t = Math.ceil(t0 / 600) * 600; t <= t0 + span; t += 600) {
    g5.fillStyle = "#26302c"; g5.fillRect(X(t), top - 4, 1, H - top - 14);
    g5.fillStyle = "#7d8b83"; g5.fillText(fmt(t).replace(/:\d\d$/, ""), X(t), 12);
  }
  const busy = {};
  people.forEach((p, i) => {
    const y = top + i * rowH, role = roleOf(p);
    g5.fillStyle = "#a9b8b0"; g5.textAlign = "right"; g5.fillText(`${ROLE_NAME[role] || role} ${p.match(/\d+$/)[0]}`, L - 6, y + 11);
    for (const x of st.tasks) {
      if (x.person !== p) continue;
      const now = x.start <= T && T < x.end; if (now) busy[role] = (busy[role] || 0) + 1;
      if (x.end < t0 || x.start > t0 + span) continue;
      const a = Math.max(L, X(x.start)), b = Math.min(R, X(x.end)), v = trainsView.get(x.train);
      g5.fillStyle = ROLE_COL[role] || "#888"; g5.globalAlpha = now ? 1 : 0.45; g5.fillRect(a, y + 2, Math.max(2, b - a), rowH - 5); g5.globalAlpha = 1;
      if (v) { g5.fillStyle = css(v.color); g5.fillRect(a, y + rowH - 4, Math.max(2, b - a), 2); }
      if (b - a > 60) { g5.fillStyle = "#101512"; g5.textAlign = "left"; g5.fillText(`${x.train} ${x.what}`.slice(0, Math.floor((b - a) / 6)), a + 3, y + 10); }
    }
  });
  g5.strokeStyle = "#f2f2ff"; g5.lineWidth = 1; g5.beginPath(); g5.moveTo(X(T), top - 4); g5.lineTo(X(T), H - 14); g5.stroke();
  g5.textAlign = "left"; g5.fillStyle = "#e8efe6";
  const ro = st.roster, txt = order.filter((k) => ro[k] && ro[k].posts).map((k) => `${ROLE_NAME[k]}: ${busy[k] || 0} busy of ${ro[k].posts}`).join("   ·   ");
  g5.fillText(txt || "no Ottawa tasks in this run", 8, H - 3);
}
function renderEquipment() {
  const eq = geom.cps.OTT && geom.cps.OTT.equipment, el = $("equip-body"); if (!eq || !el) { if ($("equip")) $("equip").hidden = true; return; }
  let cat = "", h = `<p class="small">${eq.status}. Basis: layout = counted from the assumed track layout; model = generic station model; sourced = station source; founder = founder statement; rule = an assumed rule.</p><table class="eq">`;
  for (const it of eq.items) {
    if (it.category !== cat) { cat = it.category; h += `<tr><th colspan="3">${cat}</th></tr>`; }
    h += `<tr><td>${it.item}</td><td class="n">${it.count}</td><td><span class="basis ${it.basis}">${it.basis}</span> ${it.note}</td></tr>`;
  }
  el.innerHTML = h + "</table>";
}

// Status line for the selected train
function whereIs(ch) {
  const cps = geom.order.map((k) => [k, geom.cps[k]]).filter(([, c]) => c.kind !== "block");
  for (const [k, c] of cps) if (ch >= c.s0 - 50 && ch <= c.s0 + c.length + 50) return `at ${shortName(k)}`;
  let a = cps[0], b = cps[cps.length - 1];
  for (const e of cps) { if (e[1].s0 <= ch) a = e; if (e[1].s0 > ch) { b = e; break; } }
  return `between ${shortName(a[0])} and ${shortName(b[0])}`;
}
function updateNow() {
  const id = $("train").value, p = pose.get(id);
  $("now-clock").textContent = fmt(T);
  $("now-count").textContent = `${pose.size} train${pose.size === 1 ? "" : "s"} running`;
  const v = trainsView.get(id); $("now-train").style.setProperty("--c", v ? css(v.color) : "#999");
  if (!p) { $("now-train").textContent = `${id}: not on the line now`; return; }
  const dir = p.dir > 0 ? "towards Ottawa" : p.dir < 0 ? "towards Brockville" : "";
  $("now-train").textContent = `${id} · ${(p.v * 3.6).toFixed(0)} km/h · ${whereIs(p.ch)}${p.v < 0.1 ? " (standing)" : ""}${dir ? " · " + dir : ""} · ${(p.ch / 1000).toFixed(1)} km`;
}
const STOP_NAME = { SF: "Smiths Falls", FF: "Fallowfield", OTT: "Ottawa", BRK: "Brockville" };
function renderPunctuality(r) {
  const sec = $("punctuality"), body = $("punct").querySelector("tbody");
  body.textContent = "";
  sec.hidden = !(r.schedule && r.schedule.length);
  if (sec.hidden) return;
  for (const x of [...r.schedule].sort((a, b) => a.sched - b.sched)) {
    const tr = document.createElement("tr"), m = Math.round(x.late / 6) / 10;
    for (const [txt, cls] of [[x.train, ""], [STOP_NAME[x.cp] || x.cp, ""], [fmt(x.sched) + (x.est ? " (est.)" : ""), ""], [fmt(x.sim), ""],
      [`${m > 0 ? "+" : ""}${m.toFixed(1)} min`, x.late > 60 ? "late" : (x.late < -60 ? "early" : "")]]) {
      const td = document.createElement("td"); td.textContent = txt; if (cls) td.className = cls; tr.appendChild(td);
    }
    body.appendChild(tr);
  }
}
let CLOCK0 = 0;   // wall-clock time of t = 0 for timetable runs
const fmt = (t0) => { const t = t0 + CLOCK0; return `${Math.floor(t / 3600)}:${String(Math.floor(t / 60) % 60).padStart(2, "0")}:${String(Math.floor(t % 60)).padStart(2, "0")}`; };

function describe(e) {
  switch (e.type) {
    case "spawn": return `appears at ${e.cp} track ${e.track}`;
    case "depart": return `departs ${e.cp}` + (e.delay_s > 5 ? ` (+${e.delay_s.toFixed(0)} s)` : "");
    case "arrive": return `stops at ${e.cp} track ${e.track} (${e.stop_error_m >= 0 ? "+" : ""}${e.stop_error_m} m)`;
    case "hold": return `holds at ${e.cp} track ${e.track}`;
    case "waiting": return `waits at ${e.at}: ${e.reason.slice(0, 70)}`;
    case "doors_open": return `doors open ${e.cp} (${e.platforms.join("/")}) ${e.boarding}`;
    case "reverse": return `reverses at ${e.cp} (${e.leading} leading)`;
    case "despawn": return `leaves service at ${e.cp}`;
    case "authority": return `movement authority to ${e.to} T${e.track} [${e.aspect}]`;
    case "signal": return `passes ${e.cp} signal at ${e.aspect.replace("_", " ").toLowerCase()}`;
    case "protection": return `PROTECTION: ${e.reason} (${e.speed_kmh} km/h, limit ${e.permitted_kmh})`;
    default: return JSON.stringify(e);
  }
}
let evEls = [];
function buildEvents() {
  const box = $("events"); box.textContent = ""; evEls = [];
  const f = $("evfilter").value, selId = $("train").value;
  for (const e of run.events) {
    if (f !== "all" && ["authority", "boarding_window"].includes(e.type)) continue;
    if (f === "train" && e.train !== selId) continue;
    const d = document.createElement("div"), v = trainsView.get(e.train);
    const dot = document.createElement("i"); dot.style.background = v ? css(v.color) : "#999";
    const tm = document.createElement("b"); tm.textContent = fmt(e.t);
    d.append(dot, tm, ` ${e.train || ""}  ${describe(e)}`);
    if (["waiting", "hold", "signal", "protection"].includes(e.type) || (e.type === "depart" && e.delay_s > 60)) d.className = "warn";
    d.onclick = () => { T = Math.max(0, e.t - 15); if (e.train) $("train").value = e.train; };
    box.appendChild(d); evEls.push([e.t, d]);
  }
}
let lastCur = null;
function markEvents() {
  let last = null; for (const [t, d] of evEls) { if (t <= T) last = d; else break; }
  if (last === lastCur) return;
  if (lastCur) lastCur.classList.remove("cur"); lastCur = last;
  if (last) { last.classList.add("cur"); const box = $("events"); if (box.matches(":not(:hover)")) box.scrollTop = last.offsetTop - box.offsetTop - box.clientHeight / 2; }
}
function firstBusyTime() {                       // earliest moment with two trains on the line (else the first appearance)
  const spans = Object.values(run.trains).map((t) => [t.t[0], t.t[t.t.length - 1]]);
  for (const [a] of [...spans].sort((x, y) => x[0] - y[0])) if (spans.filter(([b, c]) => b <= a + 60 && c >= a + 60).length >= 2) return a + 60;
  return Math.min(...spans.map((x) => x[0]));
}

// ---------------------------------------------------------------------------------------------- main
async function loadRun(name) {
  run = await getJSON(`data/${runs[name].file}`);
  CLOCK0 = runs[name].clock_origin_s || 0;
  renderPunctuality(runs[name]);
  T = 0; $("time").max = Math.ceil(run.end_time_s);
  $("train").innerHTML = Object.keys(run.trains).map((t) => `<option>${t}</option>`).join("");
  await buildTrains(); buildEvents(); lastCur = null; buildGraph();
  T = firstBusyTime(); const p0 = Object.entries(run.trains).find(([, t]) => t.t[0] <= T && t.t[t.t.length - 1] >= T); if (p0) $("train").value = p0[0];
  note(`run ${name}: ${Object.keys(run.trains).length} trains, ${run.events.length} events, ${run.end_time_s.toFixed(0)} s, overlaps=${run.metrics.overlaps}`);
}

function frame(now) {
  const dt = Math.min(0.1, (now - lastWall) / 1000); lastWall = now;
  if (run) {
    if (playing) { T += dt * Number($("speed").value); if (T > run.end_time_s) T = 0; }
    $("time").value = T; $("clock").textContent = fmt(T);
    applyTrains();
    if (renderer) {
      try {
        applyLOD(); applySignals(); updateCamera(dt);
        const w = $("scene").clientWidth, h = $("scene").clientHeight;
        if (renderer.domElement.width !== w * renderer.getPixelRatio()) { renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); }
        renderer.render(scene, camera);
        if (Math.floor(now / 1000) !== frame.sec) { frame.sec = Math.floor(now / 1000); note(`render: ${renderer.info.render.calls} calls, ${renderer.info.render.triangles} tris, tiles ${stats.tiles_visible}/${stats.tiles}, sleeper tiles ${stats.sleeper_tiles}, glb ok/failed ${stats.glb_ok}/${stats.glb_failed}`); }
      } catch (e) { fail("render failed: " + e.message); renderer = null; }
    }
    if ($("camera").value === "follow" && !pose.has($("train").value) && pose.size) $("train").value = [...pose.keys()][0];   // keep following something
    drawSchematic(); drawGraph(); drawBox(); drawStaff(); markEvents(); updateNow();
  }
  requestAnimationFrame(frame);
}

async function main() {
  geom = await getJSON("data/geometry.json"); runs = await getJSON("data/runs.json");
  renderEquipment();
  $("scenario").innerHTML = Object.keys(runs).map((k) => `<option value="${k}">${k} – ${runs[k].description.slice(0, 60)}</option>`).join("");
  $("station").innerHTML = geom.order.filter((k) => geom.cps[k].kind !== "block").map((k) => `<option value="${k}">${geom.cps[k].name}</option>`).join("");
  $("station").value = "FF";
  addEventListener("resize", () => run && buildGraph());
  buildTracks(); await buildStations();
  await loadRun($("scenario").value);
  if (camera && controls) { const o = geom.cps.FF.origin; controls.target.copy(W3(o[0], o[1], 0)); camera.position.copy(W3(o[0] - 300, o[1] - 500, 160)); controls.update(); }
  $("camera").addEventListener("change", () => {            // free camera: start orbiting around whatever was in view
    if ($("camera").value !== "free" || !controls) return; const p = pose.get($("train").value);
    const q = p ? p.cars[0] : geom.cps.FF.origin; controls.target.copy(W3(q[0], q[1], 0));
    camera.up.set(0, 1, 0); camera.position.copy(W3(q[0] - 260, q[1] - 320, 180)); controls.update();
  });
  $("scenario").onchange = () => loadRun($("scenario").value);
  $("play").onclick = () => { playing = !playing; $("play").textContent = playing ? "Pause" : "Play"; };
  $("time").oninput = () => { T = Number($("time").value); };
  $("evfilter").onchange = buildEvents;
  $("train").addEventListener("change", () => { if ($("evfilter").value === "train") buildEvents(); });
  window.corridorDemo = { get T() { return T; }, set T(v) { T = v; }, stats, run: () => run, pose, diag, signals: signal3D, camera: () => camera };   // for automated tests
  requestAnimationFrame(frame);
}
main().catch((e) => fail("startup failed: " + e.message));
