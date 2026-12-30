"""A solid version of the car for 3D printing as a scale model.

The panels are 5 mm thick, far too thin to print at 1:24, so the kit is drawn again as a
few chunky bodies from the same master surfaces.
"""

import numpy as np

from panelloft import (
    Scene,
    Solid,
    circle,
    extrude,
    lerp,
    loft,
    polygon,
    rect,
    slab,
    tube,
    xy,
    xz,
    yz,
)

from . import chassis, rear
from . import materials as m
from .body import HEADER, HOOD, LAMP, arch, door_line, grid, pillar
from .form import FRONT_AXLE, REAR_AXLE, Form
from .shape import Shape

SCALE = 1 / 24
PIN = 74  # axle hole in the wheels: 3.1 mm on the model, for a 3 mm rod
BORE = 82  # axle hole in the body, loose enough to turn: 3.4 mm
GROOVE = 13  # panel gaps: about half a millimetre on the model
SINK = 130  # how deep the colored windows go: 5 mm on the model


def lower(f: Form) -> Solid:
    """The lower body as one block, down to the floor."""
    t = np.r_[np.linspace(-5, -1, 60), np.linspace(-1, 1, 25)[1:-1], np.linspace(1, 5, 60)]
    rings = []
    for y in np.linspace(-2368, 2326, 160):
        r = f.lower(y, t)
        floor = r[[-1, 0]]
        floor[:, 2] = 120
        rings.append(np.vstack([r, floor]))
    return loft(rings)


def upper(f: Form, lift: float = 0) -> Solid:
    """Roof, glass and engine cover as one block, sunk into the lower body."""
    t = np.linspace(0, 2, 61)
    rings = []
    for y in np.linspace(-1098, 1748, 110):
        r = f.canopy(y, t) + [0, 0, lift]
        rings.append(np.vstack([r, r[[-1, 0]] - [0, 0, 170]]))
    return loft(rings)


def grooves(f: Form) -> Solid:
    """Panel gaps, cut along the surface."""
    t = np.linspace(1.02, 4.6, 50)
    a = [
        f.lower(-743 + 14 * door_line(t), t),
        f.lower(333 - 26 * door_line(t), t),
        f.lower(np.linspace(-743, 333, 40), 4.63),
        f.lower(np.linspace(HOOD, -900, 50), 1.0),
        f.lower(HOOD, np.linspace(0, 2.95, 50)),
    ]
    return Solid.union(tube(p, GROOVE, sides=8) for p in a).both_sides()


def windows(f: Form, room: float = 0) -> Solid:
    """Blocks that reach through the glass areas. `room` widens them, for a loose fit."""

    def block(y0, y1, low, high):
        y, v = grid(np.linspace(y0 - 1000 * room, y1 + 1000 * room, 40), np.linspace(0, 1, 24))
        p = f.canopy(y, lerp(low(y) - room, high(y) + room, v))
        return Solid.from_grids(slab(p + [0, 0, 60], p - [0, 0, SINK + 1000 * room]))

    top = lambda y: np.where(y < HEADER, np.minimum(pillar(y) - 0.07, 0.36), 0.36)  # noqa: E731
    front = block(-1080, HEADER, pillar, lambda y: 2 - pillar(y))
    side = block(-960, 330, lambda y: 0 * y + 0.06, top)
    back = block(372, 1170, lambda y: 0 * y + 0.43, lambda y: 0 * y + 1.57)
    return front + side.both_sides() + back


def lamps(f: Form) -> Solid:
    x, y = grid(np.linspace(440, 945, 40), np.linspace(-2150, -1775, 30))
    p = f.plan(x, y)
    pocket = Solid.from_grids(slab(p + [0, 0, 40], p - [0, 0, 36]))
    return (pocket & extrude(polygon(LAMP, 8), 900, xy(200))).both_sides()


def openings() -> Solid:
    """Front intakes, hood outlets, side intakes and the tail light band, as pockets."""
    side = polygon([[395, 352], [745, 372], [728, 205], [330, 205]], 20)
    middle = polygon([[-250, 262], [250, 262], [282, 200], [-282, 200]], 16)
    duct = polygon([[338, 200], [338, 640], [640, 690], [560, 200]], 30)
    a = [
        extrude(side, 160, xz(-2250)).both_sides(),
        extrude(middle, 160, xz(-2300)),
        extrude(duct, 300, yz(890)).both_sides(),
        extrude(rect(1640, 130, (0, 705), 30), -200, xz(2270)),
    ]
    return Solid.union(a)


def outlets(f: Form) -> Solid:
    hole = polygon([[150, -1930], [400, -1860], [455, -1560], [330, -1420], [205, -1640]], 30)
    x, y = grid(np.linspace(140, 465, 30), np.linspace(-1940, -1410, 30))
    p = f.plan(x, y)
    pocket = Solid.from_grids(slab(p + [0, 0, 60], p - [0, 0, 40]))
    return (pocket & extrude(hole, 900, xy(200))).both_sides()


