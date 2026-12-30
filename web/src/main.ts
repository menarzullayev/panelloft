import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { projectUv, studioFloor, studioLight, weave } from "./studio";
import { TEXT, type Key, type Lang } from "./text";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

const PAINTS: [Key, string, number][] = [
  ["garnet", "#7d0a14", 0.35], ["graphite", "#24272c", 0.6], ["pearl", "#d9d8d2", 0.1],
  ["lagoon", "#0b3f63", 0.45], ["moss", "#1f3b2a", 0.45], ["amber", "#c9720c", 0.3],
];
// camera position, then the point it looks at
const VIEWS: [Key, THREE.Vector3Tuple, THREE.Vector3Tuple][] = [
  ["front", [-3.9, 1.35, 5.1], [0, 0.45, 0]], ["side", [-7, 0.95, 0], [0, 0.5, 0]],
  ["rear", [-3.7, 1.7, -5.2], [0, 0.5, 0]], ["top", [-0.01, 8.6, 0], [0, 0.4, 0]],
  ["cabin", [0.12, 1.0, -0.12], [0.16, 0.74, 0.7]],
];

const renderer = new THREE.WebGLRenderer({ canvas: $("view"), antialias: true });
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 0.95;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b0c0e);
scene.fog = new THREE.Fog(0x0b0c0e, 9, 16);
scene.environment = studioLight(renderer);
scene.add(studioFloor());

const camera = new THREE.PerspectiveCamera(32, 1, 0.02, 60);
const controls = new OrbitControls(camera, renderer.domElement);
Object.assign(controls, {
  enableDamping: !calm, dampingFactor: 0.06, enablePan: false, maxPolarAngle: 1.55,
  minDistance: 0.25, maxDistance: 11, autoRotateSpeed: 0.7,
});

/** A value that glides toward its goal. */
class Glide {
  goal = 0;
  now = 0;
  step(dt: number): number {
    this.now = calm ? this.goal : THREE.MathUtils.damp(this.now, this.goal, 4, dt);
    return this.now;
  }
}
const doors = new Glide();
const wing = new Glide();
const move = { t: 1, at: new THREE.Vector3(), to: new THREE.Vector3(), at0: new THREE.Vector3(), to0: new THREE.Vector3() };
const joints = new Map<string, { node: THREE.Object3D; rest: THREE.Matrix4; low: number; high: number }>();
const lights: [THREE.MeshStandardMaterial, number][] = [];
let paint: THREE.MeshPhysicalMaterial | undefined;

let inside = false;
/** Keep the whole car in frame on narrow screens by widening the lens. */
function fit(): void {
  const across = Math.tan(THREE.MathUtils.degToRad(19)) / camera.aspect;
  const portrait = THREE.MathUtils.radToDeg(2 * Math.atan(across));
  camera.fov = inside ? 62 : THREE.MathUtils.clamp(portrait, 32, 70);
  camera.updateProjectionMatrix();
}

function look(k: number, jump = false): void {
  const [name, at, to] = VIEWS[k];
  move.at0.copy(camera.position);
  move.to0.copy(controls.target);
  move.at.set(...at);
  move.to.set(...to);
  inside = name === "cabin";
  if (!inside && camera.aspect < 1) move.at.sub(move.to).multiplyScalar(1.3).add(move.to);
  fit();
  move.t = jump || calm ? 0.9999 : 0;
}

let lang: Lang = navigator.language.startsWith("uz") ? "uz" : "en";
function speak(): void {
  document.documentElement.lang = lang;
  document.querySelectorAll<HTMLElement>("[data-t]").forEach((o) => {
    const word = TEXT[lang][o.dataset.t as Key];
    if (o.classList.contains("swatch")) {
      o.title = word;
      o.ariaLabel = word;
    } else o.textContent = word;
  });
  $("lang").textContent = TEXT[lang].other;
}
$("lang").onclick = () => {
  lang = lang === "en" ? "uz" : "en";
  speak();
};

