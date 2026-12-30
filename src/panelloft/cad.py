"""Exact solids for CAD programs, and STEP files.

The mesh kernel is quick but knows only triangles. This module repeats the steps each
`Solid` remembers with build123d (Open CASCADE): grids become B-spline surfaces, and the
arcs in a sketch become true arcs. Install it with `pip install panelloft[cad]`.
"""

from __future__ import annotations

from collections.abc import Container
from copy import copy
from pathlib import Path
from typing import Any

import build123d as b3d
import numpy as np
from nanocct.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_Sewing,
    BRepBuilderAPI_Transform,
)
from nanocct.BRepLib import BRepLib
from nanocct.Geom import Geom_BSplineCurve, Geom_BSplineSurface
from nanocct.gp import gp_Pnt, gp_Trsf
from nanocct.NCollection import NCollection_Array1, NCollection_Array2
from scipy.interpolate import make_interp_spline

from .curves import Array
from .scene import Scene
from .solid import Solid

SEW = 0.05  # largest gap in millimetres that sewing may close
SHARP = 27  # degrees: a sharper bend becomes an edge between two faces


def _bends(p: Array) -> Array:
    """Turning angle in degrees at the inner points along the first axis of a grid."""
    d = np.diff(p, axis=0)
    size = np.linalg.norm(d, axis=-1, keepdims=True)
    t = d / np.maximum(size, 1e-9)
    c = np.clip((t[1:] * t[:-1]).sum(-1), -1, 1)
    small = np.minimum(size[1:], size[:-1])[..., 0] < 1e-6
    return np.asarray(np.where(small, 0, np.degrees(np.arccos(c))))


def _cuts(*grids: Array) -> list[int]:
    """Where the first axis of any of these grids has a sharp bend, with both ends."""
    n = len(grids[0])
    bend = [_bends(p).reshape(n - 2, -1).max(1) > SHARP for p in grids if n > 2]
    return [0, *(np.flatnonzero(np.any(bend, axis=0)) + 1 if bend else []), n - 1]


def _knots_for(*grids: Array) -> Array:
    """Spline parameter for each row, shared by every surface that meets along these rows."""
    step = [np.linalg.norm(np.diff(p, axis=0), axis=-1).mean(-1) for p in grids]
    return np.r_[0, np.cumsum(np.sqrt(np.maximum(np.mean(step, axis=0), 1e-6)))]


def _spline(p: Array, u: Array) -> tuple[Array, Array, int]:
    """Curve through the rows of a grid: control rows, knots and degree."""
    k = 3 if len(p) > 3 else 1
    u = (u - u[0]) / (u[-1] - u[0])
    s = make_interp_spline(u, p, k, bc_type="natural" if k == 3 else None)
    return s.c, s.t, k


def _array(kind: Any, a: Any) -> Any:
    out = NCollection_Array1[kind](1, len(a))
    for i in range(len(a)):
        out.SetValue(i + 1, kind(a[i]))
    return out


def _knots(t: Array) -> tuple[Any, Any]:
    value, count = np.unique(t, return_counts=True)
    return _array(float, value), _array(int, count)


def _curve(p: Array, u: Array | None = None) -> b3d.Edge:
    """Curve through points, or a straight edge between two."""
    if len(p) == 2:
        return b3d.Edge.make_line(tuple(p[0]), tuple(p[1]))
    c, t, k = _spline(p, _knots_for(p[:, None]) if u is None else u)
    poles = NCollection_Array1[gp_Pnt](1, len(c))
    for i in range(len(c)):
        poles.SetValue(i + 1, gp_Pnt(*map(float, c[i])))
    return b3d.Edge(BRepBuilderAPI_MakeEdge(Geom_BSplineCurve(poles, *_knots(t), k)).Edge())


def _faces(p: Array, u: Array, v: Array, rows: list[int], cols: list[int]) -> list[Any]:
    """Smooth surfaces through a grid, split at the given rows and columns."""
    out = []
    for a, b in zip(rows, rows[1:], strict=False):
        for d, e in zip(cols, cols[1:], strict=False):
            q = p[a : b + 1, d : e + 1]
            if np.ptp(q.reshape(-1, 3), axis=0).max() > 1e-3:
                out.append(_face(q, u[a : b + 1], v[d : e + 1]))
    return out


