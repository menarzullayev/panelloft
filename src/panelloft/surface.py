"""Turn point grids into closed, thick panels.

A grid has shape (rows, columns, 3). Every function returns a list of grids that
share their borders, which `Solid.from_grids` sews into a watertight solid.
"""

import numpy as np

from .curves import Array


def _unit(v: Array) -> Array:
    return np.asarray(v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9))


def normals(p: Array) -> Array:
    """Unit normals of a grid, from central differences."""
    du = np.gradient(p, axis=0, edge_order=min(2, p.shape[0] - 1))
    dv = np.gradient(p, axis=1, edge_order=min(2, p.shape[1] - 1))
    return _unit(np.cross(du, dv))


def slab(p: Array, q: Array) -> list[Array]:
    """Closed solid between two grids of the same shape."""
    ends = [np.stack([p[0], q[0]]), np.stack([p[-1], q[-1]])]
    sides = [np.stack([p[:, 0], q[:, 0]]), np.stack([p[:, -1], q[:, -1]])]
    return [p, q, *ends, *sides]


def panel(
    p: Array,
    thick: float,
    radius: float = 2.2,
    toward: tuple[float, float, float] | None = None,
    steps: int = 4,
) -> list[Array]:
    """Thick panel with rolled edges, like a pressed or laid-up body skin.

    p       the visible surface
    toward  any direction the visible side roughly faces, checked at the middle of the grid
    """
    n = normals(p)
    if toward is not None and n[p.shape[0] // 2, p.shape[1] // 2] @ np.array(toward, float) < 0:
        n = -n
    du, dv = _unit(np.gradient(p, axis=0)), _unit(np.gradient(p, axis=1))

    def outward(along: Array, n_edge: Array, away: Array) -> Array:
        o = _unit(np.cross(along, n_edge))
        return np.asarray(o * np.where((o * away).sum(-1, keepdims=True) < 0, -1, 1))

    def miter(a: Array, b: Array) -> Array:
        m = a + b
        return np.asarray(m / max(float(m @ a), 0.35))

    o0, o1 = outward(dv[0], n[0], -du[0]), outward(dv[-1], n[-1], du[-1])
    s0, s1 = outward(du[:, 0], n[:, 0], -dv[:, 0]), outward(du[:, -1], n[:, -1], dv[:, -1])
    o0[0] = s0[0] = miter(o0[0], s0[0])
    o0[-1] = s1[0] = miter(o0[-1], s1[0])
    o1[0] = s0[-1] = miter(o1[0], s0[-1])
    o1[-1] = s1[-1] = miter(o1[-1], s1[-1])

    def roll(edge: Array, n_edge: Array, out: Array) -> Array:
        rows = []
        for a in np.linspace(0, np.pi / 2, steps):
            rows.append(edge + radius * np.sin(a) * out - radius * (1 - np.cos(a)) * n_edge)
        rows.append(edge + radius * out - thick * n_edge)
        return np.array(rows)

    ends = [roll(p[0], n[0], o0), roll(p[-1], n[-1], o1)]
    sides = [roll(p[:, 0], n[:, 0], s0), roll(p[:, -1], n[:, -1], s1)]
    q = p - thick * n
    q[0], q[-1] = ends[0][-1], ends[1][-1]
    q[:, 0], q[:, -1] = sides[0][-1], sides[1][-1]
    return [p, q, *ends, *sides]


def sheet(p: Array, thick: float, toward: tuple[float, float, float] | None = None) -> list[Array]:
    """Thin panel with a barely broken edge: glass, trays and liners."""
    return panel(p, thick, min(0.8, thick * 0.4), toward, 3)
