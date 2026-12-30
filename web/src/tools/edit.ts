import * as THREE from "three";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import type { App, Tool } from "../app";
import type { Part } from "../car";
import { button, choice, el, note, onSpeak, partName, row, say } from "../ui";

interface State {
  part: Part;
  at: THREE.Vector3;
  turn: THREE.Quaternion;
  size: THREE.Vector3;
  shown: boolean;
  material: THREE.MeshPhysicalMaterial;
}

export const edit = (app: App): Tool => {
  let gizmo: TransformControls;
  const past: State[] = [];
  const keep = (part: Part): State => {
    const m = part.mesh;
    return {
      part, at: m.position.clone(), turn: m.quaternion.clone(), size: m.scale.clone(),
      shown: m.visible, material: m.material,
    };
  };
  const restore = (s: State) => {
    const m = s.part.mesh;
    m.position.copy(s.at);
    m.quaternion.copy(s.turn);
    m.scale.copy(s.size);
    m.visible = s.shown;
    m.material = s.material;
  };
  const undo = () => {
    const s = past.pop();
    if (s) restore(s);
    app.redraw();
  };
  const keys = (e: KeyboardEvent) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      undo();
    }
    if (e.key === "Escape") app.select();
  };
  return {
    name: "edit",
    build(panel) {
      gizmo = new TransformControls(app.camera, app.renderer.domElement);
      gizmo.setSpace("local");
      gizmo.size = 0.8;
      gizmo.addEventListener("change", () => app.redraw());
      gizmo.addEventListener("dragging-changed", (e) => (app.controls.enabled = !e.value));
      gizmo.addEventListener("mouseDown", () => past.push(keep(app.selected!)));
      app.scene.add(gizmo.getHelper());
      const name = el("strong");
      const color = el("input", { type: "color" });
      let fresh = true;
      color.oninput = () => {
        const p = app.selected;
        if (!p) return;
        if (fresh) {
          past.push(keep(p));
          p.mesh.material = p.mesh.material.clone();
          p.mesh.material.map = null;
          fresh = false;
        }
        p.mesh.material.color.set(color.value);
        app.redraw();
      };
      color.onchange = () => (fresh = true);
      const tint = el("label", { className: "pick" }, color, el("span", { t: "color" }));
      const hide = button("hide", () => {
        const p = app.selected!;
        past.push(keep(p));
        p.mesh.visible = false;
        app.select();
      });
      const describe = (p?: Part) => {
        name.textContent = p ? partName(p.name) : say("noPart");
        tint.hidden = hide.hidden = !p;
        if (p) color.value = `#${p.mesh.material.color.getHexString()}`;
        if (app.tool?.name === "edit" && p) gizmo.attach(p.mesh);
        else gizmo.detach();
      };
      app.onSelect.push(describe);
      onSpeak(() => describe(app.selected));
      panel.append(
        note("editNote"), el("div", { className: "chosen" }, name),
        choice<"translate" | "rotate" | "scale">(
          [["shift", "translate"], ["turn", "rotate"], ["scale", "scale"]], 0,
          (m) => gizmo.setMode(m),
        ),
        tint, row(hide),
        row(button("undo", undo), button("undoAll", () => {
          app.select();
          while (past.length) restore(past.pop()!);
          app.redraw();
        })),
      );
    },
    open() {
      app.apart.goal = 0;
      app.controls.autoRotate = false;
      addEventListener("keydown", keys);
    },
    close() {
      removeEventListener("keydown", keys);
      app.select();
      app.controls.enabled = true;
    },
    click(hit) {
      if (!gizmo.axis) app.select(hit?.part);
    },
  };
};