def _face(p: Array, u: Array, v: Array) -> Any:
    c, tu, ku = _spline(p, u)
    c, tv, kv = _spline(c.transpose(1, 0, 2), v)
    c = c.transpose(1, 0, 2)
    poles = NCollection_Array2[gp_Pnt](1, c.shape[0], 1, c.shape[1])
    for i in range(c.shape[0]):
        for j in range(c.shape[1]):
            poles.SetValue(i + 1, j + 1, gp_Pnt(*map(float, c[i, j])))
    (au, nu), (av, nv) = _knots(tu), _knots(tv)
    return BRepBuilderAPI_MakeFace(Geom_BSplineSurface(poles, au, av, nu, nv, ku, kv), 1e-6).Face()


def _sew(faces: list[Any]) -> b3d.Solid:
    """Join faces along their shared borders into a closed solid."""
    tool = BRepBuilderAPI_Sewing(SEW)
    for f in faces:
        tool.Add(f)
    tool.Perform()
    shell = b3d.Shape.cast(tool.SewedShape()).shells()
    if len(shell) != 1:
        raise ValueError(f"the faces make {len(shell)} shells instead of one")
    solid = b3d.Solid(shell[0])
    if not solid.wrapped or not shell[0].is_manifold:
        raise ValueError("the faces leave a gap")
    BRepLib.OrientClosedSolid_s(solid.wrapped)
    return solid


def _from_grids(grids: list[Array]) -> b3d.Solid:
    """Solid from the six grids of `slab` or `panel`: two skins, two ends and two sides."""
    p, q, *edges = grids
    turned = [g.transpose(1, 0, 2) for g in (p, q)]
    u, rows = _knots_for(p, q), _cuts(p, q)
    v, cols = _knots_for(*turned), _cuts(*turned)
    faces = _faces(p, u, v, rows, cols) + _faces(q, u, v, rows, cols)
    w, deep = _knots_for(edges[0], edges[1]), _cuts(edges[0], edges[1])
    for g in edges[:2]:
        faces += _faces(g, w, v, deep, cols)
    w, deep = _knots_for(edges[2], edges[3]), _cuts(edges[2], edges[3])
    for g in edges[2:]:
        faces += _faces(g, w, u, deep, rows)
    return _sew(faces)


