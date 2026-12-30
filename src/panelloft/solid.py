"""Watertight solids: sewn grids, extrusions, tubes and boolean operations."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from manifold3d import CrossSection, Manifold, ManifoldError, Mesh64, OpType, triangulate
from numpy.typing import ArrayLike, NDArray
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation

from .curves import Array

Index = NDArray[np.int64]
Made = tuple[Any, ...]


@dataclass(frozen=True)
class Frame:
    """A place to sketch on: sketch x and y lie in the plane, z points out of it."""

    origin: tuple[float, float, float] = (0, 0, 0)
    z: tuple[float, float, float] = (0, 0, 1)
    x: tuple[float, float, float] = (1, 0, 0)

    @property
    def matrix(self) -> Array:
        z = np.array(self.z, float) / np.linalg.norm(self.z)
        x = np.array(self.x, float) - z * (z @ np.array(self.x, float))
        x /= np.linalg.norm(x)
        return np.column_stack([x, np.cross(z, x), z, self.origin])


def xy(z: float = 0) -> Frame:
    """Plane seen from above: sketch (x, y), extrudes up."""
    return Frame((0, 0, z))


def xz(y: float = 0) -> Frame:
    """Plane seen from the front: sketch (x, z), extrudes toward -y."""
    return Frame((0, y, 0), (0, -1, 0), (1, 0, 0))


def yz(x: float = 0) -> Frame:
    """Plane seen from the side: sketch (y, z), extrudes toward +x."""
    return Frame((x, 0, 0), (1, 0, 0), (0, 1, 0))


def _grid_faces(rows: int, cols: int) -> Index:
    k = np.arange(rows * cols).reshape(rows, cols)
    a, b, c, d = k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]
    return np.stack([a, b, c, a, c, d], -1).reshape(-1, 3)


def _weld(points: Array, tol: float) -> tuple[Array, Index]:
    _, first, back = np.unique(
        np.round(points / tol).astype(np.int64), axis=0, return_index=True, return_inverse=True
    )
    return points[first], back.reshape(-1)


def _orient(groups: list[Index]) -> Index:
    """Flip whole patches until neighbours run their shared edges in opposite directions."""
    owner: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for g, f in enumerate(groups):
        e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        key = e[:, 0] * (e.max() + 1) + e[:, 1]
        back = e[:, 1] * (e.max() + 1) + e[:, 0]
        for a, b in e[~np.isin(key, back)]:  # border edges only
            owner.setdefault((min(a, b), max(a, b)), []).append((g, 1 if a < b else -1))
    links: dict[int, list[tuple[int, int]]] = {g: [] for g in range(len(groups))}
    for users in owner.values():
        if len(users) == 2 and users[0][0] != users[1][0]:
            (g, s), (h, t) = users
            links[g].append((h, -s * t))
            links[h].append((g, -s * t))
    sign = {0: 1}
    todo = [0]
    while todo:
        g = todo.pop()
        for h, s in links[g]:
            if h not in sign:
                sign[h] = sign[g] * s
                todo.append(h)
    out = [f if sign.get(g, 1) > 0 else f[:, ::-1] for g, f in enumerate(groups)]
    return np.concatenate(out)


class Solid:
    """A closed 3D shape in millimetres. Combine with +, - and &.

    `made` remembers how the shape was built, so that `panelloft.cad` can repeat the same
    steps with exact surfaces.
    """

    def __init__(self, body: Manifold, made: Made = ("mesh",)):
        self.body = body
        self.made = made

    @classmethod
    def from_mesh(cls, points: Array, faces: Index, made: Made = ("mesh",)) -> Solid:
        p = points[faces]
        if np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() < 0:
            faces = faces[:, ::-1]
        try:
            body = Manifold(Mesh64(points.astype(np.float64), faces.astype(np.uint64)))
            body.num_tri()
        except ManifoldError as e:
            raise ValueError(f"the mesh is not a closed solid: {e}") from e
        return cls(body, made)

    @classmethod
    def from_grids(cls, grids: Sequence[Array], tol: float = 1e-3) -> Solid:
        """Sew grids that share their borders into one solid."""
        points, back = _weld(np.concatenate([g.reshape(-1, 3) for g in grids]), tol)
        groups, start = [], 0
        for g in grids:
            f = back[_grid_faces(*g.shape[:2]) + start]
            start += g.shape[0] * g.shape[1]
            keep = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])
            groups.append(f[keep])
        return cls.from_mesh(points, _orient(groups), ("grids", list(grids)))

    def __add__(self, other: Solid) -> Solid:
        return Solid(self.body + other.body, ("add", self, other))

    def __sub__(self, other: Solid) -> Solid:
        return Solid(self.body - other.body, ("cut", self, other))

    def __and__(self, other: Solid) -> Solid:
        return Solid(self.body ^ other.body, ("common", self, other))

    @staticmethod
    def union(parts: Iterable[Solid]) -> Solid:
        parts = list(parts)
        body = Manifold.batch_boolean([s.body for s in parts], OpType.Add)
        return Solid(body, ("add", *parts))

    def transformed(self, matrix: ArrayLike) -> Solid:
        """Apply a 3 by 4 matrix: rotation or mirror in the first columns, then the shift."""
        m = np.asarray(matrix, float)
        return Solid(self.body.transform(m), ("place", self, m))

    def moved(self, x: float = 0, y: float = 0, z: float = 0) -> Solid:
        return self.transformed(np.column_stack([np.eye(3), (x, y, z)]))

    def turned(self, x: float = 0, y: float = 0, z: float = 0) -> Solid:
        """Rotate by degrees about the x, then y, then z axis."""
        turn = Rotation.from_euler("xyz", (x, y, z), degrees=True).as_matrix()
        return self.transformed(np.column_stack([turn, np.zeros(3)]))

    def placed(self, frame: Frame) -> Solid:
        return self.transformed(frame.matrix)

    def mirrored(self, axis: str = "x") -> Solid:
        flip = np.where(np.arange(3) == "xyz".index(axis), -1.0, 1.0)
        return self.transformed(np.column_stack([np.diag(flip), np.zeros(3)]))

    def warped(self, f: Callable[[Array], Array]) -> Solid:
        """Bend the shape: `f` maps an (n, 3) array of points to their new places."""
        body = self.body.warp_batch(lambda p: f(np.asarray(p, float)))
        return Solid(body, ("warp", self, f))

    def both_sides(self) -> Solid:
        """This shape and its mirror image across x = 0."""
        return self + self.mirrored()

    def spun(self, count: int) -> Solid:
        """Copies evenly spaced about the z axis."""
        return Solid.union(self.turned(z=360 * i / count) for i in range(count))

    def row(self, count: int, x: float = 0, y: float = 0, z: float = 0) -> Solid:
        """Copies in a straight line, each one step from the last."""
        return Solid.union(self.moved(x * i, y * i, z * i) for i in range(count))

    @property
    def volume(self) -> float:
        return float(self.body.volume())

    @property
    def bounds(self) -> Array:
        """[[min x, y, z], [max x, y, z]]"""
        return np.array(self.body.bounding_box()).reshape(2, 3)

    def mesh(self) -> tuple[Array, Index]:
        m = self.body.to_mesh64()
        return np.asarray(m.vert_properties[:, :3], float), np.asarray(m.tri_verts, np.int64)


def extrude(
    sketch: CrossSection,
    height: float,
    frame: Frame | None = None,
    start: float = 0,
    taper: float = 1,
) -> Solid:
    """Pull a sketch along its frame's z, from `start`. A negative height goes the other way."""
    lo = min(start, start + height)
    body = Manifold.extrude(sketch, abs(height), scale_top=(taper, taper)).translate((0, 0, lo))
    m = (frame or Frame()).matrix
    made = ("extrude", sketch.to_polygons(), lo, abs(height), taper, m)
    return Solid(body.transform(m), made)


