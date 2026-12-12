"""Clips of a humanoid in numbers: what a contact sheet only shows to a careful eye.

For every clip, frame by frame: how deep a forearm, a hand or a lower leg sinks into the rest of the figure
(the limbs cutting through the body, the gear included), whether a foot that stands slides, whether the figure
floats, how far apart the hands are (a tool held in both must keep them at one distance), how far the elbows
and knees fold, how fast the fastest bone turns, and whether a hand was asked to reach further than the arm is
long. `verdict` turns the numbers into lines that say what is wrong; an empty list means the clip passes.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CORE = ("root", "spine", "chest", "neck", "head", "ear_l", "ear_r")
ARM = ("arm_lower", "hand", "fingers", "thumb")
LEG = ("leg_lower", "leg_foot")
# What a clip may do before a line is written about it.
LIMITS = {"cut": 0.02, "slide": 0.03, "float": 0.03, "grip": 0.04, "elbow": 28.0, "knee": 35.0, "turn": 1400.0, "miss": 0.02, "neck": 60.0}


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


def _depth(points, tree):
    """How deep the deepest of the points lies under the surface (0 = none inside), and where."""
    worst = (0.0, None)
    for p in points:
        loc, normal, _, dist = tree.find_nearest(p, 0.12)
        if loc is not None and (p - loc).dot(normal) < 0 and dist > worst[0]:
            worst = (dist, p)
    return worst


def cuts(objects, mains):
    """{limb: depth in metres} for the pose the figure stands in now: forearms and hands against everything
    but the arms, lower legs and feet against the other leg."""
    co, tris, bone = _frame(objects, mains)
    out = {}
    for side, other in (("l", "r"), ("r", "l")):
        body = [t for t in tris if all(not bone[i].startswith(("arm_", "hand_", "fingers_", "thumb_")) for i in t)]
        mine = [co[i] for i, b in enumerate(bone) if b[:-2] in ARM and b.endswith(side)]
        if body and mine:
            out["arm_" + side] = _depth(mine, BVHTree.FromPolygons(co, body))[0]
        leg = [t for t in tris if all(bone[i].startswith("leg_") and bone[i].endswith(other) for i in t)]
        mine = [co[i] for i, b in enumerate(bone) if b[:-2] in LEG and b.endswith(side)]
        if leg and mine:
            out["leg_" + side] = _depth(mine, BVHTree.FromPolygons(co, leg))[0]
    return out


def _angle(a, b, c):
    """Inner angle at b, degrees."""
    u, v = a - b, c - b
    return math.degrees(u.angle(v)) if u.length > 1e-6 and v.length > 1e-6 else 180.0


def measure(arm, objects, actions, clips):
    """{clip: numbers}: cut {limb: (deepest metres, at which share of the clip)}, slide {foot: metres a standing
    foot moves}, float (lowest point of the figure at its highest, metres), grip (hands' distance: least, most;
    only where both hands are led), elbow / knee (least inner angle), turn (fastest bone, degrees a second),
    neck (most the head points away from the chest), miss (share of the clip, hand, metres its target is out of reach)."""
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
        got = {"cut": {}, "slide": {}, "float": 0.0, "elbow": 180.0, "knee": 180.0, "turn": (0.0, ""), "neck": 0.0, "miss": max(clip.get("_missed", []), key=lambda m: m[2], default=(0.0, "", 0.0))}
        led = all(("hand_%s@reach" % s) in clip["keys"] for s in "lr")
        grip, before, ankles = [], None, {"l": [], "r": []}
        step = max(1, frames // 24)
        for f in range(frames + 1):
            scene.frame_set(f)
            now = {b.name: (b.matrix.to_3x3().normalized().to_quaternion()) for b in bones}
            if before:
                for b in now:
                    if b.startswith(("fingers", "thumb", "ear")):
                        continue
                    speed = math.degrees(before[b].rotation_difference(now[b]).angle) * 30.0
                    if speed > got["turn"][0]:
                        got["turn"] = (speed, "%s at %.2f" % (b, f / frames))
            before = now
            for s in "lr":
                got["elbow"] = min(got["elbow"], _angle(bones["arm_upper_" + s].head, bones["arm_lower_" + s].head, bones["hand_" + s].head))
                got["knee"] = min(got["knee"], _angle(bones["leg_upper_" + s].head, bones["leg_lower_" + s].head, bones["leg_foot_" + s].head))
            head, chest = bones["head"], bones["chest"]
            got["neck"] = max(got["neck"], math.degrees((head.tail - head.head).angle(chest.tail - chest.head)))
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
                for limb, deep in cuts(objects, mains).items():
                    if deep > got["cut"].get(limb, (0.0, 0.0))[0]:
                        got["cut"][limb] = (deep, f / frames)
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
    base = {limb: deep for limb, (deep, _) in numbers.get(idle, {}).get("cut", {}).items()}
    out = {}
    for name, got in numbers.items():
        lines = []
        for limb, (deep, at) in got["cut"].items():
            if deep - base.get(limb, 0.0) > LIMITS["cut"] and not clips[name].get("lies"):
                lines.append("%s cuts %.1f cm into the figure at %.2f" % (limb, 100 * deep, at))
        if not clips[name].get("stance") and not clips[name].get("lies"):
            for foot, far in got["slide"].items():
                if far > LIMITS["slide"]:
                    lines.append("%s stands but slides %.1f cm" % (foot, 100 * far))
        if got["float"] > LIMITS["float"]:
            lines.append("floats %.1f cm above the ground" % (100 * got["float"]))
        if "grip" in got and clips[name].get("two_handed") and got["grip"][1] - got["grip"][0] > LIMITS["grip"]:
            lines.append("the hands' distance changes from %.1f to %.1f cm" % (100 * got["grip"][0], 100 * got["grip"][1]))
        if got["elbow"] < LIMITS["elbow"]:
            lines.append("an elbow folds to %.0f degrees" % got["elbow"])
        if got["knee"] < LIMITS["knee"]:
            lines.append("a knee folds to %.0f degrees" % got["knee"])
        if got["turn"][0] > LIMITS["turn"]:
            lines.append("%s turns %.0f degrees a second" % (got["turn"][1], got["turn"][0]))
        if got["neck"] > LIMITS["neck"] and not clips[name].get("lies"):
            lines.append("the head points %.0f degrees away from the chest" % got["neck"])
        if got["miss"][2] > LIMITS["miss"]:
            lines.append("%s is asked %.1f cm further than the arm reaches at %.2f" % (got["miss"][1], 100 * got["miss"][2], got["miss"][0]))
        out[name] = lines
    return out


def report(numbers, wrong):
    lines = []
    for name, got in numbers.items():
        cut = "  ".join("%s %.1f cm" % (limb, 100 * deep) for limb, (deep, _) in sorted(got["cut"].items())) or "none"
        slide = "  ".join("%s %.1f cm" % (foot, 100 * far) for foot, far in sorted(got["slide"].items())) or "no foot stands throughout"
        grip = "  hands %.0f-%.0f cm apart" % (100 * got["grip"][0], 100 * got["grip"][1]) if "grip" in got else ""
        lines.append("%-8s cut: %s | slide: %s | elbow %.0f knee %.0f | fastest %s %.0f deg/s | neck %.0f%s | %s" % (
            name, cut, slide, got["elbow"], got["knee"], got["turn"][1], got["turn"][0], got["neck"], grip,
            "OK" if not wrong[name] else "WRONG: " + "; ".join(wrong[name])))
    return lines
