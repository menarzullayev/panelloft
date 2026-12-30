"""Carbon parts, lights, ducts and mirrors on the front and sides."""

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d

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
    sheet,
    slab,
    tube,
    xy,
    xz,
    yz,
)

from . import materials as m
from .body import LAMP, arch, cowl, grid
from .form import FRONT_AXLE, REAR_AXLE, Form

UP, OUT, FRONT = (0, 0, 1), (1, 0, 0), (0, -1, 0)


def skin(p, thick, toward) -> Solid:
    return Solid.from_grids(sheet(p, thick, toward))


def drop(p, depth) -> Solid:
    """Solid from a grid straight down by depth."""
    return Solid.from_grids(slab(p, p - [0, 0, depth]))


def splitter() -> Solid:
    x = np.linspace(-830, 830, 61)
    edge = np.column_stack([x, -2436 + 290 * (x / 1000) ** 2 + 30 * (abs(x) / 830) ** 6])
    plan = polygon([*edge, [842, -2090], [905, -1800], [-905, -1800], [-842, -2090]])
    fence = polygon([[-2215, 140], [-1990, 140], [-1990, 236], [-2080, 228]], 7)
    return extrude(plan, 16, xy(136)) + extrude(fence, 7, yz(818)).both_sides()


def grille() -> Solid:
    side = rect(440, 200) - honeycomb(434, 194, 15, 18)
    seat = Frame((560, -2226, 285), (0.309, -0.951, 0), (0.951, 0.309, 0))
    middle = rect(590, 90, (0, 232)) - honeycomb(584, 84, 15, 18, (0, 232))
    return extrude(side, 5, seat).both_sides() + extrude(middle, 5, xz(-2318))


def front_vanes(f: Form) -> Solid:
    a = []
    for z, inset in ((262, 0), (318, 20)):
        x, d = grid(np.linspace(352 + inset, 742, 24), np.linspace(8, 60, 5))
        p = f.face(x, z) + np.stack([0 * x, d, np.linspace(-6, 6, 24)[:, None] + 0 * d], -1)
        a.append(skin(p, 5, UP))
    return Solid.union(a).both_sides()


FRONT_EDGE = CubicSpline(
    [0, 0.42, 0.86, 1], [[470, -2118], [690, -2092], [902, -1900], [915, -1800]]
)
BACK_EDGE = CubicSpline([0, 0.42, 0.8, 1], [[500, -2068], [700, -2000], [850, -1868], [915, -1800]])


def across_lamp(s, k):
    """Plan point in the headlight: s along it, k from its front edge to its back edge."""
    return lerp(FRONT_EDGE(s), BACK_EDGE(s), np.asarray(k)[..., None])


def headlight(s: Scene, f: Form) -> None:
    x, y = grid(np.linspace(440, 945, 48), np.linspace(-2150, -1775, 40))
    top = f.plan(x, y)
    hole = polygon(LAMP, 8)
    lens = skin(top - [0, 0, 1.5], 3, UP) & extrude(hole.offset(-2), 900, xy(200))
    s.add_pair("lamp_lens", lens, m.LENS)
    floor = skin(top - [0, 0, 52], 4, UP) & extrude(hole.offset(4), 900, xy(200))
    wall = extrude(hole.offset(5) - hole.offset(1.5), 420, xy(420)) & drop(top - [0, 0, 7], 55)
    s.add_pair("lamp_housing", floor + wall, m.PLASTIC)
    blades = []
    for k, a, b in ((0.20, 0.05, 0.90), (0.48, 0.08, 0.80), (0.74, 0.12, 0.70)):
        u, v = grid(np.linspace(a, b, 40), np.linspace(k, k + 0.15, 5))
        q = across_lamp(u, v)
        blades.append(drop(f.plan(q[..., 0], q[..., 1]) - [0, 0, 16], 7))
    s.add_pair("lamp_blades", Solid.union(blades), m.WHITE_LIGHT)
    eyes = []
    for u in (0.3, 0.47, 0.62):
        x0, y0 = across_lamp(u, 0.55)
        eyes.append(extrude(circle(20, (x0, y0)), 12, xy(float(f.plan(x0, y0)[2]) - 46)))
    s.add_pair("lamp_projector", Solid.union(eyes), m.WHITE_LIGHT)


def hood_vanes(f: Form) -> Solid:
    a = []
    spans = ((-1830, 190, 430), (-1740, 174, 442), (-1650, 192, 458), (-1560, 240, 468))
    for y0, x0, x1 in spans:
        x, u = grid(np.linspace(x0, x1, 24), np.linspace(-34, 20, 9))
        a.append(skin(f.plan(x, y0 + u) + np.stack([0 * x, 0 * x, u / 2 - 17], -1), 4, UP))
    return Solid.union(a).both_sides()


