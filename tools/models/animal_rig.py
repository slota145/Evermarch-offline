"""Skeleton, skin weights and animation clips for the animals of gen_animals.py (D-314).

The builder tags every face with a bone and remembers where each bone starts and ends (Builder.joints), so the
skeleton needs no numbers of its own. Clips are tables in animal_clips.py: keys per bone as (time 0..1,
(pitch, yaw, roll) in degrees). The angles turn the bone about the MODEL's axes as its parent carries them:
pitch + = nose up / a leg swings forward / a tail goes down, yaw + = to the animal's left, roll + = leans to
its left. "front_upper" keys both sides (yaw and roll mirrored on the right), "front_upper_l" one side.
"root@loc": metres (x = to its left, y = BACK, z = up), "<bone>@scale": bone axes (y runs along the bone).
"<bone>@reach": a point in the model's space the bone is led to (humanoids: see humanoid_rig.hold); "<bone>@grip" and
"<bone>@edge": the handle's direction in that fist and where its working side faces (humanoid_rig.hold).
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

FPS = 30
PARENT = {"root": None, "spine": "root", "chest": "spine", "neck": "chest", "head": "neck", "ear_l": "head",
          "ear_r": "head", "tail": "root"}
for _side in "lr":
    PARENT.update({"front_upper_" + _side: "chest", "front_lower_" + _side: "front_upper_" + _side,
                   "front_foot_" + _side: "front_lower_" + _side, "hind_upper_" + _side: "root",
                   "hind_lower_" + _side: "hind_upper_" + _side, "hind_foot_" + _side: "hind_lower_" + _side})
JOIN = 0.35  # share of a swing over which the pose at lift-off fades out and the pose at landing fades in
SEAT = 0.6  # share of an upper leg, from its joint down, that fades into the body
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


def weights(bm, bone_layer, names, joints, passes=4):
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
    throat = Vector(joints["neck"][0])
    neck = Vector(joints["neck"][1]) - throat
    for v in bm.verts:
        w = acc[v.index]
        if "spine" in w:
            t = (v.co - rump).dot(axis) / axis.length_squared
            share = min(1.0, max(0.0, (t - 0.1) / 0.6))
            share = share * share * (3 - 2 * share)
            w["root"] = w.get("root", 0.0) + w["spine"] * (1 - share)
            w["spine"] *= share
        if "neck" in w and neck.length > 0.2:  # a long neck bends along its length, not in one crease at its base
            share = min(1.0, max(0.0, (v.co - throat).dot(neck) / neck.length_squared / 0.7))
            share = share * share * (3 - 2 * share)
            w["chest"] = w.get("chest", 0.0) + w["neck"] * (1 - share)
            w["neck"] *= share
        for name in list(w):  # the top of a leg stays seated in the body: it fades into the bone above it
            if name.startswith(("front_upper", "hind_upper")) and name in joints:
                a, b = Vector(joints[name][0]), Vector(joints[name][1])
                t = min(1.0, (v.co - a).length / (b - a).length / SEAT)  # by distance from the joint it turns about
                keep = t * t * (3 - 2 * t)
                above = PARENT[name]
                w[above] = w.get(above, 0.0) + w[name] * (1 - keep)
                w[name] *= keep
        top = sorted(w.items(), key=lambda x: -x[1])[:4]
        total = sum(x for _, x in top)
        acc[v.index] = {name: x / total for name, x in top if x / total > 0.01}
    return acc


SOLES = {}  # lower leg bone -> the front end of its sole at rest (see soles); empty: the bone's own end is the toe


def soles(obj, arm, height=0.03):
    """For an animal that walks on the whole sole (bear): the paw reaches well past the end of its bone, so
    the point to pin to the ground and to roll over is the front end of the sole, taken from the mesh
    (vertices lower than `height`)."""
    names = [g.name for g in obj.vertex_groups]
    out = {}
    for bone in arm.data.bones:
        if "_lower_" not in bone.name or bone.name.replace("lower", "foot") in arm.data.bones:
            continue
        mine = [v.co for v in obj.data.vertices if v.groups and names[max(v.groups, key=lambda g: g.weight).group] == bone.name and v.co.z < height]
        if mine:
            out[bone.name] = Vector((0.0, min(p.y for p in mine), 0.0))
    return out


def soften(mesh, vertex_weights, bones, passes):
    """Blur the weights of `bones` only, along the edges of the finished mesh: a short thick neck (boar) packs
    its rings so close that the usual blur leaves a crease which tears when the head lifts."""
    near = [[] for _ in mesh.vertices]
    for e in mesh.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    acc = [dict(w) for w in vertex_weights]
    for _ in range(passes):
        new = []
        for i, w in enumerate(acc):
            share = sum(w.get(b, 0.0) for b in bones)
            around = [acc[k] for k in near[i]]
            if not around or share <= 0.0:
                new.append(w)
                continue
            mix = {b: 0.5 * w.get(b, 0.0) + 0.5 * sum(o.get(b, 0.0) for o in around) / len(around) for b in bones}
            total = sum(mix.values())
            out = {b: x for b, x in w.items() if b not in bones}
            if total > 0.0:
                out.update({b: x * share / total for b, x in mix.items() if x > 0.0})
            else:
                out.update({b: w[b] for b in bones if b in w})
            new.append(out)
        acc = new
    return acc


def rig(obj, joints, vertex_weights):
    """Armature for obj (bones from joints), vertex groups from vertex_weights. Returns the armature object."""
    pts = skeleton_points(joints)
    print("  joints (m): " + "  ".join("%s %.2f/%.2f/%.2f" % (n, *pts[n][0]) for n in PARENT if n in pts and not n.endswith("_r")))
    print("  legs at rest (degrees behind straight down, length cm): " + "  ".join("%s %.0f° %.0f" % (
        n, _flat(pts[n][1] - pts[n][0]), 100 * (pts[n][1] - pts[n][0]).length) for n in PARENT if n in pts and n.endswith("_l") and "ear" not in n))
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


HOLD = None  # hook: a rig with arms and standing legs fills it in (humanoid_rig.hold)


def bake(arm, name, clip, speed=None):
    """One clip as an action on the armature, a key on every frame. speed: how fast the animal moves while
    the clip plays (model metres a second): with it the clip's "stance" pins the feet to the ground."""
    frames = max(2, int(round(clip["length"] * FPS)))
    loop = clip.get("loop", False)
    arm.animation_data_create()
    arm.animation_data.action = None
    rest = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
    tracks = _tracks(clip, rest)
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for bone in rest:  # every bone is keyed in every clip: none keeps the pose of the clip played before
        tracks.setdefault((bone, "rot"), ([(0.0, (0.0, 0.0, 0.0))], 0.0))
    tracks.setdefault(("root", "loc"), ([(0.0, (0.0, 0.0, 0.0))], 0.0))
    poses, swings = [], []
    for f in range(frames + 1):
        t = f / frames
        for (bone, channel), (keys, lag) in tracks.items():
            pb = arm.pose.bones[bone]
            tt = (t - lag) % 1.0 if loop else max(0.0, t - lag)
            v = _sample(keys, tt, loop)
            if channel == "rot":
                r = rest[bone]
                pb.rotation_quaternion = (r.inverted() @ _delta(*v) @ r).to_quaternion()
            elif channel == "loc":
                pb.location = rest[bone].inverted() @ Vector(v)
            elif channel == "scale":
                pb.scale = v
        keyed = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones}
        pinned = _stance(arm, clip, t, speed, rest["root"]) if speed and clip.get("stance") else []
        reach = {bone: Vector(_sample(keys, (t - lag) % 1.0 if loop else max(0.0, t - lag), loop)) for (bone, channel), (keys, lag) in tracks.items() if channel == "reach"}
        grip = {bone: Vector(_sample(keys, (t - lag) % 1.0 if loop else max(0.0, t - lag), loop)) for (bone, channel), (keys, lag) in tracks.items() if channel == "grip"}
        clip["_edge"] = {bone: Vector(_sample(keys, (t - lag) % 1.0 if loop else max(0.0, t - lag), loop)) for (bone, channel), (keys, lag) in tracks.items() if channel == "edge"}
        if HOLD and (reach or grip or clip.get("pin")):  # feet that stay where they stand, hands led to points in space
            HOLD(arm, clip, t, reach, rest["root"], grip)
        swings.append((keyed, pinned))
        poses.append({pb.name: (pb.rotation_quaternion.copy(), pb.location.copy(), pb.scale.copy()) for pb in arm.pose.bones})
    if loop:
        _join_swing(poses, swings, frames)
    action = bpy.data.actions.new(name)
    arm.animation_data.action = action
    scaled = {bone for bone, channel in tracks if channel == "scale"}
    for f, pose in enumerate(poses):
        for pb in arm.pose.bones:
            pb.rotation_quaternion, pb.location, pb.scale = pose[pb.name]
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name == "root":
                pb.keyframe_insert("location", frame=f)
            if pb.name in scaled:
                pb.keyframe_insert("scale", frame=f)
    _plant(arm, action, frames, rest["root"])
    for fc in action.fcurves:  # neighbouring quaternions on the same side, straight lines between frames
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    _same_side(action)
    action.frame_range = (0, frames)
    action.use_frame_range = True
    return action


