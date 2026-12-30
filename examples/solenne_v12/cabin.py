"""Tub, seats, dashboard, controls and displays. The driver sits on the left, at x = 350."""

import numpy as np
from scipy.interpolate import CubicSpline

from panelloft import (
    Frame,
    Scene,
    Solid,
    circle,
    extrude,
    lerp,
    panel,
    polygon,
    rect,
    ring,
    sheet,
    slab,
    slot,
    table,
    tube,
    xy,
    xz,
)

from . import materials as m
from .body import HEADER, grid
from .form import Form

DRIVER = 350
UP, BACK = (0, 0, 1), (0, 1, 0)


def path(points):
    """Smooth 2D curve through points, by the share 0..1 of its length."""
    p = np.array(points, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return CubicSpline(s / s[-1], p)


SPINE = path(
    [
        (-585, 318),
        (-560, 352),
        (-470, 356),
        (-330, 318),
        (-200, 268),
        (-120, 258),
        (-55, 300),
        (-8, 400),
        (40, 520),
        (92, 650),
        (140, 760),
        (170, 840),
        (190, 945),
        (202, 1030),
    ]
)
HALF = table(
    [0, 0.1, 0.3, 0.45, 0.6, 0.75, 0.86, 0.93, 1],
    [205, 232, 238, 236, 250, 232, 158, 140, 110],
    monotone=True,
)
BOLSTER = table(
    [0, 0.12, 0.3, 0.45, 0.6, 0.75, 0.86, 1], [30, 78, 100, 120, 150, 95, 22, 12], monotone=True
)


def seat_point(s, w, lift=0.0):
    """Seat surface. s runs from the knees up to the headrest, w across it from -1 to 1."""
    s, w = np.broadcast_arrays(np.asarray(s, float), np.asarray(w, float))
    q, d = SPINE(s), SPINE(s, 1)
    n = abs(d[..., ::-1]) / np.linalg.norm(d, axis=-1, keepdims=True) * [-1, 1]
    e = BOLSTER(s) * np.clip((abs(w) - 0.55) / 0.45, 0, 1) ** 1.6 + lift
    return np.stack(
        [DRIVER + w * HALF(s), q[..., 0] + n[..., 0] * e, q[..., 1] + n[..., 1] * e], -1
    )


def tub() -> Solid:
    sill = polygon([[590, 130], [848, 150], [838, 330], [800, 372], [690, 384], [630, 330]], 14)
    tunnel = polygon([[-120, 130], [120, 130], [96, 330], [-96, 330]], 20)
    wall = polygon([[-640, 130], [640, 130], [690, 330], [660, 730], [-660, 730], [-690, 330]], 26)
    return Solid.union(
        [
            extrude(rect(1380, 1290, (0, -280), 20), 22, xy(124)),
            extrude(sill, 1240, xz(335)).both_sides(),
            extrude(tunnel, 1240, xz(335)),
            extrude(wall, 24, xz(-885)),
        ]
    )


def seats(s: Scene) -> None:
    k, w = grid(np.linspace(0, 1, 80), np.linspace(-1, 1, 45))
    s.add_pair("seat", Solid.from_grids(panel(seat_point(k, w), 24, 6, UP)), m.LEATHER)
    pads = []
    for a, b in (
        (0.10, 0.17),
        (0.185, 0.255),
        (0.27, 0.34),
        (0.43, 0.49),
        (0.505, 0.565),
        (0.58, 0.64),
        (0.655, 0.715),
        (0.865, 0.955),
    ):
        k, w = grid(np.linspace(a, b, 12), np.linspace(-0.5, 0.5, 20))
        face = UP if a < 0.3 else (0, -1, 0.2)
        p = seat_point(k, w, 7 - 3 * (2 * abs(w)) ** 4)
        pads.append(Solid.from_grids(panel(p, 14, 5, face)))
    s.add_pair("seat_inserts", Solid.union(pads), m.RED_LEATHER)
    k, w = grid(np.linspace(0.36, 0.98, 40), np.linspace(-0.97, 0.97, 31))
    shell = Solid.from_grids(panel(seat_point(k, w, -30), 5, 1.5, BACK))
    rails = extrude(rect(26, 300, (220, -270)), 100, xy(144))
    s.add_pair("seat_shell", shell + rails + rails.moved(260), m.CARBON)
    straps = []
    for w0 in (-0.30, 0.30):
        k, w = grid(np.linspace(0.845, 0.36, 40), np.linspace(w0 - 0.1, w0 + 0.1, 5))
        p = seat_point(k, w, 13)
        straps.append(Solid.from_grids(slab(p, p + [0, 2, -2])))
        top = seat_point(0.845, w0, 13)
        straps.append(tube([top - [0, 2, 0], [top[0], 331, top[2] + 6]], 12))
    w, d = grid(np.linspace(-0.74, 0.74, 40), np.linspace(-20, 20, 5))
    p = seat_point(0.335 - 0.06 * np.cos(2 * w), w, 15) + np.stack([0 * d, d, 0 * d], -1)
    straps.append(Solid.from_grids(slab(p, p + [0, 0.6, -3])))
    s.add_pair("belts", Solid.union(straps), m.WEB)
    c = seat_point(0.275, 0, 20)
    s.add_pair("belt_buckle", extrude(circle(58, c[:2]), 16, xy(float(c[2]) - 4)), m.STEEL)


DASH = path(
    [
        (-905, 742),
        (-820, 776),
        (-720, 790),
        (-650, 790),
        (-616, 760),
        (-622, 722),
        (-668, 690),
        (-690, 640),
        (-700, 560),
        (-760, 470),
    ]
)
HUMP = table([0, 0.12, 0.33, 0.42, 0.5, 0.58, 0.68], [-4, 0, 22, 26, 32, 24, 0], monotone=True)


def dash_point(x, v):
    """Dashboard surface. v runs from the windshield, over the lip and down to the knees."""
    x, v = np.broadcast_arrays(np.asarray(x, float), np.asarray(v, float))
    q, a = DASH(v), abs(x) / 690
    hood = np.exp(-(((x - DRIVER) / 210) ** 4)) * np.where(v < 0.68, HUMP(np.minimum(v, 0.68)), 0)
    y = q[..., 0] + 55 * a**3 * np.minimum(4 * v, 1)
    return np.stack([x, y, q[..., 1] + hood - 22 * a**4], -1)


def dashboard(s: Scene) -> None:
    x, v = grid(np.linspace(-672, 672, 91), np.linspace(0, 1, 70))
    s.add("dashboard", Solid.from_grids(panel(dash_point(x, v), 9, 4, UP)), m.LEATHER)
    x, v = grid(np.linspace(-640, 640, 71), np.linspace(0.655, 0.735, 8))
    s.add("dash_trim", Solid.from_grids(sheet(dash_point(x, v) + [0, 7, 3], 5, BACK)), m.CARBON)
    vents = []
    vent = rect(120, 42, corner=12) - rect(112, 34, corner=9)
    for y in (-11, 0, 11):
        vent += rect(114, 3, (0, y))
    for x0 in (-560, -165, 165, 585):
        c = dash_point(x0, 0.70)
        seat = Frame((x0, float(c[1]) + 8, float(c[2]) + 3), (0, 0.96, 0.28), (-1, 0, 0))
        vents.append(extrude(vent, 9, seat))
    s.add("air_vents", Solid.union(vents), m.MACHINED)


def digits(text: str, h: float, at) -> list:
    """Seven-segment numbers, drawn with plain bars."""
    on = {
        "0": "abcdef",
        "1": "bc",
        "2": "abged",
        "3": "abgcd",
        "4": "fgbc",
        "5": "afgcd",
        "6": "afgedc",
        "7": "abc",
        "8": "abcdefg",
        "9": "abcdfg",
    }
    w, t = h * 0.5, h * 0.13
    bars = {
        "a": (0, h, 1),
        "g": (0, h / 2, 1),
        "d": (0, 0, 1),
        "f": (-w / 2, h * 0.75, 0),
        "b": (w / 2, h * 0.75, 0),
        "e": (-w / 2, h / 4, 0),
        "c": (w / 2, h / 4, 0),
    }
    a = []
    x0 = at[0] - (len(text) - 1) * h * 0.4
    for i, ch in enumerate(text):
        for k in on[ch]:
            x, y, flat = bars[k]
            size = (w + t, t) if flat else (t, h / 2)
            a.append(rect(*size, (x0 + i * h * 0.8 + x, at[1] + y)))
    return a


def join(a):
    out = a[0]
    for q in a[1:]:
        out += q
    return out


def display(s: Scene, name, seat: Frame, w, h, white, red) -> None:
    s.add(name, extrude(rect(w, h, corner=9), -9, seat), m.SCREEN)
    s.add(f"{name}_white", extrude(join(white), 0.8, seat), m.WHITE_PIXEL)
    s.add(f"{name}_red", extrude(join(red), 0.8, seat), m.RED_PIXEL)


def tilted(x, y, z, lean) -> Frame:
    a = np.radians(lean)
    return Frame((x, y, z), (0, float(np.cos(a)), float(np.sin(a))), (-1, 0, 0))


def displays(s: Scene) -> None:
    ticks = [rect(8, 1.6, (42, 0)).rotate(a) for a in np.linspace(215, -35, 14)]
    bars = [rect(70, 2, (100, -12)), rect(70, 2, (-98, 30))]
    a = np.radians(np.linspace(60, -35, 24))
    arc = np.column_stack([np.cos(a), np.sin(a)])
    needle = polygon([[8, -1.4], [44, -0.5], [44, 0.5], [8, 1.4]]).rotate(205)
    display(
        s,
        "driver_display",
        tilted(DRIVER, -604, 776, 14),
        296,
        104,
        [
            *ticks,
            *bars,
            *digits("0", 24, (-98, -4)),
            *digits("642", 12, (100, 4)),
            *digits("12", 18, (0, -9)),
        ],
        [polygon([*(arc * 50), *(arc[::-1] * 47.5)]), needle, rect(44, 5, (87, -22))],
    )
    cards = [rect(52, 34, (x, 8), 5) - rect(50, 32, (x, 8), 4) for x in (-58, 0, 58)]
    icons = [
        ring(18, 13, (-58, 8)),
        polygon([[-6, 0], [8, 8], [-6, 16]]),
        rect(3, 18, (58, 8)),
        rect(18, 3, (58, 8)),
    ]
    display(
        s,
        "center_display",
        tilted(0, -668, 640, 14),
        196,
        150,
        [
            *cards,
            *icons,
            rect(172, 0.8, (0, 34)),
            *digits("10", 13, (-62, 46)),
            *digits("24", 13, (-34, 46)),
            *digits("21", 13, (68, 46)),
            *digits("84", 12, (0, -34)),
        ],
        [rect(118, 6, (-26, -48), 3)],
    )


def steering_wheel(s: Scene) -> None:
    seat = tilted(DRIVER, -470, 705, 24)
    a = np.linspace(0, 2 * np.pi, 25)
    x, y = 172 * np.cos(a), 172 * np.sin(a)
    y = np.where(y < -118, np.maximum(y, -128 - 6 * np.cos(2 * a)), y)  # flat bottom
    p = np.column_stack([x, y, 0 * x])
    p[-1] = p[0]
    s.add("steering_wheel", tube(p, 31, True, 24).placed(seat), m.LEATHER)
    arms = polygon(
        [
            [-168, 16],
            [-60, 34],
            [60, 34],
            [168, 16],
            [168, -12],
            [60, -26],
            [-60, -26],
            [-168, -12],
        ],
        5,
    )
    low = polygon([[-26, -30], [26, -30], [18, -126], [-18, -126]], 2) - rect(20, 44, (0, -82), 6)
    paddle = polygon([[78, -40], [142, -26], [158, 58], [130, 86], [92, 40]], 9)
    center = Solid.union(
        [
            extrude(rect(132, 92, corner=26) + arms + low, -15, seat),
            extrude(rect(108, 72, corner=24), 14, seat),
            extrude(paddle + paddle.mirror((1, 0)), -5, seat, -34),
            extrude(circle(78), -190, seat, -10),
            extrude(rect(200, 22), -8, seat, -28),
        ]
    )
    s.add("wheel_center", center, m.CARBON)
    keys = [circle(17, (x, y), 32) for x, y in ((-98, 4), (98, 4), (-124, 3), (124, 3))]
    s.add("wheel_buttons", extrude(join([*keys, rect(30, 9, (0, -44), 4)]), 5, seat), m.RED_PLASTIC)
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    oval = np.column_stack([13 * np.cos(a), 18 * np.sin(a)])
    sail = polygon([[-8, -11], [1.5, 14], [8, -11], [1.5, -4]])
    s.add("wheel_badge", extrude(polygon(oval) - polygon(oval * 0.86) + sail, 16, seat), m.BRASS)


def console_point(u, x):
    u, x = np.broadcast_arrays(np.asarray(u, float), np.asarray(x, float))
    h = CubicSpline([0, 0.12, 0.3, 0.6, 0.85, 1], [560, 505, 440, 412, 425, 430])(u)
    return np.stack([x * lerp(98, 112, u), lerp(-672, 300, u), h - 34 * x**4], -1)


def console(s: Scene) -> None:
    u, x = grid(np.linspace(0, 1, 50), np.linspace(-1, 1, 31))
    top = Solid.from_grids(panel(console_point(u, x), 7, 3, UP))
    u, v = grid(np.linspace(0, 1, 50), np.linspace(0, 1, 6))
    p = console_point(u, 1.0) - [3, 0, 4]
    p[..., 2] = lerp(p[..., 2], 300, v)
    s.add("console", top + Solid.from_grids(slab(p, p - [6, 0, 0])).both_sides(), m.CARBON)
    u, x = grid(np.linspace(0.62, 0.95, 20), np.linspace(-0.72, 0.72, 20))
    pad = console_point(u, x) + [0, 0, 16]
    s.add("armrest", Solid.from_grids(panel(pad, 22, 8, UP)), m.RED_LEATHER)
    (_, y1, z1), (_, y2, z2), (_, y3, z3) = (console_point(u, 0) for u in (0.24, 0.36, 0.5))
    keys = [extrude(rect(34, 24, (x, y2), 5), 20, xy(z2 - 14)) for x in (-40, 0, 40)]
    knobs = [extrude(circle(38, (x, y3)), 34, xy(z3 - 14)) for x in (-34, 34)]
    collar = extrude(ring(54, 42, (0, y1)), 24, xy(z1 - 14))
    s.add("console_controls", Solid.union([collar, *keys, *knobs]), m.MACHINED)
    s.add("start_button", extrude(circle(40, (0, y1)), 16, xy(z1 - 10)), m.RED_PLASTIC)


def pedals() -> Solid:
    seat = Frame((DRIVER, -800, 262), (0, 0.88, 0.475), (-1, 0, 0))
    brake = rect(96, 74, (-32, 26), 10)
    gas = rect(52, 150, (78, 0), 10)
    for y in (6, 26, 46):
        brake -= slot((-62, y), (-2, y), 7)
    for y in np.linspace(-54, 54, 6):
        gas -= slot((64, y), (92, y), 7)
    arms = rect(20, 40, (-32, 26)) + rect(20, 60, (78, 0)) + rect(20, 60, (-170, 0))
    return extrude(brake + gas + rect(80, 160, (-170, 0), 10), 7, seat) + extrude(arms, -90, seat)


def door_trim(s: Scene, f: Form) -> None:
    def card(u, v):
        y = lerp(-690, 296, u)
        z = np.minimum(lerp(812, 300, v), f.lower(y, 1.05)[..., 2] - 4)
        rest = 26 * np.sin(np.pi * v) ** 2 + 18 * np.exp(-(((v - 0.45) / 0.10) ** 2))
        return f.flank(y, z) - np.stack([46 + rest, 0 * v, 0 * v], -1)

    inward = (-1, 0, 0)
    u, v = grid(np.linspace(0, 1, 50), np.linspace(0, 1, 40))
    s.add_pair("door_card", Solid.from_grids(panel(card(u, v), 8, 3, inward)), m.LEATHER, "door")
    u, v = grid(np.linspace(0.22, 0.82, 30), np.linspace(0.40, 0.60, 14))
    rest = Solid.from_grids(panel(card(u, v) - [7, 0, 0], 14, 5, inward))
    s.add_pair("door_armrest", rest, m.RED_LEATHER, "door")
    c = card(np.array(0.30), np.array(0.24))
    pull = tube(c + np.array([[4, -60, 0], [-26, -48, 0], [-26, 48, 0], [4, 60, 0]]), 11, True)
    s.add_pair("door_pull", pull, m.MACHINED, "door")


def add(s: Scene, f: Form) -> None:
    s.add("tub", tub(), m.CARBON)
    top = f.canopy(338, np.linspace(0.03, 1.97, 61))
    outline = polygon([[-700, 140], [700, 140], *(top[:, [0, 2]] * [0.985, 1] - [0, 14])])
    wall = extrude(outline - rect(620, 120, (0, 1010), 40), -22, xz(332))
    s.add("bulkhead", wall, m.LEATHER)
    s.add("bulkhead_window", extrude(rect(616, 116, (0, 1010), 38), -10, xz(337)), m.GLASS)
    y, t = grid(np.linspace(HEADER + 4, 330, 24), np.linspace(0.42, 1.58, 41))
    s.add("headliner", Solid.from_grids(sheet(f.canopy(y, t) - [0, 0, 24], 6, UP)), m.LEATHER)
    seats(s)
    dashboard(s)
    displays(s)
    steering_wheel(s)
    console(s)
    s.add("pedals", pedals(), m.MACHINED)
    door_trim(s, f)
    q = f.canopy(-420, 1)
    glass = extrude(rect(226, 58, (0, q[2] - 70), 24), 22, xz(q[1] + 40))
    stem = tube([[0, q[1] + 20, q[2] - 66], [0, q[1] - 30, q[2] - 12]], 14)
    s.add("rear_view_mirror", glass + stem, m.PLASTIC)
