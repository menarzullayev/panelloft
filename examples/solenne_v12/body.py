"""Painted panels and glass."""

import numpy as np

from panelloft import (
    Scene,
    Solid,
    box,
    circle,
    extrude,
    lerp,
    panel,
    polygon,
    rect,
    runs,
    sheet,
    xy,
    xz,
    yz,
)

from . import materials as m
from .form import FRONT_AXLE, REAR_AXLE, Form

SKIN = 5  # panel thickness
HOOD, HEADER = -2150, -335  # front edge of the hood, top edge of the windshield
LAMP = [[470, -2118], [690, -2092], [902, -1900], [915, -1800], [700, -2000], [500, -2068]]


def side_samples(a, b, n=26):
    """Section positions from a to b, crowded at t = 3 so the character line stays tight."""
    if a < 3 < b:
        return runs((a, 2.955, n), (2.955, 3.05, 4), (3.05, b, n))
    return np.linspace(a, b, n)


def arch(axle, r):
    return extrude(circle(2 * r, axle, 160), 1600, yz(300))


def cowl(x):
    """Line in plan where the hood meets the windshield."""
    return -1128 + 673.6 * (np.asarray(x) / 1000) ** 2


def pillar(y):
    """Canopy position of the windshield pillar, from the belt up to the roof rail."""
    return np.interp(y, [-1110, -900, -700, -500, -335], [0.03, 0.16, 0.27, 0.355, 0.40])


def grid(rows, cols):
    return np.meshgrid(rows, cols, indexing="ij")


def nose(f: Form) -> Solid:
    y, t = grid(
        np.linspace(-2368, HOOD - 5, 20), runs((-2.975, -1, 30), (-1, 1, 41), (1, 2.975, 30))
    )
    return Solid.from_grids(panel(f.lower(y, t), SKIN, toward=(0, 0, 1)))


def hood(f: Form) -> Solid:
    u, t = grid(np.linspace(0, 1, 60), np.linspace(-0.992, 0.992, 61))
    x = f.at["x1"](lerp(HOOD, -1000, u)) * abs(t)
    p = f.lower(lerp(HOOD, cowl(x) - 6 - f.at["bow"](-1000) * (x / 1000) ** 2, u), t)
    outlet = polygon([[150, -1930], [400, -1860], [455, -1560], [330, -1420], [205, -1640]], 30)
    holes = extrude(outlet, 900, xy(200)).both_sides()
    return Solid.from_grids(panel(p, SKIN, toward=(0, 0, 1))) - holes


def door_line(t):
    """How far the door's shut lines bulge at section position t."""
    return np.sin((t - 1) / 4 * np.pi)


def fender(f: Form) -> Solid:
    u, t = grid(np.linspace(0, 1, 84), side_samples(1.01, 4.62))
    p = f.lower(lerp(HOOD + 3, -748.5 + 14 * door_line(t), u), t)
    gill = polygon([[-985, 300], [-905, 560], [-845, 560], [-925, 300]], 11)
    holes = [
        arch(FRONT_AXLE, 374),
        extrude(polygon(LAMP, 8), 560, xy(440)),
        extrude(gill, 900, yz(500)),
    ]
    return Solid.from_grids(panel(p, SKIN, toward=(1, 0, 0))) - Solid.union(holes)


def front_corner(f: Form) -> Solid:
    y, t = grid(np.linspace(-2367, -2156, 14), np.linspace(3.035, 4.62, 24))
    return Solid.from_grids(panel(f.lower(y, t), SKIN, toward=(1, 0, 0)))


def bumper(f: Form) -> Solid:
    w = 794 * f.shape.width
    x, v = grid(np.linspace(-w, w, 81), np.linspace(0, 1, 39))
    p = f.face(x, lerp(f.lip(x) - 1, 152, v))
    side = polygon([[395, 352], [745, 372], [728, 205], [330, 205]], 20)
    middle = polygon([[-250, 262], [250, 262], [282, 200], [-282, 200]], 16)
    holes = extrude(side, 700, xz(-1900)).both_sides() + extrude(middle, 700, xz(-1900))
    return Solid.from_grids(panel(p, SKIN, toward=(0, -1, 0))) - holes


