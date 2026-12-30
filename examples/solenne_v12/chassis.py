"""Wheels, tires, brakes and suspension.

A wheel is drawn with its axle on z and its outer face at z = 0, then put in place by its joint.
"""

import numpy as np
from scipy.interpolate import CubicSpline

from panelloft import (
    Frame,
    Scene,
    Solid,
    circle,
    extrude,
    helix,
    lerp,
    loft,
    polygon,
    rect,
    revolve,
    ring,
    text,
    tube,
    xy,
    yz,
)

from . import materials as m
from .form import FRONT_AXLE, REAR_AXLE

AXLES = {
    "front": {"axle": FRONT_AXLE, "x": 975, "tire": 686, "width": 262, "rim": 508, "arm": 440},
    "rear": {"axle": REAR_AXLE, "x": 990, "tire": 740, "width": 342, "rim": 533, "arm": 420},
}


def tire(d, w, rim) -> Solid:
    R, r = d / 2, rim / 2
    h, r0 = R - r, r - 6
    a = np.array(
        [
            [r0, -24],
            [r + 4, -13],
            [r + h * 0.22, -4],
            [r + h * 0.45, 0],
            [r + h * 0.72, -3],
            [R - 14, -10],
            [R - 5, -19],
            [R, -34],
        ]
    )
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]
    wall = CubicSpline(t, a)(np.linspace(0, t[-1], 22))
    half = polygon([*wall, *(wall[::-1] * [1, -1] - [0, w])])
    for k, g in ((0.27, 9), (0.44, 12), (0.62, 12), (0.78, 9)):
        half -= rect(14, g, (R, -w * k), 1.5)
    half += circle(4.4, (r + h * 0.27, -2.2), 12) + circle(3.2, (r + h * 0.60, -1.2), 12)
    body = revolve(half, segments=112)
    cuts = []
    for k, lean in ((0.155, 9), (0.355, -9), (0.53, 9), (0.70, -9), (0.845, -9)):
        sipe = rect(3.2, w * 0.108, turn=-lean)
        cuts.append(extrude(sipe, 20, Frame((R - 5, 0, -w * k), (1, 0, 0), (0, 1, 0))))
    return body - Solid.union(cuts).spun(44)


def wheel(w, rim) -> Solid:
    """Barrel, hub and twelve arms in six pairs."""
    r = rim / 2
    barrel = polygon(
        [
            [r + 7, -8],
            [r + 7, -16],
            [r - 2, -24],
            [r - 14, -52],
            [r - 20, -90],
            [r - 14, 30 - w],
            [r + 7, 18 - w],
            [r + 7, 10 - w],
            [r - 20, 22 - w],
            [r - 28, 44 - w],
            [r - 28, -80],
            [r - 21, -40],
            [r - 10, -13],
            [r - 1, -7],
        ],
        1.2,
    )
    hub = polygon([[0, -150], [82, -150], [78, -96], [58, -62], [46, -52], [0, -52]], 1.5)
    arms = []
    for side in (1, -1):
        rings = []
        for u in np.linspace(0, 1, 24):
            a = np.radians(side * lerp(7.4, 11.2, u**0.8))
            along, over = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
            half, deep = lerp(12.5, 10.5, u) + 4 * u**6, lerp(40, 24, u)
            c = along * lerp(50, r - 8, u) + [0, 0, -60 + 46 * u**1.8]
            cut = [
                (-half, -5),
                (-half + 6, 0),
                (half - 6, 0),
                (half, -5),
                (half * 0.7, -deep),
                (-half * 0.7, -deep),
            ]
            rings.append([c + over * x + [0, 0, z] for x, z in cut])
        arms.append(loft(rings))
    return revolve(barrel, segments=144) + revolve(hub) + Solid.union(arms).spun(6)


def brake_disc(rim) -> Solid:
    """Two drilled friction rings with cooling vanes between them, on a hat."""
    r = rim / 2 - 52
    face = ring(2 * r, 2 * r - 164)
    for i in range(22):
        for inset, turn in ((14, 0), (32, 0.09), (52, 0.2), (68, 0.02)):
            a = turn + 2 * np.pi * i / 22
            face -= circle(7, ((r - inset) * np.cos(a), (r - inset) * np.sin(a)), 14)
    vane = extrude(rect(74, 5, (r - 42, 0)), -16, xy(-125))
    vanes = vane.turned(z=8.31).spun(22) + vane.turned(z=14.04).spun(22)
    hat = revolve(polygon([[84, -152], [r - 75, -145], [r - 75, -120], [96, -122], [84, -140]]))
    return Solid.union([extrude(face, -11, xy(-116)), extrude(face, -11, xy(-139)), vanes, hat])


