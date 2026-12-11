"""Retarget a Mixamo animation (FBX, mixamorig skeleton) onto our Tripo biped and save it as a clip.

Usage:
  blender -b -P retarget_mixamo.py -- body.glb anim.fbx out_clip.glb [--name idle] [--preview out.png]

The clip file holds the body and one action named --name (default: the file name), in the format
add_animations.py reads (rest pose = body.glb's, so the clip is used as is).

How bones are matched, per mapped bone and frame, in world space (Mixamo faces -Y, ours +X, so the
source is first turned 90 degrees about Z):
- torso, legs, neck, head: the source bone's rotation relative to its rest is applied to ours
  (both rest poses stand straight);
- arms and fingers: Mixamo rests in a T-pose and ours in an A-pose, so the source rest is first swung
  until each bone points where ours points; the clip then moves our arm the way the source moves away
  from that aligned rest (arms hang at the sides when the source's arms hang at the sides).
Unmapped bones (pelvis, twist and share bones) keep their rest relative to their parent. The hips move
by the source hip offset scaled by the ratio of hip heights.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
BODY, FBX, OUT = argv[:3]
opts = {argv[i]: argv[i + 1] for i in range(3, len(argv) - 1, 2)}
NAME = opts.get("--name", os.path.splitext(os.path.basename(OUT))[0])
PREVIEW = opts.get("--preview")

TORSO = {"Hips": "Hip", "Spine": "Waist", "Spine1": "Spine01", "Spine2": "Spine02", "Neck": "NeckTwist01",
         "Head": "Head"}
ARMS, LEGS = {}, {}
for m, o in (("Left", "L"), ("Right", "R")):
    LEGS.update({f"{m}UpLeg": f"{o}_Thigh", f"{m}Leg": f"{o}_Calf", f"{m}Foot": f"{o}_Foot",
                 f"{m}ToeBase": f"{o}_ToeBase"})
    ARMS.update({f"{m}Shoulder": f"{o}_Clavicle", f"{m}Arm": f"{o}_Upperarm", f"{m}ForeArm": f"{o}_Forearm",
                 f"{m}Hand": f"{o}_Hand"})
    for mf, of in (("Thumb", "Thumb"), ("Index", "Index"), ("Middle", "Mid"), ("Ring", "Ring"), ("Pinky", "Pinky")):
        for i in (1, 2, 3):
            ARMS[f"{m}Hand{mf}{i}"] = f"{o}_{of}{i}"
TURN = Matrix.Rotation(math.radians(90), 3, "Z")  # Mixamo world -> ours

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=BODY)
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:
    bpy.data.objects.remove(o)
tgt = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=FBX)
src_objs = [o for o in bpy.data.objects if o not in before]
src = next(o for o in src_objs if o.type == "ARMATURE")
act = src.animation_data.action
f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
sc = bpy.context.scene


def sbone(name):
    return src.pose.bones.get("mixamorig:" + name)


mapping = {**TORSO, **LEGS, **ARMS}
mapping = {s: t for s, t in mapping.items() if sbone(s) and t in tgt.data.bones}
tw = tgt.matrix_world
t_rest = {b.name: tw @ b.matrix_local for b in tgt.data.bones}
offset = {}  # target bone -> constant offset K (target world = turned source world @ K)
for s, t in mapping.items():
    srest = TURN @ (src.matrix_world @ src.data.bones["mixamorig:" + s].matrix_local).to_3x3().normalized()
    trest = t_rest[t].to_3x3().normalized()
    if s in ARMS:
        srest = srest.col[1].rotation_difference(trest.col[1]).to_matrix() @ srest
    offset[t] = srest.inverted() @ trest

src_hip_rest = src.matrix_world @ src.data.bones["mixamorig:Hips"].head_local
scale = t_rest["Hip"].translation.z / src_hip_rest.z


def depth(b):
    d = 0
    while b.parent:
        b, d = b.parent, d + 1
    return d


order = sorted(tgt.data.bones, key=depth)
inv_tw = tw.inverted()
new = bpy.data.actions.new(NAME)
tgt.animation_data_create()
tgt.animation_data.action = new
for pb in tgt.pose.bones:
    pb.rotation_mode = "QUATERNION"

for f in range(f0, f1 + 1):
    sc.frame_set(f)
    posed = {}
    for b in order:
        rest = t_rest[b.name]
        if b.parent:
            parent_rest = t_rest[b.parent.name]
            head = posed[b.parent.name] @ (parent_rest.inverted() @ rest.translation)
            follow = posed[b.parent.name].to_3x3().normalized() @ parent_rest.to_3x3().normalized().inverted() \
                @ rest.to_3x3().normalized()
        else:
            head, follow = rest.translation, rest.to_3x3().normalized()
        rot = follow
        s = next((k for k, v in mapping.items() if v == b.name), None)
        if s:
            rot = TURN @ (src.matrix_world @ sbone(s).matrix).to_3x3().normalized() @ offset[b.name]
        if b.name == "Hip":
            now = src.matrix_world @ sbone("Hips").matrix.translation
            head = rest.translation + TURN @ (now - src_hip_rest) * scale
        posed[b.name] = Matrix.Translation(head) @ rot.to_4x4()
    for b in order:
        pb = tgt.pose.bones[b.name]
        local_rest = (t_rest[b.parent.name].inverted() @ t_rest[b.name]) if b.parent else t_rest[b.name]
        local_now = (posed[b.parent.name].inverted() @ posed[b.name]) if b.parent else posed[b.name]
        basis = local_rest.inverted() @ local_now
        pb.rotation_quaternion = basis.to_quaternion()
        pb.keyframe_insert("rotation_quaternion", frame=f - f0)
        if b.name == "Hip":
            pb.location = basis.translation
            pb.keyframe_insert("location", frame=f - f0)

for o in src_objs:
    bpy.data.objects.remove(o)
for a in [a for a in bpy.data.actions if a != new]:
    bpy.data.actions.remove(a)
sc.frame_start, sc.frame_end = 0, f1 - f0
print(f"{NAME}: {f1 - f0 + 1} frames, {len(mapping)} bones mapped, hip scale {scale:.3f}")
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_animations=True)

if PREVIEW:
    import numpy as np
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
    cam.data.ortho_scale = 1.15
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 380, 520
    cells = []
    for d in ((1, 0, 0.05), (0, -1, 0.05)):
        row = []
        for f in (0, (f1 - f0) // 4, (f1 - f0) // 2, 3 * (f1 - f0) // 4):
            sc.frame_set(f)
            dv = Vector(d).normalized()
            cam.location = Vector((0, 0, 0.5)) + dv * 4
            cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = PREVIEW + "_t.png"
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(sc.render.filepath)
            px = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            row.append(px.reshape(im.size[1], im.size[0], 4).copy())
            bpy.data.images.remove(im)
        cells.append(np.concatenate(row, axis=1))
    sheet = np.concatenate(cells[::-1], axis=0)
    out = bpy.data.images.new("s", sheet.shape[1], sheet.shape[0])
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = PREVIEW
    out.file_format = "PNG"
    out.save()