def door(f: Form) -> Solid:
    u, t = grid(np.linspace(0, 1, 60), side_samples(1.01, 4.62))
    y = lerp(-738, 330, u) + 14 * door_line(t) * (1 - u) - 26 * door_line(t) * u
    return Solid.from_grids(panel(f.lower(y, t), SKIN, toward=(1, 0, 0)))


def quarter(f: Form) -> Solid:
    y, t = grid(np.linspace(337, 2326, 96), side_samples(1.01, 3.115, 34))
    y = y - 26 * door_line(t) * np.maximum(0, 1 - (y - 337) / 200)
    return Solid.from_grids(panel(f.lower(y, t), SKIN, toward=(1, 0, 1))) - arch(REAR_AXLE, 400)


def quarter_low(f: Form) -> Solid:
    u, t = grid(np.linspace(0, 1, 76), np.linspace(3.15, 4.62, 28))
    p = f.lower(lerp(800 - 30 * (t - 3), 2326, u), t)
    return Solid.from_grids(panel(p, SKIN, toward=(1, 0, 0))) - arch(REAR_AXLE, 400)


def canopy(f: Form, y0, y1, low, high, n, k, thick=SKIN, glass=False) -> Solid:
    """Part of the canopy between two stations and two edges, each a number or a curve of y."""
    y, v = grid(np.linspace(y0, y1, n), np.linspace(0, 1, k))
    lo = low(y) if callable(low) else low
    hi = high(y) if callable(high) else high
    p = f.canopy(y, lerp(lo, hi, v))
    out = (0, 0, 1)
    return Solid.from_grids(sheet(p, thick, out) if glass else panel(p, thick, toward=out))


def tail_deck(f: Form) -> Solid:
    y, t = grid(np.linspace(1756, 2326, 28), np.linspace(-0.985, 0.985, 41))
    return Solid.from_grids(panel(f.lower(y, t), SKIN, toward=(0, 0, 1)))


def add(s: Scene, f: Form) -> None:
    s.add("nose", nose(f), m.PAINT)
    s.add("hood", hood(f), m.PAINT)
    s.add("front_bumper", bumper(f), m.PAINT)
    s.add("tail_deck", tail_deck(f), m.PAINT)
    s.add_pair("fender", fender(f), m.PAINT)
    s.add_pair("front_corner", front_corner(f), m.PAINT)
    s.add_pair("door", door(f), m.PAINT, "door")
    s.add_pair("quarter", quarter(f), m.PAINT)
    s.add_pair("quarter_low", quarter_low(f), m.PAINT)
    s.add("roof", canopy(f, HEADER + 7, 349, 0.395, 1.605, 40, 49), m.PAINT)
    s.add_pair("buttress", canopy(f, 357, 1746, 0.014, 0.385, 70, 26), m.PAINT)
    s.add(
        "windshield",
        canopy(f, -1098, HEADER, pillar, lambda y: 2 - pillar(y), 48, 61, glass=True),
        m.GLASS,
    )
    s.add_pair(
        "pillar",
        canopy(
            f,
            -1085,
            HEADER - 1,
            lambda y: np.maximum(pillar(y) - 0.055, 0.006),
            lambda y: pillar(y) - 0.008,
            40,
            6,
        ),
        m.CARBON,
    )
    top = lambda y: np.where(y < HEADER, np.minimum(pillar(y) - 0.066, 0.382), 0.382)  # noqa: E731
    s.add_pair("side_glass", canopy(f, -1010, 346, 0.014, top, 60, 24, 4, True), m.GLASS, "door")
    s.add("engine_glass", canopy(f, 360, 1180, 0.415, 1.585, 40, 45, glass=True), m.GLASS)
    louvre = rect(330, 26, (0, 1240), 12)
    slots = Solid.union(extrude(louvre.translate((0, 52.5 * i)), 500, xy(700)) for i in range(9))
    s.add("engine_vents", canopy(f, 1188, 1748, 0.415, 1.585, 30, 45) - slots, m.CARBON)


__all__ = ["LAMP", "add", "arch", "box", "cowl", "grid"]
