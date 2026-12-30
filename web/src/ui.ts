import { NAMES } from "./names";
import { TEXT, type Key, type Lang } from "./text";

export const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

let lang: Lang = navigator.language.startsWith("uz") ? "uz" : "en";
const hearers: (() => void)[] = [];
export const say = (key: Key): string => TEXT[lang][key];
export const language = () => lang;

/** Run now and again whenever the language changes. */
export function onSpeak(f: () => void): void {
  hearers.push(f);
  f();
}
export function speak(next: Lang = lang): void {
  lang = next;
  document.documentElement.lang = lang;
  document.querySelectorAll<HTMLElement>("[data-t]").forEach(label);
  hearers.forEach((f) => f());
}
function label(o: HTMLElement): void {
  const word = say(o.dataset.t as Key);
  if (o.classList.contains("swatch")) {
    o.title = word;
    o.ariaLabel = word;
  } else o.textContent = word;
}

/** "door_left" as a person would say it. */
export function partName(id: string): string {
  const side = /_(left|right)(?=_|$)/.exec(id)?.[1];
  let base = id.replace(/_(left|right)(?=_|$)/, "");
  const end = NAMES[base] ? undefined : /_(front|rear)$/.exec(base)?.[1];
  if (end) base = base.replace(/_(front|rear)$/, "");
  const words = [];
  if (lang === "uz") {
    if (end) words.push(end === "front" ? "old" : "orqa");
    if (side) words.push(side === "left" ? "chap" : "o‘ng");
    words.push(NAMES[base] ?? base.replaceAll("_", " "));
  } else {
    if (end) words.push(end);
    if (side) words.push(side);
    words.push(base.replaceAll("_", " "));
  }
  const s = words.join(" ");
  return s[0].toUpperCase() + s.slice(1);
}

type Child = Node | string;
export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K, set: Partial<HTMLElementTagNameMap[K]> & { t?: Key } = {}, ...inside: Child[]
): HTMLElementTagNameMap[K] {
  const o = document.createElement(tag);
  const { t, ...rest } = set;
  Object.assign(o, rest);
  o.append(...inside);
  if (t) {
    o.dataset.t = t;
    label(o);
  }
  return o;
}

export const press = (b: HTMLElement, on: boolean) => b.setAttribute("aria-pressed", String(on));

export function button(t: Key, act: (b: HTMLButtonElement) => void): HTMLButtonElement {
  const b = el("button", { t, type: "button", className: "key" });
  b.onclick = () => act(b);
  return b;
}

export interface Switch extends HTMLButtonElement {
  set(on: boolean): void;
}
export function toggle(t: Key, on: boolean, act: (on: boolean) => void): Switch {
  const b = button(t, () => b.set(!on)) as Switch;
  b.set = (next) => {
    on = next;
    press(b, on);
    act(on);
  };
  press(b, on);
  return b;
}

/** Buttons of which one is on. */
export function choice<T>(items: [Key, T][], start: number, act: (v: T, i: number) => void): HTMLElement {
  const row = el("div", { className: "row" });
  items.forEach(([key, value], i) => {
    const b = button(key, () => {
      row.querySelectorAll("button").forEach((o) => press(o, o === b));
      act(value, i);
    });
    press(b, i === start);
    row.append(b);
  });
  return row;
}

export interface Slider extends HTMLLabelElement {
  input: HTMLInputElement;
  set(v: number): void;
}
export function slider(
  t: Key, [min, max]: [number, number], start: number, unit: string,
  act: (v: number, done: boolean) => void, step = 1,
): Slider {
  const out = el("output");
  const input = el("input", { type: "range" });
  Object.assign(input, { min: String(min), max: String(max), step: String(step), value: String(start) });
  const show = () => {
    const v = +input.value;
    out.textContent = `${min < 0 && v > 0 ? "+" : ""}${v}${unit && ` ${unit}`}`;
    input.style.setProperty("--p", `${(100 * (v - min)) / (max - min)}%`);
  };
  const o = el("label", { className: "slider" }, el("span", { t }), out, input) as Slider;
  o.input = input;
  o.set = (v) => {
    input.value = String(v);
    show();
  };
  input.oninput = () => {
    show();
    act(+input.value, false);
  };
  input.onchange = () => act(+input.value, true);
  show();
  return o;
}

export const row = (...o: Child[]) => el("div", { className: "row" }, ...o);
export const note = (t: Key) => el("p", { t, className: "note" });
/** 1,234.5 in English and 1 234,5 in Uzbek. Browsers often lack the Uzbek format. */
export function number(v: number, digits = 0): string {
  const s = v.toLocaleString("en-US", { maximumFractionDigits: digits });
  return lang === "en" ? s : s.replace(".", ";").replaceAll(",", "\u00a0").replace(";", ",");
}

export function save(data: BlobPart, name: string): void {
  const a = el("a", { href: URL.createObjectURL(new Blob([data])), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}
