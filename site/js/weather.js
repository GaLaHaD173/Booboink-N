// Weather controller: reuses the existing snow system and adds a small, fixed-cost rain particle field.
import * as THREE from "three";

const RAIN_COUNT = 180;
const rainGeometry = new THREE.BufferGeometry();
const rainPositions = new Float32Array(RAIN_COUNT * 3);
const rainVelocity = new Float32Array(RAIN_COUNT);
const rainMaterial = new THREE.PointsMaterial({
  color: 0xc9e7ff, size: 2.2, sizeAttenuation: false, transparent: true, opacity: 0.62,
  depthWrite: false
});
const rain = new THREE.Points(rainGeometry, rainMaterial);
rain.name = "rain";
rain.frustumCulled = false;
rain.renderOrder = 2;

for (let i = 0; i < RAIN_COUNT; i++) {
  const k = i * 3;
  rainPositions[k] = (Math.random() - 0.5) * 0.72;
  rainPositions[k + 1] = Math.random() * 0.62 - 0.31;
  rainPositions[k + 2] = 0.12 + Math.random() * 0.22;
  rainVelocity[i] = 0.32 + Math.random() * 0.42;
}
rainGeometry.setAttribute("position", new THREE.BufferAttribute(rainPositions, 3));

let mode = 1, sceneRef = null, modelRef = null, ornamentsRef = null;
const wetMaterials = new Map();

function wetSkin(model, enabled) {
  model?.traverse((object) => {
    if (!object.isMesh || object.name !== "body") return;
    const material = object.material;
    if (!material || !("roughness" in material)) return;
    if (!wetMaterials.has(material)) {
      wetMaterials.set(material, {
        roughness: material.roughness,
        metalness: material.metalness,
        clearcoat: material.clearcoat,
        clearcoatRoughness: material.clearcoatRoughness,
        envMapIntensity: material.envMapIntensity,
      });
    }
    const original = wetMaterials.get(material);
    material.roughness = enabled ? 0.19 : original.roughness;
    if ("clearcoat" in material) {
      material.clearcoat = enabled ? 0.82 : original.clearcoat;
      material.clearcoatRoughness = enabled ? 0.12 : original.clearcoatRoughness;
    }
    material.envMapIntensity = enabled ? Math.max(original.envMapIntensity ?? 1, 1.25) : original.envMapIntensity;
    material.needsUpdate = true;
  });
}

export function setWeather(next, ornaments, scene, model) {
  mode = next;
  ornamentsRef = ornaments;
  sceneRef = scene;
  modelRef = model;
  const snow = ornaments.getObjectByName("snow");
  if (snow) snow.visible = mode === 1;
  if (mode === 2) {
    if (!rain.parent) scene.add(rain);
  } else if (rain.parent) rain.parent.remove(rain);
  wetSkin(model, mode === 2);
}

export function updateWeather(dt, model, ornaments) {
  if (model !== modelRef) {
    modelRef = model;
    wetSkin(model, mode === 2);
  }
  if (mode !== 2 || !rain.parent) return;
  const positions = rainGeometry.attributes.position;
  const fall = Math.min(dt, 0.05);
  for (let i = 0; i < RAIN_COUNT; i++) {
    const k = i * 3;
    rainPositions[k + 1] -= rainVelocity[i] * fall;
    rainPositions[k] += Math.sin((rainPositions[k + 1] + i) * 9) * fall * 0.018;
    if (rainPositions[k + 1] < -0.34) {
      rainPositions[k + 1] = 0.34 + Math.random() * 0.12;
      rainPositions[k] = (Math.random() - 0.5) * 0.72;
    }
  }
  positions.needsUpdate = true;
}
