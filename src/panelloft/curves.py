"""One-dimensional helpers that shape the surfaces."""

from collections.abc import Callable, Sequence

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.interpolate import CubicSpline, PchipInterpolator

Array = NDArray[np.float64]


def lerp(a: ArrayLike, b: ArrayLike, u: ArrayLike) -> Array:
    """Mix a and b: u = 0 gives a, u = 1 gives b."""
    a, b, u = np.asarray(a, float), np.asarray(b, float), np.asarray(u, float)
    return np.asarray(a + (b - a) * u)


def table(x: Sequence[float], y: Sequence[float], monotone: bool = False) -> Callable[..., Array]:
    """Smooth curve through design stations, continued as a straight line past both ends.

    monotone=True keeps the curve from overshooting between stations.
    """
    f = PchipInterpolator(x, y) if monotone else CubicSpline(x, y, bc_type="natural")
    df = f.derivative()
    lo, hi = x[0], x[-1]

    def at(v: ArrayLike) -> Array:
        v = np.asarray(v, float)
        c = np.clip(v, lo, hi)
        return np.asarray(f(c) + (v - c) * df(c))

    return at


def spline3(p0: Array, p1: Array, p2: Array, u: ArrayLike, power: float = 0.6) -> Array:
    """Natural cubic spline through three points, for many triples at once.

    Points have shape (..., k). u runs 0..1 from p0 to p1 and 1..2 from p1 to p2.
    """
    u = np.asarray(u, float)[..., None]
    h0 = np.linalg.norm(p1 - p0, axis=-1, keepdims=True) ** power
    h1 = np.linalg.norm(p2 - p1, axis=-1, keepdims=True) ** power
    m = 3 * ((p2 - p1) / h1 - (p1 - p0) / h0) / (h0 + h1)  # second derivative at p1
    w = np.clip(u, 0, 1)
    first = p0 + (p1 - p0) * w + m * h0**2 / 6 * (w**3 - w)
    w = np.clip(2 - u, 0, 1)
    last = p2 + (p1 - p2) * w + m * h1**2 / 6 * (w**3 - w)
    return np.asarray(np.where(u <= 1, first, last))


def runs(*parts: tuple[float, float, int]) -> Array:
    """Sample positions from (start, end, count) runs that share their end points."""
    a: list[float] = []
    for start, end, n in parts:
        a += list(np.linspace(start, end, n))[1 if a else 0 :]
    return np.array(a)
