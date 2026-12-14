"""Probes for the hero's scene: how its clips pass the check, where the body comes out through a plate in a pose,
and close pictures of a pose. They work on the scene gen_human.py saves (the figure on its armature, before the
clips), so a change to a clip or a look at a pose does not need the figure built again.

blender -b -P tools/models/gen_human.py -- <out.glb> --game --blend <scene.blend>
blender -b <scene.blend> -P tools/models/human_probe.py -- [--patch "<python>"] check [<clip> ...]
blender -b <scene.blend> -P tools/models/human_probe.py -- [--patch "<python>"] poke <clip>:<share>[,<clip>:<share>...]
blender -b <scene.blend> -P tools/models/human_probe.py -- [--patch "<python>"] [--bare] shot <out.png> <clip>:<share>
                                                            ["size=WxH"] "x,y,z>x,y,z@width" ["..." ...]

<clip>:<share> is a moment of a clip (share 0..1); "@pose:0" is the pose the figure was modelled in, "@rest:0" the
T-pose. --patch runs python on the clips first (it sees `clips` and `gh`), to try other keys before writing them
into gen_human.hero_clips. --bare leaves the plates out of the pictures. A picture's view is the camera's place,
the point it looks at and the width it shows, in metres.

poke: a point of the body or the cloth counts when a plate's face lies up to 5 cm behind it, turned the same way,
and no plate lies before it (so it is in view). Rigid plates are fitted to stay clear in standing, walking and
running; this finds what is left in the other clips, and whose weights carried the skin there.
"""
import os
import sys

import bpy
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv, sys.argv = sys.argv, sys.argv[:1] + ["--", os.devnull, "--game"]  # gen_human reads its own arguments
import gen_human as gh  # noqa: E402
sys.argv = _argv

DEPTH, AHEAD = 0.05, 0.12  # how far behind a point a plate is looked for, and how far before it one that hides it
THIN = 0.0015              # a plate nearer than this behind the skin is the skin touching it, not coming through
LISTED = 60                # spots printed for a plate


def option(name, value=True):
    """Take a flag (or an option with its value) out of the arguments."""
    if name not in ARGS:
        return "" if value else False
    i = ARGS.index(name)
    found = ARGS[i + 1] if value else True
    del ARGS[i:i + (2 if value else 1)]
    return found


def moments(spec):
    return [(s.split(":")[0], float(s.split(":")[1])) for s in spec.split(",")]


def stand(arm, actions, name, share):
    """Put the armature in a clip's moment (or in the modelled pose / the rest pose)."""
    gh.animal_rig.reset(arm)
    if name.startswith("@"):
        if arm.animation_data:
            arm.animation_data.action = None
        gh.humanoid_pose.pose(arm, gh.POSE if name == "@pose" else {})
    else:
        action = actions[name]
        arm.animation_data.action = action
        bpy.context.scene.frame_set(int(round(share * action.frame_range[1])))
    bpy.context.view_layer.update()


def posed(obj, faces_only=False):
    """World points and triangles of an object as the armature holds it now."""
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    co = [ev.matrix_world @ v.co for v in mesh.vertices]
    mesh.calc_loop_triangles()
    rim = mesh.attributes.get("rim")
    if faces_only and rim is not None:  # a plate's face, not the strip where it ends
        tris = [tuple(t.vertices) for t in mesh.loop_triangles if rim.data[t.polygon_index].value == 0]
    else:
        tris = [tuple(t.vertices) for t in mesh.loop_triangles]
    ev.to_mesh_clear()
    return co, tris


def shares(obj):
    """Per vertex, its three heaviest bones as text."""
    names = [g.name for g in obj.vertex_groups]
    out = []
    for v in obj.data.vertices:
        ws = sorted(((g.weight, names[g.group]) for g in v.groups), reverse=True)[:3]
        out.append(" ".join("%s %.2f" % (n, w) for w, n in ws if w > 0.03))
    return out


def at_rest(obj):
    return [tuple(round(x, 3) for x in (obj.matrix_world @ v.co)) for v in obj.data.vertices]


def check(arm, pieces, clips, names):
    """humanoid_check on the named clips (all of them when none is named)."""
    hc = gh.humanoid_check
    sub = {n: clips[n] for n in (names or list(clips))}
    whole = gh.humanoid_rig.joined(pieces, "A_whole")
    actions = gh.animal_rig.animate(arm, sub, gh.SPEEDS)
    for name, clip in sub.items():
        if clip.get("lies"):
            gh.settle(arm, actions[name], [whole])
    numbers = hc.measure(arm, [whole], actions, sub)
    for line in hc.report(numbers, hc.verdict(numbers, sub)):
        print("  CHECK " + line)
    bpy.data.objects.remove(whole)