def under() -> tuple[Solid, Solid]:
    """What to cut away under the tail, and the diffuser fins and splitter to add."""
    y = np.linspace(1700, 2500, 30)
    ramp = polygon([[1700, 0], *np.column_stack([y, rear.floor_height(y)]), [2500, 0]])
    fins = []
    for x in (90, 270, 450, 630):
        top = np.column_stack([y[:26], rear.floor_height(y[:26]) + 30])
        low = [[y[25], 180], [2150, 130], [1700, 120]]
        fins.append(extrude(polygon([*top, *low]), 24, yz(x - 12)))
    x = np.linspace(-830, 830, 61)
    edge = np.column_stack([x, -2425 + 290 * (x / 1000) ** 2])
    lip = extrude(polygon([*edge, [842, -1900], [-842, -1900]]), 36, xy(120))
    return extrude(ramp, 2400, yz(-1200)), Solid.union(fins).both_sides() + lip


def wing() -> Solid:
    """The wing at double thickness, on posts wide enough to print."""
    rings = []
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    for x in np.linspace(-780, 780, 41):
        k = abs(x) / 780
        chord = 250 - 70 * k**2.5
        u, thick = (1 + np.cos(a)) / 2, 17 * np.sin(a) * (1 - 0.45 * np.cos(a))
        y = 2095 + 95 * k**2 + chord * u
        rings.append(np.column_stack([0 * a + x, y, 945 - 26 * k**3 + 0.16 * chord * u + thick]))
    return loft(rings) + posts()


def posts(room: float = 0) -> Solid:
    leg = polygon([[2130, 960], [2235, 966], [2225, 790], [2150, 790]]).offset(room)
    return extrude(leg, 40 + 2 * room, yz(354 - room)).both_sides()


def wheel(d) -> Solid:
    """Tire and rim in one piece, solid behind the spokes, with a hole for the axle."""
    w, rim = d["width"], d["rim"]
    body = chassis.tire(d["tire"], w, rim) + chassis.wheel(w, rim)
    body += extrude(circle(rim), w - 100, xy(-w))
    return body - extrude(circle(PIN), w - 70, xy(-w - 5))


def build_kit(shape: Shape | None = None) -> Scene:
    f = Form()
    wells = arch(FRONT_AXLE, 376) + arch(REAR_AXLE, 402)
    wells = (wells & extrude(rect(4000, 1500, (0, 500)), 700, yz(618))).both_sides()
    pins = [extrude(circle(BORE, a), 2000, yz(-1000)) for a in (FRONT_AXLE, REAR_AXLE)]
    block, glass = lower(f) + upper(f), windows(f)
    away, extra = under()
    cuts = [wells, *pins, grooves(f), lamps(f), openings(), outlets(f), posts(5)]
    body = (block - away) + extra - Solid.union(cuts)
    s = Scene("Solenne V12 scale model kit")
    s.add("body", body - windows(f, 0.004), m.PAINT)
    s.add("windows", block & glass, m.PLASTIC)
    s.add("wing", wing(), m.CARBON)
    for name, d in chassis.AXLES.items():
        for side, k in (("left", 1), ("right", -1)):
            part = f"wheel_{name}_{side}"
            s.add(part, wheel(d).placed(chassis.hub(d["axle"], k * d["x"])), m.RUBBER)
            s.anchors[part] = (float(k * d["x"]), *d["axle"])
    return s if shape is None or shape == Shape() else s.warped(shape)


def plate(kit: Scene) -> Scene:
    """The kit laid out on a print bed, every loose piece as an object of its own."""
    s = Scene("Solenne V12 print plate")

    def put(name, solid, material, x, y, turn=(0, 0, 0)):
        solid = solid.turned(*turn)
        lo, hi = solid.bounds
        s.add(name, solid.moved(x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, -lo[2]), material)

    put("body", kit.parts["body"][0], m.PAINT, 0, 0)
    solid, material, _ = kit.parts["windows"]
    pieces = sorted((Solid(q) for q in solid.body.decompose()), key=lambda q: q.bounds[0, 1])
    names = ("windshield", "side_window_a", "side_window_b", "rear_window")
    spots = ((1950, -1750), (1500, -500), (2350, -500), (1950, 750))
    for name, piece, (x, y) in zip(names, pieces, spots, strict=True):
        put(name, piece, material, x, y)
    put("wing", kit.parts["wing"][0], m.CARBON, 1950, 1800, (180, 0, 0))
    for i, name in enumerate(q for q in kit.parts if q.startswith("wheel_")):
        solid, material, _ = kit.parts[name]
        flat = (0, 90 if name.endswith("left") else -90, 0)
        put(name, solid, material, -1600, -1700 + 1100 * i, tuple(-v for v in flat))
    return s
