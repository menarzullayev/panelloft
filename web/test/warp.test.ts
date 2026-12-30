import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { bend, bendNormal, LIMITS, type Dials } from "../src/warp.ts";

// Written by tests/test_shape.py from the Python formula.
const file = JSON.parse(readFileSync(new URL("../../tests/shape_cases.json", import.meta.url), "utf8")) as {
  limits: Record<string, [number, number]>;
  cases: { dials: Dials; points: [number, number, number][]; moved: [number, number, number][] }[];
};

test("the page and Python agree on the dials", () => {
  assert.deepEqual(LIMITS, file.limits);
});

test("the page bends points exactly like Python", () => {
  for (const { dials, points, moved } of file.cases) {
    points.forEach((p, i) => {
      bend(dials, ...p).forEach((v, k) => assert.ok(Math.abs(v - moved[i][k]) < 1e-3, `${p}: ${v} and ${moved[i][k]}`));
    });
  }
});

test("a bent normal stays square to the bent surface", () => {
  const { dials } = file.cases.at(-1)!;
  const p: [number, number, number] = [760, 1900, 800];
  const at = (x: number, y: number) => bend(dials, x, y, p[2] + 0.1 * (x - p[0]) - 0.2 * (y - p[1]));
  const n0 = [-0.1, 0.2, 1];
  const n = bendNormal(dials, ...p, n0[0], n0[1], n0[2]);
  const [o, a, b] = [at(p[0], p[1]), at(p[0] + 0.5, p[1]), at(p[0], p[1] + 0.5)];
  for (const q of [a, b]) {
    const t = q.map((v, i) => v - o[i]);
    const dot = t.reduce((s, v, i) => s + v * n[i], 0) / Math.hypot(...t);
    assert.ok(Math.abs(dot) < 2e-3, String(dot));
  }
});
