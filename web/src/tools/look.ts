import { App, VIEWS, type Tool } from "../app";
import type { Key } from "../text";
import { button, choice, el, press, row, say, toggle } from "../ui";

export const PAINTS: [Key, string, number][] = [
  ["garnet", "#7d0a14", 0.35], ["graphite", "#24272c", 0.6], ["pearl", "#d9d8d2", 0.1],
  ["lagoon", "#0b3f63", 0.45], ["moss", "#1f3b2a", 0.45], ["amber", "#c9720c", 0.3],
];
// roughness, clear coat, roughness of the coat, extra metal
const FINISH: [Key, [number, number, number, number]][] = [
  ["gloss", [0.32, 1, 0.03, 0]], ["metallic", [0.27, 1, 0.03, 0.4]],
  ["satin", [0.42, 0.5, 0.38, 0]], ["matte", [0.66, 0, 0.5, -0.1]],
];

/** The paint in use, shared with the comparison. */
export class Paint {
  index = 0;
  private metal = PAINTS[0][2];
  private finish = FINISH[0][1];
  readonly seen: (() => void)[] = [];
  constructor(private app: App) {}

  set(i: number): void {
    this.index = i;
    this.mix(PAINTS[i][1], PAINTS[i][2]);
  }
  mix(color: string, metal: number): void {
    this.metal = metal;
    this.app.car.paint.color.set(color);
    this.apply();
    this.seen.forEach((f) => f());
  }
  coat(f: [number, number, number, number]): void {
    this.finish = f;
    this.apply();
  }
  private apply(): void {
    const [rough, coat, haze, extra] = this.finish;
    Object.assign(this.app.car.paint, {
      roughness: rough, clearcoat: coat, clearcoatRoughness: haze,
      metalness: Math.min(1, Math.max(0, this.metal + extra)),
    });
    this.app.redraw();
  }
}

export const look = (app: App, paint: Paint): Tool => ({
  name: "look",
  build(panel) {
    const dots = PAINTS.map(([key, color], i) => {
      const b = button(key, () => paint.set(i));
      b.className = "swatch";
      b.style.setProperty("--c", color);
      b.title = b.ariaLabel = say(key);
      b.textContent = "";
      return b;
    });
    const any = el("input", { type: "color", value: "#5b1f6b" });
    any.oninput = () => {
      paint.index = -1;
      paint.mix(any.value, 0.35);
    };
    const show = () => dots.forEach((b, i) => press(b, i === paint.index));
    paint.seen.push(show);
    show();
    const views = (Object.keys(VIEWS) as Key[]).map((v): [Key, Key] => [v, v]);
    const spin = toggle("spin", false, (on) => (app.controls.autoRotate = on));
    panel.append(
      el("h3", { t: "paint" }), row(...dots),
      el("label", { className: "pick" }, any, el("span", { t: "custom" })),
      el("h3", { t: "finish" }), choice(FINISH, 0, (f) => paint.coat(f)),
      el("h3", { t: "view" }), choice(views, 0, (v) => app.look(v)),
      el("h3", { t: "car" }),
      row(
        toggle("doors", false, (on) => (app.doors.goal = on ? 1 : 0)),
        toggle("wing", false, (on) => (app.wing.goal = on ? 1 : 0)),
        toggle("lights", true, (on) => {
          app.car.lights(on);
          app.redraw();
        }),
        spin,
      ),
    );
  },
});
