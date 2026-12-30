"""Build the car: python -m solenne_v12 car.glb kit.3mf car.step --roof -20 --tail 30"""

import argparse
import time
from dataclasses import fields
from pathlib import Path

from .car import build
from .shape import LIMITS, Shape


def main() -> None:
    p = argparse.ArgumentParser(prog="solenne_v12", description="Build the Solenne V12.")
    p.add_argument("files", nargs="*", default=["solenne_v12.glb"], help=".glb .stl .3mf .step")
    p.add_argument("--scale", type=float, default=1, help="for .stl and .3mf, such as 0.05")
    p.add_argument("--kit", action="store_true", help="write the solid model for 3D printing")
    for f in fields(Shape):
        low, high = LIMITS[f.name]
        p.add_argument(f"--{f.name}", type=float, default=0, metavar="MM", help=f"{low} to {high}")
    a = p.parse_args()
    start = time.perf_counter()
    shape = Shape(**{f.name: getattr(a, f.name) for f in fields(Shape)})
    if a.kit:
        from .kit import build_kit, plate

        scene = build_kit(shape)
        if not a.files[0].endswith(".glb"):
            scene = plate(scene)
    else:
        scene = build(shape)
    print(f"{len(scene.parts)} parts, {scene.triangles:,} triangles")
    for name in a.files:
        kind = Path(name).suffix.lower()
        if kind == ".glb":
            path = scene.write_glb(name)
        elif kind == ".stl":
            path = scene.write_stl(name, a.scale)
        elif kind == ".3mf":
            path = scene.write_3mf(name, a.scale)
        elif kind in (".step", ".stp"):
            if shape != Shape():
                p.error("STEP files are only for the car as designed, without the shape dials")
            from panelloft.cad import write_step

            path = write_step(scene, name)
        else:
            p.error(f"I cannot write {name}: use .glb, .stl, .3mf or .step")
        size = path.stat().st_size / 1e6
        print(f"{path}  {size:.1f} MB  {time.perf_counter() - start:.1f} s")


main()
