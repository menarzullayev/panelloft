import "@fontsource-variable/archivo/wdth.css";
import "./style.css";
import { App, type Tool } from "./app";
import { Car, loadScene } from "./car";
import { air } from "./tools/air";
import { build } from "./tools/build";
import { drive } from "./tools/drive";
import { edit } from "./tools/edit";
import { files } from "./tools/files";
import { look, Paint } from "./tools/look";
import { measure } from "./tools/measure";
import { paints } from "./tools/paints";
import { parts } from "./tools/parts";
import { section } from "./tools/section";
import { shape } from "./tools/shape";
import { $, el, language, speak } from "./ui";

const app = new App();
const phone = matchMedia("(max-width: 760px)");

/** The tool column: a list of names, each opening its controls right below it. */
function column(tools: Tool[]): void {
  const heads: HTMLButtonElement[] = [], bodies: HTMLElement[] = [];
  const nav = $("tools"), sheet = $("sheet");
  let current = -1;
  const use = (i: number) => {
    current = i === current ? -1 : i;
    heads.forEach((h, k) => h.setAttribute("aria-expanded", String(k === current)));
    bodies.forEach((b, k) => (b.hidden = k !== current));
    app.use(tools[current]);
    if (current >= 0) heads[current].scrollIntoView({ inline: "center", block: "nearest" });
    measureColumn();
  };
  tools.forEach((tool, i) => {
    const body = el("div", { className: `body ${tool.name}`, hidden: true, id: `tool-${tool.name}` });
    const head = el("button", { t: tool.name, type: "button", className: "tool" });
    head.setAttribute("aria-expanded", "false");
    head.setAttribute("aria-controls", body.id);
    head.onclick = () => use(i);
    tool.build(body);
    heads.push(head);
    bodies.push(body);
  });
  const arrange = () => {
    if (phone.matches) {
      nav.replaceChildren(...heads);
      sheet.replaceChildren(...bodies);
    } else nav.replaceChildren(...heads.flatMap((h, i) => [h, bodies[i]]));
    measureColumn();
  };
  phone.addEventListener("change", arrange);
  arrange();
  use(0);
}

function measureColumn(): void {
  const c = $("column").getBoundingClientRect();
  if (phone.matches) app.setInset(0, innerHeight - c.top);
  else app.setInset(c.right, 0);
}

$("lang").onclick = () => speak(language() === "en" ? "uz" : "en");
speak();

try {
  const file = await loadScene("solenne_v12.glb", (k) => $("bar").style.setProperty("--p", `${100 * k}%`));
  app.start(new Car(file));
  const paint = new Paint(app);
  column([
    look(app, paint), shape(app), paints(app, paint), parts(app), section(app), measure(app),
    drive(app), air(app), edit(app), build(app), files(app),
  ]);
  $("column").hidden = false;
  measureColumn();
  new ResizeObserver(measureColumn).observe($("column"));
  $("wait").hidden = true;
  if (import.meta.env.DEV) Object.assign(window, { app });
} catch (e) {
  console.error(e);
  document.querySelector<HTMLElement>("#wait span")!.dataset.t = "failed";
  speak();
}
