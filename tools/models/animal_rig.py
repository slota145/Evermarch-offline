"""Skeleton, skin weights and animation clips for the animals of gen_animals.py (D-314).

The builder tags every face with a bone and remembers where each bone starts and ends (Builder.joints), so the
skeleton needs no numbers of its own. Clips are tables in animal_clips.py: keys per bone as (time 0..1,
(pitch, yaw, roll) in degrees). The angles turn the bone about the MODEL's axes as its parent carries them:
pitch + = nose up / a leg swings forward / a tail goes down, yaw + = to the animal's left, roll + = leans to
its left. "front_upper" keys both sides (yaw and roll mirrored on the right), "front_upper_l" one side.
"root@loc": metres (x = to its left, y = BACK, z = up), "<bone>@scale": bone axes (y runs along the bone).
"""
import math

import bpy
from mathutils import Matrix, Vector

FPS = 30
PARENT = {"root": None, "spine": "root", "chest": "spine", "neck": "chest", "head": "neck", "ear_l": "head",
          "ear_r": "head", "tail": "root"}
for _side in "lr":
    PARENT.update({"front_upper_" + _side: "chest", "front_lower_" + _side: "front_upper_" + _side,
                   "front_foot_" + _side: "front_lower_" + _side, "hind_upper_" + _side: "root",
                   "hind_lower_" + _side: "hind_upper_" + _side, "hind_foot_" + _side: "hind_lower_" + _side})
SEAT = 0.5  # share of an upper leg, from its joint down, that fades into the body
SPINE_PIVOT = 0.4  # where the back bends, as a share of the way from the rump to the chest


def skeleton_points(joints):
    """Head and tail of every bone from the builder's joints: {bone: (head, tail)}."""
    pts = {name: (Vector(a), Vector(b)) for name, (a, b) in joints.items()}
    rump, chest = pts["spine"][0], pts["chest"][0]
    pivot = rump.lerp(chest, SPINE_PIVOT)
    hips = (pts["hind_upper_l"][0] + pts["hind_upper_r"][0]) / 2 if "hind_upper_l" in pts else rump
    hips.x = 0.0
    pts["root"] = (hips, pivot)
    pts["spine"] = (pivot, chest)
    for name in ("chest", "neck"):  # a trunk bone ends where the next one starts
        nxt = {"chest": "neck", "neck": "head"}[name]
        if nxt in pts:
            pts[name] = (pts[name][0], pts[nxt][0])
    return pts


def weights(bm, bone_layer, names, joints, passes=2):
    """Per vertex {bone: weight}: the bones of the faces around it, blurred along the edges so joints bend
    over a few rings; the back fades from the hips (root) into the spine bone."""
    bm.verts.index_update()
    acc = [dict() for _ in bm.verts]
    for f in bm.faces:
        name, area = names[f[bone_layer]], f.calc_area()
        for v in f.verts:
            acc[v.index][name] = acc[v.index].get(name, 0.0) + area
    for w in acc:
        total = sum(w.values()) or 1.0
        for name in w:
            w[name] /= total
    for _ in range(passes):
        new = []
        for v in bm.verts:
            near = [e.other_vert(v).index for e in v.link_edges]
            w = {name: 0.5 * x for name, x in acc[v.index].items()}
            for i in near:
                for name, x in acc[i].items():
                    w[name] = w.get(name, 0.0) + 0.5 * x / len(near)
            new.append(w if near else acc[v.index])
        acc = new
    rump, chest = Vector(joints["spine"][0]), Vector(joints["chest"][0])
    axis = chest - rump
    for v in bm.verts:
        w = acc[v.index]
        if "spine" in w:
            t = (v.co - rump).dot(axis) / axis.length_squared
            share = min(1.0, max(0.0, (t - 0.1) / 0.6))
            share = share * share * (3 - 2 * share)
            w["root"] = w.get("root", 0.0) + w["spine"] * (1 - share)
            w["spine"] *= share
        for name in list(w):  # the top of a leg stays seated in the body: it fades into the bone above it
            if name.startswith(("front_upper", "hind_upper")) and name in joints:
                a, b = Vector(joints[name][0]), Vector(joints[name][1])
                t = min(1.0, max(0.0, (v.co - a).dot(b - a) / (b - a).length_squared / SEAT))
                keep = t * t * (3 - 2 * t)
                above = PARENT[name]
                w[above] = w.get(above, 0.0) + w[name] * (1 - keep)
                w[name] *= keep
        top = sorted(w.items(), key=lambda x: -x[1])[:4]
        total = sum(x for _, x in top)
        acc[v.index] = {name: x / total for name, x in top if x / total > 0.01}
    return acc