def _join_swing(poses, swings, frames):
    """A leg leaves the ground and lands in the pose its stance gave it, not in the keyed one: the difference
    between the two at lift-off fades over the first part of the swing, the one at landing grows over the last
    part. So the keys shape the swing and nothing snaps where the pinning starts or stops (a loop only)."""
    from mathutils import Quaternion
    same = Quaternion()
    legs = sorted({leg for _, pinned in swings for leg in pinned})
    for leg in legs:
        on = [leg in swings[f][1] for f in range(frames)]
        if all(on) or not any(on):
            continue
        for start in range(frames):  # every run of frames in the air
            if on[start] or not on[start - 1]:
                continue
            air = []
            f = start
            while not on[f % frames]:
                air.append(f % frames)
                f += 1
            left, landed = (start - 1) % frames, f % frames
            for part in ("upper", "lower", "foot"):
                bone = leg.replace("_", "_%s_" % part)
                if bone not in poses[left]:  # a leg of two parts: no foot bone
                    continue
                off_left = poses[left][bone][0] @ swings[left][0][bone].inverted()
                off_land = poses[landed][bone][0] @ swings[landed][0][bone].inverted()
                for j, k in enumerate(air):
                    v = (j + 1) / (len(air) + 1)
                    w_out, w_in = max(0.0, 1 - v / JOIN), max(0.0, 1 - (1 - v) / JOIN)
                    w_out, w_in = w_out * w_out * (3 - 2 * w_out), w_in * w_in * (3 - 2 * w_in)
                    q = same.slerp(off_left, w_out) @ same.slerp(off_land, w_in) @ poses[k][bone][0]
                    poses[k][bone] = (q, poses[k][bone][1], poses[k][bone][2])
    poses[frames] = dict(poses[0])


