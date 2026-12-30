import * as THREE from "three";
import { loadScene } from "../car";
import { Glide, type App, type Tool } from "../app";
import type { Key } from "../text";
import { button, el, note, onSpeak, row, say } from "../ui";
import { FILES } from "./files";

const STEPS: Key[] = ["s1", "s2", "s3", "s4", "s5", "s6", "s7"];
const NEEDS: Key[] = ["n1", "n2", "n3", "n4"];
// the step at which each piece goes on, and where it waits until then, in metres
const PIECES: [RegExp, number, THREE.Vector3Tuple][] = [
  [/^windows/, 4, [0, 1.1, 0]], [/^wheel_.*_left/, 5, [1.3, 0, 0]],
  [/^wheel_.*_right/, 5, [-1.3, 0, 0]], [/^wing/, 6, [0, 0.9, -0.5]],
];

/** How to print and put together the 1:24 kit, with the pieces shown step by step. */
export const build = (app: App): Tool => {
  let kit: THREE.Group | undefined, step = 0;
  const moves: { o: THREE.Object3D; home: THREE.Vector3; away: THREE.Vector3; at: number; go: Glide }[] = [];
  const words = el("p", { className: "step" }), count = el("strong");
  const show = () => {
    count.textContent = `${say("step")} ${step + 1} / ${STEPS.length}`;
    words.textContent = say(STEPS[step]);
    moves.forEach((m) => (m.go.goal = step >= m.at ? 0 : 1));
    app.redraw();
  };
  const go = (by: number) => {
    step = THREE.MathUtils.clamp(step + by, 0, STEPS.length - 1);
    show();
  };
  return {
    name: "build",
    build(panel) {
      const list = el("ul");
      NEEDS.forEach((t) => list.append(el("li", { t })));
      panel.append(count, words, row(button("back", () => go(-1)), button("next", () => go(1))),
        el("h3", { t: "need" }), list, el("h3", { t: "files" }),
        ...FILES.filter((f) => f.kit).map((f) => f.link()), note("kitNote"));
      onSpeak(show);
    },
    async open() {
      app.car.root.visible = false;
      app.look([[-4.4, 2.6, 5.2], [0, 0.55, 0]]);
      if (!kit) {
        kit = await loadScene("kit.glb");
        const dark = new THREE.MeshPhysicalMaterial({ color: 0x141518, roughness: 0.25, clearcoat: 1 });
        kit.updateWorldMatrix(true, true);
        const turn = new THREE.Quaternion();
        for (const [test, at, away] of PIECES) {
          kit.traverse((o) => {
            if (!test.test(o.name) || moves.some((m) => m.o === o || m.o === o.parent)) return;
            const inverse = o.parent!.matrixWorld.clone().invert();
            const far = new THREE.Vector3(...away).applyQuaternion(turn.setFromRotationMatrix(inverse));
            moves.push({ o, home: o.position.clone(), away: far, at, go: new Glide(1) });
            if (o.name.startsWith("windows")) o.traverse((q) => q instanceof THREE.Mesh && (q.material = dark));
          });
        }
        moves.forEach((m) => (m.go.now = 1));
      }
      if (app.tool?.name !== "build") return;
      app.scene.add(kit);
      show();
      moves.forEach(({ o, home, away, go }) => o.position.copy(home).addScaledVector(away, go.now));
    },
    close() {
      kit?.removeFromParent();
      app.car.root.visible = true;
    },
    frame(dt) {
      let busy = false;
      for (const { o, home, away, go } of moves) {
        if (!go.step(dt)) continue;
        o.position.copy(home).addScaledVector(away, go.now);
        busy = true;
      }
      return busy;
    },
  };
};