def wiper(f: Form) -> Solid:
    arm = [
        f.canopy(-1085, 1) + [0, -20, 2],
        f.canopy(-1040, 0.86) + [0, 0, 16],
        f.canopy(-985, 0.62) + [0, 0, 14],
        f.canopy(-930, 0.42) + [0, 0, 12],
    ]
    t = np.linspace(1.35, 0.30, 9)
    blade = f.canopy(np.linspace(-1085, -1061, 9), t) + [0, 0, 7]
    return tube(arm, 9, True) + tube(blade, 7, True)


def arch_lip(f: Form, axle, r, start, stop, inner) -> Solid:
    """Return edge that closes the gap between the panel and the wheel well."""
    a = np.radians(np.linspace(start, stop, 90))
    d = np.column_stack([np.cos(a), np.sin(a)])

    def at(radius):
        q = np.array(axle) + radius * d
        return gaussian_filter1d(f.flank(q[:, 0], q[:, 1])[:, 0], 2.4, mode="nearest")

    edge, next_edge, flange = at(r), at(r + 8), at(r + 16)
    x_in = min(inner, flange.min() - 40, edge.min() - 40)
    rings = []
    for i in range(len(a)):
        corners = [
            (edge[i] + 3, r),
            (x_in, r),
            (x_in, r + 4),
            (lerp(edge[i], next_edge[i], 0.45) - 1, r + 4),
        ]
        rings.append([[x, *(np.array(axle) + k * d[i])] for x, k in corners])
    return loft(rings)


def liner(axle, r, x0, x1) -> Solid:
    window = rect(1000, 900, (axle[0], 588))
    disc = circle(2 * r, axle, 128) ^ window
    tunnel = extrude(disc - circle(2 * r - 10, axle, 128), x1 - x0, yz(x0))
    return tunnel + extrude(disc - circle(336, axle), 5, yz(x0))


def skirt(f: Form) -> Solid:
    y = np.linspace(-1010, 950, 40)
    swell = np.clip((y + 1010) / 1700, 0, 1)
    x = f.lower(y, 5)[:, 0] + 8 + 34 * np.sin(np.pi * swell).clip(0) ** 0.8
    x += 18 * np.clip((y - 620) / 160, 0, 1)
    fin = polygon([[560, 118], [940, 118], [945, 236], [880, 228]], 8)
    plan = polygon([[700, -1010], *np.column_stack([x, y]), [700, 950]])
    return extrude(plan, 15, xy(114)) + extrude(fin, 8, yz(972))


def side_duct(f: Form) -> Solid:
    """Wall, roof and floor that lead air from behind the door to the radiator."""
    u, v = grid(np.linspace(0, 1, 30), np.linspace(0, 1, 24))

    def wall(u, v):
        x = f.flank(330, lerp(160, 690, v))[..., 0] - 9 - 300 * u**1.25 * (0.75 + 0.25 * u)
        return np.stack([x, lerp(322, 905, u), lerp(150, 712 + 30 * u, v)], -1)

    a = [skin(wall(u, v), 5, OUT)]
    w = v[..., None]
    for edge, t, gap in ((1.0, 3.04, -4), (0.0, 4.9, 3)):
        near = wall(u, 0 * u + edge) + [-10, 0, gap]
        far = f.lower(lerp(330, 905, u), t) - [12 if edge else 8, 0, 0]
        far[..., 1] = near[..., 1]
        far[..., 2] = far[..., 2] - 16 if edge else 153
        a.append(skin(lerp(near, far, w), 5, (0, 0, -1) if edge else UP))
    return Solid.union(a)


def side_radiator() -> Solid:
    frame = rect(330, 540, (788, 428)) - rect(302, 512, (788, 428))
    fin = rect(306, 3, (788, 178))
    fins = extrude(fin, -24, xz(868)).row(42, z=500 / 41)
    return extrude(frame, -24, xz(868)) + fins


def intake_blade(f: Form) -> Solid:
    foil = np.array(
        [
            [1, 0],
            [0.6, 0.07],
            [0.2, 0.10],
            [0.05, 0.06],
            [0, 0],
            [0.05, -0.04],
            [0.2, -0.06],
            [0.6, -0.05],
        ]
    )
    rings = []
    for k in np.linspace(0, 1, 30):
        z = lerp(168, 690, k)
        y = 560 + 70 * k - 60 * np.sin(np.pi * k)
        x = f.flank(y, z)[0] - 6
        rings.append([[x - 24 * a + 99 * w, y - 47 + 105 * a, z] for a, w in foil])
    return loft(rings)


