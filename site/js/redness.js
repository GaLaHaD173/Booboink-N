// Surface redness on the real body mesh. Spatial buckets avoid scanning every vertex on each touch,
// and a sparse active list avoids walking the whole mesh on every animation frame.
import * as THREE from "three";

const RADIUS = 0.052;
const CELL = RADIUS;
const FADE_SECONDS = 7.2;
const RED = new THREE.Color(1.34, 0.48, 0.52);
const raycaster = new THREE.Raycaster();
const ndc = new THREE.Vector2();
const vertex = new THREE.Vector3();
const activeStates = [];
let targets = [];

function cellKey(x, y, z) {
  return `${x},${y},${z}`;
}

async function prepare(mesh) {
  if (mesh.userData.rednessState) return mesh.userData.rednessState;
  if (mesh.userData.rednessPreparing) return mesh.userData.rednessPreparing;
  mesh.userData.rednessPreparing = (async () => {
  const geometry = mesh.geometry.clone();
  mesh.geometry = geometry;
  const position = geometry.attributes.position;
  const count = position.count;
  const source = geometry.attributes.color;
  const original = new Float32Array(count * 3);
  for (let start = 0; start < count; start += 4096) {
    const end = Math.min(count, start + 4096);
    for (let i = start; i < end; i++) {
      const k = i * 3;
      if (source) {
        original[k] = source.getX(i);
        original[k + 1] = source.getY(i);
        original[k + 2] = source.getZ(i);
      } else original[k] = original[k + 1] = original[k + 2] = 1;
    }
    if (end < count) await new Promise(resolve => setTimeout(resolve, 0));
  }
  const color = new THREE.Float32BufferAttribute(original.slice(), 3);
  color.setUsage(THREE.DynamicDrawUsage);
  geometry.setAttribute("color", color);

  const buckets = new Map();
  const p = new THREE.Vector3();
  for (let start = 0; start < count; start += 4096) {
    const end = Math.min(count, start + 4096);
    for (let i = start; i < end; i++) {
      p.fromBufferAttribute(position, i);
      const key = cellKey(Math.floor(p.x / CELL), Math.floor(p.y / CELL), Math.floor(p.z / CELL));
      let bucket = buckets.get(key);
      if (!bucket) buckets.set(key, bucket = []);
      bucket.push(i);
    }
    if (end < count) await new Promise(resolve => setTimeout(resolve, 0));
  }
  const state = {
    mesh, original, intensity: new Float32Array(count), color, buckets,
    active: [], activeFlag: new Uint8Array(count), vertex: new THREE.Vector3(),
  };
  mesh.userData.rednessState = state;
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  for (const material of materials) {
    material.vertexColors = true;
    material.needsUpdate = true;
  }
  delete mesh.userData.rednessPreparing;
  return state;
  })();
  try { return await mesh.userData.rednessPreparing; }
  catch (error) { delete mesh.userData.rednessPreparing; throw error; }
}

export async function attachRedness(model) {
  targets = [];
  activeStates.length = 0;
  model.traverse((object) => {
    if (!object.isMesh || (object.material?.name || "").toLowerCase() === "fabric") return;
    const name = (object.name || "").toLowerCase();
    if (name === "body" || name.includes("skin")) targets.push(object);
  });
  if (!targets.length) {
    model.traverse((object) => {
      if (object.isMesh && (object.material?.name || "").toLowerCase() !== "fabric") targets.push(object);
    });
  }
  const selected = targets.slice();
  for (const mesh of selected) {
    try {
      const state = await prepare(mesh);
      if (targets.includes(mesh)) activeStates.push(state);
    } catch (error) { console.warn("Redness unavailable for mesh", mesh.name, error); }
  }
  targets = targets.filter(mesh => !!mesh.userData.rednessState);
}

function addActive(state, index) {
  if (state.activeFlag[index]) return;
  state.activeFlag[index] = 1;
  state.active.push(index);
}