def revolve(sketch: CrossSection, angle: float = 360, segments: int = 96) -> Solid:
    """Spin a (radius, height) sketch about the z axis."""
    made = ("revolve", sketch.to_polygons(), angle)
    return Solid(Manifold.revolve(sketch, segments, angle), made)


def box(lo: Sequence[float], hi: Sequence[float]) -> Solid:
    size = tuple(np.subtract(hi, lo))
    return Solid(Manifold.cube(size).translate(tuple(lo)), ("box", tuple(lo), tuple(hi)))


def loft(sections: ArrayLike) -> Solid:
    """Solid through closed, flat sections of shape (sections, points, 3), capped at both ends.

    Give each ring once around; the last point is joined to the first.
    """
    a = np.asarray(sections, float)
    rows, cols = a.shape[:2]
    k = np.arange(rows * cols).reshape(rows, cols)
    n = np.roll(k, -1, axis=1)
    side = np.stack([k[:-1], n[:-1], n[1:], k[:-1], n[1:], k[1:]], -1).reshape(-1, 3)

    def cap(ring: Array, first: int, flip: bool) -> Index:
        c = ring - ring.mean(0)
        axes = np.linalg.svd(c, full_matrices=False)[2][:2]
        q = c @ axes.T
        area = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
        order = np.arange(cols) if area > 0 else np.arange(cols)[::-1]
        f = order[np.asarray(triangulate([q[order]]), np.int64)]
        return (f[:, ::-1] if (area > 0) != flip else f) + first

    faces = np.concatenate([side, cap(a[0], 0, False), cap(a[-1], (rows - 1) * cols, True)])
    points, back = _weld(a.reshape(-1, 3), 1e-3)
    faces = back[faces]
    keep = (
        (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 2] != faces[:, 0])
    )
    return Solid.from_mesh(points, faces[keep], ("loft", a))


def tube(
    path: ArrayLike, d: float, smooth: bool = False, sides: int = 20, step: float = 12
) -> Solid:
    """Round bar along a path. smooth=True runs a spline through the points.

    Sections turn with the path without twisting (parallel transport).
    """
    p = np.asarray(path, float)
    closed = np.allclose(p[0], p[-1])
    if smooth:
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        f = CubicSpline(s, p, bc_type="periodic" if closed else "natural")
        p = f(np.linspace(0, s[-1], max(8, int(s[-1] / step) + 1)))
    t = np.gradient(p, axis=0)
    if closed:
        t[0] = t[-1] = p[1] - p[-2]
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    u = np.cross(t[0], np.eye(3)[np.argmin(abs(t[0]))])
    rings = []
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for i in range(len(p)):
        u = u - t[i] * (u @ t[i])
        u /= np.linalg.norm(u)
        w = np.cross(t[i], u)
        rings.append(p[i] + d / 2 * (np.outer(np.cos(ang), u) + np.outer(np.sin(ang), w)))
    if closed:  # two halves, so that each is an ordinary capped tube
        m = len(rings) // 2
        halves = loft(rings[: m + 1]) + loft([*rings[m:-1], rings[0]])
        return Solid(halves.body, ("hoop", np.array([*rings[:-1], rings[0]])))
    return loft(rings)


def helix(d: float, pitch: float, turns: float, per_turn: int = 28) -> Array:
    """Points of a coil about the z axis, starting at z = 0."""
    a = np.linspace(0, 2 * np.pi * turns, int(turns * per_turn) + 1)
    return np.column_stack([d / 2 * np.cos(a), d / 2 * np.sin(a), pitch * a / (2 * np.pi)])
