"""Skeleton and skin weights for the humanoids of gen_humanoids.py (D-322).

The figure is a set of pieces (body, cap, jerkin, club, ...), each its own mesh: all of them hang on one
armature, so the game can show any choice of them. Bones come from the figure's own tables (a joint is the
first station of the next bone). Clips are baked by animal_rig (same table format, see humanoid_clips.py):
pitch + = head back / a leg or a lowered arm swings forward, yaw + = turns to its left, roll + = leans to
its left / the left arm goes DOWN from the T-pose (a pair's roll is mirrored on the right).
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import animal_rig

DEBUG = False
animal_rig.BEND.setdefault("leg_lower", -10)  # a knee: the lower leg folds back

PARENT = {"root": None, "spine": "root", "chest": "spine", "neck": "chest", "head": "neck", "ear_l": "head", "ear_r": "head"}
for _side in ("_l", "_r"):
    PARENT.update({"arm_upper" + _side: "chest", "arm_lower" + _side: "arm_upper" + _side, "hand" + _side: "arm_lower" + _side,
                   "fingers" + _side: "hand" + _side, "thumb" + _side: "hand" + _side, "leg_upper" + _side: "root",
                   "leg_lower" + _side: "leg_upper" + _side, "leg_foot" + _side: "leg_lower" + _side})
# The builder's name for a face's bone -> the armature's (animal_rig pins a leg by the names <pair>_upper / _lower / _foot)
BONE_OF = {"hips": "root", "foot_l": "leg_foot_l", "foot_r": "leg_foot_r"}
SEAT = {"arm_upper": 0.45, "leg_upper": 0.5}  # share of the limb's first bone that fades into the body
CLOTH = 0.8  # how much of a thigh's swing the hem of a skirt takes
RIGID = ("hand", "fingers", "thumb")  # what these carry (a weapon) does not bend


def joints_of(spec, ground):
    """{bone: (head, tail)} in metres from the figure's tables."""
    x0, k = spec["sheet"]

    def point(px, py, lat=0.0):
        return Vector((lat * k, (px - x0) * k, (ground - py) * k))

    def chain(points):  # [(bone, point)] -> a bone runs from its first point to the next bone's first one
        out, names = {}, [n for n, _ in points]
        for i, (name, p) in enumerate(points):
            if name in out:
                continue
            later = [q for n, q in points[i + 1:] if n != name]
            out[name] = (p, later[0] if later else points[-1][1])
        return out

    pts = chain([(r[6], point(r[0], r[1])) for r in spec["trunk"]])
    pts["root"] = pts.pop("hips")
    legs = chain([(r[6], point(r[0], r[1], r[7])) for r in spec["leg"]])
    toes = spec["foot"][-1]
    legs["leg_foot"] = (legs["leg_lower"][1], point(toes[0], ground - toes[1], toes[7]))
    legs["leg_lower"] = (legs["leg_lower"][0], legs["leg_foot"][0])
    pts["root"] = (Vector((0, pts["root"][0].y, legs["leg_upper"][0].z + 0.02)), pts["root"][1])
    arms = chain([(r[7], point(r[2], r[1], r[0])) for r in spec["arm"]])
    thumb = spec["hand"]["thumb"]
    arms["thumb"] = (point(*thumb[0][:3]), point(*thumb[-1][:3]))
    e = spec["ear"]
    arms["ear"] = (point(*e["base"]), point(*e["tip"]))
    for name, (a, b) in list(legs.items()) + list(arms.items()):
        pts[name + "_l"] = (a, b)
        pts[name + "_r"] = (Vector((-a.x, a.y, a.z)), Vector((-b.x, b.y, b.z)))
    return pts


