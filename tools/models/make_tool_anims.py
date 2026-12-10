"""Hand-keyed, loopable tool animations (pickaxe strike, axe chop) for the Tripo biped skeleton.

Text-to-motion gives one-off, drifting motions for repetitive tool work, so these are posed with IK:
both hands hold a virtual handle (an animated "grip" empty), feet stay pinned, the spine bends/twists
and the hips drop on impact. The result is baked to plain bone keys and written as a skeleton-only clip
(the body mesh rides along) that add_animations.py can put on any character with this skeleton.

Usage:
  blender -b -P make_tool_anims.py -- body.glb mine|woodcut out_clip.glb [--preview out.png] [--blend out.blend]

The character faces +X, Z is up, model height ~1.0. Poses below are in that space.
"""
import math
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
BODY, CLIP, OUT = argv[0], argv[1], argv[2]
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None
BLEND = argv[argv.index("--blend") + 1] if "--blend" in argv else None
FPS = 24
HAND_GAP = 0.045  # half the distance between the hands along the handle
FINGER_CURL = 75  # degrees per finger joint, so the hands close around the handle
GRIP_BACK = 0.004  # hand bone tail (knuckles) sits this far behind the handle axis

# Key poses: frame, grip position, handle direction (pitch up from horizontal, yaw from +X; degrees),
# spine bend forward, spine twist (left = +), hip drop (or a (forward, left, down) shift), optional hip yaw (left = +).
# Per clip: "roll" turns the tool about its handle, "stance" moves each foot (dx, dy, yaw) from rest.
CLIPS = {
    # Overhead pickaxe strike straight down in front, for ore and stone.
    "mine": dict(length=32, tool=(0.34, 0.11), keys=[
        (0, (-0.03, -0.03, 1.02), (150, 0), -8, 0, 0.0),
        (7, (-0.05, -0.03, 1.04), (160, 0), -10, 0, 0.0),
        (13, (0.17, -0.03, 0.93), (80, 0), 8, 0, 0.01),
        (16, (0.21, -0.03, 0.50), (-55, 0), 30, 0, 0.04),
        (21, (0.20, -0.03, 0.49), (-60, 0), 32, 0, 0.045),
        (27, (0.10, -0.03, 0.76), (60, 0), 12, 0, 0.02),
    ]),
    # Horizontal felling swing into a standing trunk in front: side-on stance (left foot towards the tree),
    # the axe comes round from behind the right shoulder at waist height. Roll 90 turns the blade into the swing.
    "woodcut": dict(length=30, tool=(0.36, 0.08), roll=90,
                    stance={"L": (0.10, 0.03, 10), "R": (-0.12, -0.05, -50)}, keys=[
        (0, (-0.07, -0.22, 0.80), (30, -165), 0, -30, (-0.03, 0, 0.03), -35),
        (6, (-0.09, -0.23, 0.82), (36, -172), -2, -34, (-0.04, 0, 0.03), -38),
        (10, (0.10, -0.24, 0.64), (8, -95), 5, -12, (0.0, 0, 0.04), -24),
        (13, (0.29, -0.02, 0.53), (-3, 10), 12, 14, (0.04, 0, 0.05), -6),
        (18, (0.28, -0.01, 0.53), (-4, 14), 13, 16, (0.045, 0, 0.05), -4),
        (24, (0.10, -0.19, 0.68), (14, -90), 4, -12, (0.0, 0, 0.04), -24),
    ]),
}
spec = CLIPS[CLIP]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=BODY)
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:
    bpy.data.objects.remove(o)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 0, spec["length"]
bones = arm.data.bones
pbones = arm.pose.bones
for pb in pbones:
    pb.rotation_mode = "QUATERNION"


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.parent = parent
    e.location = loc
    return e


def handle_euler(pitch, yaw):
    # Local +X of the grip points along the handle towards the tool head; the head leads along local -Z.
    return Euler((math.radians(spec.get("roll", 0)), -math.radians(pitch), math.radians(yaw)), "XYZ")


