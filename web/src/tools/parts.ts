import * as THREE from "three";
import type { App, Tool } from "../app";
import type { Part } from "../car";
import type { Key } from "../text";
import { button, el, note, number, onSpeak, partName, row, say, slider } from "../ui";
import { bend } from "../warp";

const SYSTEMS: Key[] = ["body", "trim", "rear", "chassis", "engine", "cabin"];

/** Size along the car's own axes: width, length, height. */
export const size = (app: App, { points: p }: Part) => {
  const box = new THREE.Box3(), v = new THREE.Vector3();
  for (let i = 0; i < p.length; i += 3) {
    box.expandByPoint(v.set(...bend(app.car.dials, p[i], p[i + 1], p[i + 2])));
  }
  const s = box.getSize(v);
  return `${number(s.x)} × ${number(s.y)} × ${number(s.z)} mm`;
};

export const parts = (app: App): Tool => {
  const items = new Map<Part, HTMLButtonElement>();
  let wide = false;
  const show = (test: (p: Part) => boolean) => {
    for (const [p, b] of items) {
      p.mesh.visible = test(p);
      b.classList.toggle("off", !p.mesh.visible);
    }
    app.redraw();
  };
  return {
    name: "parts",
    build(panel) {
      const search = el("input", { type: "search" });
      const list = el("div", { className: "list" });
      const none = note("nothing");
      const chosen = el("div", { className: "chosen" });
      for (const key of SYSTEMS) {
        const group = el("section", {}, el("h3", { t: key }));
        for (const p of app.car.parts.filter((q) => q.system === key)) {
          const b = el("button", { type: "button", className: "part" });
          b.onclick = () => app.select(app.selected === p ? undefined : p);
          items.set(p, b);
          group.append(b);
        }
        list.append(group);
      }
      const filter = () => {
        const q = search.value.trim().toLowerCase().replace(/['’ʻ`]/g, "‘");
        for (const [p, b] of items) b.hidden = !`${b.textContent} ${p.name}`.toLowerCase().includes(q);
        list.querySelectorAll("section").forEach((s) => (s.hidden = !s.querySelector(".part:not([hidden])")));
        none.hidden = !!list.querySelector(".part:not([hidden])");
      };
      search.oninput = filter;
      const name = el("strong"), dims = el("span");
      chosen.append(name, dims, row(
        button("hide", () => {
          const p = app.selected!;
          app.select();
          show((q) => q !== p && q.mesh.visible);
        }),
        button("only", () => show((q) => q === app.selected)),
      ));
      const describe = (p?: Part) => {
        chosen.hidden = !p;
        items.forEach((b, q) => b.setAttribute("aria-pressed", String(q === p)));
        if (!p) return;
        name.textContent = partName(p.name);
        dims.textContent = size(app, p);
        if (app.tool?.name === "parts") items.get(p)!.scrollIntoView({ block: "nearest" });
      };
      app.onSelect.push(describe);
      onSpeak(() => {
        search.placeholder = search.ariaLabel = say("search");
        for (const [p, b] of items) b.textContent = partName(p.name);
        describe(app.selected);
        filter();
      });
      panel.append(
        slider("explode", [0, 100], 0, "%", (v) => {
          app.apart.goal = v / 100;
          if (v > 30 && !wide) app.look([[-5.6, 3.1, 6.6], [0, 1.0, 0]]);
          wide = v > 30;
        }),
        chosen, note("partsNote"), search, row(button("all", () => show(() => true))), none, list,
      );
    },
    click: (hit) => app.select(hit?.part),
    close: () => app.select(),
  };
};
