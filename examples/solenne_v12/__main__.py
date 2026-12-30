"""Build the car: python -m solenne_v12 [output.glb]"""

import sys
import time

from .car import build

out = sys.argv[1] if len(sys.argv) > 1 else "solenne_v12.glb"
start = time.perf_counter()
scene = build()
path = scene.write_glb(out)
print(
    f"{len(scene.parts)} parts, {scene.triangles:,} triangles, "
    f"{path.stat().st_size / 1e6:.1f} MB, {time.perf_counter() - start:.1f} s -> {path}"
)