function button(into: string, key: Key, act: (b: HTMLButtonElement) => void): HTMLButtonElement {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "key";
  b.dataset.t = key;
  b.onclick = () => act(b);
  $(into).append(b);
  return b;
}
const press = (b: HTMLElement, on: boolean) => b.setAttribute("aria-pressed", String(on));
const pick = (b: HTMLElement) => b.parentElement!.querySelectorAll("button").forEach((o) => press(o, o === b));

PAINTS.forEach(([key, color, metal], i) => {
  const b = button("paints", key, (b) => {
    paint?.color.set(color);
    if (paint) paint.metalness = metal;
    pick(b);
  });
  b.className = "swatch";
  b.style.setProperty("--c", color);
  press(b, i === 0);
});
VIEWS.forEach(([key], i) => button("views", key, (b) => {
  look(i);
  pick(b);
}).setAttribute("aria-pressed", String(i === 0)));

function toggle(key: Key, on: boolean, act: (on: boolean) => void): void {
  const b = button("moves", key, () => {
    on = !on;
    press(b, on);
    act(on);
  });
  press(b, on);
  act(on);
}

function setUp(car: THREE.Object3D): void {
  car.updateWorldMatrix(true, true);
  const twill = weave();
  const seen = new Set<THREE.Material>();
  car.traverse((o) => {
    if (o.userData.joint) {
      const { low, high } = o.userData as { low: number; high: number };
      o.matrixAutoUpdate = false;
      o.updateMatrix();
      joints.set(o.name, { node: o, rest: o.matrix.clone(), low, high });
    }
    if (!(o instanceof THREE.Mesh)) return;
    const m = o.material as THREE.MeshPhysicalMaterial;
    if (m.name === "carbon") projectUv(o, 0.024);
    if (m.transparent) o.renderOrder = 1;
    if (seen.has(m)) return;
    seen.add(m);
    if (m.name === "paint") paint = m;
    if (m.name === "carbon") {
      m.map = twill;
      m.color.set(0xffffff);
    }
    if (m.name.startsWith("light_")) lights.push([m, m.emissiveIntensity]);
    if (m.transparent) m.depthWrite = false;
  });
  scene.add(car);
  toggle("doors", false, (on) => (doors.goal = on ? 1 : 0));
  toggle("wing", false, (on) => (wing.goal = on ? 1 : 0));
  toggle("lights", true, (on) => lights.forEach(([m, k]) => (m.emissiveIntensity = on ? k : 0.02)));
  toggle("spin", !calm, (on) => (controls.autoRotate = on));
  speak();
  $("panel").hidden = false;
  $("wait").hidden = true;
}

function resize(): void {
  const { innerWidth: w, innerHeight: h } = window;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  fit();
}
addEventListener("resize", resize);
renderer.domElement.addEventListener("pointerdown", () => (move.t = 1));

const turn = new THREE.Matrix4();
const clock = new THREE.Timer();
function frame(now?: number): void {
  clock.update(now);
  const dt = Math.min(clock.getDelta(), 0.1);
  const [d, w] = [doors.step(dt), wing.step(dt)];
  for (const [name, j] of joints) {
    if (name.startsWith("door_")) {
      turn.makeRotationZ(THREE.MathUtils.degToRad(d * (j.low || j.high)));
    } else if (name === "wing") turn.makeTranslation(0, 0, (w * j.high) / 1000);
    else continue;
    j.node.matrix.multiplyMatrices(j.rest, turn);
    j.node.matrixWorldNeedsUpdate = true;
  }
  if (move.t < 1) {
    move.t = Math.min(1, move.t + dt / 1.1);
    const e = THREE.MathUtils.smootherstep(move.t, 0, 1);
    camera.position.lerpVectors(move.at0, move.at, e);
    controls.target.lerpVectors(move.to0, move.to, e);
  }
  controls.update(dt);
  renderer.render(scene, camera);
}

resize();
speak();
look(0, true);
renderer.setAnimationLoop(frame);

new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).load(
  `${import.meta.env.BASE_URL}solenne_v12.glb`,
  (g) => setUp(g.scene),
  (e) => e.total && $("bar").style.setProperty("--p", `${(100 * e.loaded) / e.total}%`),
  (e) => {
    console.error(e);
    document.querySelector<HTMLElement>("#wait span")!.dataset.t = "failed";
    speak();
  },
);
