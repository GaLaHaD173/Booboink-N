// The sound button and the two effects, a boink and a bell strike, both made in the browser with Web Audio.
import { addButton } from "./counter.js";

const TAU = 2 * Math.PI, BOINK_GAP = 0.10, BELL_GAP = 0.36;
const BOINK_HZ = 259, BELL_HZ = 1850, FULL_HIT = 1.1, FULL_SWING = 15;
// Volume of each effect: least, what a full hit adds, and how much the pitch varies from one play to the next.
const BOINK_LEVEL = [0.08, 0.20, 0.12], BELL_LEVEL = [0.025, 0.037, 0.014];
// Every sample fades in and out over these seconds, so it never clicks.
const FADE_IN = 0.002, FADE_OUT = 0.012;
// The boink, in seconds and hertz: its length, a wobble (rate, speeding up, phase, decay), how fast the pitch rises
// and from how far below, how much the wobble bends it, a brighter tone (pitch ratio, bend, level) and its own
// overtone, then how fast the whole note starts and dies.
const RUBBER = {
  seconds: 0.54, wobble: [7, 4, 1.25, 6.1], rise: 17, dip: 84, bend: 118, twang: [2.28, 309, 0.41],
  body: [0.85, 0.35], attack: 163, decay: 5.2,
};
// The bell: its length, then the pitch ratio, level and decay per second of each partial. The second sits close to
// the first, so the rim beats softly as the higher partials fade.
const BRASS_SECONDS = 0.61;
const BRASS = [[1, 1, 8], [1.006, 0.38, 8], [2.65, 0.47, 20], [4.46, 0.33, 20], [1.52, 0.46, 13]];
const button = document.getElementById("sound");
let context, spring, bell, nextBoink, nextBell;

function sample(seconds, wave) {
  const rate = context.sampleRate;
  const buffer = context.createBuffer(1, Math.ceil(rate * seconds), rate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < data.length; i++) {
    const t = i / rate;
    data[i] = wave(t) * Math.min(1, t / FADE_IN, (seconds - t) / FADE_OUT);
  }
  return buffer;
}

function rubber() {
  const step = TAU / context.sampleRate, R = RUBBER;
  const [rate, speedUp, phase, fade] = R.wobble, [ratio, pull, bright] = R.twang, [level, overtone] = R.body;
  let body = 0, twang = 0;
  return sample(R.seconds, (t) => {
    const bounce = Math.cos(TAU * (rate * t + speedUp * t * t) + phase) * Math.exp(-fade * t);
    const rise = 1 - Math.exp(-R.rise * t);
    const hz = BOINK_HZ - R.dip * (1 - rise) + R.bend * bounce;
    body += step * hz;
    twang += step * (ratio * hz + pull * bounce);
    // Bring in the brighter tone on the rebound to keep the contact soft.
    const note = level * Math.sin(body + overtone * Math.sin(body)) + bright * rise * Math.sin(twang);
    return note * (1 - Math.exp(-R.attack * t)) * Math.exp(-R.decay * t);
  });
}

function brass(t) {
  const phase = TAU * BELL_HZ * t;
  let note = 0;
  for (const [ratio, level, decay] of BRASS) note += level * Math.sin(phase * ratio) * Math.exp(-decay * t);
  return note;
}

function play(buffer, gain, variation) {
  const voice = context.createBufferSource(), level = context.createGain();
  voice.buffer = buffer;
  voice.playbackRate.value = 1 + (Math.random() - 0.5) * variation;
  level.gain.value = gain;
  voice.connect(level).connect(context.destination);
  voice.start();
}

export function playBoink(speed) {
  if (context?.state !== "running" || document.hidden || context.currentTime < nextBoink) return;
  nextBoink = context.currentTime + BOINK_GAP;
  play(spring, BOINK_LEVEL[0] + BOINK_LEVEL[1] * Math.min(1, speed / FULL_HIT), BOINK_LEVEL[2]);
}

export function ringBell(spin) {
  if (context?.state !== "running" || document.hidden || context.currentTime < nextBell) return;
  nextBell = context.currentTime + BELL_GAP;
  play(bell, BELL_LEVEL[0] + BELL_LEVEL[1] * Math.min(1, spin / FULL_SWING), BELL_LEVEL[2]);
}

function mute() {
  context?.close().catch(() => {});
  context = null;
  button.setAttribute("aria-pressed", "false");
  button.title = "Turn sound on";
}

button.hidden = !window.AudioContext;
button.addEventListener("click", () => {
  if (context) return mute();
  try {
    const audio = new AudioContext();
    context = audio;
    audio.resume().catch(() => { if (context === audio) mute(); });
    spring ??= rubber();
    bell ??= sample(BRASS_SECONDS, brass);
    nextBoink = nextBell = 0;
    button.setAttribute("aria-pressed", "true");
    button.title = "Mute sound";
    addButton("sound");
  } catch {
    mute();
    button.hidden = true;
  }
});