def _flat(v):
    """Angle of a direction in the side plane, degrees behind straight down."""
    return math.degrees(math.atan2(v.y, -v.z))


def _aim(pb, angle):
    """Turns a pose bone about the model's sideways axis until it points `angle` degrees behind straight down."""
    base = (pb.parent.matrix @ pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local).to_3x3()
    turn = Matrix.Rotation(math.radians(angle - _flat(base @ Vector((0, 1, 0)))), 3, "X")
    pb.rotation_quaternion = (base.inverted() @ turn @ base).to_quaternion()
    bpy.context.view_layer.update()


def _stance(arm, clip, t, speed, root_rest):
    """Feet on the ground stay on the ground: clip["stance"] = {"hind": dict(span=(from, to), mid=.., foot=(a, b))}.
    Over `span` of the clip the toe is pinned to a point of the ground that passes under the body at `speed`
    (`mid`: where the toe is at the middle of the span, metres behind the hip joint), the foot goes from `a` to
    `b` degrees of heel lift (0 = flat), and the upper and lower leg take the angles that reach it; the body
    comes down as far as the legs need; "spread" turns the standing leg out at the hip, degrees. Keys of those bones only count outside the span (_join_swing fits them to its ends). Returns the legs pinned. The right leg follows by the clip's "lag"."""
    bones = arm.pose.bones
    jobs = []
    for pair, spec in clip["stance"].items():
        for side in "lr":
            lag = clip.get("lag", {}).get(pair, 0.0) if side == "r" else 0.0
            t0, t1 = spec["span"]
            u = ((t - lag - t0) % 1.0) / (t1 - t0)
            if u >= 1.0:
                continue
            up, lo, ft = (bones.get("%s_%s_%s" % (pair, part, side)) for part in ("upper", "lower", "foot"))
            a, b = (Vector((0, x.bone.tail_local.y - x.bone.head_local.y, x.bone.tail_local.z - x.bone.head_local.z)).length for x in (up, lo))
            end = ft or lo  # a leg of two parts (boar) stands on the end of its lower bone
            tip = SOLES.get(lo.name) if not ft else None  # ...or on the front end of its sole (bear)
            turn = 0.0
            if tip:
                sole = Vector((0, tip.y - lo.bone.head_local.y, tip.z - lo.bone.head_local.z))
                turn = _flat(lo.bone.tail_local - lo.bone.head_local) - _flat(sole)
                b = sole.length
            toe = Vector((0, up.bone.head_local.y + spec.get("mid", 0.0) + speed * clip["length"] * (t1 - t0) * (u - 0.5), tip.z if tip else end.bone.tail_local.z))
            hock, lift = toe, 90.0
            if ft:
                c = Vector((0, ft.bone.tail_local.y - ft.bone.head_local.y, ft.bone.tail_local.z - ft.bone.head_local.z)).length
                lift = spec["foot"][0] + (spec["foot"][1] - spec["foot"][0]) * u * u
                lift += _flat(ft.bone.tail_local - ft.bone.head_local) + 90.0  # 0 = the foot as it stands in the model
                heel = math.radians(lift - 90.0)
                hock = toe - c * Vector((0, math.sin(heel), -math.cos(heel)))
            knee_front = BEND[pair + "_lower"] < 0  # the lower leg folds back: the joint above it goes forward
            jobs.append((up, lo, ft, a, b, hock, lift - 90.0, knee_front, min(1.0, (u + 0.08) / 0.2, (1.08 - u) / 0.2), turn))
    if not jobs:
        return []
    bpy.context.view_layer.update()
    drop = 0.0
    for up, lo, ft, a, b, hock, _, _, weight, _ in jobs:
        d, reach = hock - up.head, 0.985 * (a + b)
        d.x = 0.0
        if d.length > reach and abs(d.y) < reach:  # eased like the leg itself: no tug on the body as a foot lands or leaves
            drop = min(drop, weight * (hock.z + math.sqrt(reach * reach - d.y * d.y) - up.head.z))
    if drop < 0.0:
        bones["root"].location = bones["root"].location + root_rest.inverted() @ Vector((0, 0, drop))
        bpy.context.view_layer.update()
    for up, lo, ft, a, b, hock, foot_angle, knee_front, weight, turn in jobs:
        d = hock - up.head
        d.x = 0.0
        reach = min(d.length, a + b - 1e-4)
        bend = math.degrees(math.acos(max(-1.0, min(1.0, (a * a + reach * reach - b * b) / (2 * a * reach)))))
        _aim(up, _flat(d) - bend if knee_front else _flat(d) + bend)
        _aim(lo, _flat(Vector((0, hock.y - lo.head.y, hock.z - lo.head.z))) + turn)
        if ft:
            _aim(ft, foot_angle)
    spreads = {pair: spec.get("spread", 0.0) for pair, spec in clip["stance"].items()}
    for up, *_ in jobs:  # "spread": the standing leg turned out at the hip by so many degrees (wide boots pass each other)
        deg = spreads.get(up.name.split("_")[0], 0.0)
        if deg:
            turn_out = Matrix.Rotation(math.radians(-deg if up.name.endswith("_l") else deg), 4, "Y")
            up.matrix = Matrix.Translation(up.head) @ turn_out @ Matrix.Translation(-up.head) @ up.matrix
    return [up.name.replace("_upper", "") for up, *_ in jobs]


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
        if os.environ.get("PLANT_DEBUG") and low < -0.02:
            k = min(body, key=lambda i: mesh.vertices[i].co.z)
            g = max(obj.data.vertices[k].groups, key=lambda g: g.weight)
            print("PLANT %s f%d %.3f %s rest=(%.2f %.2f %.2f)" % (action.name, f, low, obj.vertex_groups[g.group].name, *obj.data.vertices[k].co))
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


