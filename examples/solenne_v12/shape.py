"""Dials that reshape the whole car by bending the space around it.

Every part follows the same smooth formula, so gaps and seams stay closed. The web demo
runs a copy of it (web/src/warp.ts), and both are tested against the same numbers.
"""

from dataclasses import dataclass, fields

import numpy as np


def ease(a, b, v):
    """0 below a, 1 above b, smooth in between."""
    u = np.clip((v - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


@dataclass(frozen=True)
class Shape:
    """All in millimetres. Zero is the car as designed."""

    width: float = 0  # overall
    wheelbase: float = 0
    roof: float = 0
    shoulder: float = 0  # the hips over the rear wheels and the doors' upper edge
    nose: float = 0
    tail: float = 0

    def __post_init__(self):
        for f in fields(self):
            low, high = LIMITS[f.name]
            if not low <= getattr(self, f.name) <= high:
                raise ValueError(f"{f.name} must be between {low} and {high} mm")

    def __call__(self, p):
        x, y, z = np.asarray(p, float).T
        side = abs(x)
        up = self.roof * ease(880, 1130, z) * ease(-1150, -350, y) * (1 - ease(500, 1750, y))
        hips = ease(620, 800, z) * (1 - ease(960, 1160, z)) * ease(520, 820, side)
        up = up + self.shoulder * hips * ease(-900, 200, y) * (1 - ease(2000, 2450, y))
        up = up + self.nose * ease(180, 520, z) * (1 - ease(-2450, -1350, y))
        up = up + self.tail * ease(300, 620, z) * ease(1500, 2400, y)
        stretch = self.wheelbase * (ease(-750, 450, y) - 0.5)
        return np.column_stack([x * (1 + self.width / 2000), y + stretch, z + up])


LIMITS = {
    "width": (-80, 80),
    "wheelbase": (-100, 160),
    "roof": (-50, 60),
    "shoulder": (-25, 35),
    "nose": (-50, 50),
    "tail": (-50, 70),
}
