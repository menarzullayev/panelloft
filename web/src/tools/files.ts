import * as THREE from "three";
import type { App, Tool } from "../app";
import type { Part } from "../car";
import type { Key } from "../text";
import { button, el, note, save } from "../ui";

const RELEASE = "https://github.com/menarzullayev/panelloft/releases/latest/download/";

class File {
  constructor(readonly name: string, readonly what: Key, readonly group: Key, readonly kit = false) {}
  link(): HTMLAnchorElement {
    const kind = this.name.replace(/^[^.]+\./, "").replace(".zip", "").toUpperCase();
    return el("a", { className: "file", href: RELEASE + this.name }, el("span", { t: this.what }), el("b", { textContent: kind }));
  }
}
export const FILES = [
  new File("solenne_v12.step.zip", "full", "fileCad"),
  new File("solenne_v12.glb", "full", "fileGame"),
  new File("solenne_v12.3mf", "full", "filePrint"),
  new File("solenne_v12.stl.zip", "full", "filePrint"),
  new File("solenne_v12_kit.3mf", "kit3mf", "filePrint", true),
  new File("solenne_v12_kit.stl", "kitStl", "filePrint", true),
];

/** Copy of the car as it stands, without the highlight and the hidden parts. */
function copy(app: App, only?: Part): THREE.Group {
  const out = new THREE.Group();
  app.car.root.updateMatrixWorld(true);
  for (const p of app.car.parts) {
    if (only ? p !== only : !p.mesh.visible) continue;
    const m = new THREE.Mesh(p.mesh.geometry, p.mesh.material);
    m.name = p.name;
    p.mesh.matrixWorld.decompose(m.position, m.quaternion, m.scale);
    out.add(m);
  }
  return out;
}

export const files = (app: App): Tool => ({
  name: "files",
  build(panel) {
    const wait = note("working");
    wait.hidden = true;
    const busy = (act: () => Promise<void>) => async (b: HTMLButtonElement) => {
      wait.hidden = false;
      b.disabled = true;
      await new Promise((done) => setTimeout(done, 30)); // let the message appear
      await act().finally(() => {
        wait.hidden = true;
        b.disabled = false;
      });
    };
    const stl = async (name: string, only?: Part) => {
      const { STLExporter } = await import("three/addons/exporters/STLExporter.js");
      const o = copy(app, only);
      o.rotation.x = Math.PI / 2; // z up and millimetres, as slicers expect
      o.scale.setScalar(1000);
      o.updateMatrixWorld(true);
      save(new STLExporter().parse(o, { binary: true }) as unknown as BlobPart, name);
    };
    const glb = button("glbNow", busy(async () => {
      const { GLTFExporter } = await import("three/addons/exporters/GLTFExporter.js");
      save((await new GLTFExporter().parseAsync(copy(app), { binary: true })) as ArrayBuffer, "solenne_v12_mine.glb");
    }));
    const one = button("stlPart", busy(() => stl(`${app.selected!.name}.stl`, app.selected)));
    one.disabled = true;
    app.onSelect.push((p) => (one.disabled = !p));
    for (const group of ["fileCad", "fileGame", "filePrint"] as const) {
      panel.append(el("h3", { t: group }), ...FILES.filter((f) => f.group === group).map((f) => f.link()));
    }
    panel.append(note("filesNote"), el("h3", { t: "fileYours" }),
      el("div", { className: "stack" }, glb, button("stlNow", busy(() => stl("solenne_v12_mine.stl"))), one), wait);
  },
  click: (hit) => app.select(hit?.part),
  close: () => app.select(),
});