def animate(arm, clips, speeds=None):
    """Bakes every clip and lays them on NLA tracks (one glTF animation each). Returns {name: action}.
    speeds: {clip: the animal's speed while it plays, model metres a second} for the clips that travel."""
    actions = {}
    for name, clip in clips.items():
        reset(arm)
        bpy.context.view_layer.update()
        actions[name] = bake(arm, name, clip, (speeds or {}).get(name))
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


# Which way the leg joints bend in life, as a pitch of the bone below the joint (animal_clips.BEND, set per
# animal by the generator): the stance solver and the check tool tell a natural bend from a broken one by it.
BEND = {"front_lower": 25, "front_foot": -25, "hind_lower": -10, "hind_foot": 10}

SIDE_VIEW = Matrix.Rotation(math.radians(-90), 4, "Z")
GAME_VIEW = Matrix.Rotation(math.radians(55), 4, "X") @ Matrix.Rotation(math.radians(-50), 4, "Z")


def render_sheet(path, obj, arm, actions, clips, columns=8, view=SIDE_VIEW, size=None, width=3200):
    """Contact sheet: a row per clip, `columns` moments, seen from the animal's left (or `view`); `size` = metres a cell."""
    size = size or max(obj.dimensions) * 1.5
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
    _stage(width, int(width * rows / columns), size * max(columns, rows), size * 0.4 - (rows - 1) * size / 2)  # the scale spans the longer side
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


