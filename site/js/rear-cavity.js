// Touch-drag reveal for the rear cleft. Uses the exported vertex-colour channel,
// keeping the interaction compatible with the standard mobile-safe material.
import * as THREE from "three";

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let canvas = null, mesh = null, geometry = null, base = null, down = null, cameraRef = null;

function hit(event) {
  const rect = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1,
              -((event.clientY - rect.top) / rect.height) * 2 + 1);
  raycaster.setFromCamera(pointer, cameraRef);
  const found = raycaster.intersectObject(mesh, false)[0];
  return found ? mesh.worldToLocal(found.point.clone()) : null;
}

function restore() {
  if (geometry && base) {
    geometry.attributes.color.array.set(base);
    geometry.attributes.color.needsUpdate = true;
  }
  down = null;
}

function move(event) {
  if (!down || !mesh) return;
  const point = hit(event);
  if (!point) return;
  const inward = Math.max(0, Math.sign(down.x) * (down.x - point.x));
  const strength = THREE.MathUtils.clamp(inward / 0.028, 0, 1);
  const colors = geometry.attributes.color.array;
  const positions = geometry.attributes.position.array;
  for (let i = 0; i < geometry.attributes.position.count; i++) {
    const x = Math.abs(positions[i * 3]), z = positions[i * 3 + 2];
    const across = Math.exp(-Math.pow(x / 0.010, 2));
    const vertical = Math.exp(-Math.pow((z - down.z) / 0.060, 2));
    const amount = strength * across * vertical * 0.68;
    const k = i * 3;
    colors[k] = base[k] * (1 - amount);
    colors[k + 1] = base[k + 1] * (1 - amount * 0.84);
    colors[k + 2] = base[k + 2] * (1 - amount * 0.80);
  }
  geometry.attributes.color.needsUpdate = true;
}

function start(event) {
  if (!mesh || event.button > 0) return;
  const point = hit(event);
  if (!point || Math.abs(point.x) < 0.035) return;
  down = point;
  canvas.setPointerCapture?.(event.pointerId);
  event.preventDefault();
}
function end() { restore(); }

export function attachRearCavity(model, element, camera) {
  detachRearCavity();
  canvas = element;
  cameraRef = camera;
  model.traverse((object) => {
    if (object.isMesh && object.name === "body") mesh = object;
  });
  if (!mesh) return;
  geometry = mesh.geometry;
  const color = geometry.attributes.color;
  if (!color || color.itemSize < 3) { mesh = null; return; }
  base = color.array.slice();
  canvas.addEventListener("pointerdown", start, { passive: false });
  canvas.addEventListener("pointermove", move, { passive: true });
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);
}
export function detachRearCavity() {
  if (canvas) {
    canvas.removeEventListener("pointerdown", start);
    canvas.removeEventListener("pointermove", move);
    canvas.removeEventListener("pointerup", end);
    canvas.removeEventListener("pointercancel", end);
  }
  restore();
  canvas = mesh = geometry = base = down = cameraRef = null;
}
