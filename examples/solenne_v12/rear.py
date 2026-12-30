"""Tail lights, exhaust tips, bumper, diffuser, floor and wing."""

import numpy as np
from scipy.interpolate import CubicSpline

from panelloft import (
    Frame,
    Scene,
    Solid,
    circle,
    extrude,
    honeycomb,
    lerp,
    loft,
    panel,
    polygon,
    rect,
    revolve,
    slab,
    text,
    xy,
    xz,
    yz,
)

from . import materials as m
from .body import grid
from .form import Form
from .trim import skin

BACK, DOWN = (0, 1, 0), (0, 0, -1)
PIPES = (-215, -78, 78, 215)


def tail_blades(f: Form) -> Solid:
    """Six upright blades a side: one for each cylinder."""
    a = []
    for k in range(6):
        x0 = 412 + 82 * k
        low, high = 640 + 4 * k, float(f.tail_top(x0 + 18)) - 30
        rings = []
        for w in np.linspace(0, 1, 16):
            x, out = x0 + 26 * w, -14 - 16 * abs(2 * w - 1) ** 3
            cut = [(-8.5, -48), (-8.5, out - 3), (-5, out), (5, out), (8.5, out - 3), (8.5, -48)]
            rings.append([[x + dx, f.tail(x, dy), lerp(low, high, w)] for dx, dy in cut])
        a.append(loft(rings))
    return Solid.union(a)


def tailpipes() -> Solid:
    """Four double-walled tips with rolled rims."""
    outer = polygon([[44, 0], [50, 172], [46.5, 172], [40.5, 0]])
    inner = polygon([[37, -30], [39, 160], [36.5, 160], [34.5, -30]])
    web = rect(14, 6, (40, 20))
    tip = revolve(outer + inner + web + circle(8, (47, 172), 12), segments=48)
    tip = tip.placed(Frame((0, 2180, 640), (0, 1, 0), (1, 0, 0)))
    return Solid.union(tip.moved(x) for x in PIPES)


def bumper(f: Form) -> Solid:
    bulge = CubicSpline([300, 380, 470, 545, 575], [-46, 8, 26, 6, -34])
    x, z = grid(np.linspace(-872, 872, 75), np.linspace(572, 372, 28))
    p = np.stack([x, f.tail(x) + bulge(z) * (1 - 0.75 * (abs(x) / 870) ** 6), z], -1)
    recess = polygon([[-275, 545], [275, 545], [262, 418], [-262, 418]], 13)
    return Solid.from_grids(panel(p, 5, toward=BACK)) - extrude(recess, -400, xz(2200))


def floor_height(y):
    """Underside of the diffuser."""
    return 122 + 268 * (np.maximum(np.asarray(y, float) - 1700, 0) / 680) ** 1.35


def diffuser() -> Solid:
    x, y = grid(np.linspace(-800, 800, 31), np.linspace(1690, 2392, 34))
    sweep = -60 * (x / 800) ** 4 * (y - 1690) / 702
    body = Solid.from_grids(panel(np.stack([x, y + sweep, floor_height(y)], -1), 8, toward=DOWN))
    a = []
    for k, x0 in enumerate((90, 270, 450, 630)):
        y1 = np.linspace(1760, 2408, 24)
        top = np.column_stack([y1, floor_height(np.minimum(y1, 2388)) + 3])
        low = [[2404, 176 + 12 * k], [2330, 150 + 8 * k], [1900, 112], [1780, 112]]
        a.append(extrude(polygon([*top, *low]), 6, yz(x0 - 3)))
    return body + Solid.union(a).both_sides()


def underfloor() -> Solid:
    half = [[590, -1800], [697, -985], [697, 935], [560, 950], [560, 1700]]
    plate = extrude(polygon(half + [[-x, y] for x, y in half[::-1]]), 8, xy(114))
    scoop = polygon([[-18, 0], [18, 0], [62, -210], [-62, -210]], 9)
    for x, y in ((-420, 850), (420, 850), (-300, -350), (300, -350)):
        plate -= extrude(scoop.translate((x, y)), 40, xy(100))
    bolts = [
        extrude(circle(22, (-540 + 360 * i, -810 + 270 * k), 20), 6, xy(111))
        for i in range(4)
        for k in range(7)
    ]
    return plate + Solid.union(bolts)


