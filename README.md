# panelloft

[O‘zbekcha](README.uz.md)

Smooth body panels and full 3D assemblies from plain Python.

**[Live demo](https://menarzullayev.github.io/panelloft/)**

![Solenne V12, front view](docs/images/front.jpg)

The car above is **Solenne V12**, an original design. Its 179 parts come from about 1,600 lines of
Python in [`examples/solenne_v12`](examples/solenne_v12): no modelling program, no downloaded
meshes, no textures. A full build takes about 10 seconds on two CPU cores.

## Try it

```bash
git clone https://github.com/menarzullayev/panelloft && cd panelloft
uv sync
cd examples && uv run python -m solenne_v12 solenne_v12.glb
```

Open the `.glb` in Blender or any glTF viewer, or run the configurator:

```bash
cd web && npm install && npm run model && npm run dev
```

It has paint colors, camera views, opening doors, a rising wing and lights, in English and Uzbek.

## Make a panel

```python
import numpy as np
from panelloft import Material, Scene, Solid, circle, extrude, panel, xy

# 1. A grid of points on the visible surface
x, y = np.meshgrid(np.linspace(-200, 200, 40), np.linspace(-120, 120, 24), indexing="ij")
z = 40 - (x / 40) ** 2 - (y / 30) ** 2

# 2. Give it thickness and rolled edges, then sew it shut
skin = Solid.from_grids(panel(np.stack([x, y, z], -1), thick=4, radius=2, toward=(0, 0, 1)))

# 3. Cut it, colour it, save it
scene = Scene("panel")
scene.add("skin", skin - extrude(circle(60), 200, xy(-50)), Material("red", "#7d0a14", coat=1))
scene.write_glb("panel.glb")
```

## How it works

| Step | Where | What happens |
|---|---|---|
| Design tables | [`form.py`](examples/solenne_v12/form.py) | A few numbers at 13 stations along the car, joined by splines |
| Master surfaces | `Form.lower`, `Form.canopy` | Functions that give a point for any station and section position |
| Panels | [`surface.py`](src/panelloft/surface.py) | A window onto a master surface gets thickness and rolled edges |
| Solids | [`solid.py`](src/panelloft/solid.py) | Grids are welded and turned the same way out, so the mesh is watertight |
| Cuts and joins | [manifold3d](https://github.com/elalish/manifold) | Wheel arches, slots, honeycomb, engine parts |
| Output | [`scene.py`](src/panelloft/scene.py) | Creased normals, materials and joints in one binary glTF file |

Neighbouring panels read the same surface, so highlights run across the gaps between them.

## Tests

`uv run pytest` checks exact volumes of simple shapes, and on the car: that every part is closed,
left matches right, the tires touch the ground, and nine pairs of neighbours stay clear of each other.

## Limits

- Output is a triangle mesh. STEP export through build123d is planned for v0.2.
- Solenne V12 is a visual model. Nothing about it has been engineered or tested as a vehicle.

## Roadmap

| Version | Adds |
|---|---|
| **0.1** | Mesh kernel, the car, the configurator |
| 0.2 | CAD kernel with STEP export, live shape sliders in the browser |
| 0.3 | Step-by-step tutorials and a second example |
| 1.0 | Stable API, release on PyPI |

## Credits and licenses

Designed and directed by [menarzullayev](https://github.com/menarzullayev). The code was written
with Claude, Anthropic's AI model.

Code is MIT, the car and images are CC BY 4.0, and the Blender script is GPL. See
[LICENSES.md](LICENSES.md).