def mirror(s: Scene, f: Form) -> None:
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    c, n = np.cos(a), np.sin(a)
    size = CubicSpline(
        [958, 972, 1000, 1040, 1080, 1112, 1128], [0.30, 0.62, 0.88, 1, 0.95, 0.70, 0.34]
    )
    rings = []
    for x in np.linspace(958, 1128, 26):
        k = float(size(x))
        y = -655 + (x - 958) * 0.10 + 62 * k * np.sign(c) * abs(c) ** 0.8 - 18 * k * (c < 0)
        rings.append(np.column_stack([0 * a + x, y, 905 + (x - 958) * 0.06 + 46 * k * n]))
    pocket = extrude(rect(142, 66, (1044, 911), 26, 3), -60, xz(-608))
    s.add_pair("mirror", loft(rings) - pocket, m.PAINT, "door")
    glass = extrude(rect(139, 63, (1044, 911), 25, 3), 6, xz(-601))
    s.add_pair("mirror_glass", glass, m.MIRROR, "door")
    root, tip = f.flank(-640, 812) - [12, 0, 0], np.array([985, -652, 893])
    rings = []
    for w in np.linspace(0, 1, 20):
        mid = lerp(root, tip, w) - [0, 0, 14 * np.sin(np.pi * w)]
        rings.append(mid + np.column_stack([0 * a, 27 * (1 - 0.25 * w) * c, 8 * n]))
    s.add_pair("mirror_arm", loft(rings), m.CARBON, "door")


def add(s: Scene, f: Form) -> None:
    s.add("splitter", splitter(), m.CARBON)
    x, z = grid(np.linspace(-765, 765, 41), np.linspace(410, 165, 14))
    s.add("front_duct", skin(f.face(x, z) + [0, 115, 0], 6, FRONT), m.DARK)
    s.add("grille", grille(), m.BLACK_METAL)
    s.add("front_vanes", front_vanes(f), m.CARBON)
    headlight(s, f)
    x, z = grid(np.linspace(350, 772, 40), np.linspace(5.5, -0.5, 4))
    s.add_pair("running_light", skin(f.face(x, f.lip(x) + z) + [0, 9, 0], 6, FRONT), m.WHITE_LIGHT)
    y, t = grid(np.linspace(-2340, -1215, 30), np.linspace(-0.99, 0.99, 31))
    s.add("hood_tray", skin(f.lower(y, t) - [0, 0, 46], 4, UP), m.DARK)
    s.add("hood_vanes", hood_vanes(f), m.CARBON)
    x, d = grid(np.linspace(-700, 700, 51), np.linspace(-26, 95, 10))
    below = np.stack([0 * d, 0 * d, 9 + d * 0.06], -1)
    s.add("cowl", skin(f.plan(x, cowl(x) + d) - below, 4, UP), m.DARK)
    s.add("wiper", wiper(f), m.PLASTIC)
    s.add_pair("arch_front", arch_lip(f, FRONT_AXLE, 372, -22, 202, 868), m.CARBON)
    s.add_pair("arch_rear", arch_lip(f, REAR_AXLE, 398, -24, 204, 880), m.CARBON)
    s.add_pair("liner_front", liner(FRONT_AXLE, 380, 610, 880), m.DARK)
    s.add_pair("liner_rear", liner(REAR_AXLE, 406, 560, 890), m.DARK)
    y, t = grid(np.linspace(-1012, 948, 60), np.linspace(4.66, 5, 8))
    s.add_pair("rocker", Solid.from_grids(panel(f.lower(y, t), 5, toward=OUT)), m.CARBON)
    y, t = grid(np.linspace(-2364, -1792, 24), np.linspace(4.67, 5, 8))
    low = Solid.from_grids(panel(f.lower(y, t), 5, toward=OUT)) - arch(FRONT_AXLE, 376)
    s.add_pair("front_skirt", low, m.CARBON)
    s.add_pair("skirt", skirt(f), m.CARBON)
    s.add_pair("side_duct", side_duct(f), m.CARBON)
    s.add_pair("side_radiator", side_radiator(), m.BLACK_METAL)
    s.add_pair("intake_blade", intake_blade(f), m.CARBON)
    y, z = grid(np.linspace(120, 268, 20), np.linspace(600, 622, 5))
    s.add_pair("door_handle", skin(f.flank(y, z) + [1.5, 0, 0], 4, OUT), m.CARBON, "door")
    y, z = grid(np.linspace(-1015, -800, 12), np.linspace(270, 610, 14))
    vane = rect(130, 4, (-915, 330), 0, 14)
    gills = Solid.union(
        extrude(vane.translate((-22 + 11 * i, 50 * i)), 62, yz(860)) for i in range(5)
    )
    s.add_pair("gill_vanes", skin(f.flank(y, z) - [46, 0, 0], 4, OUT) + gills, m.DARK)
    mirror(s, f)
