"""Puts the whole car together."""

import numpy as np

from panelloft import Frame, Joint, Scene

from . import body, cabin, chassis, engine, rear, trim
from .form import Form
from .shape import Shape

WHEEL = (cabin.DRIVER, -470.0, 705.0)  # steering wheel hub
# Parts that keep their shape when the car is reshaped, with the point they follow.
RIGID = {
    "steering_wheel": WHEEL,
    "wheel_center": WHEEL,
    "wheel_buttons": WHEEL,
    "wheel_badge": WHEEL,
    "pedals": (cabin.DRIVER, -800.0, 262.0),
    "rear_view_mirror": (0.0, -400.0, 1100.0),
}
for name in ("driver_display", "driver_display_white", "driver_display_red"):
    RIGID[name] = (cabin.DRIVER, -604.0, 776.0)
for name in ("center_display", "center_display_white", "center_display_red"):
    RIGID[name] = (0.0, -668.0, 640.0)
for name in ("engine_block", "cylinder_heads", "cam_covers", "ignition_coils"):
    RIGID[name] = (0.0, 800.0, 330.0)
for name in ("intake_plenums", "intake_runners", "gearbox"):
    RIGID[name] = (0.0, 800.0, 330.0)
for name in ("seat", "seat_inserts", "seat_shell", "belts", "belt_buckle"):
    RIGID[f"{name}_left"] = (350.0, -200.0, 500.0)
    RIGID[f"{name}_right"] = (-350.0, -200.0, 500.0)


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
    s, f = Scene("Solenne V12", joints()), Form()
    systems = {
        "body": lambda: body.add(s, f),
        "trim": lambda: trim.add(s, f),
        "rear": lambda: rear.add(s, f),
        "chassis": lambda: chassis.add(s),
        "engine": lambda: engine.add(s, f),
        "cabin": lambda: cabin.add(s, f),
    }
    for system, add in systems.items():
        add()
        for name in s.parts:
            s.notes.setdefault(name, {"system": system})
    s.anchors.update({k: v for k, v in RIGID.items() if k in s.parts})
    for side, k in (("left", 1), ("right", -1)):
        for axle, a in chassis.AXLES.items():
            tag = f"{axle}_{side}"
            for name in ("wheel", "tire", "center_nut", "brake_disc", "caliper", "caliper_name"):
                s.anchors[f"{name}_{tag}"] = (float(k * a["x"]), *a["axle"])
            for name in ("spring", "damper"):
                y, z = a["axle"]
                s.anchors[f"{name}_{tag}"] = (float(k * (a["x"] - 285)), y - 60, z)
    return s if shape is None or shape == Shape() else s.warped(shape)