def caliper(rim, sweep) -> tuple[Solid, Solid]:
    """Six-piston body around the disc's edge, centred on the x axis."""
    r = rim / 2 - 52
    cut = polygon(
        [
            [r - 66, -90],
            [r + 6, -84],
            [r + 20, -96],
            [r + 20, -168],
            [r + 6, -182],
            [r - 66, -176],
            [r - 66, -156],
            [r + 5, -156],
            [r + 5, -110],
            [r - 66, -110],
        ],
        3,
    )
    body = revolve(cut, sweep, 180).turned(z=-sweep / 2)
    pistons = []
    for a in (-0.32, 0, 0.32):
        at = np.radians(a * sweep)
        c = ((r - 34) * np.cos(at), (r - 34) * np.sin(at))
        pistons.append(extrude(circle(38, c, 32), 9, xy(-91)))
    # The name runs around the caliper's outer face.
    word = text("SOLENNE", 10.5, m.FONT, gap=0.2).rotate(-90)
    name = extrude(word, 5, Frame((r - 4, 0, -86), (0, 0, 1), (1, 0, 0)))
    return body + Solid.union(pistons), name


def nut() -> Solid:
    cone = polygon(
        [[0, -56], [46, -56], [42, -44], [34, -26], [30, -23], [24, -23], [22, -32], [0, -32]], 0.8
    )
    return revolve(cone) - extrude(circle(12, (43, 0)), 40, xy(-48)).spun(6)


def suspension(s: Scene, name: str, axle, x, arm) -> None:
    y, z = axle
    k = x - 190
    up = polygon(
        [
            [y - 34, z - 150],
            [y + 34, z - 150],
            [y + 92, z],
            [y + 30, z + 165],
            [y - 30, z + 165],
            [y - 92, z],
        ],
        12,
    ) - circle(62, axle)
    a = [
        extrude(up, -46, yz(k)),
        extrude(ring(130, 40, axle), 60, yz(k - 70)),
        tube([[k + 20, y, z], [arm - 60, y, z]], 38),
    ]
    for side in (-1, 1):
        a.append(tube([[k - 24, y, z - 140], [arm, y + 190 * side, z - 128]], 30))
        a.append(tube([[k - 24, y, z + 150], [arm + 40, y + 150 * side, z + 120]], 24))
    s.add_pair(f"suspension_{name}", Solid.union(a), m.CAST)
    foot, lean = np.array([k - 95, y - 60, z - 105]), np.array([-0.42, 0, 0.9075])
    coil = tube(helix(74, 26, 8), 11, sides=14).placed(Frame(tuple(foot), tuple(lean), (0, 1, 0)))
    s.add_pair(f"spring_{name}", coil, m.GOLD)
    strut = tube([foot - 24 * lean, foot + 90 * lean], 48)
    s.add_pair(f"damper_{name}", strut + tube([foot + 85 * lean, foot + 245 * lean], 20), m.STEEL)


def hub(axle, x) -> Frame:
    """Where a wheel sits: z out of the car, x to the rear."""
    return Frame((x, *axle), (1 if x > 0 else -1, 0, 0), (0, 1, 0))


def add(s: Scene) -> None:
    for name, d in AXLES.items():
        shapes = [
            ("wheel", wheel(d["width"], d["rim"]), m.DARK_METAL),
            ("tire", tire(d["tire"], d["width"], d["rim"]), m.RUBBER),
            ("center_nut", nut(), m.RED_METAL),
            ("brake_disc", brake_disc(d["rim"]), m.CERAMIC),
        ]
        # Calipers sit behind the front axle and ahead of the rear one.
        turn = 0 if name == "front" else 180
        grip = [q.turned(z=turn) for q in caliper(d["rim"], 68 if name == "front" else 54)]
        for side, sign in (("left", 1), ("right", -1)):
            seat = hub(d["axle"], sign * d["x"])
            for part, solid, material in shapes:
                s.add(f"{part}_{name}_{side}", solid.placed(seat), material, f"wheel_{name}_{side}")
            s.add(f"caliper_{name}_{side}", grip[0].placed(seat), m.GOLD)
            s.add(f"caliper_name_{name}_{side}", grip[1].placed(seat), m.PLASTIC)
        suspension(s, name, d["axle"], d["x"], d["arm"])
