"""Render a contact sheet of every animation clip of an open character (.blend from add_animations.py).

Usage:
  blender -b animated.blend -P render_animations.py -- out.png [--frames 6] [--show Armor_,Body_Visible]

Rows = clips, columns = evenly spaced frames. Each cell is rendered separately and pasted together
with numpy and Blender's image API (no PIL in Blender's Python).
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
opts = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1, 2)}
FRAMES = int(opts.get("--frames", "6"))
SHOW = tuple(opts.get("--show", "Armor_,Body_Visible").split(","))
CELL_W, CELL_H = 320, 400

sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
for o in sc.objects:
    if o.type == "MESH":
        o.hide_render = not o.name.startswith(SHOW)
clips = [t.strips[0].action for t in arm.animation_data.nla_tracks]
for t in arm.animation_data.nla_tracks:
    t.mute = True

sc.render.engine = "CYCLES"
sc.cycles.samples = 16
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = CELL_W, CELL_H
sc.render.film_transparent = False
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.62, 0.65, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
sc.collection.objects.link(sun)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 1.9
sc.collection.objects.link(cam)
sc.camera = cam
# Characters face +X; look from the front-right, slightly above, framing a 1-unit-tall figure.
d = Vector((1.0, -0.7, 0.35)).normalized()
centre = Vector((0, 0, 0.5))
cam.location = centre + d * 4
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()

tmp = os.path.join(os.path.dirname(os.path.abspath(OUT)), "_anim_cells")
os.makedirs(tmp, exist_ok=True)
sheet_w, sheet_h = CELL_W * FRAMES, CELL_H * len(clips)
pixels = np.zeros((sheet_h, sheet_w, 4), dtype=np.float32)
for row, act in enumerate(clips):
    arm.animation_data.action = act
    f0, f1 = act.frame_range
    for col in range(FRAMES):
        frame = f0 + (f1 - f0) * col / max(FRAMES - 1, 1)
        sc.frame_set(int(frame), subframe=frame - int(frame))
        path = os.path.join(tmp, f"{row}_{col}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = np.empty(CELL_W * CELL_H * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        y0 = (len(clips) - 1 - row) * CELL_H  # Blender images start at the bottom row
        pixels[y0:y0 + CELL_H, col * CELL_W:(col + 1) * CELL_W] = px.reshape(CELL_H, CELL_W, 4)
        bpy.data.images.remove(img)
    print(f"rendered {act.name}")
sheet = bpy.data.images.new("sheet", sheet_w, sheet_h)
sheet.pixels.foreach_set(pixels.ravel())
sheet.filepath_raw = OUT
sheet.file_format = "PNG"
sheet.save()
print("saved", OUT, [a.name for a in clips])
