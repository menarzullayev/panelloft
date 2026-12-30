"""2D outlines, built on manifold3d's CrossSection. They combine with +, - and ^ (overlap)."""

from collections.abc import Sequence

import numpy as np
from manifold3d import CrossSection, JoinType
from numpy.typing import ArrayLike

SEGMENTS = 64


def polygon(points: ArrayLike, corner: float = 0) -> CrossSection:
    p = np.asarray(points, float)
    x, y = p.T
    if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() < 0:
        p = p[::-1]
    s = CrossSection([p])
    return rounded(s, corner) if corner else s


def rounded(s: CrossSection, r: float, segments: int = 32) -> CrossSection:
    """Round every corner, inside and outside, to radius r."""
    j = JoinType.Round
    s = s.offset(-r, j, 2, segments).offset(2 * r, j, 2, segments)
    return s.offset(-r, j, 2, segments)


def rect(
    w: float, h: float, center: Sequence[float] = (0, 0), corner: float = 0, turn: float = 0
) -> CrossSection:
    s = CrossSection.square((w, h), True)
    if corner:
        x, y = w / 2 - corner, h / 2 - corner
        s = CrossSection.batch_hull(
            [circle(2 * corner, c, 32) for c in ((x, y), (-x, y), (-x, -y), (x, -y))]
        )
    return s.rotate(turn).translate(tuple(center))


def circle(d: float, center: Sequence[float] = (0, 0), segments: int = SEGMENTS) -> CrossSection:
    return CrossSection.circle(d / 2, segments).translate(tuple(center))


def ring(outer: float, inner: float, center: Sequence[float] = (0, 0)) -> CrossSection:
    return circle(outer, center) - circle(inner, center)


def slot(a: Sequence[float], b: Sequence[float], width: float) -> CrossSection:
    ends = [circle(width, a, 16), circle(width, b, 16)]
    return CrossSection.batch_hull(ends)


def honeycomb(
    w: float, h: float, cell: float, step: float, center: Sequence[float] = (0, 0)
) -> CrossSection:
    """Hexagonal holes that fit whole inside a w by h window."""
    a = np.radians(np.arange(6) * 60 + 30)
    hexagon = cell / np.sqrt(3) * np.column_stack([np.cos(a), np.sin(a)])
    rows = int((h - cell) / 2 / (step * 0.75**0.5))
    holes = []
    for i in range(-rows, rows + 1):
        shift = step / 2 if i % 2 else 0
        n = int((w - cell) / 2 / step)
        for k in range(-n, n + 1):
            x = k * step + shift
            if abs(x) <= (w - cell) / 2:
                holes.append(hexagon + [x + center[0], i * step * 0.75**0.5 + center[1]])
    return CrossSection(holes)
