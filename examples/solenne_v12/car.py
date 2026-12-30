"""Puts the whole car together."""

import numpy as np

from panelloft import Frame, Joint, Scene

from . import body, cabin, chassis, engine, rear, trim
from .form import Form, Shape


def joints() -> dict[str, Joint]:
    """The doors swing out and up, the wing rises, and the wheels turn."""
    d = {"wing": Joint("slide", Frame(), 0, 45)}
    axis = np.array([-0.60, 0.10, 0.79])
    across = np.cross([0, 0, 1], axis)
    for side, k in (("left", 1), ("right", -1)):
        flip = np.array([k, 1, 1])
        seat = Frame((k * 868, -694, 700), tuple(axis * flip), tuple(across * flip))
        d[f"door_{side}"] = Joint("turn", seat, *((-56, 0) if k > 0 else (0, 56)))
        for name, a in chassis.AXLES.items():
            d[f"wheel_{name}_{side}"] = Joint("turn", chassis.hub(a["axle"], k * a["x"]))
    return d


def build(shape: Shape | None = None) -> Scene:
    s, f = Scene("Solenne V12", joints()), Form(shape)
    body.add(s, f)
    trim.add(s, f)
    rear.add(s, f)
    chassis.add(s)
    engine.add(s, f)
    cabin.add(s, f)
    return s
