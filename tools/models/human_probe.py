"""Probes for the hero's scene: how its clips pass the check, where the body comes out through a plate in a pose,
and close pictures of a pose. They work on the scene gen_human.py saves (the figure on its armature, before the
clips), so a change to a clip or a look at a pose does not need the figure built again.

blender -b -P tools/models/gen_human.py -- <out.glb> --game --blend <scene.blend>
blender -b <scene.blend> -P tools/models/human_probe.py -- [--set plate|leather|robe] [--patch "<python>"] check [<clip> ...]
blender -b <scene.blend> -P tools/models/human_probe.py -- [--patch "<python>"] poke <clip>:<share>[,<clip>:<share>...]
blender -b <scene.blend> -P tools/models/human_probe.py -- [--patch "<python>"] layers <clip>:<share>[,<clip>:<share>...]
blender -b <scene.blend> -P tools/models/human_probe.py -- [--patch "<python>"] [--bare] shot <out.png> <clip>:<share>
                                                            ["size=WxH"] "x,y,z>x,y,z@width" ["..." ...]

<clip>:<share> is a moment of a clip (share 0..1); "@pose:0" is the pose the figure was modelled in, "@rest:0" the
T-pose. --set: the set of armour poke, layers and shot look at (plate when not given). --patch runs python on the clips first (it sees `clips` and `gh`), to try other keys before writing them
into gen_human.hero_clips. --bare leaves the plates out of the pictures. A picture's view is the camera's place,
the point it looks at and the width it shows, in metres; with a bone's name for the point ("0.6,-0.6,0.2>hand_r@0.3")
the view looks at that bone's head in the moment and the place is measured from it.

poke: a point of the body, the cloth or a glove counts when a plate's face lies up to 5 cm behind it (2 cm for a glove;
never past where the ray leaves the piece again), turned the same way, and no plate lies before it (so it is in
view). Rigid plates are fitted to stay clear in standing, walking and running; this finds what is left in the other
clips, and whose weights carried the skin there.

layers: which plate lies over which in the modelled pose (a plate's face that has another plate up to 4 cm before
it), and in the listed moments where the one under comes out through the one over it (the order of the plates is
lost: a belly plate over the breast plate's edge, a lower lame over the one above it).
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
SOFT = ("glove", "mitt", "boot_foot", "kid", "shoe")  # what a set wears under its plates: poke counts it with the body,
GLOVED = 0.02              # looking for the plate over it no further than this (a glove is thin: further on lies its other side)


def option(name, value=True):
    """Take a flag (or an option with its value) out of the arguments."""
    if name not in ARGS:
        return "" if value else False
    i = ARGS.index(name)
    found = ARGS[i + 1] if value else True
    del ARGS[i:i + (2 if value else 1)]
    return found


KIND = option("--set") or "plate"  # the set of armour looked at: its pieces are "<Slot>_<set>_t<N>" (gen_human.tier_pieces)
TIER = int(option("--tier") or 4)  # ... at this tier


WORN = set()  # the names gen_human.tier_pieces gives for the pieces loaded (set in main)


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


def posed(obj, faces_only=False, looks=None, other=False):
    """World points and triangles of an object as the armature holds it now. looks: only the faces of these looks
    (other: all but them)."""
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    co = [ev.matrix_world @ v.co for v in mesh.vertices]
    mesh.calc_loop_triangles()
    rim, look = mesh.attributes.get("rim"), mesh.attributes.get("look")
    names = gh.human_plates.LOOKS
    tris = []
    for t in mesh.loop_triangles:
        if faces_only and rim is not None and rim.data[t.polygon_index].value != 0:  # a plate's face, not the strip where it ends
            continue
        if looks is not None and look is not None and (names[look.data[t.polygon_index].value] in looks) == other:
            continue
        tris.append(tuple(t.vertices))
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
    ground, made = gh.firm({o.name: o for o in pieces})  # as gen_human: loose cloth neither holds up nor cuts
    whole = gh.humanoid_rig.joined(ground, "A_whole")
    actions = gh.animal_rig.animate(arm, sub, gh.SPEEDS)
    for name, clip in sub.items():
        if clip.get("lies"):
            gh.settle(arm, actions[name], [whole])
    shown, extra = gh.firm({o.name: o for o in pieces if o.name in ("Body", "Undercloth", "Hair") or o.name in WORN})
    seen = gh.humanoid_rig.joined(shown, "A_seen")
    numbers = hc.measure(arm, [seen], actions, sub)
    for line in hc.report(numbers, hc.verdict(numbers, sub)):
        print("  CHECK " + line)
    for o in [whole, seen] + made + extra:
        bpy.data.objects.remove(o)


def poke(arm, pieces, clips, spec):
    """Where the body, the cloth or the gloves are out through a plate in the listed moments."""
    inner = [o for o in pieces if o.name in ("Body", "Undercloth")] + [o for o in pieces if (o.name in WORN and o.name.startswith("Hands_"))]
    outer = [o for o in pieces if o.name in WORN]
    wanted = moments(spec)
    actions = gh.animal_rig.animate(arm, {n: clips[n] for n in sorted({n for n, _ in wanted if not n.startswith("@")})}, gh.SPEEDS)
    rest = {o.name: at_rest(o) for o in inner + outer}
    weights = {o.name: shares(o) for o in inner}
    total = {}
    for name, share in wanted:
        stand(arm, actions, name, share)
        shells = []
        for o in outer:
            co, tris = posed(o, True, SOFT, other=True)
            shells.append((o.name, tris, BVHTree.FromPolygons(co, tris)))
        found = []
        for o in inner:
            co, tris = posed(o, looks=SOFT) if o.name in WORN else posed(o)
            itself = BVHTree.FromPolygons(co, tris)  # a plate past where the ray leaves the piece again is not over it
            for t in tris:
                a, b, c = (co[i] for i in t)
                n = (b - a).cross(c - a)
                if n.length < 1e-9:
                    continue
                n.normalize()
                mid = (a + b + c) / 3.0
                for p, vi in [(mid, t[0])] + [(co[i] * 0.85 + mid * 0.15, i) for i in t]:
                    best = None
                    depth = GLOVED if o.name in WORN else DEPTH
                    out = itself.ray_cast(p - n * 0.001, -n, depth)
                    if out[0] is not None:
                        depth = out[3] + 0.001
                    for sname, stris, tree in shells:
                        loc, sn, index, dist = tree.ray_cast(p, -n, depth)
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


def islands(obj, least=12):
    """A joined piece's separate plates: lists of vertex indices (rivets and other bits under `least` points are
    left out)."""
    parent = list(range(len(obj.data.vertices)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for e in obj.data.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            parent[a] = b
    groups = {}
    for v in range(len(parent)):
        groups.setdefault(find(v), []).append(v)
    return [g for g in groups.values() if len(g) >= least]


def layers(arm, pieces, clips, spec):
    """Where a plate that lies under another in the modelled pose comes out over it in the listed moments."""
    plates = [o for o in pieces if o.name in WORN]
    wanted = moments(spec)
    actions = gh.animal_rig.animate(arm, {n: clips[n] for n in sorted({n for n, _ in wanted if not n.startswith("@")})}, gh.SPEEDS)
    parts, names = [], []  # (object, its faces (outer faces only)) per plate
    for o in plates:
        rim = o.data.attributes.get("rim")
        rest = [o.matrix_world @ v.co for v in o.data.vertices]
        for k, group in enumerate(islands(o)):
            own = set(group)
            faces = [p.index for p in o.data.polygons if p.vertices[0] in own and (rim is None or rim.data[p.index].value == 0)]
            if not faces:
                continue
            zs, xs = [rest[i].z for i in group], [rest[i].x for i in group]
            parts.append((o, faces))
            names.append("%s#%d (z %.2f-%.2f, x %+.2f..%+.2f)" % (o.name, k, min(zs), max(zs), min(xs), max(xs)))

    def frame():
        """Per part: [(centre, normal)] of its faces, and a tree of them, as the armature holds the figure now."""
        cache, out = {}, []
        for o, faces in parts:
            if o.name not in cache:
                co, _tris = posed(o)
                cache[o.name] = co
            co = cache[o.name]
            polys = [[co[i] for i in o.data.polygons[f].vertices] for f in faces]
            cn = []
            for vs in polys:
                n = (vs[1] - vs[0]).cross(vs[2] - vs[0])
                if len(vs) == 4:
                    n += (vs[2] - vs[0]).cross(vs[3] - vs[0])
                cn.append((sum(vs, vs[0] * 0) / len(vs), n.normalized() if n.length > 1e-12 else n))
            points = [tuple(v) for vs in polys for v in vs]
            first, tris = 0, []
            for vs in polys:
                tris += [(first, first + a, first + a + 1) for a in range(1, len(vs) - 1)]
                first += len(vs)
            out.append((cn, BVHTree.FromPolygons(points, tris)))
        return out

    stand(arm, actions, "@pose", 0.0)
    base = frame()
    under = []  # (part, face, the part over it)
    for a, (cn, _tree) in enumerate(base):
        for f, (c, n) in enumerate(cn):
            if n.length < 0.5:
                continue
            best = None
            for b, (_cn, tree) in enumerate(base):
                if b == a:
                    continue
                loc, hn, _i, dist = tree.ray_cast(c + n * 0.0005, n, 0.04)
                if loc is not None and hn.dot(n) > 0.3 and (best is None or dist < best[1]):
                    best = (b, dist)
            if best is not None:
                under.append((a, f, best[0]))
    pairs = sorted({(a, b) for a, _f, b in under})
    print("LAYERS %d plates, %d of them lie over another; in the modelled pose:" % (len(parts), len({b for _a, b in pairs})))
    for a, b in pairs:
        print("LAYERS   %s under %s: %d faces" % (names[a], names[b], sum(1 for x, _f, y in under if (x, y) == (a, b))))
    worst = {}
    for name, share in wanted:
        stand(arm, actions, name, share)
        now = frame()
        out = {}
        for a, f, b in under:
            c, n = now[a][0][f]
            if n.length < 0.5:
                continue
            loc, hn, _i, dist = now[b][1].ray_cast(c - n * 0.0005, -n, 0.05)
            if loc is not None and hn.dot(n) > 0.3 and dist > THIN:
                out.setdefault((a, b), []).append((dist, tuple(round(x, 3) for x in c)))
        print("LAYERS %s %.2f: %d plates out over the one that lies on them" % (name, share, len(out)))
        for (a, b), ds in sorted(out.items(), key=lambda kv: -max(kv[1])[0]):
            deep, at = max(ds)
            print("LAYERS   %s out through %s: %d faces, deepest %.1f mm at %s" % (names[a], names[b], len(ds), deep * 1000, at))
            if deep > worst.get((a, b), (0.0, ""))[0]:
                worst[(a, b)] = (deep, "%s %.2f" % (name, share))
    print("LAYERS all: %d pairs out of order somewhere" % len(worst))
    for (a, b), (d, at) in sorted(worst.items(), key=lambda kv: -kv[1][0]):
        print("LAYERS   %.1f mm at %-14s %s through %s" % (d * 1000, at, names[a], names[b]))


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
        place = [float(x) for x in place.split(",")]
        if at in arm.pose.bones:  # a bone's head as the armature holds it now, the camera's place relative to it
            head = arm.matrix_world @ arm.pose.bones[at].head
            at, place = tuple(head), [h + d for h, d in zip(head, place)]
        else:
            at = tuple(float(x) for x in at.split(","))
        cams.append((tuple(place), at, float(wide)))
    shown = [o for o in pieces if o.name in ("Body", "Undercloth") or (o.name in WORN and not bare)]
    gh.render(shown, out, cams, size=size)


def main():
    patch, bare = option("--patch"), option("--bare", value=False)
    arm = bpy.data.objects["Player_Rig"]
    pieces = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    WORN.update(gh.tier_pieces([o.name for o in pieces], KIND, TIER))
    clips = gh.hero_clips()
    if patch:
        exec(patch, {"clips": clips, "gh": gh})
    mode, rest = (ARGS[0] if ARGS else ""), ARGS[1:]
    if mode == "check":
        check(arm, pieces, clips, rest)
    elif mode == "poke" and rest:
        poke(arm, pieces, clips, rest[0])
    elif mode == "layers" and rest:
        layers(arm, pieces, clips, rest[0])
    elif mode == "shot" and len(rest) >= 3:
        shot(arm, pieces, clips, rest[0], rest[1], rest[2:], bare)
    else:
        print(__doc__)


main()
