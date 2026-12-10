"""Preview equipment-slot combinations of a file made by fit_armor.py.
Usage: blender -b fitted.blend -P render_armor_slots.py -- [--poses] out.png
  --poses: full armor in strong arm/leg poses (checks pauldrons and slot borders) instead of slot combos.
"""
import math
import sys

import bpy
import mathutils

OUT = sys.argv[-1]
POSES = "--poses" in sys.argv
SLOTS = ["Helmet", "Torso", "Gloves", "Boots"]
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = False
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.45, 0.5, 1)
base = {o.name: o for o in bpy.data.objects}
arm0 = base["Armature"]
have = [s for s in SLOTS if f"Armor_{s}" in base]
for o in base.values():
    o.hide_render = True


def figure(x, rot, worn, moves=()):
    arm = arm0.copy()
    arm.data = arm0.data.copy()
    arm.hide_render = False
    sc.collection.objects.link(arm)
    names = ["Body_Visible"] + [f"Armor_{s}" if s in worn else f"Body_Under_{s}" for s in have]
    for n in names:
        if n not in base:
            continue
        o = base[n].copy()
        o.hide_render = False
        sc.collection.objects.link(o)
        o.parent = arm
        o.modifiers["Armature"].object = arm
    arm.rotation_mode = "XYZ"
    arm.rotation_euler.z += math.radians(rot)
    arm.scale = (1.8,) * 3
    arm.location = (x, 0, 0)
    bpy.context.view_layer.update()
    aw = arm.matrix_world
    for bn, ax, deg in moves:
        pb = arm.pose.bones[bn]
        m = pb.matrix.copy()
        t = m.translation.copy()
        r = aw.inverted() @ mathutils.Matrix.Rotation(math.radians(deg), 4, ax) @ aw
        r.translation = (0, 0, 0)
        pb.matrix = mathutils.Matrix.Translation(t) @ r @ mathutils.Matrix.Translation(-t) @ m
        bpy.context.view_layer.update()


WALK = [("L_Upperarm", "X", -55), ("R_Upperarm", "X", 55), ("L_Thigh", "Y", -30), ("R_Thigh", "Y", 25),
        ("L_Calf", "Y", 35), ("L_Forearm", "Z", -35), ("R_Forearm", "Z", 35)]
RAISE = [("R_Upperarm", "Y", -80), ("L_Upperarm", "X", -50), ("L_Forearm", "Z", -30)]
UP = [("L_Upperarm", "X", 60), ("R_Upperarm", "X", -60)]
SWING = [("R_Upperarm", "Y", 60), ("L_Upperarm", "Y", -60), ("R_Upperarm", "X", 45), ("L_Upperarm", "X", -45),
         ("L_Thigh", "Y", -45), ("L_Calf", "Y", 60)]
if POSES:
    for i, (rot, moves) in enumerate([(-35, WALK), (-35, RAISE), (-90, UP), (-60, SWING), (160, SWING)]):
        figure(-3.4 + 1.7 * i, rot, have, moves)
else:
    combos = [[], ["Helmet"], ["Torso"], ["Gloves", "Boots"], ["Torso", "Boots"], have, have]
    xs = [-5.1 + 1.7 * i for i in range(len(combos))]
    for i, c in enumerate(combos):
        figure(xs[i], -90 if i < len(combos) - 1 else 180, [s for s in c if s in have])
    # exploded slot pieces
    for s in have:
        o = base[f"Armor_{s}"].copy()
        o.hide_render = False
        o.modifiers.clear()
        o.parent = None
        sc.collection.objects.link(o)
        o.matrix_world = mathutils.Matrix.Translation((6.9, 0, 0)) @ \
            mathutils.Matrix.Rotation(math.radians(-90), 4, "Z") @ mathutils.Matrix.Scale(1.8, 4) @ arm0.matrix_world
        o.location.z += {"Helmet": 0.35, "Torso": 0.12, "Gloves": 0.0, "Boots": -0.18}[s]
sc.render.resolution_x, sc.render.resolution_y = (2600, 1000) if POSES else (3000, 1000)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 9.0 if POSES else 14.4
cam.location = (0.0 if POSES else 0.95, -12, 1.1 if POSES else 1.0)
cam.rotation_euler = (math.radians(90), 0, 0)
for e, rx, rz in [(3.5, 50, -30), (1.5, 60, 150)]:
    light = bpy.data.objects.new("l", bpy.data.lights.new("l", "SUN"))
    light.data.energy = e
    light.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    sc.collection.objects.link(light)
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
