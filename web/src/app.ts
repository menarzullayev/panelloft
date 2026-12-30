import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { Car, type Part } from "./car";
import { studioFloor, studioLight } from "./studio";
import type { Key } from "./text";
import { $ } from "./ui";

export const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

/** One entry in the tool column. */
export interface Tool {
  name: Key;
  /** Fill the panel, once. */
  build(panel: HTMLElement): void;
  open?(): void;
  close?(): void;
  /** A click on the car; `hit` is missing when the click went past it. */
  click?(hit?: Hit): void;
  /** The same in window pixels, for tools that draw their own picture. */
  tap?(x: number, y: number): void;
  /** Runs every frame while the tool is open. Return true to keep drawing. */
  frame?(dt: number): boolean;
  /** Draws the picture in place of the usual single view. */
  draw?(): void;
}
export interface Hit {
  part: Part;
  point: THREE.Vector3;
  face: THREE.Face;
}

/** A value that glides toward its goal. */
export class Glide {
  now = 0;
  constructor(public goal = 0, private pace = 4) {}
  step(dt: number): boolean {
    const old = this.now;
    this.now = calm ? this.goal : THREE.MathUtils.damp(this.now, this.goal, this.pace, dt);
    if (Math.abs(this.now - this.goal) < 1e-4) this.now = this.goal;
    return this.now !== old;
  }
}

type View = [THREE.Vector3Tuple, THREE.Vector3Tuple];
// camera position, then the point it looks at
export const VIEWS: Partial<Record<Key, View>> = {
  front: [[-3.9, 1.35, 5.1], [0, 0.45, 0]], side: [[-7, 0.95, 0], [0, 0.5, 0]],
  rear: [[-3.7, 1.7, -5.2], [0, 0.5, 0]], top: [[-0.01, 8.6, 0], [0, 0.4, 0]],
  under: [[-3.2, -4.6, 2.6], [0, 0.35, 0]], motor: [[-1.4, 2.6, -3.0], [0, 0.65, -0.95]],
  cabin: [[0.12, 1.0, -0.12], [0.16, 0.74, 0.7]],
};

export class App {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(32, 1, 0.02, 80);
  readonly controls: OrbitControls;
  readonly doors = new Glide();
  readonly wing = new Glide();
  readonly apart = new Glide(0, 5);
  readonly floor = studioFloor();
  car!: Car;
  tool?: Tool;
  selected?: Part;
  /** Called when a part is picked or let go. */
  readonly onSelect: ((part?: Part) => void)[] = [];
  /** Run every frame whatever tool is open; return true to keep drawing. */
  readonly always: ((dt: number) => boolean)[] = [];
  /** Free part of the window, left of which the tool column sits. */
  private inset = { left: 0, bottom: 0 };
  private dirty = true;
  private inside = false;
  back = 1; // how many times farther the camera stands in a narrow window
  private flight = { t: 1, at: new THREE.Vector3(), to: new THREE.Vector3(), at0: new THREE.Vector3(), to0: new THREE.Vector3() };
  private glow = new THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>(
    undefined, new THREE.MeshBasicMaterial({
      color: 0xd9ad4e, transparent: true, opacity: 0.32, depthTest: false, depthWrite: false,
    }),
  );

  constructor() {
    const canvas = $<HTMLCanvasElement>("view");
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.toneMapping = THREE.NeutralToneMapping;
    this.renderer.toneMappingExposure = 0.95;
    this.renderer.localClippingEnabled = true;
    this.scene.background = new THREE.Color(0x0b0c0e);
    this.scene.fog = new THREE.Fog(0x0b0c0e, 9, 18);
    this.scene.environment = studioLight(this.renderer);
    this.scene.add(this.floor);
    this.glow.renderOrder = 5;
    this.controls = new OrbitControls(this.camera, canvas);
    Object.assign(this.controls, {
      enableDamping: !calm, dampingFactor: 0.06, enablePan: false, maxPolarAngle: 2.7,
      minDistance: 0.25, maxDistance: 12, autoRotateSpeed: 0.7,
    });
    this.controls.addEventListener("change", () => (this.dirty = true));
    addEventListener("resize", () => this.resize());
    this.listenForClicks(canvas);
  }

  redraw(): void {
    this.dirty = true;
  }

  start(car: Car): void {
    this.car = car;
    this.scene.add(car.root);
    for (const m of car.materials) {
      if (m.name !== "carbon") continue;
      m.envMap = this.scene.environment; // its own, dimmer: flat floors would mirror a whole lamp
      m.envMapIntensity = 0.35;
    }
    this.look("front", true);
    const timer = new THREE.Timer();
    this.renderer.setAnimationLoop((now) => {
      timer.update(now);
      this.frame(Math.min(timer.getDelta(), 0.1));
    });
  }

  /** Fly to one of the views, or to a given place. */
  look(view: Key | View, jump = false): void {
    const [at, to] = typeof view === "string" ? VIEWS[view]! : view;
    const f = this.flight;
    f.at0.copy(this.camera.position);
    f.to0.copy(this.controls.target);
    f.at.set(...at);
    f.to.set(...to);
    this.inside = view === "cabin";
    if (!this.inside) f.at.sub(f.to).multiplyScalar(this.back).add(f.to);
    if (view === "motor") this.apartGlass(true);
    else if (typeof view === "string") this.apartGlass(false);
    this.lens();
    f.t = jump || calm ? 0.9999 : 0;
  }

