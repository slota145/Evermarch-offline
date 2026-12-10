"""Preview sheet for gen_ore_node.py: sizes in the top row, mining stages below."""
import math

import bpy
from mathutils import Vector


def _place(name, loc, keep=None):
    for part in ("Base", "OreA", "OreB", "Chips"):
        src = bpy.data.objects[name + "_" + part]
        if keep is not None and part not in keep:
            continue
        o = src.copy()
        bpy.context.collection.objects.link(o)
        o.location = loc


def render(sizes, path):
    originals = list(bpy.data.objects)
    _place("Small", Vector((-3.2, 1.6, 0)))
    _place("Medium", Vector((0, 1.6, 0)))
    _place("Large", Vector((3.4, 1.6, 0)))
    _place("Medium", Vector((-3.2, -2.0, 0)))
    _place("Medium", Vector((0, -2.0, 0)), keep=("Base", "OreB", "Chips"))
    _place("Medium", Vector((3.4, -2.0, 0)), keep=("Base", "Chips"))
    for o in originals:
        o.hide_render = True
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.85, 0.87, 0.9, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(40), math.radians(-20), math.radians(-30))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 10.5
    cam.location = (0, -12, 10)
    cam.rotation_euler = (math.radians(52), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.use_freestyle = False
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)
