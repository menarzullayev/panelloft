/** The same bending as examples/solenne_v12/shape.py. Millimetres, z up, nose at -y. */
export type Dials = Record<"width" | "wheelbase" | "roof" | "shoulder" | "nose" | "tail", number>;

export const LIMITS: Record<keyof Dials, [number, number]> = {
  width: [-80, 80], wheelbase: [-100, 160], roof: [-50, 60], shoulder: [-25, 35],
  nose: [-50, 50], tail: [-50, 70],
};
export const FLAT: Dials = { width: 0, wheelbase: 0, roof: 0, shoulder: 0, nose: 0, tail: 0 };

function ease(a: number, b: number, v: number): number {
  const u = v <= a ? 0 : v >= b ? 1 : (v - a) / (b - a);
  return u * u * (3 - 2 * u);
}

export function lift(d: Dials, x: number, y: number, z: number): number {
  const side = Math.abs(x);
  const hips = ease(620, 800, z) * (1 - ease(960, 1160, z)) * ease(520, 820, side);
  return d.roof * ease(880, 1130, z) * ease(-1150, -350, y) * (1 - ease(500, 1750, y))
    + d.shoulder * hips * ease(-900, 200, y) * (1 - ease(2000, 2450, y))
    + d.nose * ease(180, 520, z) * (1 - ease(-2450, -1350, y))
    + d.tail * ease(300, 620, z) * ease(1500, 2400, y);
}

export const stretch = (d: Dials, y: number) => d.wheelbase * (ease(-750, 450, y) - 0.5);
export const wide = (d: Dials) => 1 + d.width / 2000;

export function bend(d: Dials, x: number, y: number, z: number): [number, number, number] {
  return [x * wide(d), y + stretch(d, y), z + lift(d, x, y, z)];
}

/** How a surface normal turns when the space around it bends. */
export function bendNormal(
  d: Dials, x: number, y: number, z: number, nx: number, ny: number, nz: number,
): [number, number, number] {
  const h = 2;
  const gx = (lift(d, x + h, y, z) - lift(d, x - h, y, z)) / (2 * h);
  const gy = (lift(d, x, y + h, z) - lift(d, x, y - h, z)) / (2 * h);
  const gz = (lift(d, x, y, z + h) - lift(d, x, y, z - h)) / (2 * h);
  const sy = (stretch(d, y + h) - stretch(d, y - h)) / (2 * h);
  const mz = nz / (1 + gz);
  const my = (ny - gy * mz) / (1 + sy);
  const mx = (nx - gx * mz) / wide(d);
  const n = Math.hypot(mx, my, mz);
  return [mx / n, my / n, mz / n];
}
