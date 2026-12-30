"""Smooth body panels and full 3D assemblies from plain Python."""

from .curves import lerp, runs, spline3, table
from .scene import Joint, Material, Scene
from .sketch import circle, honeycomb, polygon, rect, ring, rounded, slot, text
from .solid import Frame, Solid, box, extrude, helix, loft, revolve, tube, xy, xz, yz
from .surface import normals, panel, sheet, slab

__version__ = "0.2.0"
__all__ = [
    "Frame",
    "Joint",
    "Material",
    "Scene",
    "Solid",
    "box",
    "circle",
    "extrude",
    "helix",
    "honeycomb",
    "lerp",
    "loft",
    "normals",
    "panel",
    "polygon",
    "rect",
    "revolve",
    "ring",
    "rounded",
    "runs",
    "sheet",
    "slab",
    "slot",
    "spline3",
    "table",
    "text",
    "tube",
    "xy",
    "xz",
    "yz",
]
