"""The 60 degree V12, its exhaust, the gearbox and the hybrid battery."""

import numpy as np

from panelloft import (
    Frame,
    Scene,
    Solid,
    circle,
    extrude,
    lerp,
    loft,
    polygon,
    rect,
    revolve,
    sheet,
    text,
    tube,
    xy,
    xz,
    yz,
)

from . import materials as m
from .body import grid
from .form import Form

ROWS = np.linspace(525, 1075, 6)  # y of each pair of cylinders


def bank(side: int) -> Frame:
    """Sketch plane square to one cylinder bank, at the crankshaft."""
    return Frame((0, 800, 330), (side * 0.5, 0, 0.75**0.5), (0, 1, 0))


def on_banks(sketch, height, start) -> Solid:
    return Solid.union(extrude(sketch, height, bank(k), start) for k in (1, -1))


def block() -> Solid:
    case = polygon(
        [
            [-150, 240],
            [-110, 200],
            [110, 200],
            [150, 240],
            [160, 400],
            [90, 470],
            [-90, 470],
            [-160, 400],
        ],
        12,
    )
    fin = polygon([[-120, 208], [120, 208], [100, 180], [-100, 180]])
    fins = extrude(fin, -8, xz(480)).row(16, y=40)
    pulleys = extrude(circle(150, (0, 330)), 26, xz(460)) + extrude(
        circle(90, (95, 415)), 22, xz(460)
    )
    return (
        extrude(case, -680, xz(460)) + on_banks(rect(660, 150, corner=12), 170, 60) + fins + pulleys
    )


def heads() -> Solid:
    body = on_banks(rect(672, 170, corner=10), 88, 230.5)
    ribs = [on_banks(rect(8, 182, (-300 + 50 * i, 0)), 70, 238) for i in range(13)]
    return Solid.union([body, *ribs])


def cam_covers() -> Solid:
    a = [on_banks(rect(664, 162, corner=16), 44, 319)]
    a += [on_banks(rect(600, 5, (0, y)), 47, 320) for y in (-62, -52, 52, 62)]
    bolts = [
        on_banks(circle(13, (-300 + 100 * i, y), 6), 48, 320) for i in range(7) for y in (-72, 72)
    ]
    # Read from the side of the car, so the left bank is turned around.
    word = text("SOLENNE V12", 24, m.FONT, (0, -28), 0.12)
    names = [extrude(word.rotate(turn), 47, bank(k), 320) for k, turn in ((1, 0), (-1, 180))]
    return Solid.union(a + bolts + names)


def plenum() -> Solid:
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    c, n = np.cos(a), np.sin(a)
    x, z = np.sign(c) * abs(c) ** 0.7, np.sign(n) * abs(n) ** 0.7
    rings = []
    for y in np.r_[
        478 + 22 * (1 - np.cos(np.linspace(0, 1.57, 8))),
        1140 - 22 * (1 - np.cos(np.linspace(1.57, 0, 8))),
    ]:
        edge = min(y - 478, 1140 - y) / 22
        k = 0.45 + 0.55 * np.sqrt(max(0, 1 - (1 - min(edge, 1)) ** 2))
        rings.append(np.column_stack([88 + 64 * k * x, 0 * x + y, 818 + 46 * k * z]))
    return loft(rings).both_sides()


def runners() -> Solid:
    y = ROWS[0]
    path = [[72, y, 792], [58, y, 745], [46, y, 692], [48, y, 645], [66, y, 604]]
    one = tube(path, 42, True) + tube([[56, y, 738], [52, y, 718]], 50)
    rail = tube([[0, 490, 700], [0, 1110, 700]], 14)
    clips = tube([[-30, y, 700], [30, y, 700]], 9).row(6, y=110)
    return one.row(6, y=110).both_sides() + rail + clips


def headers() -> Solid:
    a = []
    for k, y in enumerate(ROWS):
        path = [
            [238, y, 565],
            [300, y + 4, 540],
            [338, y + 30, 480],
            [330, min(y + 130, 1180), 410 - 6 * k],
            [316, 1240, 400],
        ]
        a.append(tube(path, 42, True))
    a.append(
        tube(
            [
                [316, 1225, 400],
                [330, 1360, 480],
                [320, 1520, 510],
                [300, 1700, 570],
                [250, 1905, 640],
            ],
            88,
            True,
        )
    )
    return Solid.union(a).both_sides()


def gearbox() -> Solid:
    bell = extrude(circle(400), 130, Frame((0, 1141, 380), (0, 1, 0), (1, 0, 0)), taper=0.84)
    case = extrude(rect(300, 300, (0, 390), 40), -430, xz(1262))
    rib = extrude(rect(324, 324, (0, 390), 46) - rect(280, 280, (0, 390), 30), -10, xz(1290))
    motor = extrude(circle(250, (1360, 390)), 430, yz(-215))
    shaft = tube([[-385, 1360, 372], [385, 1360, 372]], 60)
    return Solid.union([bell, case, rib.row(8, y=52), motor, shaft])


def silencer() -> Solid:
    can = rect(640, 168, (0, 640), 70)
    band = extrude(rect(650, 178, (0, 640), 74) - rect(636, 164, (0, 640), 68), -22, xz(1940))
    return extrude(can, -262, xz(1890)) + band.row(2, y=140)


def add(s: Scene, f: Form) -> None:
    s.add("engine_block", block(), m.CAST)
    s.add("cylinder_heads", heads(), m.CAST)
    s.add("cam_covers", cam_covers(), m.CRACKLE)
    coils = [on_banks(rect(38, 30, (-275 + 110 * i, 0), 6), 26, 361) for i in range(6)]
    s.add("ignition_coils", Solid.union(coils), m.PLASTIC)
    s.add("intake_plenums", plenum(), m.CARBON)
    s.add("intake_runners", runners(), m.MACHINED)
    bars = [
        tube([[-548 * k, 420, 806], [0, 720, 905], [548 * k, 1130, 806]], 34, True) for k in (1, -1)
    ]
    brace = Solid.union([*bars, extrude(circle(96, (0, 731)), 42, xy(884))])
    s.add("engine_brace", brace, m.CARBON)
    s.add("exhaust_headers", headers(), m.INCONEL)
    s.add("silencer", silencer(), m.TITANIUM)
    s.add("gearbox", gearbox(), m.CAST)
    pack = extrude(rect(1040, 66, (0, 404), 12), 420, xy(147))
    ribs = extrude(rect(8, 56, (-480, 404)), 8, xy(567)).row(13, x=80)
    s.add("battery", pack + ribs, m.ORANGE)
    s.add("battery_shield", extrude(rect(1080, 440, (0, 366), 14), -2, xz(442)), m.STEEL)
    y, v = grid(np.linspace(366, 1740, 40), np.linspace(0, 1, 8))
    low, high = np.where(y < 950, 170, 138), f.plan(548, y)[..., 2] - 60
    wall = np.stack([0 * y + 548, y, lerp(low, high, v)], -1)
    s.add_pair("bay_wall", Solid.from_grids(sheet(wall, 5, (-1, 0, 0))), m.DARK)


__all__ = ["add", "revolve"]
