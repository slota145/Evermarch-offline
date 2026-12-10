"""Copy the animation clips of a Tripo-rigged glb onto an already open character (e.g. a fit_armor.py .blend).

Both must use the same Tripo biped skeleton (identical bone names). When the clip's rest pose matches the
target's (fit_armor.py output keeps the body's own armature, make_body_variant.py keeps bone rolls), the
clip is used as is. Otherwise (another Tripo rig: same bones, different rolls and proportions) it is baked:
every frame each target bone gets the source bone's armature-space rotation relative to its rest, and the
Hip translation is scaled by the ratio of hip heights.

Usage:
  blender -b fitted.blend -P add_animations.py -- out.glb clip.glb [clip.glb ...] [--blend out.blend]
      [--in-place walk,run] [--tools Tool_Axe=axe.glb,Tool_Pickaxe=pickaxe.glb]

Each clip file (e.g. a Tripo retarget clip) may hold one or more animations; a file holding exactly one
names it after the file (walk.glb -> "walk").
--in-place: for these looping clips remove the linear drift of the root bone (Tripo locomotion moves the
Hip forward) and its starting horizontal offset; the game moves the character itself, and the clip then loops seamlessly.
--tools: tool meshes from prepare_tool.py (modelled in tool-socket space) bound to the "Tool" bone that the
tool clips of make_tool_anims.py animate; the bone is added to the character when a clip brings it. Each tool
becomes its own mesh object, so the game shows the one in use.
"""
import os
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT_BONE = "Hip"


def take_opt(name):
    if name not in argv:
        return None
    i = argv.index(name)
    value = argv[i + 1]
    del argv[i:i + 2]
    return value


BLEND = take_opt("--blend")
IN_PLACE = set((take_opt("--in-place") or "").split(",")) - {""}
TOOLS = [t.split("=") for t in (take_opt("--tools") or "").split(",") if t]
OUT, CLIPS = argv[0], argv[1:]
TOOL_BONE, TOOL_PARENT = "Tool", "R_Hand"

REST_TOLERANCE = 0.035  # radians (2 degrees) of rest-pose difference treated as "same skeleton"
LOCATION_BONES = {"BoneRoot", ROOT_BONE, TOOL_BONE}

target = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")


def depth(bone) -> int:
    d = 0
    while bone.parent:
        bone, d = bone.parent, d + 1
    return d


def rest_difference(src) -> float:
    worst = 0.0
    for b in target.data.bones:
        sb = src.data.bones.get(b.name)
        if sb:
            diff = sb.matrix_local.to_quaternion().rotation_difference(b.matrix_local.to_quaternion())
            worst = max(worst, diff.angle)
    return worst


def ensure_tool_bone(src):
    """Give the target the clip's tool socket bone: same place relative to the right hand, same orientation in
    armature space (all these characters stand in the same rest pose, only bone rolls differ)."""
    if TOOL_BONE in target.data.bones or TOOL_BONE not in src.data.bones:
        return
    sb = src.data.bones[TOOL_BONE]
    shift = target.data.bones[TOOL_PARENT].head_local - src.data.bones[TOOL_PARENT].head_local
    head, y_axis, z_axis = sb.head_local + shift, sb.matrix_local.col[1].to_3d(), sb.matrix_local.col[2].to_3d()
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.mode_set(mode="EDIT")
    eb = target.data.edit_bones.new(TOOL_BONE)
    eb.head, eb.tail = head, head + y_axis * sb.length
    eb.align_roll(z_axis)
    eb.parent = target.data.edit_bones[TOOL_PARENT]
    bpy.ops.object.mode_set(mode="OBJECT")
    target.pose.bones[TOOL_BONE].rotation_mode = "QUATERNION"


def bake(src, act):
    """Re-express act (posing src) on the target skeleton; returns a new action."""
    src.animation_data.action = act
    tb = sorted((b for b in target.data.bones if b.name in src.data.bones), key=depth)
    rest_t = {b.name: b.matrix_local for b in tb}
    swap = {b.name: src.data.bones[b.name].matrix_local.to_quaternion().inverted() @
            b.matrix_local.to_quaternion() for b in tb}
    hip_scale = rest_t[ROOT_BONE].translation.z / src.data.bones[ROOT_BONE].matrix_local.translation.z
    f0, f1 = (int(round(x)) for x in act.frame_range)
    keys = {b.name: {"rot": [], "loc": []} for b in tb}
    sc = bpy.context.scene
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        posed = {}
        for b in tb:
            sp = src.pose.bones[b.name].matrix
            rot = (sp.to_quaternion() @ swap[b.name]).to_matrix().to_4x4()
            parent = b.parent.name if b.parent and b.parent.name in posed else None
            local_rest = rest_t[parent].inverted() @ rest_t[b.name] if parent else rest_t[b.name]
            if b.name == TOOL_BONE:  # keeps its place in the (re-expressed) hand
                hand = src.pose.bones[TOOL_PARENT].matrix
                posed[b.name] = posed[parent] @ swap[parent].inverted().to_matrix().to_4x4() @ hand.inverted() @ sp
            else:
                if b.name in LOCATION_BONES or parent is None:
                    head = sp.translation * hip_scale
                else:
                    head = (posed[parent] @ local_rest).translation
                posed[b.name] = Matrix.Translation(head) @ rot
            basis = local_rest.inverted() @ (posed[parent].inverted() if parent else Matrix()) @ posed[b.name]
            q = basis.to_quaternion()
            prev = keys[b.name]["rot"]
            if prev and prev[-1].dot(q) < 0:
                q.negate()
            prev.append(q)
            keys[b.name]["loc"].append(basis.translation.copy())
    new = bpy.data.actions.new(act.name)
    for name, k in keys.items():
        channels = [("rotation_quaternion", 4, k["rot"])]
        if name in LOCATION_BONES:
            channels.append(("location", 3, k["loc"]))
        for prop, size, values in channels:
            for i in range(size):
                fc = new.fcurves.new(f'pose.bones["{name}"].{prop}', index=i, action_group=name)
                fc.keyframe_points.add(len(values))
                fc.keyframe_points.foreach_set("co", [c for n, v in enumerate(values) for c in (f0 + n, v[i])])
                fc.update()
    return new


