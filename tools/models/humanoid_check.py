"""Clips of a humanoid in numbers: what a contact sheet only shows to a careful eye.

For every clip, frame by frame: how deep a forearm, a hand or a lower leg sinks into the rest of the figure
(the limbs cutting through the body, the gear included), whether a foot that stands slides, whether the figure
floats, how far apart the hands are (a tool held in both must keep them at one distance), how far the elbows
and knees fold, how fast the fastest bone turns, and whether a hand was asked to reach further than the arm is
long. `verdict` turns the numbers into lines that say what is wrong; an empty list means the clip passes.
"""
import math

import animal_rig
import bpy
import numpy as np
from humanoid_rig import GRIP_AXIS, edge_axis
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CORE = ("root", "spine", "chest", "neck", "head", "ear_l", "ear_r")
ARM = ("arm_lower", "hand", "fingers", "thumb")
LEG = ("leg_lower", "leg_foot")
# What a clip may do before a line is written about it.
LIMITS = {"cut": 0.02, "slide": 0.03, "float": 0.03, "grip": 0.04, "elbow": 28.0, "knee": 35.0, "turn": 1400.0, "wrist": 1800.0, "miss": 0.02, "neck": 60.0, "edge": 50.0}


def _main_bones(o):
    names = {g.index: g.name for g in o.vertex_groups}
    return [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "root" for v in o.data.vertices]


def _frame(objects, mains):
    """Vertices and triangles of the posed pieces, with every vertex's main bone."""
    dg = bpy.context.evaluated_depsgraph_get()
    co, tris, bone = [], [], []
    for o, main in zip(objects, mains):
        e = o.evaluated_get(dg)
        mesh = e.to_mesh()
        first = len(co)
        co += [e.matrix_world @ v.co for v in mesh.vertices]
        bone += main
        tris += [tuple(first + i for i in p.vertices) for p in mesh.polygons if len(p.vertices) == 3]
        e.to_mesh_clear()
    return co, tris, bone


DEEP = 0.06  # metres under a surface the check still tells apart; deeper reads as this much


def _depth(points, tree):
    """How deep the deepest of the points lies under the surface (0 = none under it), and under which face. The pieces are open
    shells, so a point counts as under a surface only when it is close behind a face and nearly straight
    behind it (not past the rim of a shell)."""
    worst, face = 0.0, -1
    for p in points:
        loc, normal, index, dist = tree.find_nearest(p, DEEP)
        if loc is not None and dist > worst and dist > 0.004 and (p - loc).dot(normal) < -0.7 * dist:
            worst, face = dist, index
    return worst, face


def cuts(objects, mains, together=False):
    """{limb: (depth in metres, the bone of the part it lies in)} for the pose the figure stands in now: forearms and hands against everything
    but their own arm (with `together` also but the other forearm and hand), lower legs and feet against the other leg."""
    co, tris, bone = _frame(objects, mains)
    out = {}
    for side, other in (("l", "r"), ("r", "l")):
        own = tuple(n + side for n in ("arm_upper_", "arm_lower_", "hand_", "fingers_", "thumb_"))
        if together:  # hands on one handle lie against each other
            own += tuple(n + other for n in ("arm_lower_", "hand_", "fingers_", "thumb_"))
        body = [t for t in tris if all(bone[i] not in own for i in t)]
        mine = [co[i] for i, b in enumerate(bone) if b[:-2] in ARM and b.endswith(side)]
        if body and mine:
            deep, face = _depth(mine, BVHTree.FromPolygons(co, body))
            out["arm_" + side] = (deep, bone[body[face][0]] if face >= 0 else "")
        leg = [t for t in tris if all(bone[i].startswith("leg_") and bone[i].endswith(other) for i in t)]
        mine = [co[i] for i, b in enumerate(bone) if b[:-2] in LEG and b.endswith(side)]
        if leg and mine:
            deep, face = _depth(mine, BVHTree.FromPolygons(co, leg))
            out["leg_" + side] = (deep, bone[leg[face][0]] if face >= 0 else "")
    return out


def _angle(a, b, c):
    """Inner angle at b, degrees."""
    u, v = a - b, c - b
    return math.degrees(u.angle(v)) if u.length > 1e-6 and v.length > 1e-6 else 180.0