def weights(obj, names, pts, loose=0.0, cloth=False, passes=3):
    """Vertex groups for one piece from the bones its faces were built for, blurred along the edges so a
    joint bends over a few rings. The top of an arm or a leg stays seated in the body. loose: share of the
    upper arm's turn a shoulder plate follows (it rides the shoulder, it is not strapped to the arm). cloth:
    what hangs from the hips goes with the thigh on its side, the more the lower it hangs (a leg pushes it)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.faces.layers.int["bone"]
    bm.verts.index_update()
    ride = bm.faces.layers.float.get("ride")  # a plate's own share of its limb's turn (a shoulder plate rides the shoulder)
    rides = [max((f[ride] for f in v.link_faces), default=0.0) if ride else 0.0 for v in bm.verts]
    acc = [dict() for _ in bm.verts]
    for f in bm.faces:
        name, area = names[f[layer]], f.calc_area()
        name = BONE_OF.get(name, name)
        for v in f.verts:
            acc[v.index][name] = acc[v.index].get(name, 0.0) + area
    for w in acc:
        if any(n.startswith(RIGID) for n in w):  # a held thing and the hand keep one bone
            best = max((n for n in w if n.startswith(RIGID)), key=lambda n: w[n])
            w.clear()
            w[best] = 1.0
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
    for v in bm.verts:
        w = acc[v.index]
        for name in list(w):
            base = name[:-2]
            if base in SEAT and name in pts:
                above = PARENT[name]
                if rides[v.index] > 0.0:
                    keep = rides[v.index]
                elif loose:
                    keep = loose
                else:
                    a, b = pts[name]
                    t = min(1.0, max(0.0, (v.co - a).dot(b - a) / (b - a).length_squared) / SEAT[base])
                    keep = t * t * (3 - 2 * t)
                w[above] = w.get(above, 0.0) + w[name] * (1 - keep)
                w[name] *= keep
        if cloth and w.get("root", 0.0) > 0.0:
            hip, knee = pts["leg_upper_l"]
            t = min(1.0, max(0.0, (hip.z - v.co.z) / (hip.z - knee.z)))
            left = min(1.0, max(0.0, 0.5 + v.co.x / (1.2 * hip.x)))
            give = w["root"] * CLOTH * t ** 0.7
            w["root"] -= give
            for name, share in (("leg_upper_l", left), ("leg_upper_r", 1 - left)):
                w[name] = w.get(name, 0.0) + give * share
        top = sorted(w.items(), key=lambda x: -x[1])[:4]
        total = sum(x for _, x in top)
        acc[v.index] = {name: x / total for name, x in top if x / total > 0.01}
    bm.free()
    groups = {}
    for i, w in enumerate(acc):
        for name, x in w.items():
            if name not in groups:
                groups[name] = obj.vertex_groups.new(name=name)
            groups[name].add([i], x, "REPLACE")


def rig(name, pts):
    """The armature of a figure, still without its pieces (see attach)."""
    data = bpy.data.armatures.new(name + "_Rig")
    arm = bpy.data.objects.new(name + "_Rig", data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in PARENT:
        eb = data.edit_bones.new(bone)
        eb.head, eb.tail = pts[bone]
        if (eb.tail - eb.head).length < 0.01:
            eb.tail = eb.head + Vector((0, -0.02, 0))
    for bone, above in PARENT.items():
        if above:
            data.edit_bones[bone].parent = data.edit_bones[above]
            data.edit_bones[bone].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def attach(arm, obj, names, pts, loose=0.0, cloth=False):
    """Hangs one piece on the armature."""
    weights(obj, names, pts, loose=loose, cloth=cloth)
    obj.parent = arm
    obj.modifiers.new("Armature", "ARMATURE").object = arm


def joined(objects, name):
    """One skinned copy of several pieces (the previews and the ground check want a single mesh)."""
    copies = []
    for o in objects:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.collection.objects.link(c)
        copies.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    copies[0].name = name
    return copies[0]


def slip(arm, actions, clips, speeds):
    """How far the pinned toes slide over the ground and how high they hang, for every clip with a stance:
    {clip: (slide in metres, highest toe in metres)} over the left leg's span."""
    out = {}
    scene = bpy.context.scene
    for name, speed in speeds.items():
        clip = clips.get(name)
        if not clip or "stance" not in clip or name not in actions:
            continue
        animal_rig.reset(arm)
        arm.animation_data.action = actions[name]
        frames = int(actions[name].frame_range[1])
        t0, t1 = clip["stance"]["leg"]["span"]
        spots, heights = [], []
        for f in range(frames):
            t = f / frames
            if not t0 + 0.04 <= t <= t1 - 0.04:
                continue
            scene.frame_set(f)
            toe = arm.pose.bones["leg_foot_l"].tail
            spots.append(toe.y - speed * clip["length"] * t)
            if DEBUG:
                b = arm.pose.bones
                print("   %s f%02d t%.2f toe y %.3f z %.3f  ankle z %.3f  hip z %.3f  other toe z %.3f" % (name, f, t, toe.y, toe.z, b["leg_foot_l"].head.z, b["leg_upper_l"].head.z, b["leg_foot_r"].tail.z))
            heights.append(toe.z)
        if spots:
            out[name] = (max(spots) - min(spots), max(heights) - arm.data.bones["leg_foot_l"].tail_local.z)
    arm.animation_data.action = None
    animal_rig.reset(arm)
    scene.frame_set(0)
    return out


