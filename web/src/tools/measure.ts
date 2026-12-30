import * as THREE from "three";
import type { App, Hit, Tool } from "../app";
import { button, el, note, number, row, say, toggle } from "../ui";

export const measure = (app: App): Tool => {
  const drawn = new THREE.Group();
  drawn.renderOrder = 6;
  const ink = new THREE.LineBasicMaterial({ color: 0xe0b75a, depthTest: false });
  const dot = new THREE.MeshBasicMaterial({ color: 0xe0b75a, depthTest: false });
  const labels: { at: THREE.Vector3; box: HTMLElement }[] = [];
  const clicks = new THREE.Group(), overall = new THREE.Group();
  drawn.add(clicks, overall);
  let first: THREE.Vector3 | undefined;
  let whole = false;

  const mark = (at: THREE.Vector3, words: () => string, into: THREE.Group, low = false) => {
    const box = el("div", { className: low ? "tag low" : "tag" });
    box.textContent = words();
    document.body.append(box);
    labels.push({ at, box });
    into.userData.boxes = [...(into.userData.boxes ?? []), box];
  };
  const line = (a: THREE.Vector3, b: THREE.Vector3, into: THREE.Group) => {
    const o = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]), ink);
    o.renderOrder = 6;
    into.add(o);
  };
  const wipe = (group: THREE.Group) => {
    group.clear();
    for (const box of (group.userData.boxes ?? []) as HTMLElement[]) {
      box.remove();
      labels.splice(labels.findIndex((l) => l.box === box), 1);
    }
    group.userData.boxes = [];
    app.redraw();
  };
  /** The corner of the clicked triangle, if it is near on the screen. */
  const snap = ({ part, point, face }: Hit) => {
    const p = part.mesh.geometry.getAttribute("position");
    const on = (v: THREE.Vector3) => {
      const s = v.clone().project(app.camera);
      return new THREE.Vector2((s.x * innerWidth) / 2, (s.y * innerHeight) / 2);
    };
    let best = point, near = 12;
    for (const i of [face.a, face.b, face.c]) {
      const v = new THREE.Vector3().fromBufferAttribute(p, i).applyMatrix4(part.mesh.matrixWorld);
      const d = on(v).distanceTo(on(point));
      if (d < near) [best, near] = [v, d];
    }
    return best;
  };
  const drawOverall = () => {
    wipe(overall);
    if (!whole) return;
    const { min, max } = app.car.box();
    const at = (x: number, y: number, z: number) => new THREE.Vector3(x / 1000, z / 1000, -y / 1000);
    const side = min.x - 180, z = 5;
    const runs: [THREE.Vector3, THREE.Vector3, () => string][] = [
      [at(side, min.y, z), at(side, max.y, z), () => `${say("length")} ${number(max.y - min.y)} mm`],
      [at(min.x, min.y - 180, z), at(max.x, min.y - 180, z), () => `${say("width")} ${number(max.x - min.x)} mm`],
      [at(side, max.y, 0), at(side, max.y, max.z), () => `${say("height")} ${number(max.z)} mm`],
    ];
    runs.forEach(([a, b, words], i) => {
      line(a, b, overall);
      mark(a.clone().lerp(b, 0.5), words, overall, i === 0);
    });
  };
  return {
    name: "measure",
    build(panel) {
      panel.append(note("measureNote"), row(
        button("clear", () => {
          first = undefined;
          wipe(clicks);
        }),
        toggle("overall", false, (on) => {
          whole = on;
          drawOverall();
        }),
      ));
    },
    open() {
      app.scene.add(drawn);
      app.controls.autoRotate = false;
      drawOverall();
    },
    close() {
      drawn.removeFromParent();
      first = undefined;
      wipe(clicks);
      wipe(overall);
    },
    click(hit) {
      if (!hit) return;
      const p = snap(hit).clone();
      const o = new THREE.Mesh(new THREE.SphereGeometry(0.008, 12, 8), dot);
      o.position.copy(p);
      o.renderOrder = 6;
      clicks.add(o);
      if (first) {
        const a = first, mm = a.distanceTo(p) * 1000;
        line(a, p, clicks);
        mark(a.clone().lerp(p, 0.5), () => `${number(mm, mm < 100 ? 1 : 0)} mm`, clicks);
        first = undefined;
      } else first = p;
      app.redraw();
    },
    frame() {
      const v = new THREE.Vector3();
      for (const { at, box } of labels) {
        v.copy(at).project(app.camera);
        box.hidden = v.z > 1;
        const x = Math.min(((v.x + 1) * innerWidth) / 2, innerWidth - box.offsetWidth - 16);
        box.style.translate = `${x}px ${((1 - v.y) * innerHeight) / 2}px`;
      }
      return false;
    },
  };
};