def measure(arm, objects, actions, clips):
    """{clip: numbers}: cut {(limb, the bone of the part it lies in): (deepest metres, at which share of the clip)}, slide {foot: metres a standing
    foot moves}, float (lowest point of the figure at its highest, metres), grip (hands' distance: least, most;
    only where both hands are led), elbow / knee (least inner angle), turn and wrist (fastest joint: a bone against its parent, degrees a second; the wrists apart),
    neck (most the head points away from the chest), edge (most the working side of a held tool turns from facing away from the figure, degrees), miss (share of the clip, hand, metres its target is out of reach)."""
    scene = bpy.context.scene
    bones = arm.pose.bones
    mains = [_main_bones(o) for o in objects]
    body = objects[0]
    out = {}
    for name, action in actions.items():
        from animal_rig import reset
        reset(arm)
        arm.animation_data.action = action
        clip = clips[name]
        frames = int(action.frame_range[1])
        got = {"cut": {}, "slide": {}, "float": 0.0, "elbow": 180.0, "knee": 180.0, "turn": (0.0, ""), "wrist": (0.0, ""), "neck": 0.0, "miss": max(clip.get("_missed", []), key=lambda m: m[2], default=(0.0, "", 0.0))}
        led = all(("hand_%s@reach" % s) in clip["keys"] for s in "lr")
        grip, before, ankles = [], None, {"l": [], "r": []}
        tools = [s for s in "lr" if ("hand_%s@grip" % s) in clip["keys"]] or (["r"] if clip.get("hands") else [])
        rests = {s: (bones["hand_" + s].bone.matrix_local.to_3x3().inverted(), edge_axis(bones["hand_" + s].bone)) for s in tools}
        got["edge"] = 0.0
        step = max(1, frames // 24)
        for f in range(frames + 1):
            scene.frame_set(f)
            now = {b.name: ((b.parent.matrix.inverted() @ b.matrix) if b.parent else b.matrix).to_3x3().normalized().to_quaternion() for b in bones}
            if before:
                for b in now:
                    if b.startswith(("fingers", "thumb", "ear")):
                        continue
                    turned = before[b].rotation_difference(now[b]).angle
                    speed = math.degrees(min(turned, 2 * math.pi - turned)) * 30.0
                    kind = "wrist" if b.startswith("hand") else "turn"  # a wrist snaps faster than an elbow
                    if speed > got[kind][0]:
                        got[kind] = (speed, "%s at %.2f" % (b, f / frames))
            before = now
            for s in "lr":
                got["elbow"] = min(got["elbow"], _angle(bones["arm_upper_" + s].head, bones["arm_lower_" + s].head, bones["hand_" + s].head))
                got["knee"] = min(got["knee"], _angle(bones["leg_upper_" + s].head, bones["leg_lower_" + s].head, bones["leg_foot_" + s].head))
            head, chest = bones["head"], bones["chest"]
            got["neck"] = max(got["neck"], math.degrees((head.tail - head.head).angle(chest.tail - chest.head)))
            for s, (inv, axis) in rests.items():  # the working side of what the fist holds against "away from the figure"
                hand = bones["hand_" + s]
                turn = hand.matrix.to_3x3().normalized() @ inv
                keyed = clip["keys"].get("hand_%s@edge" % s)
                aim = Vector(animal_rig._sample(keyed, f / frames, bool(clip.get("loop")))) if keyed else None
                if aim is not None and clip.get("carried"):
                    chest = bones["chest"]
                    aim = (chest.matrix @ chest.bone.matrix_local.inverted()).to_3x3() @ aim
                handle, edge, away = turn @ GRIP_AXIS, turn @ axis, aim if aim is not None else hand.head - bones["chest"].tail
                edge, away = edge - handle * edge.dot(handle), away - handle * away.dot(handle)
                if edge.length > 1e-4 and away.length > 0.05:
                    got["edge"] = max(got["edge"], math.degrees(edge.angle(away)))
            if led:
                grip.append((bones["hand_l"].head - bones["hand_r"].head).length)
            mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            z = np.empty(len(mesh.vertices) * 3)
            mesh.vertices.foreach_get("co", z)
            z = z.reshape(-1, 3)[:, 2]
            got["float"] = max(got["float"], float(z.min()))
            for s in "lr":
                foot = bones["leg_foot_" + s]
                ankles[s].append((foot.head.copy(), min(foot.head.z, foot.tail.z)))
            if f % step == 0 or f == frames:
                for limb, (deep, into) in cuts(objects, mains, bool(clip.get("hands") or clip.get("together"))).items():
                    if deep > got["cut"].get((limb, into), (0.0, 0.0))[0]:
                        got["cut"][(limb, into)] = (deep, f / frames)
        for s in "lr":  # a foot that stands (near its lowest) the whole clip must not move
            low = min(z for _, z in ankles[s])
            if all(z < low + 0.03 for _, z in ankles[s]):
                first = ankles[s][0][0]
                got["slide"]["foot_" + s] = max(math.hypot(p.x - first.x, p.y - first.y) for p, _ in ankles[s])
        if grip:
            got["grip"] = (min(grip), max(grip))
        out[name] = got
    arm.animation_data.action = None
    from animal_rig import reset
    reset(arm)
    scene.frame_set(0)
    return out


def verdict(numbers, clips, idle="idle"):
    """{clip: [what is wrong]} against LIMITS. A limb that already lies in the gear when the figure just stands
    (a hand by a skirt) is forgiven as much as it lies there in `idle`."""
    base = {where: deep for where, (deep, _) in numbers.get(idle, {}).get("cut", {}).items()}
    out = {}
    for name, got in numbers.items():
        lines = []
        for (limb, into), (deep, at) in got["cut"].items():
            if deep - base.get((limb, into), 0.0) > LIMITS["cut"] and not clips[name].get("lies"):
                lines.append("%s cuts %.1f cm into %s at %.2f" % (limb, 100 * deep, into, at))
        if not clips[name].get("stance") and not clips[name].get("lies"):
            for foot, far in got["slide"].items():
                if far > LIMITS["slide"]:
                    lines.append("%s stands but slides %.1f cm" % (foot, 100 * far))
        if got["float"] > LIMITS["float"]:
            lines.append("floats %.1f cm above the ground" % (100 * got["float"]))
        if "grip" in got and clips[name].get("hands") and got["grip"][1] - got["grip"][0] > LIMITS["grip"]:
            lines.append("the hands' distance changes from %.1f to %.1f cm" % (100 * got["grip"][0], 100 * got["grip"][1]))
        if got["elbow"] < LIMITS["elbow"]:
            lines.append("an elbow folds to %.0f degrees" % got["elbow"])
        if got["knee"] < LIMITS["knee"]:
            lines.append("a knee folds to %.0f degrees" % got["knee"])
        if got["wrist"][0] > LIMITS["wrist"]:
            lines.append("%s turns %.0f degrees a second" % (got["wrist"][1], got["wrist"][0]))
        if got["turn"][0] > LIMITS["turn"]:
            lines.append("%s turns %.0f degrees a second" % (got["turn"][1], got["turn"][0]))
        if got.get("edge", 0.0) > LIMITS["edge"]:
            lines.append("the working side of the tool turns %.0f degrees from facing away" % got["edge"])
        if got["neck"] > LIMITS["neck"] and not clips[name].get("lies"):
            lines.append("the head points %.0f degrees away from the chest" % got["neck"])
        if got["miss"][2] > LIMITS["miss"]:
            lines.append("%s is asked %.1f cm further than the arm reaches at %.2f" % (got["miss"][1], 100 * got["miss"][2], got["miss"][0]))
        out[name] = lines
    return out


def report(numbers, wrong):
    lines = []
    for name, got in numbers.items():
        cut = "  ".join("%s in %s %.1f cm" % (limb, into, 100 * deep) for (limb, into), (deep, _) in sorted(got["cut"].items()) if deep > 0.01) or "none"
        slide = "  ".join("%s %.1f cm" % (foot, 100 * far) for foot, far in sorted(got["slide"].items())) or "no foot stands throughout"
        grip = "  hands %.0f-%.0f cm apart" % (100 * got["grip"][0], 100 * got["grip"][1]) if "grip" in got else ""
        lines.append("%-8s cut: %s | slide: %s | elbow %.0f knee %.0f | fastest %s %.0f deg/s, wrist %.0f | neck %.0f%s%s | %s" % (
            name, cut, slide, got["elbow"], got["knee"], got["turn"][1], got["turn"][0], got["wrist"][0], got["neck"], grip, "  edge off %.0f" % got["edge"] if got.get("edge") else "",
            "OK" if not wrong[name] else "WRONG: " + "; ".join(wrong[name])))
    return lines
