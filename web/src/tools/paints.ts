import * as THREE from "three";
import type { App, Tool } from "../app";
import { note } from "../ui";
import { PAINTS, type Paint } from "./look";

/** Six paints at once: the same scene drawn six times. */
export const paints = (app: App, paint: Paint): Tool => {
  let left = 0, top = 0, bottom = 0;
  const cells = () => {
    const w = innerWidth - left, h = innerHeight - top - bottom;
    const cols = w > h * 1.1 ? 3 : 2, rows = 6 / cols;
    return PAINTS.map((_, i) => ({
      x: left + ((i % cols) * w) / cols, y: top + (Math.floor(i / cols) * h) / rows, w: w / cols, h: h / rows,
    }));
  };
  return {
    name: "paints",
    build: (panel) => panel.append(note("paintsNote")),
    open() {
      const column = document.getElementById("column")!.getBoundingClientRect();
      const phone = innerWidth <= 760;
      left = phone ? 0 : column.right;
      top = phone ? 96 : 0;
      bottom = phone ? innerHeight - column.top : 0;
    },
    tap(x, y) {
      const i = cells().findIndex((c) => x >= c.x && x < c.x + c.w && y >= c.y && y < c.y + c.h);
      if (i >= 0) paint.set(i);
    },
    draw() {
      const { renderer: r, scene, camera: c, car } = app;
      const view = c.view && { ...c.view };
      const { fov, aspect } = c;
      const keep = car.paint.color.clone(), metal = car.paint.metalness;
      r.clear();
      r.setScissorTest(true);
      cells().forEach((b, i) => {
        const y = innerHeight - b.y - b.h;
        r.setViewport(b.x, y, b.w, b.h);
        r.setScissor(b.x, y, b.w - 1, b.h - 1);
        c.clearViewOffset();
        c.aspect = b.w / b.h;
        c.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.max(0.29, 0.43 / c.aspect) / app.back));
        c.updateProjectionMatrix();
        car.paint.color.set(PAINTS[i][1]);
        car.paint.metalness = PAINTS[i][2];
        r.render(scene, c);
      });
      r.setScissorTest(false);
      r.setViewport(0, 0, innerWidth, innerHeight);
      car.paint.color.copy(keep);
      car.paint.metalness = metal;
      Object.assign(c, { fov, aspect });
      if (view) c.setViewOffset(view.fullWidth, view.fullHeight, view.offsetX, view.offsetY, view.width, view.height);
      c.updateProjectionMatrix();
    },
  };
};