for pb in target.pose.bones:
    pb.rotation_mode = "QUATERNION"
new_actions = []
for path in CLIPS:
    before_objs = set(bpy.data.objects)
    before_actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    acts = [a for a in bpy.data.actions if a not in before_actions]
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    src = next((o for o in new_objs if o.type == "ARMATURE"), None)
    if src:
        ensure_tool_bone(src)
    if src and rest_difference(src) > REST_TOLERANCE:
        baked = [bake(src, a) for a in acts]
        for a in acts:
            bpy.data.actions.remove(a)
        acts = baked
        print(f"{os.path.basename(path)}: rest pose differs, baked onto target skeleton")
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    if len(acts) == 1:
        acts[0].name = os.path.splitext(os.path.basename(path))[0]
    new_actions += acts

missing = set()
bone_names = {b.name for b in target.data.bones}
root_axes = target.data.bones[ROOT_BONE].matrix_local.to_3x3()


def make_in_place(act):
    """Remove the root bone's drift over the clip and its starting horizontal (armature XY) offset."""
    curves = {fc.array_index: fc for fc in act.fcurves
              if fc.data_path == f'pose.bones["{ROOT_BONE}"].location' and len(fc.keyframe_points) >= 2}
    if len(curves) != 3:
        return
    start = Vector([curves[i].keyframe_points[0].co[1] for i in range(3)])
    end = Vector([curves[i].keyframe_points[-1].co[1] for i in range(3)])
    flat = root_axes @ start
    flat.z = 0.0
    offset = root_axes.inverted() @ flat
    for i, fc in curves.items():
        k = fc.keyframe_points
        t0, t1 = k[0].co[0], k[-1].co[0]
        for kp in k:
            d = offset[i] + (end[i] - start[i]) * (kp.co[0] - t0) / (t1 - t0)
            kp.co[1] -= d
            kp.handle_left[1] -= d
            kp.handle_right[1] -= d
    print(f"clip {act.name}: root drift removed")


for act in new_actions:
    act.use_fake_user = True
    if act.name in IN_PLACE:
        make_in_place(act)
    for fc in act.fcurves:
        if fc.data_path.startswith('pose.bones["'):
            bone = fc.data_path.split('"')[1]
            if bone not in bone_names:
                missing.add(bone)
    print(f"clip {act.name}: frames {act.frame_range[0]:.0f}-{act.frame_range[1]:.0f}")
if missing:
    print("bones missing in target:", sorted(missing))

# One NLA track per clip so the glTF exporter writes every clip as a separate animation.
target.animation_data_create()
target.animation_data.action = None
for t in list(target.animation_data.nla_tracks):
    target.animation_data.nla_tracks.remove(t)
for act in new_actions:
    track = target.animation_data.nla_tracks.new()
    track.name = act.name
    strip = track.strips.new(act.name, int(act.frame_range[0]), act)
    track.mute = True

# Tool meshes ride on the tool socket bone (skinned to it, like the armor parts are to the body bones).
for name, path in TOOLS:
    if TOOL_BONE not in target.data.bones:
        print("no tool bone in the clips, tools skipped")
        break
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.data.objects if o not in before_objs and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    tool = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in [o for o in bpy.data.objects if o not in before_objs and o is not tool]:
        bpy.data.objects.remove(o, do_unlink=True)
    tool.name = tool.data.name = name
    tool.data.transform(target.matrix_world @ target.data.bones[TOOL_BONE].matrix_local)
    group = tool.vertex_groups.new(name=TOOL_BONE)
    group.add(range(len(tool.data.vertices)), 1.0, "REPLACE")
    tool.parent = target
    tool.modifiers.new("Armature", "ARMATURE").object = target
    print("tool", name, len(tool.data.polygons), "faces")

if BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.context.scene.objects:
    o.hide_set(False)
    o.select_set(o.type in {"ARMATURE", "MESH"})
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True)
print("saved", OUT)