grip = empty("Grip")
# Per hand: the IK target for the knuckles (hand bone tail) on the handle, so the curled fingers close
# around it, and an aim point past the handle that the palm turns towards.
targets, aims = {}, {}
# The upper hand holds the handle nearer the tool head (grip +X), the other one near the end.
upper = spec.get("upper_hand", "R")
for side in ("R", "L"):
    sign = 1 if side == upper else -1
    targets[side] = empty(f"{side}_KnuckleTarget", (sign * HAND_GAP, 0, -GRIP_BACK), grip)
    aims[side] = empty(f"{side}_PalmAim", (sign * HAND_GAP, 0, 0.03), grip)


def ik(bone, target, chain, pole_loc, pole_angle):
    pole = empty(f"{bone}_Pole", pole_loc)
    c = pbones[bone].constraints.new("IK")
    c.target, c.pole_target, c.chain_count, c.pole_angle = target, pole, chain, math.radians(pole_angle)
    # The chain tip (hand / calf twist bone) stays in line with its parent and does not roll by itself.
    pbones[bone].lock_ik_x = pbones[bone].lock_ik_y = pbones[bone].lock_ik_z = True


# Arms: chain Hand -> Forearm -> Upperarm, the straight hand carried to the handle; elbows down/out/back.
ik("R_Hand", targets["R"], 3, (-0.25, -0.45, 0.45), -90)
ik("L_Hand", targets["L"], 3, (-0.25, 0.45, 0.45), -90)
# Tripo hand bones are not mirrored: the palm is bone +Z on the right hand and -Z on the left.
PALM_SIGN = {"R": 1, "L": -1}
# Hands keep the forearm direction (no wrist bend) and only roll so the palm faces the handle. The forearm twist bones take half and all of that roll, so the wrist skin
# turns gradually instead of tearing.
for side in ("L", "R"):
    c = pbones[f"{side}_Hand"].constraints.new("LOCKED_TRACK")
    c.target, c.lock_axis = aims[side], "LOCK_Y"
    c.track_axis = "TRACK_Z" if PALM_SIGN[side] > 0 else "TRACK_NEGATIVE_Z"
    for bone, share in ((f"{side}_ForearmTwist01", 0.5), (f"{side}_ForearmTwist02", 0.5)):
        c = pbones[bone].constraints.new("COPY_ROTATION")
        c.target, c.subtarget = arm, f"{side}_Hand"
        c.use_x = c.use_z = False
        c.target_space = c.owner_space = "LOCAL"
        c.influence = share
# Fingers closed around the handle (constant through the clip).
for pb in pbones:
    if pb.name[:2] in ("L_", "R_") and any(f in pb.name for f in ("Index", "Mid", "Ring", "Pinky", "Thumb")):
        angle = FINGER_CURL * (0.5 if "Thumb" in pb.name else 1.0) * PALM_SIGN[pb.name[0]]
        pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(angle))
        for f in (0, spec["length"]):
            pb.keyframe_insert("rotation_quaternion", frame=f)
# Legs: feet pinned at rest, knees forward; feet keep their rest orientation.
for side in ("L", "R"):
    foot = bones[f"{side}_Foot"]
    dx, dy, foot_yaw = spec.get("stance", {}).get(side, (0, 0, 0))
    turn = Matrix.Rotation(math.radians(foot_yaw), 4, "Z")
    pin = empty(f"{side}_FootPin", arm.matrix_world @ foot.head_local + Vector((dx, dy, 0)))
    ik(f"{side}_CalfTwist01", pin, 3, turn @ Vector((0.5, 0, 0.3)) + Vector((pin.location.x, pin.location.y, 0)), -90)
    keep = empty(f"{side}_FootRot")
    keep.matrix_world = turn @ arm.matrix_world @ foot.matrix_local
    c = pbones[f"{side}_Foot"].constraints.new("COPY_ROTATION")
    c.target = keep

SPINE = ("Waist", "Spine01", "Spine02")


def world_rot_basis(bone_name, rot: Quaternion) -> Quaternion:
    rest = bones[bone_name].matrix_local.to_quaternion()
    return rest.inverted() @ rot @ rest