def rig(obj, joints, vertex_weights):
    """Armature for obj (bones from joints), vertex groups from vertex_weights. Returns the armature object."""
    pts = skeleton_points(joints)
    print("  joints (m): " + "  ".join("%s %.2f/%.2f/%.2f" % (n, *pts[n][0]) for n in PARENT if n in pts and not n.endswith("_r")))
    data = bpy.data.armatures.new(obj.name + "_Rig")
    arm = bpy.data.objects.new(obj.name + "_Rig", data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name in PARENT:
        if name not in pts:
            continue
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = pts[name]
        if (eb.tail - eb.head).length < 0.01:
            eb.tail = eb.head + Vector((0, -0.02, 0))
    for name in PARENT:
        if name in data.edit_bones and PARENT[name]:
            eb = data.edit_bones[name]
            eb.parent = data.edit_bones[PARENT[name]]
            eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {}
    for i, w in enumerate(vertex_weights):
        for name, x in w.items():
            if name not in groups:
                groups[name] = obj.vertex_groups.new(name=name)
            groups[name].add([i], x, "REPLACE")
    obj.parent = arm
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    return arm


# ---------------------------------------------------------------------------------------------------------
# Clips

def _sample(keys, t, loop):
    """Value at t (0..1) of keys [(time, tuple)]: a smooth curve through the keys (periodic for a loop)."""
    keys = sorted(keys)
    if len(keys) == 1:
        return keys[0][1]
    if loop:
        keys = [k for k in keys if k[0] < 1.0]
        span = ([(k[0] - 1.0, k[1]) for k in keys[-2:]] + keys + [(k[0] + 1.0, k[1]) for k in keys[:2]])
        t %= 1.0
    else:
        span = [keys[0]] + keys + [keys[-1]]
        t = min(max(t, keys[0][0]), keys[-1][0])
    for i in range(1, len(span) - 2):
        (t0, p0), (t1, p1), (t2, p2), (t3, p3) = span[i - 1], span[i], span[i + 1], span[i + 2]
        if t1 <= t <= t2 and t2 > t1:
            u, h = (t - t1) / (t2 - t1), t2 - t1
            out = []
            for a, b, c, d in zip(p0, p1, p2, p3):
                m1 = 0.5 * ((c - b) / h + ((b - a) / (t1 - t0) if t1 > t0 else 0.0)) * h
                m2 = 0.5 * ((c - b) / h + ((d - c) / (t3 - t2) if t3 > t2 else 0.0)) * h
                if not loop and i == 1:
                    m1 = 0.0
                if not loop and i == len(span) - 3:
                    m2 = 0.0
                if (c - b) * m1 < 0:  # no swing back before leaving a key
                    m1 = 0.0
                if (c - b) * m2 < 0:
                    m2 = 0.0
                out.append((2 * u ** 3 - 3 * u ** 2 + 1) * b + (u ** 3 - 2 * u ** 2 + u) * m1
                           + (-2 * u ** 3 + 3 * u ** 2) * c + (u ** 3 - u ** 2) * m2)
            return tuple(out)
    return span[-2][1]


def _delta(pitch, yaw, roll):
    return (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(-pitch), 3, "X")
            @ Matrix.Rotation(math.radians(roll), 3, "Y"))


def _tracks(clip, bones):
    """Clip keys spread over the real bones: {(bone, channel): (keys, lag)}."""
    out = {}
    lags = clip.get("lag", {})
    for key, keys in clip["keys"].items():
        name, _, channel = key.partition("@")
        channel = channel or "rot"
        for bone, mirror in ((name, False),) if name in bones else ((name + "_l", False), (name + "_r", True)):
            if bone not in bones or ((bone, channel) in out and name not in bones):
                continue  # a side's own keys win over the pair's
            ks = [(t, (v[0], -v[1], -v[2])) if mirror and channel == "rot" else (t, tuple(v)) for t, v in keys]
            lag = next((x for prefix, x in lags.items() if bone.startswith(prefix) and bone.endswith("_r")), 0.0)
            out[(bone, channel)] = (ks, lag)
    for key in clip["keys"]:  # one-sided keys given after the pair's
        name, _, channel = key.partition("@")
        if name in bones and name[-2:] in ("_l", "_r"):
            out[(name, channel or "rot")] = ([(t, tuple(v)) for t, v in clip["keys"][key]], 0.0)
    return out


