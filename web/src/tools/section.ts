import * as THREE from "three";
import type { App, Tool } from "../app";
import { choice, row, slider, toggle, type Slider } from "../ui";

// Every part is a closed solid, so a back face seen through the cut is the inside of a wall.
const HATCH = `#include <opaque_fragment>
  #if NUM_CLIPPING_PLANES > 0
  if (!gl_FrontFacing) {
    float stripe = step(0.72, fract((gl_FragCoord.x + gl_FragCoord.y) / 9.0));
    gl_FragColor = vec4(mix(vec3(0.72, 0.68, 0.58), vec3(0.30, 0.27, 0.21), stripe), 1.0);
  }
  #endif`;

export const section = (app: App): Tool => {
  const plane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
  // the side that stays, the sign of the position on that axis, and its range in millimetres
  const WAYS = {
    along: [new THREE.Vector3(1, 0, 0), -1, [-1000, 1000]],
    across: [new THREE.Vector3(0, 0, -1), -1, [-2300, 2300]],
    flat: [new THREE.Vector3(0, -1, 0), 1, [150, 1150]],
  } as const;
  let way: keyof typeof WAYS = "along", at = -350, flipped = false;
  let dial: Slider;
  const update = () => {
    const turn = flipped ? -1 : 1;
    plane.normal.copy(WAYS[way][0]).multiplyScalar(turn);
    plane.constant = (at / 1000) * WAYS[way][1] * turn;
    app.redraw();
  };
  const each = (on: boolean) => {
    for (const p of app.car.parts) {
      const m = p.mesh.material;
      if (!m.userData.hatched) {
        m.userData.hatched = true;
        m.onBeforeCompile = (s) => {
          s.fragmentShader = s.fragmentShader.replace("#include <opaque_fragment>", HATCH);
        };
      }
      m.clippingPlanes = on ? [plane] : null;
      m.side = on ? THREE.DoubleSide : THREE.FrontSide;
      m.needsUpdate = true;
    }
    app.redraw();
  };
  return {
    name: "section",
    build(panel) {
      const pick = choice<keyof typeof WAYS>([["along", "along"], ["across", "across"], ["flat", "flat"]], 0, (w) => {
        way = w;
        const [lo, hi] = WAYS[w][2];
        Object.assign(dial.input, { min: String(lo), max: String(hi) });
        at = { along: -350, across: 100, flat: 600 }[w];
        dial.set(at);
        update();
        app.look(({ along: "side", across: "front", flat: "top" } as const)[w]);
      });
      dial = slider("cut", [-1000, 1000], at, "mm", (v) => {
        at = v;
        update();
      });
      panel.append(pick, dial, row(toggle("flip", false, (on) => {
        flipped = on;
        update();
      })));
    },
    open() {
      update();
      each(true);
      if (way === "along") app.look("side");
    },
    close: () => each(false),
  };
};
