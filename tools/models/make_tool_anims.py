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
THUMB_WRAP = ((0.1, 1.0), (0.9, 0.4), (0.8, -0.6))  # per thumb joint: (finger direction, palm normal)
MAX_ROLL = math.radians(120)
TOOL_BONE = "Tool"
FIST_CENTRE = (-0.006, 0.055, 0.010)  # middle of the closed right fist in R_Hand bone space
THUMB_UP = {"R": 1, "L": -1}  # palm normal = sign * (handle axis x finger direction) puts the thumb at the head end
ELBOW_POLE = {"R": (0.0, -0.8, -0.3), "L": (0.0, 0.8, -0.3)}  # elbows point out to the sides and a little down
TWIST_SHARE = 0.4  # part of the hand roll each of the two chained forearm twist bones adds
WRIST_BEND = 50  # degrees the hand may turn away from the forearm to lie across the handle

# Key poses: frame, grip position, handle direction (pitch up from horizontal, yaw from +X; degrees),
# spine bend forward, spine twist (left = +), hip drop (or a (forward, left, down) shift), optional hip yaw (left = +).
# Per clip: "roll" turns the tool about its handle, "stance" moves each foot (dx, dy, yaw) from rest.
CLIPS = {
    # Overhead pickaxe strike straight down in front, for ore and stone.
    "mine": dict(length=32, tool=(0.34, 0.11), gap=0.06, keys=[
        (0, (-0.02, -0.03, 1.00), (140, 0), -8, 0, 0.0),
        (7, (-0.04, -0.03, 1.02), (150, 0), -10, 0, 0.0),
        (13, (0.24, -0.03, 0.80), (60, 0), 12, 0, 0.02),
        (16, (0.18, -0.03, 0.46), (-20, 0), 36, 0, 0.07),
        (21, (0.17, -0.03, 0.45), (-23, 0), 38, 0, 0.075),
        (27, (0.14, -0.03, 0.72), (60, 0), 14, 0, 0.03),
    ]),
    # Horizontal felling swing into a standing trunk in front: side-on stance (left foot towards the tree),
    # the axe comes round from behind the right shoulder at waist height. Roll 90 turns the blade into the swing.
    "woodcut": dict(length=30, tool=(0.36, 0.08), roll=90,
                    stance={"L": (0.10, 0.03, 10), "R": (-0.12, -0.05, -50)}, keys=[
        (0, (-0.07, -0.22, 0.80), (30, -165), 0, -30, (-0.03, 0, 0.03), -35),
        (6, (-0.09, -0.23, 0.82), (36, -172), -2, -34, (-0.04, 0, 0.03), -38),
        (10, (0.10, -0.24, 0.64), (8, -95), 5, -12, (0.0, 0, 0.04), -24),
        (13, (0.255, -0.03, 0.53), (-3, 10), 12, 14, (0.04, 0, 0.05), -6),
        (18, (0.25, -0.02, 0.53), (-4, 14), 13, 16, (0.045, 0, 0.05), -4),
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
# Per hand: a wrist IK target and a hand orientation, both solved per frame from the handle (see solve_hands).
upper = spec.get("upper_hand", "R")  # this hand holds nearer the tool head (grip +X), the other near the end
wrist_t = {side: empty(f"{side}_WristTarget") for side in ("R", "L")}
hand_o = {side: empty(f"{side}_HandOri") for side in ("R", "L")}
for e in hand_o.values():
    e.rotation_mode = "QUATERNION"


def ik(bone, target, chain, pole_loc, pole_angle, lock_tip=True, pole_bone=None):
    pole = empty(f"{bone}_Pole", pole_loc)
    if pole_bone:  # the pole rides on a bone (elbows keep pointing away from the chest as the torso turns)
        pole.parent, pole.parent_type, pole.parent_bone = arm, "BONE", pole_bone
        bpy.context.view_layer.update()
        pole.matrix_world = Matrix.Translation(pole_loc)
    c = pbones[bone].constraints.new("IK")
    c.target, c.pole_target, c.chain_count, c.pole_angle = target, pole, chain, math.radians(pole_angle)
    # The chain tip (hand / calf twist bone) stays in line with its parent and does not roll by itself.
    if lock_tip:
        pbones[bone].lock_ik_x = pbones[bone].lock_ik_y = pbones[bone].lock_ik_z = True


# Arms: IK on Upperarm -> Forearm carries the wrist to a point beside the handle (the hand itself stays out of
# the chain, because IK would override its orientation); elbows down/out/back. The imported forearm bone ends
# mid-forearm, so its tail is moved to the wrist first (same direction: rest pose and skinning do not change).
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for side in ("L", "R"):
    fore = arm.data.edit_bones[f"{side}_Forearm"]
    for child in fore.children:
        child.use_connect = False
    fore.tail = arm.data.edit_bones[f"{side}_Hand"].head
# Tool socket bone: a child of the right hand that the clips drive to follow the handle exactly, so a tool
# mesh bound to it stays in both fists. Bone +Y runs up the handle to the tool head, -Z is the strike side.
# At rest it lies in the right fist, thumb side up (where a tool hangs in clips that do not animate it).
hand_m = arm.data.edit_bones["R_Hand"].matrix.copy()
tool_y, tool_z = hand_m.col[0].to_3d(), hand_m.col[2].to_3d()
tool_eb = arm.data.edit_bones.new(TOOL_BONE)
tool_eb.head = hand_m @ Vector(FIST_CENTRE) - tool_y * HAND_GAP
tool_eb.tail = tool_eb.head + tool_y * 0.1
tool_eb.align_roll(tool_z)
tool_eb.parent = arm.data.edit_bones["R_Hand"]
bpy.ops.object.mode_set(mode="OBJECT")
socket = empty("ToolSocket", parent=grip)
socket.matrix_local = Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
arm.pose.bones[TOOL_BONE].rotation_mode = "QUATERNION"
c = arm.pose.bones[TOOL_BONE].constraints.new("COPY_TRANSFORMS")
c.target = socket
ik("R_Forearm", wrist_t["R"], 2, ELBOW_POLE["R"], -90, lock_tip=False, pole_bone="Spine02")
ik("L_Forearm", wrist_t["L"], 2, ELBOW_POLE["L"], -90, lock_tip=False, pole_bone="Spine02")
for side in ("L", "R"):  # the forearm must not spin about its own axis, that would wring the elbow
    pbones[f"{side}_Forearm"].lock_ik_y = True
# Tripo hand bones are not mirrored: the palm is bone +Z on the right hand and -Z on the left.
PALM_SIGN = {"R": 1, "L": -1}
# The hand takes its solved orientation; solve_hands keys its roll onto the forearm twist bones.
for side in ("L", "R"):
    c = pbones[f"{side}_Hand"].constraints.new("COPY_ROTATION")
    c.target = hand_o[side]
# Fingers closed around the handle (constant through the clip).
for pb in pbones:
    if pb.name[:2] in ("L_", "R_") and any(f in pb.name for f in ("Index", "Mid", "Ring", "Pinky")):
        pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(FINGER_CURL * PALM_SIGN[pb.name[0]]))
        for f in (0, spec["length"]):
            pb.keyframe_insert("rotation_quaternion", frame=f)
# Thumbs wrap round the handle from the other side: out of the palm, then over towards the fingertips.
# Each joint is aimed along a mix of the finger direction and the palm normal (weights in THUMB_WRAP).
for side in ("L", "R"):
    hand = bones[f"{side}_Hand"].matrix_local.to_3x3()
    fingers, palm = hand.col[1].normalized(), hand.col[2].normalized() * PALM_SIGN[side]
    parent_delta = Quaternion()
    for i, (wf, wp) in enumerate(THUMB_WRAP, 1):
        name = f"{side}_Thumb{i}"
        rest = bones[name].matrix_local.to_quaternion()
        delta = bones[name].matrix_local.to_3x3().col[1].rotation_difference((fingers * wf + palm * wp).normalized())
        pbones[name].rotation_quaternion = rest.inverted() @ parent_delta.inverted() @ delta @ rest
        parent_delta = delta
        for f in (0, spec["length"]):
            pbones[name].keyframe_insert("rotation_quaternion", frame=f)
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



def hand_state(side):
    """Forearm direction, natural (unrolled) palm normal and wrist position of one arm, in world space."""
    fore = pbones[f"{side}_Forearm"]
    world = arm.matrix_world.to_3x3()
    f_dir = (world @ (fore.tail - fore.head)).normalized()
    palm = world @ fore.matrix.to_3x3() @ (bones[f"{side}_Forearm"].matrix_local.to_3x3().inverted() @
                                           bones[f"{side}_Hand"].matrix_local.to_3x3().col[2]) * PALM_SIGN[side]
    return f_dir, palm.normalized()


def grip_centre(side):
    return grip.matrix_world @ Vector(((1 if side == upper else -1) * spec.get("gap", HAND_GAP), 0, 0))


def aim_elbows():
    """Tripo arm bones are not mirrored, so the IK pole angle that sends the elbow towards its pole differs per
    side: try the four quarter turns on a few frames and keep the one that leaves the elbow nearest the pole."""
    for side in ("R", "L"):
        con = pbones[f"{side}_Forearm"].constraints["IK"]
        totals = {}
        for angle in (-90, 0, 90, 180):
            con.pole_angle = math.radians(angle)
            totals[angle] = 0.0
            for frame in range(0, spec["length"], 4):
                scene.frame_set(frame)
                wrist_t[side].location = grip_centre(side)
                bpy.context.view_layer.update()
                elbow = arm.matrix_world @ pbones[f"{side}_Forearm"].head
                totals[angle] += (elbow - con.pole_target.matrix_world.translation).length
        con.pole_angle = math.radians(min(totals, key=totals.get))
        print("elbow pole angle", side, min(totals, key=totals.get))


def choose_grips():
    """A hand does not slide round the handle during a swing, so each hand gets one fixed direction across the
    handle (an angle about the grip X axis) and one palm side for the whole clip: the pair that needs the least
    wrist bend and forearm roll over all frames. Arms are first posed roughly, wrists on the handle."""
    samples = {"R": [], "L": []}
    for frame in range(spec["length"] + 1):
        scene.frame_set(frame)
        for side in samples:
            wrist_t[side].location = grip_centre(side)
        bpy.context.view_layer.update()
        to_grip = grip.matrix_world.to_3x3().inverted()
        for side in samples:
            f_dir, palm = hand_state(side)
            samples[side].append((to_grip @ f_dir, to_grip @ palm))
    best = {}
    for side, frames in samples.items():
        options = []
        for step in range(36):
            u = Vector((0, math.cos(step * math.pi / 18), math.sin(step * math.pi / 18)))
            # Thumbs point up the handle towards the tool head, which fixes the palm side for a direction.
            for sign in (THUMB_UP[side],):
                n = Vector((1, 0, 0)).cross(u) * sign
                options.append((sum(u.dot(f) + n.dot(p) for f, p in frames), u, sign))
        _, u, sign = max(options, key=lambda o: o[0])
        best[side] = (u, sign)
    return best


def solve_hands():
    """Per frame: the hand lies across the handle in its chosen grip (eased towards the forearm when the wrist
    would bend more than WRIST_BEND), the wrist goes where that puts the middle of the closed fist on the
    handle, and the hand roll is spread over the forearm twist bones."""
    aim_elbows()
    grips = choose_grips()
    worst = {"R": 0.0, "L": 0.0}
    for frame in range(spec["length"] + 1):
        scene.frame_set(frame)
        gm = grip.matrix_world.to_3x3()
        for side in ("R", "L"):
            u, sign = grips[side]
            # Middle of the closed fist in hand bone space: the handle has to pass through it.
            hand_pb = pbones[f"{side}_Hand"]
            pts = [p for pb in pbones if pb.name.startswith(f"{side}_") and
                   any(k in pb.name for k in ("Index", "Mid", "Ring", "Pinky")) for p in (pb.head, pb.tail)]
            fist = hand_pb.matrix.inverted() @ (sum(pts, Vector()) / len(pts))
            for _ in range(4):
                bpy.context.view_layer.update()
                f_dir, _palm = hand_state(side)
                across = (gm @ u).normalized()
                angle = f_dir.angle(across)
                h = f_dir.slerp(across, min(1.0, math.radians(WRIST_BEND) / max(angle, 1e-5))).normalized()
                n = (gm @ Vector((1, 0, 0)).cross(u)) * sign
                n = (n - h * n.dot(h)).normalized()
                z = n * PALM_SIGN[side]
                rot = Matrix((h.cross(z), h, z)).transposed()
                wrist_goal = grip_centre(side) - rot @ fist
                wrist_t[side].location = wrist_goal
            bpy.context.view_layer.update()
            miss = (arm.matrix_world @ pbones[f"{side}_Hand"].head - wrist_goal).length
            if miss > 0.01:
                print(f"reach {side} frame {frame}: wrist misses the handle by {miss:.3f}")
            rot = rot.to_quaternion()
            if frame > 0 and rot.dot(hand_o[side].rotation_quaternion) < 0:
                rot.negate()
            hand_o[side].rotation_quaternion = rot
            # Roll of the hand about the forearm (angle from the natural palm side to the solved one), spread
            # over the twist bones (Twist02 is a child of Twist01) so the wrist skin turns gradually.
            flat = n - f_dir * n.dot(f_dir)
            roll = math.atan2(f_dir.dot(_palm.cross(flat)), _palm.dot(flat))
            roll = max(-MAX_ROLL, min(MAX_ROLL, roll))
            worst[side] = max(worst[side], abs(roll))
            for bone in (f"{side}_ForearmTwist01", f"{side}_ForearmTwist02"):
                pbones[bone].rotation_quaternion = Quaternion((0, 1, 0), roll * TWIST_SHARE)
                pbones[bone].keyframe_insert("rotation_quaternion", frame=frame)
            wrist_t[side].keyframe_insert("location", frame=frame)
            hand_o[side].keyframe_insert("rotation_quaternion", frame=frame)
    print("worst hand roll (deg):", {k: round(math.degrees(v)) for k, v in worst.items()})


solve_hands()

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
