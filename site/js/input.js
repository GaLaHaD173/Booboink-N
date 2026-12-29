// What moves the springs: the motion sensor (shake and tilt) and fingers dragging.
import * as THREE from "three";
import { drive, nudge, springs } from "./physics.js";
import { GRAVITY } from "./shared.js";
import { camera, metresPerPixel, view } from "./stage.js";

const SHAKE_GAIN = 1.5, TILT_GAIN = 0.35, GRAVITY_BLEND = 0.04;
const DRAG_GAIN = 6.0, DRAG_MEMORY_MS = 1000;
// The grip entry of the figure on show (figures.js).
let grip = { reach: 0, top: Infinity };
// Android reports the reaction to gravity (+9.81 on the axis pointing up); iOS reports the opposite sign.
const IOS = /iPad|iPhone|iPod/.test(navigator.userAgent);

// Read by the debug readout.
export const sensor = { raw: 0, good: 0, permission: "not needed", felt: new THREE.Vector3() };

const felt = sensor.felt, gravity = new THREE.Vector3(), point = new THREE.Vector3();

// ?pull=x,y,z holds a constant acceleration, to check a pose where there is no sensor.
const pull = new URLSearchParams(location.search).get("pull");
if (pull) drive.fromArray(pull.split(",").map(Number));

addEventListener("devicemotion", (e) => {
  const g = e.accelerationIncludingGravity;
  sensor.raw++;
  if (!g || g.x === null) return;
  sensor.good++;
  const sign = IOS ? -1 : 1, a = THREE.MathUtils.degToRad(screen.orientation?.angle ?? 0);
  const c = Math.cos(a), sn = Math.sin(a), ax = g.x * sign, ay = g.y * sign;
  felt.set(ax * c - ay * sn, ax * sn + ay * c, g.z * sign);
  if (gravity.lengthSq() === 0) gravity.copy(felt);
  gravity.lerp(felt, GRAVITY_BLEND);
  drive.copy(gravity).sub(felt).multiplyScalar(SHAKE_GAIN);
  drive.x -= gravity.x * TILT_GAIN;
  drive.y -= (gravity.y - GRAVITY) * TILT_GAIN;
  drive.z -= gravity.z * TILT_GAIN;
});

// Request motion access only from the dedicated user control.
export async function enableMotion() {
  if (typeof DeviceMotionEvent === "undefined") {
    sensor.permission = "unsupported";
    return "Motion unavailable";
  }
  if (!isSecureContext) {
    sensor.permission = "insecure context";
    return "Open through the local server";
  }
  if (typeof DeviceMotionEvent.requestPermission === "function") {
    try {
      const answer = await DeviceMotionEvent.requestPermission();
      sensor.permission = answer;
      if (answer !== "granted") return "Motion permission denied";
    } catch (error) {
      sensor.permission = "error " + error.message;
      return "Motion permission error";
    }
  } else {
    sensor.permission = "waiting for sensor";
  }
  const before = sensor.good;
  await new Promise(resolve => setTimeout(resolve, 1800));
  if (sensor.good > before) return "Motion enabled";
  sensor.permission = "no sensor events";
  return "Allow motion in browser settings";
}

// Each finger holds the side it landed on, so two fingers move the two sides independently.
const held = new Map();
let draggedAt = -Infinity, sweep;

export function resetGrip(figureGrip) {
  held.clear();
  draggedAt = -Infinity;
  grip = figureGrip;
}

// What a loose thing on the figure feels, in metres per second squared: the sensor's own reading, or where there
// is none the drive with gravity down the screen.
export function pullOn(target) {
  if (sensor.good) return target.copy(felt).negate();
  return target.set(drive.x, drive.y - GRAVITY, drive.z);
}

export function onDrag(fn) {
  sweep = fn;
}

// Whether a finger moved a mass just now: a boink that follows is the finger's doing, not a shake's.
export function dragging() {
  return performance.now() - draggedAt < DRAG_MEMORY_MS;
}

function springAt(x, y) {
  if ((innerHeight / 2 - y) * metresPerPixel + view.centre.y >= grip.top) return null;
  let best = null, reach = grip.reach / metresPerPixel;
  for (const s of springs) {
    s.bone.getWorldPosition(point).project(camera);
    const d = Math.hypot((point.x * 0.5 + 0.5) * innerWidth - x, (0.5 - point.y * 0.5) * innerHeight - y);
    if (d < reach) [best, reach] = [s, d];
  }
  return best;
}

addEventListener("pointerdown", (e) => {
  if (e.target.closest?.("button, a, dialog")) return;
  held.set(e.pointerId, { spring: springAt(e.clientX, e.clientY), x: e.clientX, y: e.clientY });
});
for (const type of ["pointerup", "pointercancel"]) addEventListener(type, (e) => held.delete(e.pointerId));
addEventListener("pointermove", (e) => {
  const finger = held.get(e.pointerId);
  if (!finger) return;
  if (finger.spring) {
    draggedAt = performance.now();
    const gain = metresPerPixel * DRAG_GAIN;
    nudge(finger.spring, (e.clientX - finger.x) * gain, (finger.y - e.clientY) * gain);
  }
  sweep?.(e.pointerId, finger.x, finger.y, e.clientX, e.clientY);
  finger.x = e.clientX;
  finger.y = e.clientY;
});
