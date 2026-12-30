import * as THREE from "three";
import type { App, Tool } from "../app";
import { Engine } from "../sound";
import type { Key } from "../text";
import { el, note, number, onSpeak, row, say, slider, toggle, type Switch } from "../ui";

const MASS = 1700, POWER = 740e3, GRIP = 11; // kg, W, m/s2
const TOP = [95, 145, 195, 245, 290, 330, 380]; // km/h at the limiter in each gear
const IDLE = 1100, LIMIT = 9000, REAR = 0.37, FRONT = 0.343;

export const drive = (app: App): Tool => {
  const engine = new Engine();
  let gas = 0, brake = 0, speed = 0, gear = 1, rpm = 0, turned = 0, quiet = 0;
  let starter: Switch;
  const road = lane();
  const [kmh, nth, turns] = [el("strong"), el("strong"), el("strong")];
  const dial = el("i", { className: "revs" });

  const show = () => {
    kmh.textContent = number(speed * 3.6);
    nth.textContent = speed < 0.5 ? say("neutral") : String(gear);
    turns.textContent = number(Math.round(rpm / 50) * 50);
    dial.style.setProperty("--p", `${(100 * rpm) / LIMIT}%`);
  };
  const hold = (t: Key, set: (v: number) => void) => {
    const b = el("button", { t, type: "button", className: "key pedal" });
    const off = () => set(0);
    b.onpointerdown = (e) => {
      b.setPointerCapture(e.pointerId);
      set(1);
    };
    b.onpointerup = b.onpointercancel = b.onblur = off;
    b.onkeydown = (e) => {
      if (e.key === " " || e.key === "Enter") set(1);
    };
    b.onkeyup = off;
    b.oncontextmenu = (e) => e.preventDefault();
    return b;
  };
  const step = (dt: number) => {
    const push = engine.on && gas && quiet <= 0 ? Math.min(GRIP, POWER / (MASS * Math.max(speed, 3))) : 0;
    const drag = (0.5 * 1.2 * 0.68 * speed ** 2) / MASS + (speed > 0.1 ? 0.12 : 0);
    speed = Math.max(0, speed + (push - drag - 10.5 * brake - (gas ? 0 : 0.9)) * dt);
    const at = (g: number) => (speed * 3.6 * LIMIT) / TOP[g - 1];
    quiet -= dt;
    if (at(gear) > 8700 && gear < 7) {
      gear++;
      quiet = 0.09; // a short cut in power while the gear changes
    } else if (gear > 1 && at(gear) < 4200 && at(gear - 1) < 8000) gear--;
    const goal = engine.on ? Math.max(IDLE, at(gear), gas && speed < 8 ? 5200 : 0) : 0;
    rpm = Math.min(LIMIT, THREE.MathUtils.damp(rpm, goal, 14, dt));
    engine.set(rpm + (engine.on ? 25 * Math.sin(performance.now() / 90) : 0), gas && quiet <= 0 ? 1 : 0.05);
  };
  return {
    name: "drive",
    build(panel) {
      starter = toggle("start", false, (on) => {
        if (on) engine.start();
        else engine.stop();
        starter.dataset.t = on ? "stop" : "start";
        starter.textContent = say(starter.dataset.t as Key);
      });
      const level = slider("volume", [0, 100], 60, "%", (v) => engine.loud(v / 100));
      const dl = el("dl", { className: "dials" },
        el("div", {}, kmh, el("span", { textContent: "km/h" })),
        el("div", {}, nth, el("span", { t: "gear" })),
        el("div", {}, turns, el("span", { textContent: "rpm" })));
      panel.append(row(starter), dl, dial,
        row(hold("gas", (v) => {
          if (v && !engine.on) starter.set(true);
          gas = v;
        }), hold("brake", (v) => (brake = v))),
        level, note("driveNote"));
      onSpeak(show);
    },
    open() {
      app.scene.add(road);
      app.redraw();
    },
    close() {
      starter.set(false);
      road.removeFromParent();
      gas = brake = speed = rpm = 0;
      gear = 1;
      app.wing.goal = 0;
      show();
    },
    frame(dt) {
      if (!engine.on && speed === 0 && rpm < 1) return false;
      step(dt);
      show();
      if (speed > 0) {
        turned += speed * dt;
        for (const name of app.car.joints.keys()) {
          if (!name.startsWith("wheel_")) continue;
          const way = name.endsWith("left") ? -1 : 1;
          app.car.move(name, (way * turned) / (name.includes("front") ? FRONT : REAR));
        }
        const m = (road.children[0] as THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>).material;
        m.map!.offset.y = (turned / 6) % 1;
        if (speed * 3.6 > 120) app.wing.goal = 1;
        else if (speed * 3.6 < 80) app.wing.goal = 0;
      }
      return true;
    },
  };
};

/** Lane markings on both sides of the car. */
function lane(): THREE.Group {
  const c = document.createElement("canvas");
  c.width = 4;
  c.height = 128;
  const g = c.getContext("2d")!;
  g.fillStyle = "#6b6a66";
  g.fillRect(0, 0, 4, 48);
  const map = new THREE.CanvasTexture(c);
  map.wrapT = THREE.RepeatWrapping;
  map.repeat.y = 5;
  map.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false });
  const group = new THREE.Group();
  for (const x of [-1.9, 1.9]) {
    const o = new THREE.Mesh(new THREE.PlaneGeometry(0.12, 30), m);
    o.rotation.x = -Math.PI / 2;
    o.position.set(x, 0.001, 0);
    group.add(o);
  }
  return group;
}
