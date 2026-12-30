import type { App, Tool } from "../app";
import type { Key } from "../text";
import { button, el, note, row, slider, type Slider } from "../ui";
import { FLAT, LIMITS, type Dials } from "../warp";

export const shape = (app: App): Tool => ({
  name: "shape",
  build(panel) {
    const d: Dials = { ...FLAT };
    const keys = Object.keys(LIMITS) as (keyof Dials)[];
    const command = el("code");
    let waiting = false;
    const apply = (done: boolean) => {
      if (done) {
        app.car.reshape(d, true);
        app.settle();
      } else if (!waiting) {
        waiting = true;
        requestAnimationFrame(() => {
          waiting = false;
          app.car.reshape(d, false);
          app.settle();
        });
      }
      const flags = keys.filter((k) => d[k]).map((k) => ` --${k} ${d[k]}`).join("");
      command.textContent = `python -m solenne_v12 car.glb${flags}`;
    };
    const dials: Slider[] = keys.map((k) => slider(k as Key, LIMITS[k], 0, "mm", (v, done) => {
      d[k] = v;
      apply(done);
    }));
    panel.append(...dials, row(button("reset", () => {
      Object.assign(d, FLAT);
      dials.forEach((s) => s.set(0));
      apply(true);
    })), note("shapeNote"), command);
    apply(true);
  },
});
