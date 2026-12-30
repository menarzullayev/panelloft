# panelloft

[O‘zbekcha](README.uz.md)

Smooth body panels and full 3D assemblies from plain Python.

**[Live demo](https://menarzullayev.github.io/panelloft/)**

![Solenne V12, front view](docs/images/front.jpg)

The car above is **Solenne V12**, an original design. Its 184 parts come from about 1,900 lines of
Python in [`examples/solenne_v12`](examples/solenne_v12): no modelling program, no downloaded
meshes, no textures. A full build takes about 10 seconds on two CPU cores.

![The demo with the car cut in half](docs/images/section.jpg)

## Try it

```bash
git clone https://github.com/menarzullayev/panelloft && cd panelloft
uv sync
cd examples && uv run python -m solenne_v12 solenne_v12.glb
```

The ending of the file name picks the format, and the dials reshape the whole car:

```bash
uv run python -m solenne_v12 low.glb low.3mf --roof -30 --wheelbase 80 --tail 40
uv run --extra cad python -m solenne_v12 solenne_v12.step
uv run python -m solenne_v12 --kit --scale 0.0416667 kit.3mf
```

Ready-made files are on the [releases page](https://github.com/menarzullayev/panelloft/releases/latest).

## The demo

| Tool | What it does |
|---|---|
| Paint and view | Six paints or any color, four finishes, seven views, doors, wing, lights |
| Shape | Six sliders bend the whole car at once, and show the command that builds it |
| Compare paints | All six cars side by side, turning together |
| Parts | Search, hide and measure 184 parts, or take the car apart |
| Section | Cuts the car open along any of three planes |
| Measure | Distance between two points, and overall size |
| Drive | Pedals, gears, spinning wheels and a V12 sound made in the browser |
| Airflow | Streamlines around the car, with estimated downforce and drag |
| Edit | Move, turn, resize or recolor any part, with undo |
| Build a model | Seven steps and a shopping list for a 1:24 printed model |
| Download | STEP, GLB, STL and 3MF, or the car exactly as you changed it |

To run it yourself: `cd web && npm install && npm run model && npm run dev`.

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
| Shape dials | [`shape.py`](examples/solenne_v12/shape.py) | One smooth formula bends the space around the car. The page runs a copy of it |
| Output | [`scene.py`](src/panelloft/scene.py) | glTF with materials and joints, STL, and 3MF with names and colors |
| Exact CAD | [`cad.py`](src/panelloft/cad.py) | Repeats each part's recipe with [build123d](https://github.com/gumyr/build123d): grids become B-spline surfaces, arcs become true arcs |
| Airflow | [`flow.py`](tools/flow.py) | Solves the flow of an ideal fluid on a grid of 800,000 cells |

Neighbouring panels read the same surface, so highlights run across the gaps between them.

The CAD step needs no second version of the car. Every `Solid` remembers how it was made, so
`panelloft.cad.exact(solid)` can build the same shape again with true surfaces.

## Tests

`uv run pytest` checks exact volumes of simple shapes, and on the car: that every part is closed,
left matches right, the tires touch the ground, and neighbours stay clear of each other, also with
every dial at its end. It compares the two kernels on eleven parts, and checks that the printing
kit fits a 220 mm bed. `npm test` in `web` checks that the page and Python bend the car the same way.

## Limits

- Solenne V12 is a visual model. Nothing about it has been engineered or tested as a vehicle.
- The air lines leave out friction, wake and turbulence. Downforce and drag use typical coefficients.
- STEP is for the car as designed. A reshaped car can be saved as GLB, STL or 3MF.
- Nobody has printed the 1:24 kit yet.

## Roadmap

| Version | Adds |
|---|---|
| 0.1 | Mesh kernel, the car, the configurator |
| **0.2** | CAD kernel with STEP, shape dials, printing kit, and eleven tools in the demo |
| 0.3 | Step-by-step tutorials and a second example |
| 1.0 | Stable API, release on PyPI |

## Credits and licenses

Designed and directed by [menarzullayev](https://github.com/menarzullayev). The code was written
with Claude, Anthropic's AI model.

Code is MIT, the car and images are CC BY 4.0, and the Blender script is GPL. See
[LICENSES.md](LICENSES.md).
