"""Harvestable plants per tier (fibre T1 flax ...), each with its three harvest stages.

Run headless:  blender -b -P tools/models/gen_node_plants.py -- [out_dir] [species]

Per species and variant k (1..3), one glb each (vertex colours "Col", sRGB, flat shaded, no textures):
  <Species>_k.glb        full clump
  <Species>_Half_k.glb   half harvested: one side cut down to stubs
  <Species>_Empty_k.glb  harvested: stubble, the low leaves and a couple of fallen stalks
Stalks are thin prisms, petals and leaves single faces (the game shader draws both sides), so a whole
clump stays cheap. Z up, base at z=0. game/data/visuals.json "node_models" maps fiber_t<N> to these.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ore_node as go  # noqa: E402  (hull)
import gen_trees as gt  # noqa: E402  (paint, polar, SUN)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/plants"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
UP = V((0, 0, 1))

SOIL = (V((0.44, 0.31, 0.21)), V((0.60, 0.44, 0.30)), V((0.72, 0.56, 0.40)))
STEM = (V((0.30, 0.45, 0.16)), V((0.47, 0.63, 0.24)), V((0.66, 0.78, 0.36)))
LEAF = (V((0.30, 0.50, 0.18)), V((0.42, 0.64, 0.24)), V((0.60, 0.78, 0.34)))
STRAW = (V((0.62, 0.50, 0.28)), V((0.80, 0.68, 0.42)), V((0.93, 0.85, 0.60)))
POD = (V((0.60, 0.46, 0.20)), V((0.80, 0.64, 0.30)), V((0.94, 0.82, 0.48)))
PETAL = (V((0.48, 0.64, 0.92)), V((0.63, 0.79, 0.98)), V((0.82, 0.92, 1.0)))
HEART = V((0.98, 0.93, 0.62))


def shade(pal, normal, rng, jitter=0.1, top=0.5):
    k = top * normal.z + (1.0 - top) * normal.dot(gt.SUN) + rng.uniform(-jitter, jitter)
    k = max(-1.0, min(1.0, k))
    return pal[1].lerp(pal[2], k) if k > 0 else pal[1].lerp(pal[0], -k)


def paint_all(bm, faces, pal, rng, jitter=0.1, top=0.5, k=1.0):
    bm.normal_update()
    for f in faces:
        if f.is_valid:
            gt.paint(bm, f, shade(pal, f.normal, rng, jitter, top) * k)


def frame(d):
    """Two unit vectors across direction d."""
    d = d.normalized()
    u = d.cross(UP if abs(d.z) < 0.95 else V((1, 0, 0))).normalized()
    return u, d.cross(u)


def stem(bm, pts, r0, r1, sides=3, rot=0.0):
    """A thin prism along a polyline, tapering from r0 to r1. Returns faces (side walls and the end cap)."""
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u, v = frame(d)
        r = r0 + (r1 - r0) * i / (len(pts) - 1)
        rings.append([bm.verts.new(p + (u * math.cos(rot + j * math.tau / sides) + v * math.sin(rot + j * math.tau / sides)) * r)
                      for j in range(sides)])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            faces.append(bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j])))
    cap = bm.faces.new(rings[-1])
    return faces, cap


def blade(bm, root, direction, length, width, droop=0.0, bend=1):
    """A flat leaf: a narrow diamond from root along direction, optionally bent down in the middle."""
    d = direction.normalized()
    u, _ = frame(d)
    if abs(d.z) > 0.9:
        u = V((1, 0, 0))
    faces = []
    mid = root + d * length * 0.45 + UP * droop * 0.3
    tip = root + d * length - UP * droop
    a = bm.verts.new(root)
    l = bm.verts.new(mid - u * width * 0.5)
    r = bm.verts.new(mid + u * width * 0.5)
    t = bm.verts.new(tip)
    if bend:
        faces.append(bm.faces.new((a, r, l)))
        faces.append(bm.faces.new((l, r, t)))
    else:
        faces.append(bm.faces.new((a, r, t, l)))
    return faces


def flower(bm, rng, centre, facing, size):
    """A five-petal flower facing `facing`: cupped petals, pale at the heart, and a small heart."""
    layer = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)
    hub = [bm.verts.new(centre + (u * math.cos(rot + i * math.tau / 5 + 0.63) + v * math.sin(rot + i * math.tau / 5 + 0.63)) * size * 0.2)
           for i in range(5)]
    for i in range(5):
        a = rot + i * math.tau / 5
        d = u * math.cos(a) + v * math.sin(a)
        s = u * -math.sin(a) + v * math.cos(a)
        k = rng.uniform(0.9, 1.1)
        tip = bm.verts.new(centre + d * size * k + n * size * 0.28)
        left = bm.verts.new(centre + d * size * 0.62 * k - s * size * 0.46 + n * size * 0.1)
        right = bm.verts.new(centre + d * size * 0.62 * k + s * size * 0.46 + n * size * 0.1)
        f = bm.faces.new((hub[(i - 1) % 5], left, tip, right, hub[i]))
        f.normal_update()
        lit = max(0.0, f.normal.dot(gt.SUN) if f.normal.dot(n) > 0 else -f.normal.dot(gt.SUN))
        base = PETAL[1].lerp(PETAL[2], lit * 0.6) * rng.uniform(0.94, 1.04)
        for loop in f.loops:
            c = PETAL[2].lerp(V((1, 1, 1)), 0.4) if loop.vert in hub else (base if loop.vert is tip else base.lerp(PETAL[0], 0.25))
            loop[layer] = (min(1, c.x), min(1, c.y), min(1, c.z), 1.0)
    top = bm.verts.new(centre + n * size * 0.2)
    for i in range(5):
        f = bm.faces.new((hub[i], hub[(i + 1) % 5], top))
        gt.paint(bm, f, HEART * rng.uniform(0.9, 1.0))


def pod(bm, rng, centre, r):
    """A round seed pod: a small faceted ball."""
    pts = [centre + V((0, 0, r * 1.15)), centre - V((0, 0, r * 0.9))]
    rot = rng.uniform(0, math.tau)
    for i in range(5):
        pts.append(centre + gt.polar(rot + i * math.tau / 5, r, rng.uniform(-0.2, 0.25) * r))
    return go.hull(bm, pts)


def soil_patch(bm, rng, radius):
    """A low irregular mound of bare earth."""
    pts = []
    n = 11
    for i in range(n):
        a = i * math.tau / n
        k = rng.uniform(0.88, 1.12)
        pts.append(gt.polar(a, radius * k, 0.0))
        pts.append(gt.polar(a + 0.2, radius * k * 0.7, rng.uniform(0.035, 0.06)))
    pts.append(V((0, 0, 0.075)))
    return [f for f in go.hull(bm, pts) if f.normal.z > -0.5]


def flax(seed):
    """Returns (full, half, empty) bmeshes of one flax clump: thin stalks fanning out like a sheaf,
    sky-blue five-petal flowers and golden pods on top, a tuft of dark leaves on a patch of soil."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.46), SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)  # the half that is harvested first
        count = rng.choice((18, 19, 20))
        green, straw, straw_tops, leaves, pods = [], [], [], [], []
        for i in range(count):
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.27 * math.sqrt((i + 0.5) / count)
            base = gt.polar(a, rad, 0.05)
            out = gt.polar(a, 1.0, 0.0)
            height = rng.uniform(0.7, 0.86) * (1.0 - 0.3 * (rad / 0.27) ** 2)
            lean = rad * rng.uniform(0.75, 1.15) + rng.uniform(0.0, 0.04)
            side = V((-out.y, out.x, 0)) * rng.uniform(-0.06, 0.06)
            top = base + out * lean + side + UP * height
            mid = base + out * lean * 0.3 + side * 0.6 + UP * height * 0.55
            rot = rng.uniform(0, math.tau)
            stalk_rng = random.Random(seed * 131 + i)
            is_cut = stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > -0.15)
            if is_cut:
                h = stalk_rng.uniform(0.1, 0.24)
                walls, cap = stem(bm, [base, base + (mid - base).normalized() * h], 0.021, 0.019, 4, rot)
                straw += walls
                straw_tops.append(cap)
                continue
            pts = gt.bezier(base, mid, top, 3)
            walls, cap = stem(bm, pts, 0.019, 0.011, 3, rot)
            green += walls + [cap]
            for j in range(stalk_rng.choice((3, 4))):  # narrow leaves up the stalk
                t = 0.2 + 0.18 * j + stalk_rng.uniform(-0.04, 0.04)
                p = base.lerp(mid, t).lerp(mid.lerp(top, t), t)
                la = a + stalk_rng.uniform(-1.6, 1.6) + (math.pi if j % 2 else 0)
                leaves += blade(bm, p, gt.polar(la, 1.0, 0.8), stalk_rng.uniform(0.13, 0.19), 0.045, 0.0, bend=0)
            facing = (UP + out * (0.35 + lean * 2.0) + side * 4).normalized()
            kind = stalk_rng.random()
            if kind < 0.8:
                flower(bm, stalk_rng, top + facing * 0.01, facing, stalk_rng.uniform(0.092, 0.112))
            else:
                pods += pod(bm, stalk_rng, top + UP * 0.02, stalk_rng.uniform(0.036, 0.044))
            for twig in range(2 if stalk_rng.random() < 0.45 else 1):  # side twigs with a pod or a smaller flower
                t = stalk_rng.uniform(0.58, 0.82)
                p = base.lerp(mid, t).lerp(mid.lerp(top, t), t)
                ta = a + stalk_rng.choice((-1, 1)) * stalk_rng.uniform(0.6, 1.5)
                end = p + gt.polar(ta, stalk_rng.uniform(0.08, 0.13), stalk_rng.uniform(0.07, 0.13))
                walls, cap = stem(bm, [p, end], 0.011, 0.008, 3, rot)
                green += walls + [cap]
                if stalk_rng.random() < 0.5:
                    pods += pod(bm, stalk_rng, end + UP * 0.02, stalk_rng.uniform(0.032, 0.04))
                else:
                    flower(bm, stalk_rng, end, (UP + gt.polar(ta, 0.7, 0.0)).normalized(), stalk_rng.uniform(0.075, 0.09))
        tuft = random.Random(seed * 7 + 2)
        for ring_r, n, long_ in ((0.2, 9, 0.24), (0.31, 13, 0.3)):  # low dark leaves around the foot
            for i in range(n):
                a = i * math.tau / n + tuft.uniform(-0.2, 0.2)
                root = gt.polar(a, ring_r * tuft.uniform(0.85, 1.1), 0.045)
                leaves += blade(bm, root, gt.polar(a + tuft.uniform(-0.3, 0.3), 1.0, tuft.uniform(0.7, 1.5)),
                                long_ * tuft.uniform(0.8, 1.15), tuft.uniform(0.065, 0.09), tuft.uniform(0.04, 0.1))
        if stage == "empty":  # a couple of cut stalks left lying by the patch
            lie = random.Random(seed * 7 + 3)
            for _ in range(2):
                a = lie.uniform(0, math.tau)
                p0 = gt.polar(a, lie.uniform(0.4, 0.5), 0.02)
                d = gt.polar(a + lie.uniform(0.9, 1.6), 1.0, 0.0)
                p1 = p0 + d * lie.uniform(0.3, 0.4)
                walls, cap = stem(bm, [p0, p1], 0.016, 0.011, 3, 0.3)
                green += walls + [cap]
                leaves += blade(bm, p0.lerp(p1, 0.5), (d + gt.polar(a, 0.8, 0.2)).normalized(), 0.11, 0.035, 0.0, bend=0)
                pods += pod(bm, lie, p1 + V((0, 0, 0.02)), 0.033)
        paint_all(bm, green, STEM, paint_rng, 0.12, 0.3)
        paint_all(bm, straw, STRAW, paint_rng, 0.1, 0.3, 0.9)
        paint_all(bm, straw_tops, STRAW, paint_rng, 0.05, 0.9, 1.08)
        paint_all(bm, pods, POD, paint_rng, 0.08, 0.5)
        bm.normal_update()
        for f in leaves:
            if f.is_valid:
                gt.paint(bm, f, LEAF[1].lerp(LEAF[2] if paint_rng.random() < 0.5 else LEAF[0], paint_rng.uniform(0.1, 0.7)))
        stages.append(bm)
    return stages


