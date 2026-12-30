// Builds everything the page loads: the car, the print kit and the air around the car.
import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import { resolve } from "node:path";

const run = (cmd, args, cwd = ".") =>
  execFileSync(cmd, args, { cwd, stdio: "inherit", shell: process.platform === "win32" });

mkdirSync("public", { recursive: true });
for (const [name, flags] of [["solenne_v12", []], ["kit", ["--kit"]]]) {
  const raw = resolve(`${name}.raw.glb`);
  run("uv", ["run", "python", "-m", "solenne_v12", raw, ...flags], "../examples");
  // Extra bits for the normals: with the usual eight, reflections on the paint look blotchy.
  const bits = ["--level", "medium", "--quantize-normal", "14", "--quantize-position", "14"];
  run("npx", ["gltf-transform", "meshopt", raw, `public/${name}.glb`, ...bits]);
  rmSync(raw);
}
run("uv", ["run", "python", "tools/flow.py", "web/public/flow.json"], "..");
