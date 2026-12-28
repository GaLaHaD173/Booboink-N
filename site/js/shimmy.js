// The figure at rest: the body turns slowly to and fro, now and then it shakes, and the masses follow by their springs.
import { twist } from "./physics.js";
import { OFF } from "./stage.js";

// One shake: radians the body turns to each side about its upright axis, beats a second, and the seconds it lasts.
const TURN = 0.025, ARRIVAL = 0.04, BEAT_HZ = 1.8, SHAKE_S = 1.2;
// Seconds between two shakes, picked anew each time.
const PAUSE_MIN_S = 4, PAUSE_MAX_S = 8;
// The slow turning between them, as radians and seconds of two swings that never line up.
const DRIFT = [[0.018, 6.3], [0.007, 10.1]];
const STILL = OFF.has("shimmy") || matchMedia("(prefers-reduced-motion: reduce)").matches;
const BEAT = 2 * Math.PI * BEAT_HZ, SWELL = Math.PI / SHAKE_S;
let began = pause(performance.now() / 1000), reach = TURN, side = 1, shown = null;

function pause(seconds) {
  return seconds + PAUSE_MIN_S + Math.random() * (PAUSE_MAX_S - PAUSE_MIN_S);
}

// Turns model about the upright axis at depth axis, by angle.
function turn(model, axis, angle) {
  model.rotation.y = angle;
  model.position.set(-axis * Math.sin(angle), 0, axis * (1 - Math.cos(angle)));
}

// Turns the body and tells the masses how fast the turning changes: they are left behind, then swing after it.
export function shimmy(seconds, model, figure) {
  if (STILL || !model) return;
  // A model that left mid-shake comes back straight.
  if (shown && shown.model !== model) turn(shown.model, shown.axis, 0);
  shown = { model, axis: figure.axis };
  const t = seconds - began;
  if (t > SHAKE_S) [began, reach] = [pause(seconds), TURN];
  const on = t > 0 && t < SHAKE_S;
  // The shake swells and fades as sin squared, so the body starts and stops without a jolt.
  const swell = Math.sin(SWELL * t) ** 2, rate = SWELL * Math.sin(2 * SWELL * t);
  const bend = 2 * SWELL ** 2 * Math.cos(2 * SWELL * t);
  const wave = Math.sin(BEAT * t), slope = Math.cos(BEAT * t);
  let angle = on ? side * reach * swell * wave : 0;
  let change = on ? side * reach * (bend * wave + 2 * rate * BEAT * slope - swell * BEAT ** 2 * wave) : 0;
  for (const [far, swing] of DRIFT) {
    const pace = 2 * Math.PI / swing, part = far * Math.sin(pace * seconds);
    angle += part;
    change -= pace ** 2 * part;
  }
  turn(model, figure.axis, angle);
  twist.z = figure.axis;
  twist.rate = change;
}

// The shake of a figure that a tap brings in. Each one starts the other way.
export function arrive() {
  [began, reach, side] = [performance.now() / 1000, ARRIVAL, -side];
}
