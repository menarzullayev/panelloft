import * as THREE from "three";
import { LineMaterial } from "three/addons/lines/LineMaterial.js";
import { LineSegments2 } from "three/addons/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/addons/lines/LineSegmentsGeometry.js";
import type { App, Tool } from "../app";
import { el, note, number, onSpeak, row, slider, toggle } from "../ui";
import { bend } from "../warp";

interface Flow {
  area: number; // frontal area in m2
  points: number;
  lines: number[][]; // x, y, z in mm and speed in percent of the wind, half of the car
}
// Typical of low mid-engined cars with a wing: [drag, downforce], wing down and wing up.
const GUESS = [[0.34, 0.3], [0.37, 0.52]];
const RHO = 1.2;

export const air = (app: App): Tool => {
  let flow: Flow | undefined, kmh = 200, up = false;
  let drawn: LineSegments2 | undefined;
  const ink = new LineMaterial({
    vertexColors: true, linewidth: 1.7, dashed: true, dashSize: 0.42, gapSize: 0.14,
    transparent: true, opacity: 0.85,
  });
  const values = [el("strong"), el("strong"), el("strong")];
  const show = () => {
    const v = kmh / 3.6, [cd, cl] = GUESS[+up];
    const push = 0.5 * RHO * v * v * (flow?.area ?? 1.94);
    values[0].textContent = `${number((push * cl) / 9.81)} kg`;
    values[1].textContent = `${number(push * cd)} N`;
    values[2].textContent = `${number((push * cd * v) / 1000)} kW`;
  };
  const ramp = [0x2f6fb0, 0xcfd6d8, 0xe8a13a, 0xe2433f].map((c) => new THREE.Color(c));
  const shade = (s: number) => {
    // 60% of the wind and less is blue, the wind itself is pale, 170% and more is red
    const k = THREE.MathUtils.clamp(s < 100 ? (s - 60) / 40 : 1 + ((s - 100) / 70) * 2, 0, 3);
    const i = Math.min(2, Math.floor(k));
    return ramp[i].clone().lerp(ramp[i + 1], k - i);
  };
  const draw = () => {
    if (!flow) return;
    drawn?.removeFromParent();
    drawn?.geometry.dispose();
    const at: number[] = [], color: number[] = [];
    for (const q of flow.lines) {
      for (const side of [1, -1]) {
        let last: number[] | undefined, tint: THREE.Color | undefined;
        for (let i = 0; i < q.length; i += 4) {
          const [x, y, z] = bend(app.car.dials, side * q[i], q[i + 1], q[i + 2]);
          const p = [x / 1000, z / 1000, -y / 1000], c = shade(q[i + 3]);
          if (last && tint) {
            at.push(...last, ...p);
            color.push(...tint.toArray(), ...c.toArray());
          }
          [last, tint] = [p, c];
        }
      }
    }
    const g = new LineSegmentsGeometry().setPositions(at).setColors(color);
    drawn = new LineSegments2(g, ink);
    drawn.computeLineDistances();
    drawn.frustumCulled = false;
    app.scene.add(drawn);
    app.redraw();
  };
  return {
    name: "air",
    build(panel) {
      const facts = el("dl", { className: "facts" });
      (["down", "drag", "power"] as const).forEach((k, i) => facts.append(el("dt", { t: k }), el("dd", {}, values[i])));
      const key = el("div", { className: "ramp" }, el("span", { t: "slow" }), el("i"), el("span", { t: "fast" }));
      panel.append(
        slider("speed", [0, 350], kmh, "km/h", (v) => {
          kmh = v;
          show();
        }, 10),
        row(toggle("wingUp", false, (on) => {
          up = on;
          app.wing.goal = on ? 1 : 0;
          show();
        })),
        facts, key, note("airNote"),
      );
      onSpeak(show);
    },
    async open() {
      app.look([[-5.6, 1.9, 3.4], [0, 0.5, -0.3]]);
      flow ??= (await (await fetch(`${import.meta.env.BASE_URL}flow.json`)).json()) as Flow;
      show();
      if (app.tool?.name === "air") draw();
    },
    close() {
      drawn?.removeFromParent();
      app.wing.goal = 0;
    },
    frame(dt) {
      ink.dashOffset -= (kmh / 200) * 2.4 * dt;
      return !!drawn && kmh > 0;
    },
  };
};
