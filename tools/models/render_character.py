"""Preview sheet for gen_character.py: base body, starter outfit (3 views), plate armour, a pose."""
import math

import bpy
from mathutils import Matrix, Vector

BODY = ["Body_Head", "Body_Hair", "Body_Torso", "Body_Arms", "Body_Hands", "Body_Legs", "Body_Feet"]
T1 = ["Body_Head", "Body_Hair", "Body_Arms", "Body_Hands", "T1_Shirt", "T1_Pants", "T1_Boots", "T1_Belt", "T1_Backpack"]
PLATE = ["Body_Head", "Body_Arms", "T1_Shirt", "T1_Pants", "Plate_Cuirass", "Plate_Tabard",
         "Plate_Pauldrons", "Plate_Gauntlets", "Plate_Greaves", "Plate_Helmet"]

# Pose: (bone, axis in armature space, degrees), applied parents first. Character faces -Y.
WALK = [
    ("upper_arm.L", "Y", 40), ("upper_arm.L", "X", 18), ("forearm.L", "X", -25),
    ("upper_arm.R", "Y", -40), ("upper_arm.R", "X", -20), ("forearm.R", "X", -10),
    ("thigh.L", "X", -26), ("shin.L", "X", 12),
    ("thigh.R", "X", 18), ("shin.R", "X", 38), ("foot.R", "X", -12),
    ("spine", "Z", -6), ("head", "Z", 8),
]


def _copy(arm, names, loc, yaw, pose=None):
    a = arm.copy()
    bpy.context.collection.objects.link(a)
    a.location = loc
    a.rotation_euler = (0, 0, math.radians(yaw))
    for child in arm.children:
        if child.name not in names:
            continue
        c = child.copy()
        bpy.context.collection.objects.link(c)
        c.parent = a
        c.modifiers["Armature"].object = a
    if pose:
        bpy.context.view_layer.update()
        for bone, axis, deg in pose:
            pb = a.pose.bones[bone]
            pivot = pb.head.copy()
            r = Matrix.Rotation(math.radians(deg), 4, axis)
            pb.matrix = Matrix.Translation(pivot) @ r @ Matrix.Translation(-pivot) @ pb.matrix
            bpy.context.view_layer.update()
    return a


def render(arm, path):
    figures = [(BODY, 0, None), (T1, 0, None), (T1, -90, None), (T1, 180, None),
               (PLATE, 0, None), (PLATE, 180, None), (PLATE, -35, WALK)]
    step = 1.6
    x0 = -step * (len(figures) - 1) / 2
    copies = []
    for i, (names, yaw, pose) in enumerate(figures):
        copies.append(_copy(arm, names, Vector((x0 + i * step, 0, 0)), yaw, pose))
    arm.hide_render = True
    for c in arm.children:
        c.hide_render = True

    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.82, 0.85, 0.89, 1)
    bg.inputs["Strength"].default_value = 0.9
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(50), math.radians(-15), math.radians(-25))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = step * len(figures) + 0.4
    cam.location = (0, -10, 1.6)
    cam.rotation_euler = (math.radians(85), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 2400
    scene.render.resolution_y = 860
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)
    # close-ups (3/4 view): face of the starter outfit, then the plate helmet
    tilt = 10 * math.tan(math.radians(5))
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 1000
    cam.data.ortho_scale = 0.62
    copies[1].rotation_euler.z = math.radians(-28)
    bpy.context.view_layer.update()
    cam.location = (x0 + step, -10, 1.62 + tilt)
    scene.render.filepath = path.replace(".png", "_face.png")
    bpy.ops.render.render(write_still=True)
    cam.data.ortho_scale = 1.1
    cam.location = (x0 + step * 4, -10, 1.40 + tilt)
    copies[4].rotation_euler.z = math.radians(-28)
    scene.render.filepath = path.replace(".png", "_plate.png")
    bpy.ops.render.render(write_still=True)