# ---------------------------------------------------------------------------------------------------------
# Feet that stay where they stand and hands led to points in space (clips that work on the spot)

def _base(pb):
    """The bone's orientation in the model's space if its own pose were none."""
    return (pb.parent.matrix @ pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local).to_3x3().normalized()


def _point(pb, direction):
    """Turns a pose bone the shortest way until it points along `direction` (model space)."""
    base = _base(pb)
    turn = (base @ Vector((0, 1, 0))).rotation_difference(direction).to_matrix()
    pb.rotation_quaternion = (base.inverted() @ turn @ base).to_quaternion()
    bpy.context.view_layer.update()


def _two_bones(up, lo, target, pole):
    """Upper and lower bone of a limb so that the lower one ends at `target`; the joint between them goes to
    the side of `pole`. Returns by how much the target is out of reach (0 = reached)."""
    start, a, b = up.head.copy(), up.bone.length, lo.bone.length
    d = target - start
    dist = max(min(d.length, 0.999 * (a + b)), 1.001 * abs(a - b) + 1e-4)
    n = d.normalized() if d.length > 1e-6 else Vector((0, 0, -1))
    along = (a * a + dist * dist - b * b) / (2 * dist)
    side = pole - n * pole.dot(n)
    if side.length < 1e-6:
        side = n.orthogonal()
    joint = start + n * along + side.normalized() * math.sqrt(max(0.0, a * a - along * along))
    _point(up, joint - start)
    _point(lo, start + n * dist - lo.head)
    return max(0.0, d.length - (a + b))


GRIP_AXIS = Vector((0, -1, 0))  # the way a handle runs through a closed fist, in the model's space at rest (T-pose)
WRIST = 70.0  # degrees a wrist bends to line a fist up with its handle


TWIST = 90.0  # degrees the forearm and wrist roll a fist around its handle


def edge_axis(bone):
    """The working side of what a fist holds, in the model's space at rest: the way the knuckles lead, along the
    hand and away from the elbow. A blade's edge and an axe's bit face that way, a bow's string the other way."""
    return (Vector(bone.tail_local) - Vector(bone.head_local)).normalized()


def _grip(pb, direction, away=None):
    """Turns a hand at the wrist, the shortest way and no further than WRIST, so that the handle in its fist
    runs along `direction` (model space); then rolls it around the handle, no further than TWIST, until the
    working side (edge_axis) faces `away` as nearly as the handle allows."""
    base = _base(pb)
    rest = base @ pb.bone.matrix_local.to_3x3().inverted()
    turn = (rest @ GRIP_AXIS).rotation_difference(direction)
    if DEBUG:
        print("GRIP %s wants %.0f degrees" % (pb.name, math.degrees(turn.angle)))
    if turn.angle > math.radians(WRIST):
        turn = Quaternion(turn.axis, math.radians(WRIST))
    turned = turn.to_matrix() @ rest
    if away is not None:
        handle = (turned @ GRIP_AXIS).normalized()
        now = turned @ edge_axis(pb.bone)
        now, want = now - handle * now.dot(handle), away - handle * away.dot(handle)
        if now.length > 1e-4 and want.length > 1e-4:
            angle = math.atan2(handle.dot(now.cross(want)), now.dot(want))
            angle = max(-math.radians(TWIST), min(math.radians(TWIST), angle))
            turn = Quaternion(handle, angle) @ turn
    pb.rotation_quaternion = (base.inverted() @ turn.to_matrix() @ base).to_quaternion()
    bpy.context.view_layer.update()