def wing() -> Solid:
    foil = np.array(
        [
            [1, 0],
            [0.75, 0.045],
            [0.45, 0.085],
            [0.2, 0.082],
            [0.05, 0.045],
            [0, 0],
            [0.05, -0.028],
            [0.25, -0.03],
            [0.6, -0.008],
            [1, -0.012],
        ]
    )
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(foil, axis=0), axis=1))]
    foil = CubicSpline(s, foil)(np.linspace(0, s[-1], 60))
    c, n = np.cos(np.radians(-9)), np.sin(np.radians(-9))
    rings = []
    for x in np.linspace(-780, 780, 61):
        k = abs(x) / 780
        chord = 250 - 70 * k**2.5
        y = 2095 + 95 * k**2 + chord * (foil[:, 0] * c + foil[:, 1] * n)
        z = 945 - 26 * k**3 + chord * (foil[:, 1] * c - foil[:, 0] * n)
        rings.append(np.column_stack([0 * y + x, y, z]))
    post = polygon([[2150, 962], [2235, 966], [2215, 770], [2165, 770]], 4)
    return loft(rings) + extrude(post, 12, yz(374)).both_sides()


def add(s: Scene, f: Form) -> None:
    x, v = grid(np.linspace(-868, 868, 61), np.linspace(0, 1, 14))
    back = np.stack([x, f.tail(x, -62), lerp(f.tail_top(x) - 9, 400, v)], -1)
    window = polygon([[-330, 742], [330, 742], [300, 556], [-300, 556]], 22)
    s.add("rear_panel", skin(back, 5, BACK) - extrude(window, -400, xz(2150)), m.DARK)
    screen = rect(690, 206, (0, 649)) - honeycomb(660, 184, 15, 18, (0, 649))
    for x0 in PIPES:
        screen -= circle(116, (x0, 640))
    s.add("rear_screen", extrude(screen, 5, xz(2246)), m.BLACK_METAL)
    x, z = grid(np.linspace(-420, 420, 25), np.linspace(500, 800, 6))
    s.add(
        "heat_shield_rear", skin(np.stack([x, 2170 + 120e-6 * x**2, z], -1), 3, BACK), m.BLACK_METAL
    )
    s.add("tailpipes", tailpipes(), m.TITANIUM)
    x, v = grid(np.linspace(372, 872, 30), np.linspace(0, 1, 8))
    box = np.stack([x, f.tail(x, -50), lerp(612, f.tail_top(x) - 16, v)], -1)
    s.add_pair("tail_housing", skin(box, 6, BACK), m.PLASTIC)
    s.add_pair("tail_blades", tail_blades(f), m.RED_LIGHT)
    x, v = grid(np.linspace(384, 884, 36), np.linspace(0, 1, 8))
    cover = np.stack([x, f.tail(x, -9), lerp(622, f.tail_top(x) - 10, v)], -1)
    s.add_pair("tail_lens", skin(cover, 3, BACK), m.RED_LENS)
    x, w = grid(np.linspace(-872, 872, 121), np.linspace(-1, 1, 5))
    line = np.stack([x, f.tail(x, -20 - 6 * w**2), f.tail_top(x) - 17 + 4 * w], -1)
    s.add("tail_line", Solid.from_grids(slab(line, line - [0, 22, 0])), m.RED_LIGHT)
    s.add("rear_bumper", bumper(f), m.PAINT)
    s.add("plate_tray", extrude(rect(570, 142, (0, 481)), 4, xz(2338)), m.CARBON)
    plate = extrude(rect(520, 110, (0, 481), 8), -6, xz(2341))
    back = Frame((0, 2347, 481), BACK, (-1, 0, 0))
    word = text("SOLENNE 12", 36, m.FONT, gap=0.04)
    s.add("plate", plate - extrude(word, -2, back), m.MACHINED)
    s.add("plate_letters", extrude(word, -2, back, -0.4), m.PLASTIC)
    s.add("diffuser", diffuser(), m.CARBON)
    y, w = grid(np.linspace(1790, 2318, 30), np.linspace(0, 1, 6))
    inner = np.stack([0 * y + 780, y - 10, floor_height(y)], -1)
    s.add_pair("rear_cheek", skin(lerp(f.lower(y, 4.655), inner, w[..., None]), 5, DOWN), m.CARBON)
    lamp = polygon([[-34, 398], [34, 398], [22, 352], [-22, 352]], 4)
    s.add("rain_light", extrude(lamp, -24, xz(2352)), m.RED_LIGHT)
    s.add("underfloor", underfloor(), m.CARBON)
    s.add("rear_tray", extrude(rect(1130, 800, (0, 1330), 10), 4, xy(126)), m.BLACK_METAL)
    s.add("wing", wing(), m.CARBON, "wing")
    c = f.lower(-2255, 0)
    seat = Frame((0, float(c[1]), float(c[2]) - 1), (0, -0.42, 0.907))
    a = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    oval = np.column_stack([np.cos(a), np.sin(a)])
    sail = polygon([[-15, -22], [3, 28], [16, -22], [3, -8]])
    mark = (polygon(oval * [25, 36]) - polygon(oval * [21, 32])) + sail
    badge = extrude(mark, 4, seat) + extrude(polygon(oval * [23, 34]), 2, seat)
    s.add("nose_badge", badge, m.BRASS)