def _from_loft(a: Array, capped: bool = True) -> b3d.Solid:
    around = np.concatenate([a[:, -1:], a, a[:, :1]], axis=1).transpose(1, 0, 2)
    start = int(np.argmax(_bends(around).max(1)))  # begin at the sharpest corner
    a = np.roll(a, -start, axis=1)
    a = np.concatenate([a, a[:, :1]], axis=1)
    across = a.transpose(1, 0, 2)
    v, cols = _knots_for(across), _cuts(across)
    rows = _cuts(a)
    if not capped:  # a ring needs seams to be sewn along
        rows = sorted({*rows, len(a) // 2})
        cols = sorted({*cols, len(v) // 2})
    faces = _faces(a, _knots_for(a), v, rows, cols)
    for ring in (a[0], a[-1]) if capped else ():
        parts = [(ring[i : k + 1], v[i : k + 1]) for i, k in zip(cols, cols[1:], strict=False)]
        wire = b3d.Wire([_curve(p, w) for p, w in parts if np.ptp(p, axis=0).max() > 1e-3])
        faces.append(b3d.Face(wire).wrapped)
    return _sew(faces)


def _arcs(p: Array) -> list[tuple[int, int]]:
    """Runs of an outline that lie on one circle, as (first point, number of steps)."""
    n = len(p)
    a, c = np.roll(p, 1, axis=0) - p, np.roll(p, -1, axis=0) - p
    la, lc = np.linalg.norm(a, axis=1), np.linalg.norm(c, axis=1)
    cross = a[:, 0] * c[:, 1] - a[:, 1] * c[:, 0]
    turn = 180 - np.degrees(np.arccos(np.clip((a * c).sum(1) / (la * lc), -1, 1)))
    with np.errstate(divide="ignore", invalid="ignore"):
        up = (c * la[:, None] ** 2 - a * lc[:, None] ** 2) / (2 * cross[:, None])
    center = p + np.column_stack([up[:, 1], -up[:, 0]])
    radius = np.linalg.norm(center - p, axis=1)
    round_ = (abs(la - lc) < 0.01 * la + 1e-6) & (turn > 1) & (turn < 50) & (radius < 5000)
    same = np.linalg.norm(center - np.roll(center, 1, axis=0), axis=1) < 2e-3 * radius + 2e-3
    link = round_ & np.roll(round_, 1) & same  # point i continues the arc of point i - 1
    if link.all():
        return [(0, n)]
    out = []
    for i in np.flatnonzero(round_ & ~link):
        k = 1
        while link[(i + k) % n]:
            k += 1
        if k >= 3:
            out.append((int(i) - 1, k + 1))
    return out


def _wire(p: Array) -> b3d.Wire:
    """Outline with its circles, arcs and smooth curves put back."""
    n = len(p)
    at = lambda i: (float(p[i % n, 0]), float(p[i % n, 1]), 0.0)  # noqa: E731
    arcs = _arcs(p)
    if arcs and arcs[0][1] == n:
        c = p.mean(0)
        r = float(np.linalg.norm(p - c, axis=1).mean())
        return b3d.Wire([b3d.Edge.make_circle(r, b3d.Plane((*map(float, c), 0.0)))])
    if not arcs:
        d = _bends(np.concatenate([p[-1:], p, p[:1]])[:, None])[:, 0]
        q = np.roll(p, -int(np.argmax(d)), axis=0)
        flat = np.column_stack([np.concatenate([q, q[:1]]), np.zeros(n + 1)])
        return b3d.Wire(_lines(flat))
    edges, start = [], arcs[0][0]
    for (a, k), (b, _) in zip(arcs, [*arcs[1:], (start + n, 0)], strict=True):
        if a + k > b:
            k = b - a
        edges.append(b3d.Edge.make_three_point_arc(at(a), at(a + k // 2), at(a + k)))
        edges += _lines(np.array([at(i) for i in range(a + k, b + 1)]))
    return b3d.Wire(edges)


def _lines(p: Array) -> list[b3d.Edge]:
    """Straight edges, with a curve through every gently bending run of five points or more."""
    if len(p) < 2:
        return []
    step = np.linalg.norm(np.diff(p, axis=0), axis=1)
    ratio = np.maximum(step[1:] / step[:-1], step[:-1] / step[1:])
    cuts = np.flatnonzero((_bends(p[:, None])[:, 0] > 12) | (ratio > 3)) + 1
    stops = [0, *cuts, len(p) - 1]
    out = []
    for a, b in zip(stops, stops[1:], strict=False):
        q = p[a : b + 1]
        if len(q) >= 5 and _bends(q[:, None]).max() > 0.05:
            out.append(_curve(q))
        else:
            out += [_curve(q[i : i + 2]) for i in range(len(q) - 1)]
    return out


def _outlines(polygons: list[Array]) -> list[b3d.Face]:
    """Flat faces from outlines: counter-clockwise ones are solid, clockwise ones are holes."""
    p = [np.asarray(q, float) for q in polygons]
    area = [0.5 * float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
            for q in p]  # fmt: skip
    solid = sorted((i for i in range(len(p)) if area[i] > 0), key=lambda i: area[i])
    holes: dict[int, list[b3d.Wire]] = {i: [] for i in solid}
    for i in range(len(p)):
        if area[i] < 0:
            home = next(k for k in solid if area[k] > -area[i] and _inside(p[i][0], p[k]))
            holes[home].append(_wire(p[i][::-1]))
    return [b3d.Face(_wire(p[i]), holes[i]) for i in solid]


def _inside(point: Array, p: Array) -> bool:
    a, b = p, np.roll(p, -1, axis=0)
    hit = (a[:, 1] > point[1]) != (b[:, 1] > point[1])
    a, b = a[hit], b[hit]
    x = a[:, 0] + (point[1] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
    return bool((x > point[0]).sum() % 2)


def _place(shape: b3d.Shape, m: Array) -> b3d.Shape:
    t = gp_Trsf()
    t.SetValues(*(float(v) for v in m.reshape(-1)))
    turn = np.linalg.det(m[:, :3]) < 0  # a mirror image needs its own copy
    return b3d.Shape.cast(BRepBuilderAPI_Transform(shape.wrapped, t, bool(turn)).Shape())


def _extrude(polygons: list[Array], lo: float, height: float, taper: float, m: Array) -> Any:
    parts: list[b3d.Shape] = []
    for face in _outlines(polygons):
        if taper == 1:
            parts.append(b3d.Solid.extrude(face, b3d.Vector(0, 0, height)))
        else:
            top = face.outer_wire().scale(taper).moved(b3d.Location((0, 0, height)))
            parts.append(b3d.Solid.make_loft([face.outer_wire(), top], True))
    return _place(_group(parts).moved(b3d.Location((0, 0, lo))), m)


def _group(parts: list[b3d.Shape]) -> b3d.Shape:
    return parts[0] if len(parts) == 1 else b3d.Compound(parts)


def _revolve(polygons: list[Array], angle: float) -> b3d.Shape:
    stand = b3d.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    faces = [stand.from_local_coords(f) for f in _outlines(polygons)]
    return _group([b3d.Solid.revolve(f, angle, b3d.Axis.Z) for f in faces])


def _join(kind: str, volume: float, a: b3d.Shape, rest: list[b3d.Shape]) -> b3d.Shape:
    """Combine shapes and check the volume, because exact booleans can go wrong quietly."""

    def run(first: b3d.Shape, others: list[b3d.Shape]) -> b3d.Shape:
        out = getattr(first, {"add": "fuse", "cut": "cut", "common": "intersect"}[kind])(*others)
        return out if isinstance(out, b3d.Shape) else _group(list(out or []))

    def one_by_one() -> b3d.Shape:
        out = a
        for b in rest:
            out = run(out, [b])
        return out

    tries = [lambda: run(a, rest), one_by_one]
    if kind == "add":
        tries.append(lambda: run(rest[-1], [a, *rest[:-1]]))
    for attempt in tries:
        try:
            out = attempt()
        except (ValueError, RuntimeError, IndexError):
            continue
        if abs(out.volume - volume) < 0.08 * volume:
            return out
    if kind == "add":  # leave the pieces as separate bodies that overlap
        return b3d.Compound([a, *rest])
    raise ValueError(f"the exact {kind} went wrong")


class Builder:
    """Builds exact shapes and keeps them, so that repeated parts are made once."""

    def __init__(self) -> None:
        self.done: dict[int, tuple[Solid, b3d.Shape]] = {}

    def __call__(self, solid: Solid) -> b3d.Shape:
        if id(solid) not in self.done:
            self.done[id(solid)] = (solid, self._make(solid.volume, *solid.made))
        return self.done[id(solid)][1]

    def _make(self, volume: float, kind: str, *a: Any) -> b3d.Shape:
        if kind == "grids":
            return _from_grids(a[0])
        if kind == "loft":
            return _from_loft(a[0])
        if kind == "hoop":
            return _from_loft(a[0], capped=False)
        if kind == "extrude":
            return _extrude(*a)
        if kind == "revolve":
            return _revolve(*a)
        if kind == "box":
            w, d, h = map(float, np.subtract(a[1], a[0]))
            return b3d.Solid.make_box(w, d, h, b3d.Plane(tuple(map(float, a[0]))))
        if kind == "place":
            return _place(self(a[0]), a[1])
        if kind in ("add", "cut", "common"):
            return _join(kind, volume, self(a[0]), [self(q) for q in a[1:]])
        raise ValueError(f"a {kind} shape has no exact form")


def exact(solid: Solid) -> b3d.Shape:
    """The same shape with true curves and surfaces."""
    return Builder()(solid)


def write_step(scene: Scene, path: str | Path, skip: Container[str] = ()) -> Path:
    """Write the scene as a STEP assembly, with a name and a color on every part."""
    build = Builder()
    parts = []
    for name, (solid, material, _) in scene.parts.items():
        if name in skip:
            continue
        shape = copy(build(solid))
        shape.label = name
        r, g, b = (int(material.color[i : i + 2], 16) / 255 for i in (1, 3, 5))
        shape.color = b3d.Color(r, g, b, material.alpha)
        parts.append(shape)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not b3d.export_step(
        b3d.Compound(label=scene.name, children=parts), path, write_pcurves=False
    ):
        raise OSError(f"could not write {path}")
    return path
