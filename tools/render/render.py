# SPDX-License-Identifier: GPL-3.0-or-later
"""Studio stills of a panelloft GLB, rendered with Blender's Cycles.

Uses Blender's Python module (pip install bpy), so this file is GPL while the rest is MIT.

    python tools/render/render.py solenne_v12.glb out/ --views front rear --samples 96
"""

import argparse
import math
from pathlib import Path

import bpy
from mathutils import Vector

# camera position, target (metres, z up, nose toward -y) and lens in mm
VIEWS = {
    "front": ((-3.9, -5.3, 1.35), (0, -0.15, 0.52), 45),
    "rear": ((4.0, 5.2, 1.9), (0, 0.1, 0.55), 45),
    "side": ((7.5, 0, 0.85), (0, 0, 0.58), 45),
    "top": ((0.01, 0, 9), (0, 0, 0.5), 50),
    "nose": ((-1.9, -3.9, 0.9), (-0.45, -2.0, 0.45), 60),
    "tail": ((1.5, 4.2, 1.0), (0.3, 2.2, 0.62), 55),
    "wheel": ((3.0, -1.9, 0.6), (0.95, -1.4, 0.36), 75),
    "cabin": ((-1.7, -1.5, 1.75), (0.1, -0.1, 0.7), 40),
    "engine": ((1.2, 2.6, 2.6), (0, 0.9, 0.85), 50),
}


def aim(o, at, to):
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def light(at, to, w, h, power):
    d = bpy.data.lights.new("softbox", "AREA")
    d.shape, d.size, d.size_y, d.energy = "RECTANGLE", w, h, power
    o = bpy.data.objects.new("softbox", d)
    aim(o, at, to)
    bpy.context.collection.objects.link(o)


def studio():
    bpy.ops.mesh.primitive_plane_add(size=80)
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    b = floor.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.021, 0.024, 1)
    b.inputs["Roughness"].default_value = 0.3
    bpy.context.object.data.materials.append(floor)
    world = bpy.data.worlds.new("dark")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.013, 0.016, 1)
    bpy.context.scene.world = world
    light((0, 0, 4.2), (0, 0, 0), 1.6, 6.5, 260)
    light((-5, -1, 2.2), (0, 0, 0.6), 6, 0.5, 170)
    light((5, 1, 2.2), (0, 0, 0.6), 6, 0.5, 170)
    light((0, -7, 2.4), (0, 0, 0.5), 4, 0.5, 120)
    light((0, 7, 2.2), (0, 0, 0.5), 4, 0.5, 120)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--views", nargs="+", default=["front", "rear"], choices=[*VIEWS])
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--doors", type=float, default=0, help="open the doors by this many degrees")
    p.add_argument("--hide", nargs="*", default=[], help="leave out parts whose name has this")
    a = p.parse_args()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(a.model))
    for o in bpy.data.objects:
        if any(h in o.name for h in a.hide):
            o.hide_render = True
        if o.name in ("door_left", "door_right") and a.doors:
            o.rotation_mode = "QUATERNION"
            k = -1 if o.name.endswith("left") else 1
            turn = o.matrix_basis.to_3x3() @ Vector((0, 0, 1))
            from mathutils import Quaternion

            o.rotation_quaternion = (
                Quaternion(turn, math.radians(k * a.doors)) @ o.rotation_quaternion
            )
    studio()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising = a.samples, True
    s.cycles.max_bounces, s.cycles.transparent_max_bounces = 6, 12
    s.render.resolution_x, s.render.resolution_y = a.width, round(a.width * 0.6)
    s.view_settings.view_transform = "AgX"
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    bpy.context.collection.objects.link(cam)
    s.camera = cam
    for v in a.views:
        at, to, cam.data.lens = VIEWS[v]
        aim(cam, at, to)
        s.render.filepath = str((a.out / f"{v}.png").resolve())
        bpy.ops.render.render(write_still=True)


main()