# ---------------------------------------------------------------------------------------------------------
# Measurements for tools/models/animal_check.py

LEGS = [pair + side for pair in ("front", "hind") for side in ("_l", "_r")]


def measure(obj, arm, actions, clips):
    """Every frame of every clip in numbers: {clip: {loop, frames, legs: {leg: {low, toe_y, toe_z, reach, lean,
    knee, hock}}, root_z, head_z, head_pitch, stretch, stretch_at, turn: {bone: fastest deg/s},
    jolt: {bone: biggest change of speed between frames, deg/s}}}.
    low = lowest point of the foot (m), toe_y = how far back the toe is, reach = hip-to-toe distance as a share
    of the leg's length, lean = degrees that line points behind straight down, knee / hock = the joints' inner
    angles, stretch = longest edge against its rest length. The clip "rest" is the model's own pose."""
    import numpy as np
    scene = bpy.context.scene
    names = {g.index: g.name for g in obj.vertex_groups}
    rest_co = np.array([tuple(v.co) for v in obj.data.vertices])
    edges = np.array([tuple(e.vertices) for e in obj.data.edges])
    rest_len = np.linalg.norm(rest_co[edges[:, 0]] - rest_co[edges[:, 1]], axis=1)
    edges, rest_len = edges[rest_len > 0.01], rest_len[rest_len > 0.01]  # tiny edges say nothing
    main = [max(v.groups, key=lambda g: g.weight) for v in obj.data.vertices]
    main = [names[g.group] for g in main]
    feet = {leg: [i for i, n in enumerate(main) if n == leg.replace("_", "_foot_")] or
            [i for i, n in enumerate(main) if n == leg.replace("_", "_lower_")] for leg in LEGS}
    bones = arm.pose.bones

    def angle(a, b):
        return math.degrees(a.angle(b)) if a.length > 1e-6 and b.length > 1e-6 else 180.0

    out = {}
    rest_action = bpy.data.actions.new("rest")  # the model as built: what the joints are measured against
    for name, action in [("rest", rest_action)] + list(actions.items()):
        reset(arm)
        arm.animation_data.action = action
        loop = bool(clips.get(name, {}).get("loop"))
        frames = int(action.frame_range[1]) if name != "rest" else 1  # rest: frame 0 bent the natural way, frame 1 as built
        if name == "rest":  # ...with the joints a little bent the way they bend in life, to know that way
            for b in bones:
                bend = BEND.get(b.name[:-2])
                if bend:
                    r = b.bone.matrix_local.to_3x3()
                    b.rotation_quaternion = (r.inverted() @ _delta(bend, 0, 0) @ r).to_quaternion()
        clip = {"loop": loop, "frames": frames, "fps": FPS, "root_z": [], "head_z": [], "shoulder_z": [], "head_pitch": [], "stretch": [],
                "stretch_at": [], "legs": {leg: {k: [] for k in ("low", "toe_y", "toe_z", "reach", "lean", "knee", "hock")} for leg in LEGS}}
        turns = {b.name: [] for b in bones}
        for f in range(frames + (0 if loop else 1)):
            if name == "rest" and f == 1:
                reset(arm)
            scene.frame_set(f)
            mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            co = np.empty(len(mesh.vertices) * 3)
            mesh.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            for leg in LEGS:
                pair, side = leg.split("_")
                up, lo, ft = (bones.get("%s_%s_%s" % (pair, part, side)) for part in ("upper", "lower", "foot"))
                hip, knee, hock, toe = up.head.copy(), lo.head.copy(), (ft.head if ft else lo.tail).copy(), (ft or lo).tail.copy()
                d = clip["legs"][leg]
                d["low"].append(float(co[feet[leg], 2].min()))
                d["toe_y"].append(toe.y)
                d["toe_z"].append(toe.z)
                d["reach"].append((toe - hip).length / (up.length + lo.length + (ft.length if ft else 0.0)))
                d["lean"].append(math.degrees(math.atan2(toe.y - hip.y, hip.z - toe.z)))
                # signed: a joint that bends the wrong way changes sign against the rest pose
                side_axis = up.parent.matrix.to_3x3() @ up.parent.bone.matrix_local.to_3x3().inverted() @ Vector((1, 0, 0))
                d["knee"].append(math.copysign(angle(hip - knee, hock - knee), (hip - knee).cross(hock - knee).dot(side_axis) or 1.0))
                d["hock"].append(math.copysign(angle(knee - hock, toe - hock), (knee - hock).cross(toe - hock).dot(side_axis) or 1.0) if ft else 180.0)
            clip["root_z"].append(bones["root"].head.z)
            clip["head_z"].append(bones["head"].head.z)
            clip["shoulder_z"].append(bones["front_upper_l"].head.z)
            nose = bones["head"].tail - bones["head"].head
            clip["head_pitch"].append(math.degrees(math.atan2(nose.z, -nose.y)))
            ratio = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1) / rest_len
            worst = int(ratio.argmax())
            clip["stretch"].append(float(ratio[worst]))
            clip["stretch_at"].append("%s / %s" % (main[edges[worst, 0]], main[edges[worst, 1]]))
            for b in bones:
                turns[b.name].append(b.matrix.to_quaternion())
        clip["turn"], clip["jolt"] = {}, {}
        for bone, qs in turns.items():
            pairs = list(zip(qs, qs[1:] + ([qs[0]] if loop else [])))
            speed = [math.degrees(a.rotation_difference(b).angle) * FPS for a, b in pairs] or [0.0]
            speed = [min(s, 360 * FPS - s) for s in speed]
            steps = list(zip(speed, speed[1:] + ([speed[0]] if loop else [])))
            clip["turn"][bone] = max(speed)
            clip["jolt"][bone] = max([abs(a - b) for a, b in steps] or [0.0])
        out[name] = clip
    arm.animation_data.action = None
    reset(arm)
    scene.frame_set(0)
    return out


