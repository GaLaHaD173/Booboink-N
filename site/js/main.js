// Entry: loads a figure, dresses it, turns from one figure to the next, and runs the frame loop.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { advanceCloth, fitCloth } from "./cloth.js";
import { addBoink, addButton, addJiggle } from "./totals.js";
import { FIGURES, OUTFIT } from "./figures.js";
import { countFrame, loadFailed, showLoading } from "./hud.js";
import { dragging, resetGrip, enableMotion, sensor } from "./input.js";
import { materialFor } from "./look.js";
import { advance, attach, onBoink, onJiggle, springs } from "./physics.js";
import { cheer } from "./race.js";
import { arrive, shimmy } from "./shimmy.js";
import { OFF, camera, easeZoom, frameModel, renderer, scene } from "./stage.js";
import { dress, ornaments, swingBell } from "./christmas.js";
import { fall, shakeSnow, startSnow } from "./snow.js";
import { playBoink, ringBell } from "./sound.js";
import { setWeather, updateWeather } from "./weather.js";
import { attachRedness, clearRedness, touchRedness, updateRedness } from "./redness.js";

// Touch redness uses spatially indexed skin vertices, chunked preparation and sparse GPU updates.
 // The loading bar fills to LOADED_SHARE while the file arrives and completes when the figure is on show.
const MAX_FRAME_S = 0.05, HAPTIC_MS = 12, LOADED_SHARE = 0.95;
const ORDER = Object.values(FIGURES);
const turn = document.getElementById("turn"), models = new Map();
const after = (one) => ORDER[(ORDER.indexOf(one) + 1) % ORDER.length];
let modes, active, figure;
const weatherButton = document.getElementById("weather");
let weatherState = 1; // snow
let rednessEnabled = true;
const rednessButton = document.getElementById("redness");
const motionButton = document.getElementById("motion");
const braControls = document.getElementById("bra-controls");
const braToggle = document.getElementById("bra-toggle");
const braStyle = document.getElementById("bra-style");
const hairToggle = document.getElementById("hair-toggle");
const hairStyle = document.getElementById("hair-style");
let hairEnabled = false;
let hairChoice = "medium-triangle";
hairStyle.value = hairChoice;
let braEnabled = false;
let braChoice = "original_christmas";
let bottomsChoice = "red";
function applyBra(model = active) {
  if (!model) return;
  model.traverse((object) => {
    if (!object.isMesh) return;
    if (object.name.startsWith("bra_")) {
      object.visible = braEnabled && object.name.startsWith("bra_" + braChoice);
    } else if (object.name.startsWith("panty_")) {
      object.visible = braEnabled && object.name === "panty_" + bottomsChoice;
    } else if (object.name.startsWith("pubic_hair_")) {
      object.visible = hairEnabled && object.name === "pubic_hair_" + hairChoice;
    } else if (object.name.startsWith("nipple_")) {
      // The garment is an opaque outer layer: hide the raised skin details while it is worn.
      object.visible = !braEnabled;
    }
  });
  braToggle.textContent = "Outfit: " + (braEnabled ? "On" : "Off");
  braToggle.setAttribute("aria-pressed", String(braEnabled));
}
braToggle.addEventListener("click", () => {
  braEnabled = !braEnabled;
  applyBra();
});
hairStyle.addEventListener("change", () => {
  hairChoice = hairStyle.value;
  applyBra();
});
hairToggle.addEventListener("click", () => {
  hairEnabled = !hairEnabled;
  hairToggle.textContent = "Hair: " + (hairEnabled ? "On" : "Off");
  hairToggle.setAttribute("aria-pressed", String(hairEnabled));
  applyBra();
});
braStyle.addEventListener("change", () => {
  braChoice = braStyle.value;
  // Lower-front GLB garment names are panty_<palette>; map directly to the matching generated mesh.
  // The original velvet Christmas bra has no separate lower-front mesh, so pair it with the red bottom.
  bottomsChoice = braChoice === "original_christmas" ? "red" : braChoice;
  applyBra();
});
renderer.domElement.addEventListener("pointerdown", (e) => {
  if (rednessEnabled) touchRedness(e.clientX, e.clientY, camera, renderer.domElement);
});
rednessButton.addEventListener("click", () => {
  rednessEnabled = !rednessEnabled;
  rednessButton.textContent = `Redness: ${rednessEnabled ? "On" : "Off"}`;
  rednessButton.setAttribute("aria-pressed", String(rednessEnabled));
  if (!rednessEnabled) clearRedness();
});
motionButton.addEventListener("click", async () => {
  motionButton.textContent = "Checking…";
  const result = await enableMotion();
  motionButton.textContent = result;
  if (result === "Motion enabled") motionButton.setAttribute("aria-pressed", "true");
});