def bake(arm, name, clip):
    """One clip as an action on the armature, a key on every frame."""
    frames = max(2, int(round(clip["length"] * FPS)))
    loop = clip.get("loop", False)
    action = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = action
    rest = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
    tracks = _tracks(clip, rest)
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for name in rest:  # every bone is keyed in every clip: none keeps the pose of the clip played before
        tracks.setdefault((name, "rot"), ([(0.0, (0.0, 0.0, 0.0))], 0.0))
    tracks.setdefault(("root", "loc"), ([(0.0, (0.0, 0.0, 0.0))], 0.0))
    for f in range(frames + 1):
        t = f / frames
        for (bone, channel), (keys, lag) in tracks.items():
            pb = arm.pose.bones[bone]
            tt = (t - lag) % 1.0 if loop else max(0.0, t - lag)
            v = _sample(keys, tt, loop)
            if channel == "rot":
                r = rest[bone]
                pb.rotation_quaternion = (r.inverted() @ _delta(*v) @ r).to_quaternion()
                pb.keyframe_insert("rotation_quaternion", frame=f)
            elif channel == "loc":
                pb.location = rest[bone].inverted() @ Vector(v)
                pb.keyframe_insert("location", frame=f)
            elif channel == "scale":
                pb.scale = v
                pb.keyframe_insert("scale", frame=f)
    _plant(arm, action, frames, rest["root"])
    for fc in action.fcurves:  # neighbouring quaternions on the same side, straight lines between frames
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    _same_side(action)
    action.frame_range = (0, frames)
    action.use_frame_range = True
    return action


def _plant(arm, action, frames, root_rest):
    """Nothing sinks into the ground: on every frame the body is lifted by as much as its lowest point (ears
    and tail aside) is under z = 0. So a clip may ask for a body lower than its legs allow: the feet land."""
    obj = next(o for o in arm.children if o.type == "MESH")
    soft = {g.index for g in obj.vertex_groups if g.name.startswith(("ear", "tail"))}
    body = [v.index for v in obj.data.vertices if not any(g.group in soft and g.weight > 0.3 for g in v.groups)]
    curves = [action.fcurves.find('pose.bones["root"].location', index=i) for i in range(3)]
    scene = bpy.context.scene
    for f in range(frames + 1):
        scene.frame_set(f)
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        low = min(mesh.vertices[i].co.z for i in body)
        if low < 0:
            lift = root_rest.inverted() @ Vector((0, 0, -low))
            for fc, x in zip(curves, lift):
                fc.keyframe_points[f].co[1] += x
    for fc in curves:
        fc.update()


def _same_side(action):
    groups = {}
    for fc in action.fcurves:
        if fc.data_path.endswith("rotation_quaternion"):
            groups.setdefault(fc.data_path, []).append(fc)
    for fcs in groups.values():
        fcs.sort(key=lambda fc: fc.array_index)
        prev = None
        for i in range(len(fcs[0].keyframe_points)):
            q = [fc.keyframe_points[i].co[1] for fc in fcs]
            if prev and sum(a * b for a, b in zip(q, prev)) < 0:
                q = [-x for x in q]
                for fc, x in zip(fcs, q):
                    fc.keyframe_points[i].co[1] = x
            prev = q


def reset(arm):
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)


def animate(arm, clips):
    """Bakes every clip and lays them on NLA tracks (one glTF animation each). Returns {name: action}."""
    actions = {}
    for name, clip in clips.items():
        reset(arm)
        actions[name] = bake(arm, name, clip)
    arm.animation_data.action = None
    reset(arm)
    for name, action in actions.items():
        track = arm.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, action)
        track.mute = True
    return actions


# ---------------------------------------------------------------------------------------------------------
# Previews