def render_travel(path, obj, arm, action, loop, speed, cycles=2, per_cycle=3):
    """The clip as it crosses the ground at `speed` (model metres a second), seen from its left: `per_cycle`
    moments of a cycle at their true places, in two strips half a step apart so that bodies do not hide each
    other. The line is the ground, marked every 0.5 m."""
    scene = bpy.context.scene
    frames = int(action.frame_range[1])
    seconds = frames / FPS
    reset(arm)
    arm.animation_data.action = action
    obj.hide_render = True
    length = max(speed * seconds * cycles, obj.dimensions.y) + obj.dimensions.y * 1.6
    strip = max(obj.dimensions) * 1.45
    made = []
    for row in (0, 1):
        for i in range(cycles * per_cycle + (1 if loop else 0)):
            t = (i + 0.5 * row) / per_cycle  # in cycles
            if not loop and t > 1:
                continue
            f = (t % 1.0 if loop else t) * frames
            scene.frame_set(int(f), subframe=f - int(f))
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            o = bpy.data.objects.new("travel", mesh)
            bpy.context.collection.objects.link(o)
            o.matrix_world = Matrix.Translation((length / 2 - obj.dimensions.y - speed * seconds * t, 0, -row * strip)) @ SIDE_VIEW
            made.append(o)
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        line = bpy.context.active_object
        line.matrix_world = Matrix.Translation((0, 0.3, -row * strip - 0.004)) @ Matrix.Diagonal((length, 0.01, 0.008, 1))
        made.append(line)
        for k in range(int(length / 0.5) + 1):
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            tick = bpy.context.active_object
            tick.matrix_world = Matrix.Translation((length / 2 - k * 0.5, 0.3, -row * strip - 0.03)) @ Matrix.Diagonal((0.008, 0.01, 0.05, 1))
            made.append(tick)
    _stage(2400, int(2400 * 2 * strip / length), length, strip * 0.42 - strip / 2)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in made:
        bpy.data.objects.remove(o)
    for o in [x for x in bpy.data.objects if x.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o)
    obj.hide_render = False
    arm.animation_data.action = None
    reset(arm)