# --- T2 hemp ------------------------------------------------------------------------------
HEMP_STEM = (V((0.34, 0.44, 0.17)), V((0.50, 0.60, 0.25)), V((0.68, 0.76, 0.38)))
HEMP_LEAF = (V((0.14, 0.34, 0.16)), V((0.22, 0.47, 0.21)), V((0.40, 0.62, 0.28)))
HEMP_SEED = (V((0.44, 0.50, 0.20)), V((0.60, 0.66, 0.30)), V((0.78, 0.82, 0.44)))


def palm(bm, rng, root, out, size, fingers=5):
    """A palmate leaf: pointed fingers fanning from one point, the middle one longest, tips drooping."""
    out = out.normalized()
    side = V((-out.y, out.x, 0.0)).normalized()
    faces = []
    for i in range(fingers):
        t = i / (fingers - 1) * 2.0 - 1.0  # -1 .. 1 across the hand
        a = t * 1.25 + rng.uniform(-0.08, 0.08)
        d = out * math.cos(a) + side * math.sin(a)
        long_ = size * (1.0 - 0.45 * abs(t)) * rng.uniform(0.92, 1.08)
        d = (d + UP * (0.1 - 0.25 * abs(t))).normalized()
        faces += blade(bm, root, d, long_, size * 0.2, droop=long_ * 0.3, bend=1)
    return faces