def hold(arm, clip, t, reach, root_rest, grip=None):
    """clip["pin"] = {"leg_l": (to its left, back) or dict(at=(..), toe=degrees out, lift=metres, span=(from, to))}:
    the ankle stays at that offset from where it is in the model (the foot flat, toes forward), whatever the
    body does above it; the body comes down as far as the legs need. Outside `span` the keys hold, with a
    short fade. reach = {"hand_l" / "hand_r": point}: the wrist is led there, the elbow going to the side of
    clip["elbow"][side] (default: down, out and back). Every miss (a point out of the arm's reach) is kept in
    clip["_missed"] for the check. clip["hands"] = metres: both hands on one handle, the left hand stays that far
    from the right wrist, toward its own point. grip = {"hand_r": direction}: the handle in that fist points that
    way ("hand_r@grip" keys; with clip["hands"] both fists follow the line between the wrists).
    A gripping fist is also rolled around its handle so that its working side (edge_axis: a blade's edge, an
    axe's bit, the back of a bow) faces away from the figure, or along the "hand_x@edge" keys (a crossbow aimed).
    clip["carried"]: the hands' points, directions and elbow sides are given against the chest as it stands at
    rest and travel with it, so a body that leans into a blow does not run into its own hands."""
    bones = arm.pose.bones
    bpy.context.view_layer.update()
    jobs = []
    for leg, spec in clip.get("pin", {}).items():
        spec = spec if isinstance(spec, dict) else {"at": spec}
        side = leg[-1]
        weight = 1.0
        if "span" in spec:
            t0, t1 = spec["span"]
            weight = max(0.0, min(1.0, (t - t0) / 0.08 + 1.0, (t1 - t) / 0.08 + 1.0)) if not (t0 <= t <= t1) else 1.0
        if weight <= 0.0:
            continue
        up, lo, ft = (bones["leg_%s_%s" % (part, side)] for part in ("upper", "lower", "foot"))
        at = spec.get("at", (0.0, 0.0))
        jobs.append((up, lo, ft, Vector(ft.bone.head_local) + Vector((at[0], at[1], spec.get("lift", 0.0))), 1.0 if side == "l" else -1.0,
                     spec.get("toe", 0.0), weight))
    drop = 0.0
    for up, lo, ft, target, sign, toe, weight in jobs:
        d, far = target - up.head, 0.985 * (up.bone.length + lo.bone.length)
        flat = math.hypot(d.x, d.y)
        if d.length > far and flat < far:
            drop = min(drop, weight * (target.z + math.sqrt(far * far - flat * flat) - up.head.z))
    if drop < 0.0:
        bones["root"].location = bones["root"].location + root_rest.inverted() @ Vector((0, 0, drop))
        bpy.context.view_layer.update()
    missed = clip.setdefault("_missed", [])  # (share of the clip, bone, metres out of reach)
    for up, lo, ft, target, sign, toe, weight in jobs:
        keyed = [pb.rotation_quaternion.copy() for pb in (up, lo, ft)]
        _two_bones(up, lo, target, Vector((0.3 * sign, -1.0, 0.1)))
        want = Matrix.Rotation(math.radians(toe * sign), 3, "Z") @ ft.bone.matrix_local.to_3x3()
        ft.rotation_quaternion = (_base(ft).inverted() @ want).to_quaternion()
        if weight < 1.0:
            for pb, q in zip((up, lo, ft), keyed):
                pb.rotation_quaternion = q.slerp(pb.rotation_quaternion, weight)
        bpy.context.view_layer.update()
    gap = clip.get("hands")  # one handle in both hands: the left one keeps this distance from the right wrist
    grip = dict(grip or {})
    carry = Matrix.Identity(4)
    if clip.get("carried"):  # points and directions given against the chest at rest travel with the chest
        bpy.context.view_layer.update()
        carry = bones["chest"].matrix @ bones["chest"].bone.matrix_local.inverted()
        reach = {bone: carry @ point for bone, point in reach.items()}
        grip = {bone: carry.to_3x3() @ way for bone, way in grip.items()}
    for bone, target in sorted(reach.items(), reverse=True):
        side = bone[-1]
        if gap and bone == "hand_l" and "hand_r" in reach:
            wrist = bones["hand_r"].head
            target = wrist + (target - reach["hand_r"]).normalized() * gap
        sign = 1.0 if side == "l" else -1.0
        pole = carry.to_3x3() @ Vector(clip.get("elbow", {}).get(side, (0.6 * sign, 0.5, -1.0)))
        short = _two_bones(bones["arm_upper_" + side], bones["arm_lower_" + side], target, pole)
        if short > 0.005:
            missed.append((t, bone, short))
    if gap and "hand_l" in reach and "hand_r" in reach:  # the fists lie along the handle they share
        bpy.context.view_layer.update()
        grip["hand_l"] = grip["hand_r"] = bones["hand_r"].head - bones["hand_l"].head
    for bone, direction in grip.items():
        if direction.length > 1e-6:
            fixed = clip.get("_edge", {}).get(bone)  # "hand_r@edge": where the working side faces (a crossbow's front)
            away = carry.to_3x3() @ fixed if fixed is not None else bones[bone].head - bones["chest"].tail  # else away from the figure
            _grip(bones[bone], direction.normalized(), away)


animal_rig.HOLD = hold
