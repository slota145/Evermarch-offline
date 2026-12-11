"""Render any .glb / .gltf as a three-view sheet (front, side, game camera) to compare with a reference.

blender -b -P tools/models/preview_glb.py -- <model.glb> <out.png> [object name filter]

Prints the triangle count and size of every mesh object. Views match the reference sheets in
concept-art/referencje: front (camera on -Y), side (camera on +X), and the game's top-down 3/4 view.
"""
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
src, out = args[0], args[1]
name_filter = args[2] if len(args) > 2 else ""

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if name_filter:
    for o in meshes:
        if name_filter not in o.name:
            o.hide_render = True
    meshes = [o for o in meshes if name_filter in o.name]

# Painted models keep sRGB values in the vertex colours (the game converts them): do the same here.
for mat in bpy.data.materials:
    if not mat.use_nodes:
        continue
    for node in list(mat.node_tree.nodes):
        if node.type in ("VERTEX_COLOR", "ATTRIBUTE"):
            for link in list(node.outputs["Color"].links):
                gamma = mat.node_tree.nodes.new("ShaderNodeGamma")
                gamma.inputs["Gamma"].default_value = 2.2
                mat.node_tree.links.new(node.outputs["Color"], gamma.inputs["Color"])
                mat.node_tree.links.new(gamma.outputs["Color"], link.to_socket)

lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
total = 0
for o in meshes:
    o.data.calc_loop_triangles()
    tris = len(o.data.loop_triangles)
    total += tris
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    for p in pts:
        lo = Vector(map(min, lo, p))
        hi = Vector(map(max, hi, p))
    size = Vector(map(max, *pts)) - Vector(map(min, *pts))
    print("tris: %-28s %6d  size %.2f x %.2f x %.2f m (x, y, up)" % (o.name, tris, size.x, size.y, size.z))
print("tris total: %d  bounds %.2f x %.2f x %.2f m" % (total, *(hi - lo)))

centre = (lo + hi) * 0.5
radius = max((hi - lo).length * 0.5, 0.1)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = False
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x = 700
scene.render.resolution_y = 700
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
scene.world = world
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 2.2
sun.rotation_euler = (math.radians(50), 0, math.radians(-40))
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = radius * 2.2
scene.collection.objects.link(cam)
scene.camera = cam

views = {"front": Vector((0, -1, 0.12)), "side": Vector((1, 0, 0.12)), "game": Vector((0, -0.62, 0.78))}
paths = []
for label, direction in views.items():
    cam.location = centre + direction.normalized() * radius * 6
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = "%s.%s.png" % (out, label)
    bpy.ops.render.render(write_still=True)
    paths.append(scene.render.filepath)

images = [bpy.data.images.load(p) for p in paths]
w, h = images[0].size
sheet = bpy.data.images.new("Sheet", w * len(images), h)
import numpy as np
buf = np.zeros((h, w * len(images), 4), dtype=np.float32)
for i, img in enumerate(images):
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    buf[:, i * w:(i + 1) * w, :] = px.reshape(h, w, 4)
sheet.pixels.foreach_set(buf.ravel())
sheet.filepath_raw = out
sheet.file_format = "PNG"
sheet.save()
import os
for p in paths:
    os.remove(p)
print("sheet:", out)
