"""Skeleton and skin weights for the humanoids of gen_humanoids.py (D-322).

The figure is a set of pieces (body, cap, jerkin, club, ...), each its own mesh: all of them hang on one
armature, so the game can show any choice of them. Bones come from the figure's own tables (a joint is the
first station of the next bone). Clips are baked by animal_rig (same table format, see humanoid_clips.py):
pitch + = head back / a leg or a lowered arm swings forward, yaw + = turns to its left, roll + = leans to
its left / the left arm goes DOWN from the T-pose (a pair's roll is mirrored on the right).
"""
import bmesh
import bpy
from mathutils import Vector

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