hip_rest = bones["Hip"].matrix_local.to_3x3()
keys = spec["keys"] + [(spec["length"],) + spec["keys"][0][1:]]  # loop back to the first pose
for frame, pos, (pitch, yaw), bend, twist, drop, *rest in keys:
    grip.location = pos
    grip.rotation_euler = handle_euler(pitch, yaw)
    grip.keyframe_insert("location", frame=frame)
    grip.keyframe_insert("rotation_euler", frame=frame)
    share = Quaternion((0, 0, 1), math.radians(twist) / len(SPINE)) @ \
        Quaternion((0, 1, 0), math.radians(bend) / len(SPINE))
    for name in SPINE:
        pbones[name].rotation_quaternion = world_rot_basis(name, share)
        pbones[name].keyframe_insert("rotation_quaternion", frame=frame)
    pbones["Hip"].location = hip_rest.inverted() @ (Vector((drop[0], drop[1], -drop[2])) if isinstance(drop, tuple) else Vector((0, 0, -drop)))
    pbones["Hip"].keyframe_insert("location", frame=frame)
    hip_yaw = Quaternion((0, 0, 1), math.radians(rest[0] if rest else 0))
    pbones["Hip"].rotation_quaternion = world_rot_basis("Hip", hip_yaw)
    pbones["Hip"].keyframe_insert("rotation_quaternion", frame=frame)

# Tool for the preview only: a handle through the grip with a head at its +X end.
tool_len, head_len = spec["tool"]
handle = bpy.data.objects.new("Tool", bpy.data.meshes.new("Tool"))
scene.collection.objects.link(handle)
import bmesh  # noqa: E402

bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.008, radius2=0.008, depth=tool_len,
                      matrix=Matrix.Translation((tool_len * 0.25, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
head_m = Matrix.Translation((tool_len * 0.75, 0, 0))
if CLIP == "mine":
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.014, radius2=0.002, depth=head_len,
                          matrix=head_m @ Matrix.Rotation(math.pi, 4, "X"))  # pick leads the swing (grip -Z)
else:
    bmesh.ops.create_cube(bm, size=1.0, matrix=head_m @ Matrix.Translation((0, 0, -0.03)) @
                          Matrix.Diagonal((0.012, 0.012, head_len * 0.7, 1)))
bm.to_mesh(handle.data)
bm.free()
handle.parent = grip
mat = bpy.data.materials.new("ToolMat")
mat.diffuse_color = (0.35, 0.22, 0.12, 1)
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.22, 0.12, 1)
handle.data.materials.append(mat)

# Bake the constrained pose to plain keys on every frame.
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.pose.select_all(action="SELECT")
bpy.ops.nla.bake(frame_start=0, frame_end=spec["length"], only_selected=True, visual_keying=True,
                 clear_constraints=True, use_current_action=True, bake_types={"POSE"})
bpy.ops.object.mode_set(mode="OBJECT")
arm.animation_data.action.name = CLIP

if PREVIEW:
    import os
    sc = scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.62, 0.65, 1)
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.5
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 320, 400
    frames = [round(spec["length"] * i / 8) for i in range(8)]
    tmp = os.path.splitext(PREVIEW)[0] + "_cells"
    os.makedirs(tmp, exist_ok=True)
    import numpy as np
    views = [Vector((0.25, -1, 0.2)), Vector((1, -0.7, 0.3)), Vector((0.01, -0.01, 1))]  # side, front-right, top
    sheet = np.zeros((400 * len(views), 320 * len(frames), 4), dtype=np.float32)
    for r, d in enumerate(views):
        d.normalize()
        cam.location = Vector((0.05, 0, 0.55)) + d * 4
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        for c, f in enumerate(frames):
            sc.frame_set(f)
            sc.render.filepath = f"{tmp}/{r}_{c}.png"
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(sc.render.filepath)
            px = np.empty(320 * 400 * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            y0 = (len(views) - 1 - r) * 400
            sheet[y0:y0 + 400, c * 320:(c + 1) * 320] = px.reshape(400, 320, 4)
    out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = PREVIEW
    out.file_format = "PNG"
    out.save()
    print("preview", PREVIEW)

if BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
# Export with the skinned body: a skin is what makes importers rebuild the armature (and one action for it)
# instead of one plain node, and one action, per bone. add_animations.py only takes the action.
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in arm.children:
    if o.type == "MESH":
        o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True,
                          export_animation_mode="ACTIVE_ACTIONS", export_force_sampling=True)
print("saved", OUT)