def posed_copies(obj, arm, actions, clips, columns):
    """Frozen copies of obj: one row per clip, `columns` moments of it. Returns [(row, column, object)]."""
    out = []
    scene = bpy.context.scene
    for tr in arm.animation_data.nla_tracks:
        tr.mute = True
    for r, (name, action) in enumerate(actions.items()):
        reset(arm)
        arm.animation_data.action = action
        frames = int(action.frame_range[1])
        for c in range(columns):
            f = frames * c / (columns if clips[name].get("loop") else columns - 1)
            scene.frame_set(int(f), subframe=f - int(f))
            dg = bpy.context.evaluated_depsgraph_get()
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
            o = bpy.data.objects.new("%s_%s_%d" % (obj.name, name, c), mesh)
            bpy.context.collection.objects.link(o)
            out.append((r, c, o))
    arm.animation_data.action = None
    reset(arm)
    scene.frame_set(0)
    return out


def _stage(width, height, ortho, cam_z):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.42, 0.42, 1)
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 2.6
    sun.rotation_euler = (math.radians(55), 0, math.radians(-35))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho
    cam.location = (0, -20, cam_z)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.view_settings.view_transform = "Standard"
    return cam


SIDE_VIEW = Matrix.Rotation(math.radians(-90), 4, "Z")
GAME_VIEW = Matrix.Rotation(math.radians(55), 4, "X") @ Matrix.Rotation(math.radians(-50), 4, "Z")


def render_sheet(path, obj, arm, actions, clips, columns=8, view=SIDE_VIEW):
    """Contact sheet: a row per clip, `columns` moments, seen from the animal's left (or `view`)."""
    size = max(obj.dimensions) * 1.5
    copies = posed_copies(obj, arm, actions, clips, columns)
    copies_extra = []
    obj.hide_render = True
    rows = len(actions)
    ground = bpy.data.materials.new("Ground")
    ground.diffuse_color = (0.2, 0.2, 0.2, 1)
    ground.use_nodes = True
    ground.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)
    for r, c, o in copies:
        o.matrix_world = Matrix.Translation(((c - (columns - 1) / 2) * size, 0, -r * size)) @ view
        bpy.ops.mesh.primitive_cube_add(size=1.0)  # the ground: what sinks into it shows
        slab = bpy.context.active_object
        slab.data.materials.append(ground)
        slab.matrix_world = o.matrix_world @ Matrix.Translation((0, 0, -0.004)) @ Matrix.Diagonal((size * 0.5, size * 0.62, 0.008, 1))
        copies_extra.append(slab)
    _stage(3200, int(3200 * rows / columns), size * columns, size * 0.4 - (rows - 1) * size / 2)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in [x[2] for x in copies] + copies_extra:
        bpy.data.objects.remove(o)
    obj.hide_render = False
    print("rendered", path, "rows:", ", ".join(actions))


def render_movie(folder, obj, arm, actions, clips):
    """Frames of every clip (side view and game camera next to each other) as folder/<clip>_%03d.png."""
    import os
    os.makedirs(folder, exist_ok=True)
    size = max(obj.dimensions) * 1.7
    scene = bpy.context.scene
    obj.hide_render = True
    _stage(640, 320, size * 2, size * 0.35)
    scene.cycles.samples = 12
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    floor = bpy.context.active_object
    floor.matrix_world = Matrix.Translation((size / 2, 0, 0)) @ GAME_VIEW @ Matrix.Diagonal((size * 0.9, size * 0.9, 1, 1))
    for name, action in actions.items():
        reset(arm)
        arm.animation_data.action = action
        for f in range(int(action.frame_range[1]) + (0 if clips[name].get("loop") else 1)):
            scene.frame_set(f)
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            pair = []
            for at in (Matrix.Translation((-size / 2, 0, 0)) @ SIDE_VIEW, Matrix.Translation((size / 2, 0, 0)) @ GAME_VIEW):
                o = bpy.data.objects.new("frame", mesh)
                bpy.context.collection.objects.link(o)
                o.matrix_world = at
                pair.append(o)
            scene.render.filepath = os.path.join(folder, "%s_%03d.png" % (name, f))
            bpy.ops.render.render(write_still=True)
            for o in pair:
                bpy.data.objects.remove(o)
            bpy.data.meshes.remove(mesh)
    print("frames in", folder)