  /** Lift the glass off so that the engine can be seen. */
  private apartGlass(off: boolean): void {
    for (const name of ["engine_glass", "engine_vents"]) {
      const part = this.car.byName.get(name)!;
      if (off) part.mesh.userData.off = true;
      else if (part.mesh.userData.off) part.mesh.userData.off = false;
      else continue;
      part.mesh.visible = !off;
    }
  }

  select(part?: Part): void {
    this.selected = part;
    this.glow.removeFromParent();
    if (part) {
      this.glow.geometry = part.mesh.geometry;
      part.mesh.add(this.glow);
    }
    this.onSelect.forEach((f) => f(part));
    this.redraw();
  }

  use(tool?: Tool): void {
    this.tool?.close?.();
    this.tool = tool;
    tool?.open?.();
    this.resize();
  }

  setInset(left: number, bottom: number): void {
    this.inset = { left, bottom };
    this.resize();
  }

  /** Fit the free part of the window: narrow windows step back instead of widening the lens. */
  private lens(): void {
    const { innerWidth: w, innerHeight: h } = window;
    const free = { w: w - this.inset.left, h: h - this.inset.bottom };
    const lens = Math.tan(THREE.MathUtils.degToRad(this.inside ? 31 : 16));
    const back = this.inside ? 1 : Math.max(1, 0.41 / (free.w / free.h) / lens);
    if (!this.inside && back !== this.back) {
      const { target } = this.controls;
      this.camera.position.sub(target).multiplyScalar(back / this.back).add(target);
      this.flight.at.sub(this.flight.to).multiplyScalar(back / this.back).add(this.flight.to);
      this.back = back;
      this.controls.maxDistance = 12 * back;
      Object.assign(this.scene.fog!, { near: 9 * back, far: 18 * back });
    }
    const c = this.camera;
    c.aspect = w / h;
    c.fov = THREE.MathUtils.radToDeg(2 * Math.atan((lens * h) / free.h));
    c.setViewOffset(w, h, -this.inset.left / 2, this.inset.bottom / 2, w, h);
    c.updateProjectionMatrix();
  }

  resize(): void {
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.setSize(innerWidth, innerHeight, false);
    this.lens();
    this.redraw();
  }

  /** What lies under a point of the window. */
  pick(x: number, y: number): Hit | undefined {
    const at = new THREE.Vector2((2 * x) / innerWidth - 1, 1 - (2 * y) / innerHeight);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(at, this.camera);
    const shown = this.car.parts.filter((p) => p.mesh.visible).map((p) => p.mesh);
    for (const h of ray.intersectObjects(shown, false)) {
      const cut = (h.object as THREE.Mesh<THREE.BufferGeometry, THREE.Material>).material.clippingPlanes;
      if (cut?.some((p) => p.distanceToPoint(h.point) < 0)) continue;
      return { part: h.object.userData.part as Part, point: h.point, face: h.face! };
    }
    return undefined;
  }

  private listenForClicks(canvas: HTMLCanvasElement): void {
    let from: [number, number, number] | undefined;
    canvas.addEventListener("pointerdown", (e) => {
      this.flight.t = 1;
      from = [e.clientX, e.clientY, e.timeStamp];
    });
    canvas.addEventListener("pointerup", (e) => {
      if (!from) return;
      const [x, y] = [e.clientX, e.clientY];
      const tapped = Math.hypot(x - from[0], y - from[1]) < 6 && e.timeStamp - from[2] < 600;
      from = undefined;
      if (!tapped) return;
      this.tool?.tap?.(x, y);
      if (this.tool?.click) this.tool.click(this.pick(x, y));
    });
  }

  private frame(dt: number): void {
    let busy = this.controls.autoRotate;
    if (this.doors.step(dt)) {
      this.car.move("door_left", this.doors.now);
      this.car.move("door_right", this.doors.now);
      this.dirty = true;
    }
    if (this.wing.step(dt)) {
      this.car.move("wing", this.wing.now);
      this.dirty = true;
    }
    if (this.apart.step(dt)) {
      for (const p of this.car.parts) p.mesh.position.copy(p.home).addScaledVector(p.apart, this.apart.now);
      this.dirty = true;
    }
    const f = this.flight;
    if (f.t < 1) {
      f.t = Math.min(1, f.t + dt / 1.1);
      const e = THREE.MathUtils.smootherstep(f.t, 0, 1);
      this.camera.position.lerpVectors(f.at0, f.at, e);
      this.controls.target.lerpVectors(f.to0, f.to, e);
      busy = true;
    }
    this.controls.update(dt);
    for (const g of this.always) busy = g(dt) || busy;
    busy = this.tool?.frame?.(dt) || busy;
    if (!busy && !this.dirty) return;
    this.dirty = false;
    this.floor.visible = this.camera.position.y > 0;
    if (this.tool?.draw) this.tool.draw();
    else this.renderer.render(this.scene, this.camera);
  }

  /** After the shape changes, put moving parts back where they were. */
  settle(): void {
    this.car.move("door_left", this.doors.now);
    this.car.move("door_right", this.doors.now);
    this.car.move("wing", this.wing.now);
    this.redraw();
  }
}
