"""The master surfaces of the car. Every body panel is a window onto one of these.

Axes: x to the car's left, y to the rear, z up, all in millimetres. The ground is z = 0.
"""

from dataclasses import dataclass

import numpy as np

from panelloft import lerp, spline3, table

STATIONS = [-2370, -2100, -1800, -1400, -1000, -600, 0, 500, 1000, 1360, 1800, 2200, 2330]
# Section control points at each station: 0 centre line, 1 deck edge, 2 shoulder,
# 3 character line, 4 waist, 5 sill. "bow" sweeps a section back toward the side.
SECTIONS = {
    "z0": [452, 548, 622, 702, 778, 840, 890, 905, 890, 878, 862, 848, 842],
    "x1": [330, 430, 530, 625, 694, 738, 742, 704, 610, 545, 500, 480, 472],
    "z1": [462, 566, 650, 742, 802, 836, 862, 892, 908, 908, 896, 874, 862],
    "x2": [640, 765, 838, 856, 822, 800, 808, 838, 872, 880, 858, 806, 780],
    "z2": [470, 602, 716, 794, 782, 770, 792, 848, 926, 952, 932, 892, 872],
    "x3": [800, 905, 975, 1000, 972, 950, 956, 988, 1012, 1018, 1000, 944, 915],
    "z3": [430, 508, 572, 630, 640, 644, 662, 700, 744, 762, 764, 756, 748],
    "x4": [792, 902, 968, 988, 934, 884, 876, 906, 982, 1000, 978, 908, 880],
    "z4": [320, 350, 380, 400, 396, 390, 390, 400, 430, 452, 482, 512, 522],
    "x5": [790, 896, 950, 962, 952, 944, 944, 954, 974, 980, 950, 884, 856],
    "z5": [205, 168, 150, 142, 138, 136, 136, 138, 150, 180, 240, 310, 335],
    "bow": [290, 230, 135, 60, 20, 0, 0, 0, 0, 0, 30, 60, 70],
}
CABIN = [-1110, -900, -700, -330, -100, 100, 350, 700, 1100, 1500, 1760]
FRONT_AXLE = (-1400.0, 343.0)
REAR_AXLE = (1360.0, 370.0)


@dataclass(frozen=True)
class Shape:
    """Dials for the whole body. The defaults are the car as designed."""

    width: float = 1.0
    roof: float = 1.0
    shoulder: float = 0.0


class Form:
    def __init__(self, shape: Shape | None = None):
        self.shape = s = shape or Shape()
        a = {k: np.array(v, float) for k, v in SECTIONS.items()}
        for k in a:
            if k[0] == "x":
                a[k] *= s.width
        a["z2"] += s.shoulder
        self.at = {k: table(STATIONS, v) for k, v in a.items()}
        height = np.array([0, 96, 172, 262, 274, 270, 252, 190, 112, 40, 0]) * s.roof
        self.height = table(CABIN, height)
        self.wrap = table(CABIN, [350, 330, 290, 170, 90, 45, 0, 0, 0, 0, 0], monotone=True)
        self.rail = table(
            CABIN, [0.84, 0.83, 0.81, 0.79, 0.78, 0.77, 0.74, 0.68, 0.62, 0.58, 0.56], monotone=True
        )

    def lower(self, y, t):
        """Lower body. t runs 0 centre .. 5 sill; a negative t is the other side."""
        y, t = np.broadcast_arrays(np.asarray(y, float), np.asarray(t, float))
        s = {k: f(y) for k, f in self.at.items()}
        u = abs(t)
        p = [np.stack([s[f"x{i}"], s[f"z{i}"]], -1) for i in range(1, 6)]
        deck = np.stack([s["x1"] * u, lerp(s["z0"], s["z1"], u**2)], -1)
        crest = spline3(p[0], p[1], p[2], u - 1)
        side = spline3(p[2], p[3], p[4], u - 3)
        u = u[..., None]
        xz = np.where(u <= 1, deck, np.where(u <= 3, crest, side))
        x, z = xz[..., 0], xz[..., 1]
        return np.stack([np.where(t < 0, -x, x), y + s["bow"] * (x / 1000) ** 2, z], -1)

    def deck_height(self, x, y):
        """Height of the lower body between its deck edges, under the plan point (x, y)."""
        y0 = y - self.at["bow"](y) * (x / 1000) ** 2
        z0, z1 = self.at["z0"](y0), self.at["z1"](y0)
        return lerp(z0, z1, (x / self.at["x1"](y0)) ** 2)

    def canopy(self, y, t):
        """Cabin and engine cover. t runs 0 left belt .. 1 centre .. 2 right belt."""
        y, t = np.broadcast_arrays(np.asarray(y, float), np.asarray(t, float))
        side = np.where(t > 1, -1, 1)
        t = np.where(t > 1, 2 - t, t)
        a, r, w = 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, self.wrap(y)
        across = (1 - t) ** 3 + a * self.rail(y) + r * 0.42
        up = a * 0.837 + r + t**3
        x = self.at["x1"](y + w) * across
        ya = y + w * across**2
        return np.stack([side * x, ya, self.deck_height(x, ya) + self.height(y) * up], -1)

    def plan(self, x, y):
        """Lower body point straight below the plan position (x, y)."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        y0 = y - self.at["bow"](y) * (x / 1000) ** 2
        lo, hi = np.zeros_like(y0), np.full_like(y0, 2.98)
        for i in range(40):
            mid = (lo + hi) / 2
            inside = self.lower(y0, mid)[..., 0] < abs(x)
            lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
        return np.stack([x, y, self.lower(y0, lo)[..., 2]], -1)

    def flank(self, y, z):
        """Lower body point seen square on from the side at (y, z)."""
        y, z = np.broadcast_arrays(np.asarray(y, float), np.asarray(z, float))
        y0, t = np.array(y), np.linspace(1, 5, 161)
        for i in range(4):
            q = self.lower(y0[..., None], t)
            below = q[..., 2] <= z[..., None]
            k = np.clip(np.where(below.any(-1), below.argmax(-1), 160), 1, 160)[..., None, None]
            a, b = (np.take_along_axis(q, k - j, -2)[..., 0, :] for j in (1, 0))
            u = np.clip((a[..., 2] - z) / np.maximum(a[..., 2] - b[..., 2], 1e-9), 0, 1)
            p = lerp(a, b, u[..., None])
            y0 += y - p[..., 1]
        return np.stack([p[..., 0], y, z], -1)

    def face(self, x, z):
        """Front face, below the leading edge of the nose."""
        zs = [150, 185, 230, 300, 370, 410, 440]
        push = np.interp(z, zs, [-34, -12, 8, 12, -10, -24, 0])
        y = -2370 + 290 * (x / 1000) ** 2 + push * (1 - (abs(x) / 800) ** 4)
        return np.stack(np.broadcast_arrays(np.asarray(x, float), y, np.asarray(z, float)), -1)

    def lip(self, x):
        """Height of the underside of the leading edge."""
        t = np.interp(abs(x), np.array([0, 330, 640, 800]) * self.shape.width, [0, 1, 2, 3])
        return self.lower(-2370, t)[..., 2] - 7

    def tail(self, x, step=0.0):
        """y of the tail's edge at x."""
        return 2326 + 70 * (np.asarray(x, float) / 1000) ** 2 + step

    def tail_top(self, x):
        a = self.lower(2326, np.linspace(0, 3, 80))
        return np.interp(abs(np.asarray(x, float)), a[:, 0], a[:, 2])