def poke(arm, pieces, clips, spec):
    """Where the body or the cloth is out through a plate in the listed moments."""
    inner = [o for o in pieces if o.name in ("Body", "Undercloth")]
    outer = [o for o in pieces if o.name.endswith("_plate")]
    wanted = moments(spec)
    actions = gh.animal_rig.animate(arm, {n: clips[n] for n in sorted({n for n, _ in wanted if not n.startswith("@")})}, gh.SPEEDS)
    rest = {o.name: at_rest(o) for o in inner + outer}
    weights = {o.name: shares(o) for o in inner}
    total = {}
    for name, share in wanted:
        stand(arm, actions, name, share)
        shells = []
        for o in outer:
            co, tris = posed(o, True)
            shells.append((o.name, tris, BVHTree.FromPolygons(co, tris)))
        found = []
        for o in inner:
            co, tris = posed(o)
            for t in tris:
                a, b, c = (co[i] for i in t)
                n = (b - a).cross(c - a)
                if n.length < 1e-9:
                    continue
                n.normalize()
                mid = (a + b + c) / 3.0
                for p, vi in [(mid, t[0])] + [(co[i] * 0.85 + mid * 0.15, i) for i in t]:
                    best = None
                    for sname, stris, tree in shells:
                        loc, sn, index, dist = tree.ray_cast(p, -n, DEPTH)
                        if loc is not None and sn.dot(n) > 0.4 and dist > THIN and (best is None or dist < best[0]):
                            best = (dist, sname, rest[sname][stris[index][0]])
                    if best is None or any(tree.ray_cast(p + n * 0.0005, n, AHEAD)[0] is not None for _, _, tree in shells):
                        continue
                    found.append((best[0], best[1], o.name, vi, tuple(round(x, 3) for x in p), best[2]))
        spots = {}
        for dist, sname, oname, vi, p, plate in sorted(found, reverse=True):
            spots.setdefault((sname, oname, vi), (dist, p, plate))
        by = {}
        for (sname, oname, vi), (dist, p, plate) in spots.items():
            by.setdefault(sname, []).append((dist, oname, vi, p, plate))
            total[(sname, oname, vi)] = max(total.get((sname, oname, vi), 0.0), dist)
        print("POKE %s %.2f: %d spots in view" % (name, share, len(spots)))
        for sname, rows in sorted(by.items()):
            rows.sort(reverse=True)
            print("POKE   %s: %d spots, deepest %.1f mm" % (sname, len(rows), rows[0][0] * 1000))
            for dist, oname, vi, p, plate in rows[:LISTED]:
                print("POKE     %.1f mm  %s rest %s  now %s  [%s]  plate rest %s" % (dist * 1000, oname, rest[oname][vi], p, weights[oname][vi], plate))
    print("POKE all: %d spots over the listed moments" % len(total))


def shot(arm, pieces, clips, out, moment, views, bare):
    """Close pictures of one moment."""
    size = (640, 640)
    if views and views[0].startswith("size="):
        size = tuple(int(x) for x in views[0][5:].split("x"))
        views = views[1:]
    (name, share), = moments(moment)
    actions = {} if name.startswith("@") else gh.animal_rig.animate(arm, {name: clips[name]}, gh.SPEEDS)
    stand(arm, actions, name, share)
    cams = []
    for v in views:
        place, rest = v.split(">")
        at, wide = rest.split("@")
        cams.append((tuple(float(x) for x in place.split(",")), tuple(float(x) for x in at.split(",")), float(wide)))
    shown = [o for o in pieces if o.name != "Hair" and not (bare and o.name.endswith("_plate"))]
    gh.render(shown, out, cams, size=size)


def main():
    patch, bare = option("--patch"), option("--bare", value=False)
    arm = bpy.data.objects["Player_Rig"]
    pieces = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    clips = gh.hero_clips()
    if patch:
        exec(patch, {"clips": clips, "gh": gh})
    mode, rest = (ARGS[0] if ARGS else ""), ARGS[1:]
    if mode == "check":
        check(arm, pieces, clips, rest)
    elif mode == "poke" and rest:
        poke(arm, pieces, clips, rest[0])
    elif mode == "shot" and len(rest) >= 3:
        shot(arm, pieces, clips, rest[0], rest[1], rest[2:], bare)
    else:
        print(__doc__)


main()