async function load(next) {
  if (models.has(next)) return models.get(next);
  const { scene: model } = await new GLTFLoader().loadAsync(next.file, (progress) =>
    showLoading(progress.total ? LOADED_SHARE * progress.loaded / progress.total : 0));
  model.traverse((ob) => {
    if (!ob.isMesh) return;
    ob.material = materialFor(ob);
    ob.castShadow = ob.receiveShadow = true;
    ob.frustumCulled = false;
  });
  models.set(next, model);
  return model;
}

let showRequest = 0;
async function show(next) {
  const request = ++showRequest;
  turn.disabled = true;
  try {
    const model = await load(next);
    if (request !== showRequest) return;
    if (active && active !== model) {
      modes?.restoreStudio();
      scene.remove(active);
    }
    active = model;
    figure = next;
    braControls.hidden = figure !== FIGURES.front && figure !== FIGURES.lower;
    hairToggle.hidden = figure !== FIGURES.lower;
    hairStyle.hidden = figure !== FIGURES.lower;
    applyBra(active);
    attachRedness(active);
    scene.add(active);
    frameModel(figure.frame);
    resetGrip(figure.grip);
    attach(active, figure.rig);
    fitCloth(active, figure);
    if (OUTFIT.festive && figure.bell) dress(active, figure);
    startSnow(active, ornaments, figure.snow);
    setWeather(weatherState, ornaments, scene, active);
    if (!ornaments.parent) scene.add(ornaments);
    modes?.enableLooks(active, figure);
    document.getElementById("name").textContent = `${figure.name} Boink Simulator`;
    document.title = `Booboink: ${figure.name} Boink Simulator`;
    turn.querySelector("path").setAttribute("d", after(figure).icon);
    turn.lastElementChild.textContent = after(figure).name;
    showLoading(1);
  } catch (error) {
    console.error("Could not switch to " + next.name, error);
    loadFailed();
    document.getElementById("hint").textContent = "Could not load " + next.name + ". Tap Next to retry.";
  } finally {
    if (request === showRequest) turn.disabled = !active;
  }
}

weatherButton.addEventListener("click", () => {
  weatherState = (weatherState + 1) % 3;
  setWeather(weatherState, ornaments, scene, active);
  weatherButton.textContent = ["Clear", "Snow", "Rain"][weatherState];
  weatherButton.setAttribute("aria-label", "Weather: " + weatherButton.textContent);
});

turn.addEventListener("click", () => {
  addButton("turn");
  show(after(figure)).then(arrive);
});
// A figure's query word in the address opens on it. Any other model loads only when someone turns to it.
const params = new URLSearchParams(location.search);
show(ORDER.find((entry) => entry.query && params.has(entry.query)) ?? ORDER[0]);
import("./modes.js").then((module) => {
  modes = module;
  if (active) modes.enableLooks(active, figure);
}).catch((error) => console.warn("Extra looks unavailable", error));

onBoink((hard, speed) => {
  modes?.flash(hard);
  addBoink(hard, dragging());
  playBoink(speed);
  // Android only, and only after a tap: before one the browser blocks the call and warns in the console.
  if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.(HAPTIC_MS);
});

onJiggle(() => {
  addJiggle();
  cheer();
  shakeSnow();
});

let last = performance.now();
const reportedFrameErrors = new Set();
function frameStep(name, action) {
  try { action(); }
  catch (error) {
    if (!reportedFrameErrors.has(name)) {
      reportedFrameErrors.add(name);
      console.error("Frame step failed: " + name, error);
      const hint = document.getElementById("hint");
      hint.style.opacity = 1;
      hint.textContent = name + " issue: " + (error?.message || String(error));
    }
  }
}
renderer.setAnimationLoop((now) => {
  const elapsed = Math.max(0, (now - last) / 1000), dt = Math.min(elapsed, MAX_FRAME_S);
  last = now;
  frameStep("body motion", () => shimmy(now / 1000, active, figure));
  frameStep("jiggle physics", () => advance(dt));
  frameStep("cloth", () => advanceCloth(dt));
  frameStep("camera", () => easeZoom(dt));
  if (ornaments.parent && ornaments.visible) {
    frameStep("snow and bell", () => {
      active?.updateMatrixWorld(true);
      const strike = swingBell(dt);
      if (strike) ringBell(strike);
      fall(dt);
    });
  }
  frameStep("visual effects", () => modes?.updateLook(elapsed));
  frameStep("weather", () => updateWeather(dt, active, ornaments));
  frameStep("touch redness", () => updateRedness(elapsed));
  frameStep("render", () => renderer.render(scene, camera));
  countFrame();
});
