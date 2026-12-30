// Surface redness: colour the actual skin vertices around a raycast touch point.
// The colour lives on the body mesh, so it follows its shape, lighting and rigged movement.
import * as THREE from "three";

const RADIUS = 0.048;       // metres; broad enough to read as a soft skin flush, not a dot
const FADE_SECONDS = 6.8;
const RED = new THREE.Color(1.34, 0.48, 0.52);
const raycaster = new THREE.Raycaster();
const ndc = new THREE.Vector2();
const vertex = new THREE.Vector3();
const entries = [];
let targets = [];

function prepare(mesh) {
  if (mesh.userData.rednessState) return mesh.userData.rednessState;
  // A private geometry prevents colour changes leaking into another GLTF instance.
  mesh.geometry = mesh.geometry.clone();
  const geometry = mesh.geometry;
  const count = geometry.attributes.position.count;
  const sourceColor = geometry.attributes.color;
  const original = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const k = i * 3;
    if (sourceColor) {
      original[k] = sourceColor.getX(i);
      original[k + 1] = sourceColor.getY(i);
      original[k + 2] = sourceColor.getZ(i);
    } else original[k] = original[k + 1] = original[k + 2] = 1;
  }
  // Float RGB avoids normalized-byte and RGBA attribute write pitfalls.
  geometry.setAttribute("color", new THREE.Float32BufferAttribute(original.slice(), 3));
  const state = {
    mesh, original, intensity: new Float32Array(count),
    color: geometry.attributes.color, vertex: new THREE.Vector3(),
  };
  mesh.userData.rednessState = state;
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  for (const material of materials) {
    material.vertexColors = true;
    material.needsUpdate = true;
  }
  entries.push(state);
  return state;
}

export function attachRedness(model) {
  targets = [];
  model.traverse((object) => {
    if (!object.isMesh || object.material?.name === "fabric") return;
    // The skin is the body mesh. Keep a fallback for model revisions that rename it.
    if (object.name === "body" || object.name.toLowerCase().includes("skin")) {
      prepare(object);
      targets.push(object);
    }
  });
  if (!targets.length) {
    model.traverse((object) => {
      if (object.isMesh && object.material?.name !== "fabric") {
        prepare(object);
        targets.push(object);
      }
    });
  }
}

export function touchRedness(clientX, clientY, camera, canvas) {
  if (!targets.length) return false;
  const rect = canvas.getBoundingClientRect();
  ndc.set(((clientX - rect.left) / rect.width) * 2 - 1,
          -((clientY - rect.top) / rect.height) * 2 + 1);
  raycaster.setFromCamera(ndc, camera);
  const hits = raycaster.intersectObjects(targets, false);
  if (!hits.length) return false;

  const hit = hits[0];
  const state = hit.object.userData.rednessState;
  if (!state) return false;
  const mesh = state.mesh, geometry = mesh.geometry;
  const position = geometry.attributes.position;
  const point = hit.point;
  const radiusSq = RADIUS * RADIUS;
  mesh.updateMatrixWorld(true);

  // Evaluate the deformed vertex positions once per touch. Vertex colours are then
  // interpolated by the GPU across the real triangles of the skin surface.
  for (let i = 0; i < position.count; i++) {
    mesh.getVertexPosition(i, state.vertex);
    mesh.localToWorld(state.vertex);
    const d2 = state.vertex.distanceToSquared(point);
    if (d2 >= radiusSq) continue;
    const falloff = 1 - THREE.MathUtils.smoothstep(Math.sqrt(d2), 0, RADIUS);
    const strength = 0.92 * falloff * falloff;
    state.intensity[i] = Math.max(state.intensity[i], strength);
  }
  return true;
}

export function clearRedness() {
  for (const state of entries) {
    state.intensity.fill(0);
    state.color.array.set(state.original);
    state.color.needsUpdate = true;
  }
}

export function updateRedness(dt) {
  const decay = Math.exp(-Math.max(0, dt) / FADE_SECONDS);
  for (const state of entries) {
    let changed = false;
    const colors = state.color.array;
    for (let i = 0; i < state.intensity.length; i++) {
      let amount = state.intensity[i];
      if (amount < 0.002) {
        if (amount !== 0) { state.intensity[i] = 0; changed = true; }
        continue;
      }
      amount *= decay;
      state.intensity[i] = amount;
      const k = i * 3, blend = amount;
      colors[k] = state.original[k] * (1 + (RED.r - 1) * blend);
      colors[k + 1] = state.original[k + 1] * (1 + (RED.g - 1) * blend);
      colors[k + 2] = state.original[k + 2] * (1 + (RED.b - 1) * blend);
      changed = true;
    }
    if (changed) state.color.needsUpdate = true;
  }
}