export function touchRedness(clientX, clientY, camera, canvas) {
  if (!targets.length) return false;
  const rect = canvas.getBoundingClientRect();
  ndc.set(((clientX - rect.left) / rect.width) * 2 - 1,
          -((clientY - rect.top) / rect.height) * 2 + 1);
  raycaster.setFromCamera(ndc, camera);
  const hits = raycaster.intersectObjects(targets, false);
  if (!hits.length) return false;

  const hit = hits[0], state = hit.object.userData.rednessState;
  if (!state) return false;
  const mesh = state.mesh;
  mesh.updateMatrixWorld(true);
  const localHit = mesh.worldToLocal(hit.point.clone());
  const r = RADIUS / Math.max(0.001, mesh.getWorldScale(vertex).x);
  const minX = Math.floor((localHit.x - r) / CELL), maxX = Math.floor((localHit.x + r) / CELL);
  const minY = Math.floor((localHit.y - r) / CELL), maxY = Math.floor((localHit.y + r) / CELL);
  const minZ = Math.floor((localHit.z - r) / CELL), maxZ = Math.floor((localHit.z + r) / CELL);
  const radiusSq = r * r;
  let touched = false;

  for (let x = minX; x <= maxX; x++) for (let y = minY; y <= maxY; y++) for (let z = minZ; z <= maxZ; z++) {
    const bucket = state.buckets.get(cellKey(x, y, z));
    if (!bucket) continue;
    for (const i of bucket) {
      mesh.getVertexPosition(i, state.vertex);
      const d2 = state.vertex.distanceToSquared(localHit);
      if (d2 >= radiusSq) continue;
      const falloff = 1 - THREE.MathUtils.smoothstep(Math.sqrt(d2), 0, r);
      const strength = 0.96 * falloff * falloff;
      state.intensity[i] = Math.max(state.intensity[i], strength);
      addActive(state, i);
      touched = true;
    }
  }
  return touched;
}

function uploadSparse(state, changed) {
  if (!changed.length) return;
  changed.sort((a, b) => a - b);
  state.color.clearUpdateRanges();
  let start = changed[0], end = start;
  for (let i = 1; i < changed.length; i++) {
    const index = changed[i];
    if (index <= end + 1) end = index;
    else {
      state.color.addUpdateRange(start * 3, (end - start + 1) * 3);
      start = end = index;
    }
  }
  state.color.addUpdateRange(start * 3, (end - start + 1) * 3);
  state.color.needsUpdate = true;
}

export function clearRedness() {
  for (const state of activeStates) {
    const changed = state.active;
    for (const i of changed) {
      state.intensity[i] = 0;
      state.activeFlag[i] = 0;
      const k = i * 3;
      state.color.array[k] = state.original[k];
      state.color.array[k + 1] = state.original[k + 1];
      state.color.array[k + 2] = state.original[k + 2];
    }
    uploadSparse(state, changed);
    state.active = [];
  }
}

export function updateRedness(dt) {
  const decay = Math.exp(-Math.max(0, dt) / FADE_SECONDS);
  for (const state of activeStates) {
    const active = state.active;
    if (!active.length) continue;
    const colors = state.color.array, changed = [];
    let write = 0;
    for (let n = 0; n < active.length; n++) {
      const i = active[n];
      let amount = state.intensity[i] * decay;
      if (amount < 0.002) {
        amount = 0;
        state.activeFlag[i] = 0;
        const k = i * 3;
        colors[k] = state.original[k];
        colors[k + 1] = state.original[k + 1];
        colors[k + 2] = state.original[k + 2];
        changed.push(i);
        continue;
      }
      state.intensity[i] = amount;
      const k = i * 3;
      colors[k] = state.original[k] * (1 + (RED.r - 1) * amount);
      colors[k + 1] = state.original[k + 1] * (1 + (RED.g - 1) * amount);
      colors[k + 2] = state.original[k + 2] * (1 + (RED.b - 1) * amount);
      changed.push(i);
      active[write++] = i;
    }
    active.length = write;
    uploadSparse(state, changed);
  }
}