def seed_spike(bm, rng, base, r, h):
    """An upright lumpy spike of seed clusters: a few stacked knobbly rings."""
    pts = [base]
    for z, k, n in ((0.18, 0.85, 5), (0.45, 1.0, 5), (0.72, 0.72, 4)):
        rot = rng.uniform(0, math.tau)
        for i in range(n):
            pts.append(base + gt.polar(rot + i * math.tau / n, r * k * rng.uniform(0.6, 1.3), h * z + rng.uniform(-0.035, 0.035)))
    pts.append(base + V((rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01), h)))
    return go.hull(bm, pts)


def hemp(seed):
    """Returns (full, half, empty) bmeshes of one hemp stand: tall straight canes with layered palmate
    leaves and olive seed spikes on top, on a patch of soil with a few weeds."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.44), SOIL, paint_rng, 0.12, 0.6, 0.9)
        cut_dir = rng.uniform(0, math.tau)
        count = rng.choice((8, 9))
        canes, straw, straw_tops, leaves, seeds = [], [], [], [], []
        for i in range(count):
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.24 * math.sqrt((i + 0.5) / count)
            base = gt.polar(a, rad, 0.05)
            out = gt.polar(a, 1.0, 0.0)
            height = rng.uniform(1.0, 1.4) * (1.0 - 0.12 * rad / 0.24)
            top = base + out * rad * rng.uniform(0.25, 0.5) + V((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), height))
            rot = rng.uniform(0, math.tau)
            cane_rng = random.Random(seed * 131 + i)
            is_cut = stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > -0.1)
            if is_cut:
                h = cane_rng.uniform(0.12, 0.3)
                walls, cap = stem(bm, [base, base + (top - base).normalized() * h], 0.03, 0.027, 4, rot)
                straw += walls
                straw_tops.append(cap)
                continue
            walls, cap = stem(bm, [base, base.lerp(top, 0.5), top], 0.028, 0.016, 4, rot)
            canes += walls + [cap]
            layers = cane_rng.choice((4, 5))
            turn = cane_rng.uniform(0, math.tau)
            for j in range(layers):  # leaves in layers up the cane, big below and small above
                t = 0.2 + 0.68 * j / (layers - 1)
                p = base.lerp(top, t)
                size = (0.48 - 0.23 * t) * cane_rng.uniform(0.9, 1.1)
                for half_turn in (0.0, math.pi):
                    if half_turn and cane_rng.random() < 0.25:
                        continue
                    la = turn + j * 1.9 + half_turn + cane_rng.uniform(-0.3, 0.3)
                    d = gt.polar(la, 1.0, 0.25)
                    leaves += palm(bm, cane_rng, p, d, size, 5)
            seeds += seed_spike(bm, cane_rng, top - UP * 0.02, cane_rng.uniform(0.042, 0.05), cane_rng.uniform(0.17, 0.22))
            if cane_rng.random() < 0.5:  # a smaller side spike
                p = base.lerp(top, 0.93)
                d = gt.polar(cane_rng.uniform(0, math.tau), 0.07, 0.0)
                seeds += seed_spike(bm, cane_rng, p + d, 0.032, 0.14)
        weeds = random.Random(seed * 7 + 2)
        n = 12
        low = []
        for i in range(n):  # short weeds around the foot
            a = i * math.tau / n + weeds.uniform(-0.25, 0.25)
            root = gt.polar(a, weeds.uniform(0.22, 0.36), 0.04)
            low += blade(bm, root, gt.polar(a + weeds.uniform(-0.4, 0.4), 1.0, weeds.uniform(1.0, 2.2)),
                         weeds.uniform(0.13, 0.22), weeds.uniform(0.05, 0.07), weeds.uniform(0.02, 0.06))
        if stage == "empty":  # a couple of leaves left lying by the patch
            lie = random.Random(seed * 7 + 3)
            for _ in range(2):
                a = lie.uniform(0, math.tau)
                leaves += palm(bm, lie, gt.polar(a, lie.uniform(0.42, 0.5), 0.025), gt.polar(a + lie.uniform(-1, 1), 1.0, 0.0), 0.2, 5)
        paint_all(bm, canes, HEMP_STEM, paint_rng, 0.1, 0.3)
        paint_all(bm, straw, STRAW, paint_rng, 0.1, 0.3, 0.9)
        paint_all(bm, straw_tops, STRAW, paint_rng, 0.05, 0.9, 1.08)
        paint_all(bm, seeds, HEMP_SEED, paint_rng, 0.1, 0.5)
        bm.normal_update()
        for f in leaves:  # lighter near the top of the stand, a little variety per finger
            if f.is_valid:
                z = f.calc_center_median().z
                k = max(0.0, min(1.0, z / 1.2)) * 0.6 + paint_rng.uniform(-0.15, 0.3)
                gt.paint(bm, f, HEMP_LEAF[1].lerp(HEMP_LEAF[2], k) if k > 0 else HEMP_LEAF[1].lerp(HEMP_LEAF[0], -k * 2))
        for f in low:
            if f.is_valid:
                gt.paint(bm, f, LEAF[1].lerp(LEAF[2] if paint_rng.random() < 0.5 else LEAF[0], paint_rng.uniform(0.1, 0.7)))
        stages.append(bm)
    return stages


SPECIES = [("Flax", flax, 3, 201), ("Hemp", hemp, 3, 211)]
PARTS = ("", "_Half", "_Empty")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Plant")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, count, seed in SPECIES:
        if ONLY and ONLY.lower() != name.lower():
            continue
        for k in range(count):
            for part, bm in zip(PARTS, build(seed + k)):
                mesh = bpy.data.meshes.new("%s%s_%d" % (name, part, k + 1))
                bm.to_mesh(mesh)
                bm.free()
                for p in mesh.polygons:
                    p.use_smooth = False
                mesh.color_attributes.active_color = mesh.color_attributes["Col"]
                mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
                mesh.materials.append(mat)
                obj = bpy.data.objects.new(mesh.name, mesh)
                bpy.context.collection.objects.link(obj)
                tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
                print("%-16s tris: %d" % (obj.name, tris))
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB",
                                          use_selection=True, export_yup=True, export_colors=True,
                                          export_normals=True, export_texcoords=False, export_apply=True)
                bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
