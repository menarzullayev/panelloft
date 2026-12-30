"""Air around the car as an ideal fluid, saved as streamlines for the web demo.

Solves Laplace's equation for the velocity potential on a grid, with the ground, the car
and the wind tunnel as closed walls. An ideal fluid has no friction, wake or turbulence,
so this shows where air speeds up and slows down. It says nothing about drag.

    uv run python tools/flow.py web/public/flow.json
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import cg

sys.path.insert(0, str(Path(__file__).parents[1] / "examples"))
from panelloft import Solid  # noqa: E402
from solenne_v12.kit import build_kit  # noqa: E402

H, SUB = 0.045, 3  # cell size in metres, and samples per cell edge
LO, SIZE = np.array([0, -5.4, 0]), (56, 256, 56)  # half of the tunnel: the car is symmetric


def inside(solid: Solid) -> np.ndarray:
    """Which sample points lie in the car, slice by slice."""
    n = [s * SUB for s in SIZE]
    c = [LO[i] + (np.arange(n[i]) + 0.5) * H / SUB for i in range(3)]
    out = np.zeros(n, bool)
    for k, z in enumerate(c[2]):
        for p in solid.body.slice(z * 1000).to_polygons():
            a, b = p / 1000, np.roll(p, -1, axis=0) / 1000
            for i in np.flatnonzero((c[0] > a[:, 0].min()) & (c[0] < a[:, 0].max())):
                hit = (a[:, 0] > c[0][i]) != (b[:, 0] > c[0][i])
                u, v = a[hit], b[hit]
                y = u[:, 1] + (c[0][i] - u[:, 0]) / (v[:, 0] - u[:, 0]) * (v[:, 1] - u[:, 1])
                out[i, :, k] ^= (c[1][:, None] > y).sum(1) % 2 == 1
    return out


def solve(car: np.ndarray) -> list[np.ndarray]:
    """Velocity through the faces of every cell, for a wind of 1 along +y."""
    air = ~car
    faces = []
    for ax in range(3):
        n = list(SIZE)
        n[ax] += 1
        w = np.zeros(n)
        both = air.take(range(SUB - 1, air.shape[ax] - 1, SUB), ax) & air.take(
            range(SUB, air.shape[ax], SUB), ax
        )
        shape = []
        for i in range(3):
            shape += [both.shape[i]] if i == ax else [SIZE[i], SUB]
        mean = both.reshape(shape).mean(_sub_axes(ax))
        inner = [slice(None)] * 3
        inner[ax] = slice(1, -1)
        w[tuple(inner)] = np.where(mean < 0.04, 0, mean)
        faces.append(w)
    k = np.arange(np.prod(SIZE)).reshape(SIZE)
    rows, cols, vals = [], [], []
    for ax, w in enumerate(faces):
        inner = [slice(None)] * 3
        inner[ax] = slice(1, -1)
        g = w[tuple(inner)].reshape(-1)
        a = k.take(range(SIZE[ax] - 1), ax).reshape(-1)
        b = k.take(range(1, SIZE[ax]), ax).reshape(-1)
        rows += [a, b, a, b]
        cols += [b, a, a, b]
        vals += [-g, -g, g, g]
    m = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols)))).tocsr()
    rhs = np.zeros(SIZE)
    rhs[:, 0], rhs[:, -1] = -1, 1
    d = m.diagonal()
    m = m + diags(np.where(d == 0, 1.0, 1e-9))
    phi, info = cg(m, rhs.reshape(-1), rtol=1e-6, maxiter=6000, M=diags(1 / m.diagonal()))
    if info:
        raise RuntimeError("the flow did not converge")
    phi = phi.reshape(SIZE)
    v = []
    for ax, w in enumerate(faces):
        u = np.zeros_like(w)
        inner = [slice(None)] * 3
        inner[ax] = slice(1, -1)
        u[tuple(inner)] = np.diff(phi, axis=ax) * (w[tuple(inner)] > 0)
        v.append(u)
    v[1][:, 0] = v[1][:, -1] = 1
    return v


def _sub_axes(ax: int) -> tuple[int, ...]:
    out, at = [], 0
    for i in range(3):
        if i != ax:
            out.append(at + 1)
        at += 1 if i == ax else 2
    return tuple(out)


def trace(v: list[np.ndarray], seeds: np.ndarray, step: float = 0.03) -> np.ndarray:
    """Follow the air from the seeds. Returns points and speed, (steps, seeds, 4)."""

    def speed(p):
        out = np.zeros_like(p)
        for ax in range(3):
            q = (p - LO) / H - 0.5
            q[:, ax] += 0.5
            out[:, ax] = map_coordinates(v[ax], q.T, order=1, mode="nearest")
        return out

    p, rows = seeds.copy(), []
    end = LO[1] + SIZE[1] * H - 0.6
    for _ in range(3000):
        a = speed(p)
        size = np.linalg.norm(a, axis=1)
        rows.append(np.column_stack([p, size]))
        go = (p[:, 1] < end) & (size > 0.02)
        if not go.any():
            break
        d = a / np.maximum(size, 1e-6)[:, None]
        b = speed(p + step / 2 * d)
        p = p + go[:, None] * step * b / np.maximum(np.linalg.norm(b, axis=1), 1e-6)[:, None]
        p[:, [0, 2]] = np.maximum(p[:, [0, 2]], 0.004)
    return np.array(rows)


def main(path: str) -> None:
    start = time.perf_counter()
    solid = Solid.union(s for s, _, _ in build_kit().parts.values())
    area = solid.turned(x=90).body.project().area() / 1e6
    car = inside(solid)
    v = solve(car)
    x = np.r_[0.03, np.arange(0.24, 1.3, 0.21)]
    z = np.r_[0.05, np.arange(0.18, 1.5, 0.16)]
    seeds = np.array([[a, -4.6, b] for b in z for a in x])
    lines = []
    for p in trace(v, seeds).transpose(1, 0, 2):
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1))]
        if p[-1, 1] < 4:  # ran into the car
            continue
        even = np.linspace(0, s[-1], 110)
        q = np.column_stack([np.interp(even, s, p[:, i]) for i in range(4)])
        q[:, :3] *= 1000
        q[:, 3] *= 100
        lines.append(q.round().astype(int).reshape(-1).tolist())
    out = {"area": round(area, 3), "points": 110, "lines": lines}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(out, separators=(",", ":")))
    top = max(max(q[3::4]) for q in lines) / 100
    print(f"{len(lines)} lines, frontal area {area:.2f} m2, fastest {top:.2f}x the wind, "
          f"{time.perf_counter() - start:.0f} s")  # fmt: skip


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "web/public/flow.json")
