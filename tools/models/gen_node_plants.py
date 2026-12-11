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


def palm(bm, rng, root, out, size, fingers=5, width=0.2, spread=1.25):
    """A palmate leaf: pointed fingers fanning from one point, the middle one longest, tips drooping."""
    out = out.normalized()
    side = V((-out.y, out.x, 0.0)).normalized()
    faces = []
    for i in range(fingers):
        t = i / (fingers - 1) * 2.0 - 1.0  # -1 .. 1 across the hand
        a = t * spread + rng.uniform(-0.08, 0.08)
        d = out * math.cos(a) + side * math.sin(a)
        long_ = size * (1.0 - 0.45 * abs(t)) * rng.uniform(0.92, 1.08)
        d = (d + UP * (0.1 - 0.25 * abs(t))).normalized()
        faces += blade(bm, root, d, long_, size * width, droop=long_ * 0.3, bend=1)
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


# --- T3 cotton ----------------------------------------------------------------------------
CO_BARK = (V((0.36, 0.22, 0.16)), V((0.52, 0.33, 0.23)), V((0.68, 0.47, 0.33)))
CO_CUT = (V((0.74, 0.60, 0.42)), V((0.88, 0.76, 0.56)), V((0.96, 0.88, 0.70)))
CO_LEAF = (V((0.16, 0.36, 0.16)), V((0.25, 0.50, 0.21)), V((0.42, 0.64, 0.28)))
CO_HUSK = (V((0.46, 0.33, 0.20)), V((0.62, 0.46, 0.28)), V((0.78, 0.62, 0.40)))
CO_FLUFF = (V((0.62, 0.60, 0.57)), V((0.80, 0.79, 0.76)), V((0.94, 0.94, 0.92)))
CO_BUD = (V((0.30, 0.44, 0.18)), V((0.44, 0.60, 0.26)), V((0.60, 0.74, 0.36)))


def husk(bm, rng, centre, facing, size):
    """The dry star that holds a cotton boll: five pointed leaves opening away from `facing`."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)
    faces = []
    for i in range(5):
        a = rot + i * math.tau / 5
        d = (u * math.cos(a) + v * math.sin(a)) * 0.95 + n * 0.3
        faces += blade(bm, centre - n * size * 0.25, d, size * rng.uniform(0.9, 1.15), size * 0.5, 0.0, bend=0)
    return faces


def puff(bm, rng, centre, r):
    """A soft round tuft: a ring of five points, a smaller ring above and a blunt underside."""
    pts = [centre - V((0, 0, r * 0.75))]
    rot = rng.uniform(0, math.tau)
    for i in range(5):
        pts.append(centre + gt.polar(rot + i * math.tau / 5, r * rng.uniform(0.9, 1.05), rng.uniform(-0.12, 0.12) * r))
    for i in range(3):
        pts.append(centre + gt.polar(rot + 0.5 + i * math.tau / 3, r * 0.55, r * rng.uniform(0.62, 0.78)))
    return go.hull(bm, pts)


def boll(bm, rng, centre, facing, size):
    """An open cotton boll: four puffs of fluff side by side. Returns the fluff faces."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)
    faces = []
    for i in range(4):
        a = rot + i * math.tau / 4
        c = centre + (u * math.cos(a) + v * math.sin(a)) * size * 0.42 + n * size * rng.uniform(0.25, 0.4)
        faces += puff(bm, rng, c, size * rng.uniform(0.52, 0.62))
    return faces


def cotton(seed):
    """Returns (full, half, empty) bmeshes of one cotton bush: a short woody stem forking into spreading
    branches with three-lobed leaves, white bolls in brown husk stars all over the top."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.45), SOIL, paint_rng, 0.12, 0.6, 0.8)
        cut_dir = rng.uniform(0, math.tau)
        bark, cuts, leaves, husks, fluff, buds = [], [], [], [], [], []
        fork = V((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), rng.uniform(0.2, 0.26)))
        walls, cap = stem(bm, [V((0, 0, 0.03)), fork], 0.05, 0.04, 5, rng.uniform(0, 1))
        bark += walls + [cap]

        def head(point, facing, r_, picked):
            """What sits on the end of a twig: a boll, a green bud or an empty husk."""
            kind = r_.random()
            size = r_.uniform(0.14, 0.165)
            flat = V((facing.x, facing.y, 0.0))
            if flat.length > 0.05:  # a leaf under the head, on the outer side
                la = math.atan2(flat.y, flat.x) + r_.uniform(-0.8, 0.8)
                leaves.extend(palm(bm, r_, point - UP * 0.05, gt.polar(la, 1.0, -0.1), r_.uniform(0.17, 0.22), 3, width=0.5, spread=0.75))
            if kind < 0.12:
                buds.extend(pod(bm, r_, point + facing * 0.03, 0.05))
                return
            husks.extend(husk(bm, r_, point, facing, size * 0.85))
            if not picked:
                fluff.extend(boll(bm, r_, point, facing, size))

        count = rng.choice((7, 8))
        for i in range(count):
            a = i * math.tau / count + rng.uniform(-0.25, 0.25)
            inner = i % 3 == 2  # every third branch goes up through the middle
            reach = rng.uniform(0.12, 0.2) if inner else rng.uniform(0.36, 0.48)
            end = gt.polar(a, reach, rng.uniform(0.72, 0.82) if inner else rng.uniform(0.5, 0.66))
            mid = fork.lerp(end, 0.5) + gt.polar(a, reach * 0.22, -0.06)
            br = random.Random(seed * 131 + i)
            on_cut_side = math.cos(a - cut_dir) > 0.0
            picked = stage == "half" and on_cut_side
            shorten = stage == "empty" or (picked and br.random() < 0.5)
            rot = br.uniform(0, math.tau)
            if shorten:
                t = br.uniform(0.3, 0.5) if stage == "empty" else br.uniform(0.5, 0.65)
                pts = [fork, fork.lerp(mid, t), fork.lerp(mid, t).lerp(mid.lerp(end, t), t)]
                walls, cap = stem(bm, pts, 0.032, 0.026, 4, rot)
                bark += walls
                cuts.append(cap)
                if stage == "empty" and br.random() < 0.45:  # an empty husk left on a stub
                    husks.extend(husk(bm, br, pts[-1] + UP * 0.02, (UP + gt.polar(a, 0.6, 0)).normalized(), 0.1))
                continue
            pts = gt.bezier(fork, mid, end, 3)
            walls, cap = stem(bm, pts, 0.032, 0.016, 4, rot)
            bark += walls + [cap]
            facing = (UP + gt.polar(a, 0.25 if inner else 0.9, 0.0)).normalized()
            head(end, facing, br, picked)
            for j in range(1 if inner or i % 2 else 2):  # side twigs, each with its own head
                t = 0.45 + 0.3 * j + br.uniform(-0.05, 0.05)
                p = fork.lerp(mid, t).lerp(mid.lerp(end, t), t)
                ta = a + (1 if j else -1) * br.uniform(0.7, 1.3)
                tip = p + gt.polar(ta, br.uniform(0.14, 0.2), br.uniform(0.1, 0.2))
                walls, cap = stem(bm, [p, tip], 0.016, 0.011, 3, rot)
                bark += walls + [cap]
                head(tip, (UP + gt.polar(ta, 0.8, 0.0)).normalized(), br, picked)
            for j in range(3):  # three-lobed leaves along the branch, bigger below
                t = 0.3 + 0.27 * j + br.uniform(-0.05, 0.05)
                p = fork.lerp(mid, t).lerp(mid.lerp(end, t), t)
                la = a + br.uniform(-1.4, 1.4)
                leaves += palm(bm, br, p - UP * 0.02, gt.polar(la, 1.0, 0.1), (0.24 - 0.05 * j) * br.uniform(0.9, 1.1),
                               3, width=0.5, spread=0.75)
        low = random.Random(seed * 7 + 2)
        n = 6 if stage != "empty" else 4
        for i in range(n):  # big leaves low on the stem
            a = i * math.tau / n + low.uniform(-0.3, 0.3)
            leaves += palm(bm, low, fork * 0.75 + gt.polar(a, 0.05, 0.0), gt.polar(a, 1.0, 0.15), low.uniform(0.24, 0.3),
                           3, width=0.5, spread=0.75)
        if stage == "empty":  # tufts of fluff dropped on the soil
            lie = random.Random(seed * 7 + 3)
            for _ in range(3):
                c = gt.polar(lie.uniform(0, math.tau), lie.uniform(0.25, 0.42), 0.06)
                fluff += puff(bm, lie, c, lie.uniform(0.045, 0.06))
        paint_all(bm, bark, CO_BARK, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, CO_CUT, paint_rng, 0.05, 0.8)
        paint_all(bm, fluff, CO_FLUFF, paint_rng, 0.1, 0.4)
        paint_all(bm, buds, CO_BUD, paint_rng, 0.08, 0.5)
        bm.normal_update()
        for f in husks:
            if f.is_valid:
                gt.paint(bm, f, CO_HUSK[1].lerp(CO_HUSK[2] if paint_rng.random() < 0.5 else CO_HUSK[0], paint_rng.uniform(0.1, 0.8)))
        for f in leaves:
            if f.is_valid:
                z = f.calc_center_median().z
                k = max(0.0, min(1.0, z / 0.7)) * 0.5 + paint_rng.uniform(-0.2, 0.3)
                gt.paint(bm, f, CO_LEAF[1].lerp(CO_LEAF[2], k) if k > 0 else CO_LEAF[1].lerp(CO_LEAF[0], -k * 2))
        stages.append(bm)
    return stages


# --- T4 silver nettle ---------------------------------------------------------------------
NE_STEM = (V((0.24, 0.16, 0.24)), V((0.37, 0.26, 0.36)), V((0.52, 0.39, 0.50)))
NE_LEAF = (V((0.35, 0.42, 0.44)), V((0.57, 0.63, 0.63)), V((0.80, 0.84, 0.83)))
NE_TASSEL = (V((0.60, 0.66, 0.62)), V((0.78, 0.83, 0.79)), V((0.92, 0.95, 0.92)))
NE_SOIL = (V((0.38, 0.31, 0.26)), V((0.53, 0.44, 0.37)), V((0.66, 0.57, 0.48)))


def nettle_leaf(bm, rng, root, out, size):
    """A heart-shaped saw-toothed leaf: two halves folded down from the midrib, big teeth on the edge.
    Returns its faces (a fan around a point on the midrib)."""
    d = out.normalized()
    side = V((-d.y, d.x, 0.0)).normalized()
    droop = size * rng.uniform(0.45, 0.7)

    def at(t, w):
        return root + d * size * 1.3 * t + side * size * w - UP * (droop * t * t + abs(w) * size * 0.3)

    hub = bm.verts.new(at(0.45, 0.0) + UP * size * 0.03)
    start = bm.verts.new(at(0.0, 0.0))
    tip = bm.verts.new(at(1.0, 0.0))
    faces = []
    for sign in (1, -1):
        rim = [start]
        for t, w in ((0.06, 0.36), (0.34, 0.43), (0.45, 0.28), (0.66, 0.31), (0.76, 0.15)):
            rim.append(bm.verts.new(at(t + rng.uniform(-0.02, 0.02), sign * w * rng.uniform(0.9, 1.1))))
        rim.append(tip)
        for a, b in zip(rim, rim[1:]):
            faces.append(bm.faces.new((hub, b, a) if sign > 0 else (hub, a, b)))
    return faces


def nettle(seed):
    """Returns (full, half, empty) bmeshes of one silver nettle clump: dark purple stems arching out
    like a fountain, crossed pairs of frosted saw-toothed leaves, drooping silver tassels."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.45), NE_SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)
        count = rng.choice((7, 8))
        stems, cuts, leaves, tassels = [], [], [], []
        for i in range(count):
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.22 * math.sqrt((i + 0.5) / count)
            base = gt.polar(a, rad, 0.05)
            out = gt.polar(a, 1.0, 0.0)
            height = rng.uniform(0.85, 1.12) * (1.0 - 0.15 * rad / 0.22)
            lean = rad * rng.uniform(1.3, 2.0) + 0.03
            top = base + out * lean + UP * height
            mid = base + out * lean * 0.15 + UP * height * 0.55
            rot = rng.uniform(0, math.tau)
            st = random.Random(seed * 131 + i)
            is_cut = stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > -0.1)
            if is_cut:
                h = st.uniform(0.14, 0.32)
                walls, cap = stem(bm, [base, base + (mid - base).normalized() * h], 0.03, 0.026, 4, rot)
                stems += walls
                cuts.append(cap)
                continue
            walls, cap = stem(bm, gt.bezier(base, mid, top, 3), 0.023, 0.012, 4, rot)
            stems += walls + [cap]
            levels = 5
            turn = st.uniform(0, math.tau)
            for j in range(levels):  # crossed pairs of leaves, big below and small above
                t = 0.2 + 0.78 * j / (levels - 1)
                p = base.lerp(mid, t).lerp(mid.lerp(top, t), t)
                size = (0.40 - 0.2 * t) * st.uniform(0.9, 1.1)
                for half_turn in (0.0, math.pi):
                    la = turn + j * math.pi / 2 + half_turn + st.uniform(-0.25, 0.25)
                    leaves += nettle_leaf(bm, st, p, gt.polar(la, 1.0, 0.35), size)
                    if j >= 2 and st.random() < 0.55:  # a tassel of seed beads hanging from the upper pairs
                        d = gt.polar(la + st.uniform(-0.5, 0.5), 1.0, 0.0)
                        p1 = p + d * 0.07 - UP * 0.04
                        p2 = p1 + d * 0.04 - UP * st.uniform(0.2, 0.32)
                        walls, cap = stem(bm, [p, p1, p2], 0.02, 0.011, 3, 0.0)
                        tassels += walls + [cap]
        sprout = random.Random(seed * 7 + 2)
        for _ in range(4):  # small silver seedlings on the soil
            c = gt.polar(sprout.uniform(0, math.tau), sprout.uniform(0.28, 0.4), 0.05)
            turn = sprout.uniform(0, math.tau)
            for k in range(4):
                leaves += nettle_leaf(bm, sprout, c, gt.polar(turn + k * math.pi / 2, 1.0, 0.5), sprout.uniform(0.08, 0.11))
        if stage == "empty":  # a couple of leaves left lying by the patch
            lie = random.Random(seed * 7 + 3)
            for _ in range(2):
                a = lie.uniform(0, math.tau)
                leaves += nettle_leaf(bm, lie, gt.polar(a, lie.uniform(0.42, 0.5), 0.04), gt.polar(a + lie.uniform(-1, 1), 1.0, 0.0), 0.2)
        paint_all(bm, stems, NE_STEM, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.08)
        paint_all(bm, tassels, NE_TASSEL, paint_rng, 0.08, 0.4)
        bm.normal_update()
        for f in leaves:  # frosted where they face the sky or the sun, teal-grey in the folds
            if f.is_valid:
                n = f.normal if f.normal.z >= 0 else -f.normal
                gt.paint(bm, f, shade(NE_LEAF, n, paint_rng, 0.12, 0.45))
        stages.append(bm)
    return stages



NS_BARK = (V((0.27, 0.23, 0.28)), V((0.41, 0.36, 0.42)), V((0.56, 0.51, 0.56)))
NS_LEAF = (V((0.24, 0.24, 0.37)), V((0.35, 0.36, 0.51)), V((0.51, 0.53, 0.68)))
NS_SILK = (V((0.60, 0.56, 0.70)), V((0.78, 0.75, 0.85)), V((0.92, 0.91, 0.96)))
NS_POD = (V((0.27, 0.21, 0.22)), V((0.40, 0.32, 0.32)), V((0.54, 0.45, 0.43)))
NS_SOIL = (V((0.31, 0.28, 0.27)), V((0.44, 0.40, 0.38)), V((0.57, 0.53, 0.50)))


def silk_tassel(bm, rng, top, length, r, picked=False):
    """A split pod with a thick teardrop of silk pouring out of it. Returns (pod faces, silk faces)."""
    rot = rng.uniform(0, math.tau)
    pts = [top + UP * r * 0.9]
    for i in range(5):
        pts.append(top + gt.polar(rot + i * math.tau / 5, r * 0.95, -r * (0.9 if not picked else 0.5)))
    pod_faces = go.hull(bm, pts)
    if picked:
        return pod_faces, []
    sway = gt.polar(rng.uniform(0, math.tau), length * rng.uniform(0.0, 0.08), 0.0)
    line = [top - UP * r * 0.6, top - UP * length * 0.35 + sway * 0.3, top - UP * length * 0.7 + sway * 0.7, top - UP * length + sway]
    radii = [r * 0.75, r * 1.25, r * 0.95]
    rings = [[bm.verts.new(line[k] + gt.polar(rot + j * math.tau / 5, radii[k], 0.0)) for j in range(5)] for k in range(3)]
    tip = bm.verts.new(line[3])
    faces = []
    for ra, rb in zip(rings, rings[1:]):
        for j in range(5):
            faces.append(bm.faces.new((ra[j], rb[j], rb[(j + 1) % 5], ra[(j + 1) % 5])))
    for j in range(5):
        faces.append(bm.faces.new((rings[2][j], tip, rings[2][(j + 1) % 5])))
    return pod_faces, faces


def nightsilk(seed):
    """Returns (full, half, empty) bmeshes of one nightsilk shrub: a twisted dark trunk, branches arching
    over like a small weeping willow, midnight-blue blades and pale silk tassels hanging from the dome."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.46), NS_SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)
        bark, cuts, leaves, pods, silk = [], [], [], [], []
        twist = rng.uniform(0, math.tau)
        fork = V((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(0.4, 0.46)))
        bend = gt.polar(twist, 0.045, 0.0)
        trunk = [V((0, 0, 0.03)) + (fork - V((0, 0, 0.03))) * t + bend * math.sin(t * math.tau) * (1.0 - 0.5 * t) for t in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
        walls, cap = stem(bm, trunk, 0.07, 0.048, 6, rng.uniform(0, 1))
        bark += walls + [cap]
        for i in range(3):  # root flares
            ra = twist + i * math.tau / 3 + rng.uniform(-0.3, 0.3)
            walls, cap = stem(bm, [gt.polar(ra, 0.03, 0.14), gt.polar(ra, 0.13, 0.03)], 0.04, 0.02, 3, 0.0)
            bark += walls + [cap]

        count = rng.choice((7, 8))
        for i in range(count):
            a = i * math.tau / count + rng.uniform(-0.2, 0.2)
            reach = rng.uniform(0.42, 0.52)
            rise = rng.uniform(0.42, 0.54)
            drop = rng.uniform(0.34, 0.46)
            br = random.Random(seed * 131 + i)

            def at(t, a=a, reach=reach, rise=rise, drop=drop):
                if t <= 0.45:
                    z = rise * (1.0 - ((t - 0.45) / 0.45) ** 2)
                else:
                    z = rise - drop * ((t - 0.45) / 0.55) ** 2
                return fork + gt.polar(a, reach * t ** 0.85, z)

            on_cut_side = math.cos(a - cut_dir) > 0.0
            picked = stage == "half" and on_cut_side
            shorten = stage == "empty" or (picked and br.random() < 0.45)
            rot = br.uniform(0, math.tau)
            if shorten:
                t_end = br.uniform(0.18, 0.3) if stage == "empty" else br.uniform(0.25, 0.4)
                walls, cap = stem(bm, [at(0.0), at(t_end * 0.5), at(t_end)], 0.036, 0.028, 4, rot)
                bark += walls
                cuts.append(cap)
                if br.random() < 0.6:  # a twig with an empty pod and a leaf or two left on the stub
                    p = at(t_end * 0.7)
                    ta = a + br.choice((-1, 1)) * br.uniform(0.6, 1.2)
                    tip = p + gt.polar(ta, 0.14, 0.08)
                    walls, cap = stem(bm, [p, tip], 0.014, 0.01, 3, rot)
                    bark += walls + [cap]
                    pd, _ = silk_tassel(bm, br, tip - UP * 0.03, 0.0, 0.04, True)
                    pods += pd
                    leaves += blade(bm, p, gt.polar(ta + 1.2, 1.0, 0.5), 0.2, 0.07, 0.03)
                continue
            pts = [at(t) for t in (0.0, 0.2, 0.42, 0.62, 0.82, 1.0)]
            walls, cap = stem(bm, pts, 0.034, 0.01, 4, rot)
            bark += walls + [cap]
            n_leaf = 18
            for j in range(n_leaf):  # narrow blades: fanning up near the crown, hanging further out
                t = 0.12 + 0.88 * j / (n_leaf - 1)
                la = a + (1 if j % 2 else -1) * br.uniform(0.5, 1.3) * (1.0 - 0.4 * t)
                dz = max(-1.1, 0.6 - 2.0 * t) + br.uniform(-0.15, 0.15)
                length = br.uniform(0.17, 0.24)
                leaves += blade(bm, at(t), gt.polar(la, 1.0, dz), length, 0.1, 0.04 + 0.03 * t)
            for t in ((1.0, 0.66) if i % 2 == 0 else (0.92,)):  # silk tassels under the arch
                p = at(t) + gt.polar(a, 0.05, -0.05)
                if t < 0.9:
                    p += gt.polar(a + br.choice((-1, 1)) * 1.57, 0.1, 0.0)
                pd, sk = silk_tassel(bm, br, p, br.uniform(0.36, 0.46), br.uniform(0.058, 0.07), picked)
                pods += pd
                silk += sk
        top = random.Random(seed * 7 + 5)
        if stage != "empty":  # a tuft of upright blades closing the top of the dome
            for j in range(14):
                la = j * 2.39996 + top.uniform(-0.3, 0.3)
                leaves += blade(bm, fork + UP * top.uniform(0.24, 0.38) + gt.polar(la, 0.03 + 0.01 * j, 0.0),
                                gt.polar(la, 1.0, top.uniform(0.1, 0.7)), top.uniform(0.2, 0.27), 0.11, 0.05)
        sprout = random.Random(seed * 7 + 2)
        for _ in range(3):  # tiny indigo seedlings
            c = gt.polar(sprout.uniform(0, math.tau), sprout.uniform(0.3, 0.4), 0.05)
            turn = sprout.uniform(0, math.tau)
            for k in range(3):
                leaves += blade(bm, c, gt.polar(turn + k * math.tau / 3, 1.0, 0.9), sprout.uniform(0.09, 0.12), 0.04, 0.01)
        if stage == "empty":  # silk wisps and leaves dropped on the soil
            lie = random.Random(seed * 7 + 3)
            for _ in range(2):
                la = lie.uniform(0, math.tau)
                c = gt.polar(la, lie.uniform(0.26, 0.36), 0.075)
                d = gt.polar(la + 1.57 + lie.uniform(-0.4, 0.4), 1.0, 0.0)
                side = V((-d.y, d.x, 0.0))
                walls, cap = stem(bm, [c - d * 0.13 + side * 0.02, c - d * 0.04 - side * 0.01, c + d * 0.05 + side * 0.01, c + d * 0.14 - side * 0.02],
                                  0.012, 0.034, 4, 0.0)
                silk += walls + [cap]
            for _ in range(3):
                la = lie.uniform(0, math.tau)
                leaves += blade(bm, gt.polar(la, lie.uniform(0.3, 0.46), 0.06), gt.polar(la + lie.uniform(-1.5, 1.5), 1.0, 0.0), 0.2, 0.07, 0.0)
        paint_all(bm, bark, NS_BARK, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.08)
        paint_all(bm, pods, NS_POD, paint_rng, 0.1, 0.4)
        paint_all(bm, silk, NS_SILK, paint_rng, 0.08, 0.3)
        bm.normal_update()
        for f in leaves:  # lighter indigo towards the top of the dome, deep in the skirt
            if f.is_valid:
                n = f.normal if f.normal.z >= 0 else -f.normal
                c = shade(NS_LEAF, n, paint_rng, 0.15, 0.4)
                k = max(0.0, min(1.0, (f.calc_center_median().z - 0.35) / 0.6))
                gt.paint(bm, f, c * (0.82 + 0.26 * k))
        stages.append(bm)
    return stages



SF_GOLD = (V((0.55, 0.43, 0.20)), V((0.77, 0.66, 0.34)), V((0.92, 0.84, 0.54)))
SF_LEAF = (V((0.56, 0.56, 0.26)), V((0.72, 0.72, 0.36)), V((0.88, 0.87, 0.52)))
SF_PETAL = (V((0.54, 0.65, 0.84)), V((0.71, 0.80, 0.93)), V((0.88, 0.93, 0.99)))
SF_HEART = V((0.35, 0.86, 1.0))
SF_CUT = (V((0.78, 0.70, 0.50)), V((0.90, 0.84, 0.64)), V((0.98, 0.94, 0.78)))
SF_SOIL = (V((0.33, 0.30, 0.29)), V((0.46, 0.42, 0.40)), V((0.59, 0.55, 0.52)))


def star_flower(bm, rng, centre, facing, size):
    """A five-pointed star: long sharp folded petals and a small heart that glows in the game
    (material index 1). Paints itself."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)

    def ring(angle, r, lift):
        return centre + (u * math.cos(angle) + v * math.sin(angle)) * r + n * lift

    hub = [bm.verts.new(ring(rot + (i + 0.5) * math.tau / 5, size * 0.2, 0.0)) for i in range(5)]
    for i in range(5):
        a = rot + i * math.tau / 5
        k = rng.uniform(0.92, 1.08)
        tip = bm.verts.new(ring(a, size * k, size * 0.12))
        rib = bm.verts.new(ring(a, size * 0.42, size * 0.16))
        left = bm.verts.new(ring(a - 0.52, size * 0.5, size * 0.02))
        right = bm.verts.new(ring(a + 0.52, size * 0.5, size * 0.02))
        for quad in ((hub[(i - 1) % 5], left, tip, rib), (rib, tip, right, hub[i])):
            f = bm.faces.new(quad)
            f.normal_update()
            nn = f.normal if f.normal.dot(n) > 0 else -f.normal
            gt.paint(bm, f, shade(SF_PETAL, nn, rng, 0.08, 0.3))
        f = bm.faces.new((hub[(i - 1) % 5], rib, hub[i]))
        gt.paint(bm, f, SF_PETAL[1].lerp(SF_PETAL[2], 0.5))
    top = bm.verts.new(centre + n * size * 0.2)
    for i in range(5):
        f = bm.faces.new((hub[i], hub[(i + 1) % 5], top))
        f.material_index = 1
        gt.paint(bm, f, SF_HEART * rng.uniform(0.92, 1.0))


def starflax(seed):
    """Returns (full, half, empty) bmeshes of one starflax sheaf: tall golden stalks standing close
    together, each ending at its own height in an icy star with a glowing heart or in a gold bud."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.42), SF_SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)
        count = rng.choice((13, 14, 15))
        gold, cuts, leaves = [], [], []
        for i in range(count):
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.17 * math.sqrt((i + 0.5) / count)
            base = gt.polar(a, rad, 0.05)
            out = gt.polar(a, 1.0, 0.0)
            height = rng.uniform(0.85, 1.3)
            lean = rad * rng.uniform(0.7, 1.3) + 0.02
            top = base + out * lean + UP * height
            mid = base + out * lean * 0.25 + UP * height * 0.55
            rot = rng.uniform(0, math.tau)
            st = random.Random(seed * 131 + i)
            is_cut = stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > -0.1)
            if is_cut:
                h = st.uniform(0.15, 0.34)
                walls, cap = stem(bm, [base, base + (mid - base).normalized() * h], 0.026, 0.023, 4, rot)
                gold += walls
                cuts.append(cap)
                continue
            walls, cap = stem(bm, gt.bezier(base, mid, top, 3), 0.022, 0.013, 4, rot)
            gold += walls + [cap]
            for j in range(st.choice((3, 4))):  # short narrow leaves hugging the stalk
                t = 0.25 + 0.17 * j + st.uniform(-0.04, 0.04)
                p = base.lerp(mid, t).lerp(mid.lerp(top, t), t)
                la = a + st.uniform(-1.3, 1.3)
                leaves += blade(bm, p, gt.polar(la, 1.0, 1.3), st.uniform(0.16, 0.22), 0.05, 0.02)
            facing = (UP + out * st.uniform(0.8, 1.3) + gt.polar(st.uniform(0, math.tau), 0.25, 0.0)).normalized()
            if st.random() < 0.82:
                star_flower(bm, st, top + facing * 0.015, facing, st.uniform(0.165, 0.195))
            else:  # a closed pointed bud
                u, v = frame(facing)
                pts = [top + facing * 0.13, top - facing * 0.01]
                pts += [top + facing * 0.045 + (u * math.cos(k * math.tau / 4) + v * math.sin(k * math.tau / 4)) * 0.034 for k in range(4)]
                gold += go.hull(bm, pts)
        tuft = random.Random(seed * 7 + 2)
        n = 11
        for i in range(n):  # short golden shoots around the foot
            a = i * math.tau / n + tuft.uniform(-0.25, 0.25)
            root = gt.polar(a, tuft.uniform(0.2, 0.3), 0.045)
            leaves += blade(bm, root, gt.polar(a + tuft.uniform(-0.4, 0.4), 1.0, tuft.uniform(1.2, 2.2)),
                            tuft.uniform(0.16, 0.26), 0.055, tuft.uniform(0.02, 0.06))
        if stage == "empty":  # two cut stalks and a star left lying by the patch
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            for k in range(2):
                p0 = gt.polar(a + k * 0.5, 0.3 + 0.05 * k, 0.075)
                d = gt.polar(a + 1.45 + k * 0.3, 1.0, 0.0)
                p1 = p0 + d * lie.uniform(0.26, 0.32) - gt.polar(a, 0.08, 0.0)
                walls, cap = stem(bm, [p0, p1], 0.02, 0.013, 4, 0.3)
                gold += walls + [cap]
            star_flower(bm, lie, gt.polar(a + math.pi + lie.uniform(-0.6, 0.6), 0.34, 0.085), (UP + gt.polar(a, 0.25, 0.0)).normalized(), 0.16)
        bm.normal_update()
        for f in gold:  # dark amber at the ground, pale gold at the top
            if f.is_valid:
                k = max(0.0, min(1.0, f.calc_center_median().z / 0.9))
                gt.paint(bm, f, shade(SF_GOLD, f.normal, paint_rng, 0.1, 0.3) * (0.74 + 0.32 * k))
        paint_all(bm, cuts, SF_CUT, paint_rng, 0.05, 0.9)
        for f in leaves:
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                gt.paint(bm, f, shade(SF_LEAF, nn, paint_rng, 0.12, 0.4))
        stages.append(bm)
    return stages



CH_LEAF = (V((0.20, 0.40, 0.15)), V((0.32, 0.56, 0.21)), V((0.50, 0.71, 0.31)))
CH_STEM = (V((0.30, 0.46, 0.18)), V((0.44, 0.62, 0.26)), V((0.60, 0.76, 0.36)))
CH_PETAL = (V((0.66, 0.69, 0.72)), V((0.83, 0.84, 0.84)), V((0.95, 0.95, 0.93)))
CH_DOME = (V((0.80, 0.56, 0.10)), V((0.95, 0.75, 0.17)), V((1.0, 0.89, 0.38)))
CH_BUD = (V((0.62, 0.70, 0.52)), V((0.80, 0.86, 0.70)), V((0.93, 0.95, 0.85)))


def daisy(bm, rng, centre, facing, size, petals=8):
    """A chamomile head: a raised yellow dome in a flat ring of short white petals. Paints itself."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)

    def ring(angle, r, lift):
        return centre + (u * math.cos(angle) + v * math.sin(angle)) * r + n * lift

    step = math.tau / petals
    for i in range(petals):
        a = rot + i * step
        k = rng.uniform(0.9, 1.08)
        sag = rng.uniform(-0.12, 0.02) * size
        f = bm.faces.new((bm.verts.new(ring(a - step * 0.3, size * 0.25, 0.0)), bm.verts.new(ring(a - step * 0.44, size * 0.8 * k, sag)),
                          bm.verts.new(ring(a, size * k, sag)), bm.verts.new(ring(a + step * 0.44, size * 0.8 * k, sag)),
                          bm.verts.new(ring(a + step * 0.3, size * 0.25, 0.0))))
        f.normal_update()
        nn = f.normal if f.normal.dot(n) > 0 else -f.normal
        gt.paint(bm, f, shade(CH_PETAL, nn, rng, 0.07, 0.35))
    pts = [centre + n * size * 0.34] + [ring(rot + i * math.tau / 6, size * 0.36, 0.02 * size) for i in range(6)]
    faces = go.hull(bm, pts)
    bm.normal_update()
    for f in faces:
        gt.paint(bm, f, shade(CH_DOME, f.normal, rng, 0.06, 0.5))


def chamomile(seed):
    """Returns (full, half, empty) bmeshes of one chamomile cushion: a low mound of feathery leaves
    dotted all over with white daisies on short stems."""
    stages = []
    R, H = 0.36, 0.36
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.43), SOIL, paint_rng, 0.12, 0.6, 0.85)
        cut_dir = rng.uniform(0, math.tau)
        stems, cuts, leaves, buds = [], [], [], []

        def dome(a, t):
            """A point on the cushion: t=0 at the top, 1 at the rim."""
            return gt.polar(a, R * math.sin(t * 1.45) / math.sin(1.45), 0.06 + H * math.cos(t * 1.45))

        def is_cut(a, t):
            return stage == "empty" or (stage == "half" and (math.cos(a - cut_dir) * t > 0.05))

        body_rng = random.Random(seed * 7 + 8)
        body_pts = []
        for ring_t, n in ((0.0, 1), (0.45, 6), (0.85, 9), (1.0, 9)):  # the solid green heart of the cushion
            for k in range(n):
                a = k * math.tau / n + body_rng.uniform(-0.2, 0.2) + ring_t * 2
                if not is_cut(a, max(ring_t, 0.2)):
                    q = dome(a, ring_t) * body_rng.uniform(0.76, 0.86)
                    q.z = 0.05 if ring_t == 1.0 else q.z
                    body_pts.append(q)
        body = go.hull(bm, body_pts) if len(body_pts) > 6 else []
        count = rng.choice((15, 16, 17))
        for i in range(count):  # flowers spread over the whole cushion
            t = math.sqrt((i + 0.6) / count)
            a = i * 2.39996 + rng.uniform(-0.25, 0.25)
            st = random.Random(seed * 131 + i)
            foot = gt.polar(a, R * 0.45 * t, 0.05)
            if is_cut(a, t):
                h = st.uniform(0.07, 0.17)
                foot = gt.polar(a, R * 0.62 * t, 0.05)
                walls, cap = stem(bm, [foot, foot + (UP + gt.polar(a, 0.3 * t, 0.0)).normalized() * h], 0.027, 0.024, 4, st.uniform(0, 1))
                stems += walls
                cuts.append(cap)
                continue
            p = dome(a, t)
            facing = (UP * 1.2 + gt.polar(a, 1.4 * t, 0.0) + gt.polar(st.uniform(0, math.tau), 0.2, 0.0)).normalized()
            head = p + facing * st.uniform(0.05, 0.11)
            walls, cap = stem(bm, [foot, p - facing * 0.03, head], 0.012, 0.009, 3, st.uniform(0, 1))
            stems += walls + [cap]
            if st.random() < 0.88:
                daisy(bm, st, head, facing, st.uniform(0.09, 0.105))
            else:
                buds += pod(bm, st, head + facing * 0.02, 0.03)
        leaf = random.Random(seed * 7 + 2)
        n_leaf = 30
        for i in range(n_leaf):  # feathery leaves covering the mound
            t = 0.25 + 0.75 * math.sqrt((i + 0.5) / n_leaf)
            a = i * 2.39996 + leaf.uniform(-0.3, 0.3)
            size = leaf.uniform(0.15, 0.2)
            if is_cut(a, t):
                leaf.random()
                continue
            root = dome(a, t) * 0.8
            root.z = max(root.z, 0.06)
            leaves += palm(bm, leaf, root, gt.polar(a + leaf.uniform(-0.5, 0.5), 1.0, 1.3 - 1.3 * t), size, 5, width=0.3, spread=1.5)
        if stage != "full":  # a few small leaves left low between the stubs
            low = random.Random(seed * 7 + 6)
            for i in range(5):
                a = cut_dir + (i - 2) * (0.5 if stage == "half" else 1.25) + low.uniform(-0.2, 0.2)
                leaves += palm(bm, low, gt.polar(a, low.uniform(0.1, 0.24), 0.055), gt.polar(a, 1.0, 0.25), low.uniform(0.09, 0.12), 3, width=0.3, spread=1.2)
        if stage == "empty":  # cut flowers left lying by the stubs
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            for k in range(2):
                c = gt.polar(a + k * 0.7, 0.3, 0.085)
                d = gt.polar(a + k * 0.7 + 1.7, 1.0, 0.0)
                walls, cap = stem(bm, [c - d * 0.2 - gt.polar(a, 0.05, 0.01), c], 0.012, 0.009, 3, 0.2)
                stems += walls + [cap]
                daisy(bm, lie, c + UP * 0.01, (UP + d * 0.5).normalized(), 0.085)
            buds += pod(bm, lie, gt.polar(a + 2.6, 0.3, 0.085), 0.03)
        paint_all(bm, body, CH_LEAF, paint_rng, 0.1, 0.5, 0.8)
        paint_all(bm, stems, CH_STEM, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.1)
        paint_all(bm, buds, CH_BUD, paint_rng, 0.08, 0.5)
        bm.normal_update()
        for f in leaves:  # darker deep in the cushion, fresh on top
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                k = max(0.0, min(1.0, f.calc_center_median().z / 0.35))
                gt.paint(bm, f, shade(CH_LEAF, nn, paint_rng, 0.14, 0.45) * (0.8 + 0.25 * k))
        stages.append(bm)
    return stages



SG_LEAF = (V((0.34, 0.45, 0.39)), V((0.51, 0.62, 0.54)), V((0.70, 0.79, 0.70)))
SG_FLOWER = (V((0.41, 0.28, 0.54)), V((0.57, 0.43, 0.71)), V((0.74, 0.62, 0.85)))
SG_STEM = (V((0.30, 0.34, 0.18)), V((0.43, 0.47, 0.26)), V((0.57, 0.61, 0.35)))


def oval_leaf(bm, rng, root, out, length, width, droop):
    """A thick oval leaf folded along its midrib (two quads a side). Returns its faces."""
    d = out.normalized()
    side = V((-d.y, d.x, 0.0)).normalized()
    lift = UP * width * 0.28

    def at(t, w):
        return root + d * length * t + side * width * w + lift * abs(w) - UP * droop * t * t

    mid = [bm.verts.new(at(t, 0.0)) for t in (0.0, 0.5, 1.0)]
    faces = []
    for sign in (1, -1):
        rim = [bm.verts.new(at(t + rng.uniform(-0.03, 0.03), sign * w * 0.5)) for t, w in ((0.22, 0.7), (0.56, 1.0), (0.86, 0.6))]
        quads = ((mid[0], rim[0], rim[1], mid[1]), (mid[1], rim[1], rim[2], mid[2]))
        for q in quads:
            faces.append(bm.faces.new(q if sign < 0 else q[::-1]))
    return faces


def sage_spike(bm, rng, base, top, r0=0.02):
    """A stem carrying a column of stacked flower whorls that shrink to a pointed tip.
    Returns (stem faces, flower faces)."""
    d = (top - base).normalized()
    u, v = frame(d)
    length = (top - base).length
    start = base + d * length * rng.uniform(0.4, 0.48)
    walls, cap = stem(bm, [base, start + d * 0.02], r0, r0 * 0.7, 4, rng.uniform(0, 1))
    whorls = 5 if length > 0.5 else 4
    step = (top - start).length / (whorls + 0.4)
    flowers = []
    for k in range(whorls):
        r = 0.072 - 0.034 * k / (whorls - 1)
        c = start + d * step * k
        rot = rng.uniform(0, math.tau)
        pts = [c + (u * math.cos(rot + j * math.tau / 5) + v * math.sin(rot + j * math.tau / 5)) * r * rng.uniform(0.9, 1.1) + d * step * 0.25
               for j in range(5)]
        pts += [c - d * step * 0.05, c + d * step * (1.05 if k < whorls - 1 else 1.5)]
        flowers += go.hull(bm, pts)
    return walls + [cap], flowers


def sage(seed):
    """Returns (full, half, empty) bmeshes of one sage plant: a bowl of grey-green oval leaves with a
    cluster of upright violet flower spikes in the middle."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.43), SOIL, paint_rng, 0.12, 0.6, 0.85)
        cut_dir = rng.uniform(0, math.tau)
        stems, cuts, leaves, flowers = [], [], [], []

        def is_cut(a):
            return stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > 0.0)

        count = rng.choice((8, 9, 10))
        for i in range(count):  # flower spikes, tallest in the middle
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.13 * math.sqrt((i + 0.3) / count)
            base = gt.polar(a, rad, 0.05)
            st = random.Random(seed * 131 + i)
            height = st.uniform(0.5, 0.62) * (1.25 - 0.45 * i / count)
            direction = (UP + gt.polar(a, 0.1 + rad * 2.2, 0.0)).normalized()
            if is_cut(a) and i > 0 or stage == "empty":
                h = st.uniform(0.1, 0.24)
                walls, cap = stem(bm, [base, base + (UP + gt.polar(a, 0.35, 0.0)).normalized() * h], 0.024, 0.021, 4, st.uniform(0, 1))
                stems += walls
                cuts.append(cap)
                continue
            sf, ff = sage_spike(bm, st, base, base + direction * height)
            stems += sf
            flowers += ff
        leaf = random.Random(seed * 7 + 2)
        for n, length, rise, start_r in ((9, 0.36, 0.3, 0.08), (7, 0.31, 0.8, 0.06), (6, 0.25, 1.5, 0.04)):  # the bowl, in layers
            for k in range(n):
                a = k * math.tau / n + leaf.uniform(-0.2, 0.2) + n
                ln = length * leaf.uniform(0.88, 1.1)
                droop = ln * leaf.uniform(0.12, 0.25)
                if is_cut(a):
                    continue
                leaves += oval_leaf(bm, leaf, gt.polar(a, start_r, 0.06), gt.polar(a, 1.0, rise), ln, ln * 0.5, droop)
        if stage != "full":  # a few small leaves left low on the cut side
            low = random.Random(seed * 7 + 6)
            for i in range(4 if stage == "empty" else 2):
                a = cut_dir + (i - 1.5) * (1.5 if stage == "empty" else 0.9) + low.uniform(-0.3, 0.3)
                ln = low.uniform(0.17, 0.24)
                leaves += oval_leaf(bm, low, gt.polar(a, 0.1, 0.06), gt.polar(a, 1.0, 0.1), ln, ln * 0.5, ln * 0.15)
        if stage == "empty":  # one cut spike left lying on the soil
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            c = gt.polar(a, 0.3, 0.1)
            d = gt.polar(a + 1.6, 1.0, 0.0)
            sf, ff = sage_spike(bm, lie, c - d * 0.2, c + d * 0.2, 0.014)
            stems += sf
            flowers += ff
        paint_all(bm, stems, SG_STEM, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.1)
        paint_all(bm, flowers, SG_FLOWER, paint_rng, 0.12, 0.45)
        bm.normal_update()
        for f in leaves:  # silvery where they face the sky, dull green in the folds
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                gt.paint(bm, f, shade(SG_LEAF, nn, paint_rng, 0.1, 0.5))
        stages.append(bm)
    return stages



WO_GOLD = (V((0.80, 0.56, 0.09)), V((0.94, 0.76, 0.15)), V((1.0, 0.90, 0.36)))
WO_HEART = V((0.93, 0.50, 0.10))
WO_BUD = (V((0.62, 0.24, 0.13)), V((0.80, 0.36, 0.18)), V((0.93, 0.52, 0.28)))
WO_STEM = (V((0.36, 0.17, 0.13)), V((0.52, 0.26, 0.19)), V((0.68, 0.39, 0.29)))
WO_LEAF = (V((0.14, 0.33, 0.14)), V((0.22, 0.47, 0.19)), V((0.36, 0.61, 0.27)))


def wort_flower(bm, rng, centre, facing, size):
    """A golden five-point star with a small orange tuft in the middle. Paints itself."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)

    def ring(angle, r, lift):
        return centre + (u * math.cos(angle) + v * math.sin(angle)) * r + n * lift

    hub = [bm.verts.new(ring(rot + (i + 0.5) * math.tau / 5, size * 0.24, 0.0)) for i in range(5)]
    for i in range(5):
        a = rot + i * math.tau / 5
        k = rng.uniform(0.9, 1.1)
        f = bm.faces.new((hub[(i - 1) % 5], bm.verts.new(ring(a - 0.4, size * 0.62 * k, size * 0.08)), bm.verts.new(ring(a, size * k, size * 0.02)),
                          bm.verts.new(ring(a + 0.4, size * 0.62 * k, size * 0.08)), hub[i]))
        f.normal_update()
        nn = f.normal if f.normal.dot(n) > 0 else -f.normal
        gt.paint(bm, f, shade(WO_GOLD, nn, rng, 0.12, 0.4))
    top = bm.verts.new(centre + n * size * 0.3)
    for i in range(5):
        gt.paint(bm, bm.faces.new((hub[i], hub[(i + 1) % 5], top)), WO_HEART * rng.uniform(0.9, 1.05))


def wort(seed):
    """Returns (full, half, empty) bmeshes of one St John's wort: red-brown stems spreading like a
    goblet under one wide, almost flat cap of golden star flowers."""
    stages = []
    R = 0.36
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.37), SOIL, paint_rng, 0.12, 0.6, 0.85)
        cut_dir = rng.uniform(0, math.tau)
        top_z = rng.uniform(0.6, 0.66)
        stems, cuts, leaves, buds = [], [], [], []

        def cap(a, t):
            return gt.polar(a, R * t, top_z - 0.17 * t * t)

        def is_cut(a, t):
            return stage == "empty" or (stage == "half" and math.cos(a - cut_dir) * max(t, 0.15) > 0.03)

        count = rng.choice((8, 9, 10))
        for i in range(count):  # stems fanning out from one foot
            t = math.sqrt(i / (count - 1)) * 0.82
            a = i * 2.39996 + rng.uniform(-0.25, 0.25)
            st = random.Random(seed * 131 + i)
            base = gt.polar(a, 0.03 + 0.1 * t, 0.05)
            end = cap(a, t) - UP * 0.05
            mid = base.lerp(end, 0.5) - gt.polar(a, 0.07 * t, 0.0) + UP * 0.05
            rot = st.uniform(0, 1)
            if is_cut(a, t):
                h = st.uniform(0.1, 0.22)
                walls, capf = stem(bm, [base, base + (mid - base).normalized() * h], 0.024, 0.021, 4, rot)
                stems += walls
                cuts.append(capf)
                continue
            walls, capf = stem(bm, gt.bezier(base, mid, end, 3), 0.02, 0.012, 4, rot)
            stems += walls + [capf]
            for fork in (-1, 1):  # two short twigs holding up the cap
                tip = cap(a + fork * 0.5, min(1.0, t + 0.22)) - UP * 0.04
                p = mid.lerp(end, 0.55)
                walls, capf = stem(bm, [p, tip], 0.011, 0.008, 3, rot)
                stems += walls + [capf]
            for j in range(3):  # pairs of small leaves
                tt = 0.32 + 0.2 * j
                p = base.lerp(mid, tt).lerp(mid.lerp(end, tt), tt)
                for half_turn in (0.0, math.pi):
                    la = a + 1.57 + half_turn + st.uniform(-0.4, 0.4)
                    leaves += blade(bm, p, gt.polar(la, 1.0, 0.25), st.uniform(0.11, 0.14), 0.06, 0.02)
        body_pts = []
        ring_rng = random.Random(seed * 7 + 8)
        for ring_t, n in ((0.0, 1), (0.5, 6), (1.0, 10)):  # the solid underside of the cap
            for k in range(n):
                a = k * math.tau / n + ring_rng.uniform(-0.15, 0.15)
                if not is_cut(a, ring_t):
                    body_pts += [cap(a, ring_t) - UP * 0.015, cap(a, ring_t * 0.8) - UP * 0.09]
        body = go.hull(bm, body_pts) if len(body_pts) > 8 else []
        fl = random.Random(seed * 7 + 2)
        n_flowers = 30
        for i in range(n_flowers):  # the golden cap
            t = math.sqrt((i + 0.5) / n_flowers)
            a = i * 2.39996 + fl.uniform(-0.2, 0.2)
            size = fl.uniform(0.09, 0.105)
            kind = fl.random()
            if is_cut(a, t):
                continue
            facing = (UP + gt.polar(a, 0.9 * t * t, 0.0) + gt.polar(fl.uniform(0, math.tau), 0.15, 0.0)).normalized()
            p = cap(a, t) + UP * fl.uniform(0.0, 0.03)
            if kind < 0.1:
                buds += pod(bm, fl, p + UP * 0.03, 0.03)
            else:
                wort_flower(bm, fl, p, facing, size)
        edge = random.Random(seed * 7 + 5)
        for k in range(12):  # dark leaves peeking out under the rim
            a = k * math.tau / 12 + edge.uniform(-0.15, 0.15)
            ln = edge.uniform(0.11, 0.14)
            if not is_cut(a, 1.0):
                leaves += blade(bm, cap(a, 0.9) - UP * 0.05, gt.polar(a, 1.0, -0.25), ln, 0.065, 0.02)
        if stage != "full":  # a few leaves left low on the cut side
            low = random.Random(seed * 7 + 6)
            for i in range(5 if stage == "empty" else 3):
                a = cut_dir + (i - 2) * (1.2 if stage == "empty" else 0.6) + low.uniform(-0.3, 0.3)
                leaves += blade(bm, gt.polar(a, low.uniform(0.08, 0.2), 0.055), gt.polar(a, 1.0, 0.2), low.uniform(0.11, 0.14), 0.065, 0.02)
        if stage == "empty":  # a fallen flower by the stubs
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            wort_flower(bm, lie, gt.polar(a, 0.28, 0.095), (UP + gt.polar(a, 0.3, 0.0)).normalized(), 0.095)
        paint_all(bm, stems, WO_STEM, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.1)
        paint_all(bm, buds, WO_BUD, paint_rng, 0.08, 0.5)
        bm.normal_update()
        for f in body:  # gold between the flowers, leaf green underneath
            if f.is_valid:
                gt.paint(bm, f, shade(WO_GOLD, f.normal, paint_rng, 0.1, 0.5) * 0.8 if f.normal.z > 0.2 else shade(WO_LEAF, -f.normal, paint_rng, 0.1, 0.5) * 0.85)
        bm.normal_update()
        for f in leaves:
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                gt.paint(bm, f, shade(WO_LEAF, nn, paint_rng, 0.12, 0.45))
        stages.append(bm)
    return stages



AR_PETAL = (V((0.78, 0.33, 0.08)), V((0.93, 0.50, 0.13)), V((1.0, 0.68, 0.26)))
AR_DISC = (V((0.50, 0.24, 0.10)), V((0.66, 0.36, 0.14)), V((0.80, 0.50, 0.22)))
AR_LEAF = (V((0.30, 0.50, 0.20)), V((0.45, 0.66, 0.28)), V((0.64, 0.80, 0.42)))
AR_STALK = (V((0.40, 0.52, 0.26)), V((0.55, 0.67, 0.36)), V((0.70, 0.80, 0.48)))


def sun_flower(bm, rng, centre, facing, size, petals=13):
    """An arnica head: a raised brown-orange disc in a shaggy ring of long narrow orange petals.
    Paints itself."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)

    def ring(angle, r, lift):
        return centre + (u * math.cos(angle) + v * math.sin(angle)) * r + n * lift

    step = math.tau / petals
    for i in range(petals):
        a = rot + i * step + rng.uniform(-0.08, 0.08)
        k = rng.uniform(0.82, 1.1)
        sag = rng.uniform(-0.22, 0.0) * size
        f = bm.faces.new((bm.verts.new(ring(a - step * 0.3, size * 0.3, 0.0)), bm.verts.new(ring(a - step * 0.46, size * k, sag)),
                          bm.verts.new(ring(a + rng.uniform(-0.1, 0.1) * step, size * k * 0.9, sag)),
                          bm.verts.new(ring(a + step * 0.46, size * k * rng.uniform(0.92, 1.05), sag)), bm.verts.new(ring(a + step * 0.3, size * 0.3, 0.0))))
        f.normal_update()
        nn = f.normal if f.normal.dot(n) > 0 else -f.normal
        gt.paint(bm, f, shade(AR_PETAL, nn, rng, 0.12, 0.35))
    pts = [centre + n * size * 0.3] + [ring(rot + i * math.tau / 7, size * 0.4, 0.03 * size) for i in range(7)]
    faces = go.hull(bm, pts)
    bm.normal_update()
    for f in faces:
        gt.paint(bm, f, shade(AR_DISC, f.normal, rng, 0.08, 0.5))


def arnica(seed):
    """Returns (full, half, empty) bmeshes of one arnica: a flat rosette of broad light-green leaves and
    a few tall separate stalks, each carrying one big shaggy orange sun."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.4), SF_SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)
        stalks, cuts, leaves, buds = [], [], [], []
        count = rng.choice((6, 7))
        for i in range(count):
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.03 + 0.1 * math.sqrt(i / count)
            base = gt.polar(a, rad, 0.05)
            st = random.Random(seed * 131 + i)
            height = (0.98 - 0.09 * i) * st.uniform(0.92, 1.06) if i < 5 else st.uniform(0.45, 0.6)
            lean = (0.05 + rad * 1.6) * st.uniform(0.8, 1.3)
            top = base + gt.polar(a, lean, height)
            mid = base + gt.polar(a, lean * 0.25, height * 0.55)
            rot = st.uniform(0, 1)
            is_cut = stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > -0.1)
            if is_cut:
                h = st.uniform(0.14, 0.34)
                walls, cap = stem(bm, [base, base + (mid - base).normalized() * h], 0.024, 0.021, 4, rot)
                stalks += walls
                cuts.append(cap)
                continue
            walls, cap = stem(bm, gt.bezier(base, mid, top, 3), 0.02, 0.013, 4, rot)
            stalks += walls + [cap]
            p = base.lerp(mid, 0.5).lerp(mid.lerp(top, 0.5), 0.5)
            for half_turn in (0.0, math.pi):  # one pair of small leaves halfway up
                la = a + 1.57 + half_turn + st.uniform(-0.4, 0.4)
                leaves += blade(bm, p, gt.polar(la, 1.0, 0.7), st.uniform(0.14, 0.18), 0.06, 0.03)
            facing = (UP + gt.polar(a, st.uniform(0.35, 0.75), 0.0) + gt.polar(st.uniform(0, math.tau), 0.2, 0.0)).normalized()
            if i < 5 or st.random() < 0.4:
                buds += pod(bm, st, top, 0.035)  # the green cup under the head
                sun_flower(bm, st, top + facing * 0.03, facing, st.uniform(0.15, 0.175))
            else:
                u, v = frame(facing)
                pts = [top + facing * 0.12, top - facing * 0.02]
                pts += [top + facing * 0.04 + (u * math.cos(k * math.tau / 5) + v * math.sin(k * math.tau / 5)) * 0.042 for k in range(5)]
                buds += go.hull(bm, pts)
        leaf = random.Random(seed * 7 + 2)
        shrink = 0.72 if stage == "empty" else 1.0
        for n, length, rise, start_r in ((7, 0.34, 0.16, 0.06), (5, 0.24, 0.55, 0.04)):  # the rosette
            for k in range(n):
                a = k * math.tau / n + leaf.uniform(-0.2, 0.2) + n
                ln = length * leaf.uniform(0.88, 1.1) * shrink
                droop = ln * leaf.uniform(0.1, 0.2)
                leaves += oval_leaf(bm, leaf, gt.polar(a, start_r, 0.06), gt.polar(a, 1.0, rise), ln, ln * 0.48, droop)
        if stage == "empty":  # one cut head left lying by the rosette
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            sun_flower(bm, lie, gt.polar(a, 0.3, 0.12), (UP + gt.polar(a, 0.5, 0.0)).normalized(), 0.16)
        paint_all(bm, stalks, AR_STALK, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.1)
        paint_all(bm, buds, AR_STALK, paint_rng, 0.08, 0.5, 0.9)
        bm.normal_update()
        for f in leaves:
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                gt.paint(bm, f, shade(AR_LEAF, nn, paint_rng, 0.1, 0.5))
        stages.append(bm)
    return stages



YA_FROND = (V((0.20, 0.42, 0.43)), V((0.30, 0.56, 0.55)), V((0.46, 0.72, 0.69)))
YA_STALK = (V((0.24, 0.30, 0.38)), V((0.35, 0.42, 0.51)), V((0.50, 0.57, 0.66)))
YA_DISC = (V((0.48, 0.56, 0.72)), V((0.66, 0.73, 0.85)), V((0.82, 0.87, 0.94)))
YA_MOON = V((0.70, 0.84, 0.98))


def frond(bm, rng, root, out, length, width):
    """A fern-like leaf: an arching midrib with pairs of pointed lobes shrinking to the tip.
    Returns its faces."""
    d = V((out.x, out.y, 0.0)).normalized()
    side = V((-d.y, d.x, 0.0))
    rise = out.z
    n = 4
    spine = []
    for k in range(n + 1):
        t = k / n
        spine.append(root + d * length * t + UP * (length * (rise * t - (0.55 + rise * 0.6) * t * t)))
    verts = [bm.verts.new(p) for p in spine]
    faces = []
    for k in range(n):
        w = width * (1.0 - 0.75 * k / n) * rng.uniform(0.85, 1.15)
        along = (spine[k + 1] - spine[k])
        for sign in (1, -1):
            tip = bm.verts.new(spine[k] + along * 0.75 + side * sign * w - UP * w * 0.2)
            faces.append(bm.faces.new((verts[k], tip, verts[k + 1]) if sign > 0 else (verts[k], verts[k + 1], tip)))
    return faces


def moon_disc(bm, rng, centre, facing, r):
    """A flat flower plate with a bumpy top. Returns (plate faces, glowing centre faces)."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)

    def ring(k, count, rad, lift):
        ang = rot + k * math.tau / count
        return centre + (u * math.cos(ang) + v * math.sin(ang)) * rad + n * lift

    pts = [ring(k, 8, r * rng.uniform(0.92, 1.08), rng.uniform(-0.04, 0.04) * r) for k in range(8)]
    pts += [ring(k + 0.5, 6, r * 0.72, -0.3 * r) for k in range(6)]
    pts += [ring(k + 0.3, 5, r * 0.5, r * rng.uniform(0.2, 0.3)) for k in range(5)]
    pts.append(centre + n * r * 0.36)
    faces = go.hull(bm, pts)
    bm.normal_update()
    heart = [f for f in faces if f.normal.dot(n) > 0.5 and (f.calc_center_median() - centre).length < r * 0.5]
    for f in heart:
        f.material_index = 1
    return [f for f in faces if f not in heart], heart


def yarrow(seed):
    """Returns (full, half, empty) bmeshes of one moon yarrow: dark teal fronds and a few stalks of
    different heights, each carrying one pale flat flower plate with a softly glowing centre."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.4), NS_SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)
        stalks, cuts, fronds, plates, moons = [], [], [], [], []

        def is_cut(a):
            return stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > -0.1)

        count = rng.choice((6, 7, 8))
        for i in range(count):
            a = i * 2.39996 + rng.uniform(-0.3, 0.3)
            rad = 0.03 + 0.09 * math.sqrt(i / count)
            base = gt.polar(a, rad, 0.05)
            st = random.Random(seed * 131 + i)
            height = (0.95 - 0.075 * i) * st.uniform(0.93, 1.06)
            lean = (0.03 + rad * 1.3) * st.uniform(0.8, 1.3)
            top = base + gt.polar(a, lean, height)
            mid = base + gt.polar(a, lean * 0.3, height * 0.55)
            rot = st.uniform(0, 1)
            if is_cut(a):
                h = st.uniform(0.14, 0.34)
                walls, cap = stem(bm, [base, base + (mid - base).normalized() * h], 0.024, 0.021, 4, rot)
                stalks += walls
                cuts.append(cap)
                continue
            walls, cap = stem(bm, gt.bezier(base, mid, top, 3), 0.019, 0.012, 4, rot)
            stalks += walls + [cap]
            p = base.lerp(mid, 0.45).lerp(mid.lerp(top, 0.45), 0.45)
            fronds += frond(bm, st, p, gt.polar(a + st.uniform(-1.2, 1.2), 1.0, 0.5), st.uniform(0.15, 0.2), 0.05)
            if i == count - 1 and count > 6:  # the shortest stalk still holds a closed bud
                stalks += pod(bm, st, top + UP * 0.02, 0.04)
                continue
            r = st.uniform(0.125, 0.15) * (1.08 - 0.03 * i)
            facing = (UP + gt.polar(a, st.uniform(0.05, 0.25), 0.0)).normalized()
            for k in range(3):  # the little branches holding the plate
                ra = st.uniform(0, math.tau) if k == 0 else ra + math.tau / 3
                walls, cap = stem(bm, [top - UP * 0.075, top + gt.polar(ra, r * 0.6, -0.012)], 0.009, 0.007, 3, 0.0)
                stalks += walls + [cap]
            pl, mo = moon_disc(bm, st, top + facing * r * 0.3, facing, r)
            plates += pl
            moons += mo
        leaf = random.Random(seed * 7 + 2)
        for n, length, rise, start_r in ((9, 0.5, 0.8, 0.07), (7, 0.4, 1.6, 0.04)):  # the mound of fronds
            for k in range(n):
                a = k * math.tau / n + leaf.uniform(-0.2, 0.2) + n
                ln = length * leaf.uniform(0.88, 1.1) * (0.5 if is_cut(a) else 1.0)
                fronds += frond(bm, leaf, gt.polar(a, start_r, 0.06), gt.polar(a, 1.0, rise), ln, ln * 0.36)
        if stage == "empty":  # one cut plate left lying on the soil
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            c = gt.polar(a, 0.29, 0.13)
            tilt = (UP + gt.polar(a, 0.9, 0.0)).normalized()
            walls, cap = stem(bm, [c - tilt * 0.02, c - tilt * 0.02 - gt.polar(a + 2.2, 0.16, 0.05)], 0.012, 0.01, 3, 0.0)
            stalks += walls + [cap]
            pl, mo = moon_disc(bm, lie, c, tilt, 0.115)
            plates += pl
            moons += mo
        paint_all(bm, stalks, YA_STALK, paint_rng, 0.1, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.1)
        paint_all(bm, plates, YA_DISC, paint_rng, 0.1, 0.5)
        for f in moons:
            gt.paint(bm, f, YA_MOON * paint_rng.uniform(0.94, 1.0))
        bm.normal_update()
        for f in fronds:
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                gt.paint(bm, f, shade(YA_FROND, nn, paint_rng, 0.14, 0.45))
        stages.append(bm)
    return stages



DR_SCALE = (V((0.34, 0.12, 0.11)), V((0.50, 0.19, 0.15)), V((0.66, 0.29, 0.22)))
DR_PETAL = (V((0.50, 0.09, 0.07)), V((0.80, 0.18, 0.09)), V((1.0, 0.55, 0.15)))
DR_HEART = V((1.0, 0.66, 0.12))
DR_LEAF = (V((0.13, 0.22, 0.15)), V((0.21, 0.33, 0.21)), V((0.33, 0.46, 0.29)))
DR_EDGE = V((0.55, 0.16, 0.12))


def scaly_stem(bm, pts, r0, r1, sides=6):
    """A thick stem of staggered rings, so its facets read as overlapping scales.
    Returns (scale faces pointing down, scale faces pointing up, end cap)."""
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u, v = frame(d)
        r = (r0 + (r1 - r0) * i / (len(pts) - 1)) * (1.08 if i % 2 else 0.94)
        rot = (i % 2) * math.pi / sides
        rings.append([bm.verts.new(p + (u * math.cos(rot + j * math.tau / sides) + v * math.sin(rot + j * math.tau / sides)) * r)
                      for j in range(sides)])
    down, up = [], []
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for j in range(sides):
            if i % 2 == 0:
                down.append(bm.faces.new((a[j], a[(j + 1) % sides], b[j])))
                up.append(bm.faces.new((a[(j + 1) % sides], b[(j + 1) % sides], b[j])))
            else:
                down.append(bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides])))
                up.append(bm.faces.new((a[j], b[(j + 1) % sides], b[j])))
    return down, up, bm.faces.new(rings[-1])


def flame_petal(bm, rng, base, angle, length, width, e0, e1, k=1.0):
    """A thick flame-shaped petal: it leaves the bloom at elevation e0 and curls up to e1 (radians,
    past pi/2 means back inward), widest in the middle, with a ridge down its back. Crimson at the
    base, orange at the tip. Paints itself."""
    layer = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")
    d = gt.polar(angle, 1.0, 0.0)
    side = V((-d.y, d.x, 0.0))
    seg = 4
    profile = (0.5, 0.95, 1.0, 0.68, 0.0)
    p = base.copy()
    rows = []
    for n in range(seg + 1):
        t = n / seg
        e = e0 + (e1 - e0) * t
        along = d * math.cos(e) + UP * math.sin(e)
        back = d * math.sin(e) - UP * math.cos(e)  # away from the heart
        w = width * profile[n] * 0.5
        tone = (DR_PETAL[0].lerp(DR_PETAL[1], t / 0.65) if t < 0.65 else DR_PETAL[1].lerp(DR_PETAL[2], (t - 0.65) / 0.35)) * rng.uniform(0.95, 1.05)
        if n == seg:
            rows.append((bm.verts.new(p), None, None, tone))
        else:
            rows.append((bm.verts.new(p - side * w - back * w * 0.25), bm.verts.new(p + side * w - back * w * 0.25),
                         bm.verts.new(p + back * w * 0.45), tone))
        p = p + along * length / seg * (rng.uniform(0.9, 1.15) if n == seg - 1 else 1.0)
    tones = {}
    faces = []
    for a, b in zip(rows, rows[1:]):
        for v in a[:3]:
            tones[v] = a[3]
        if b[1] is None:
            tones[b[0]] = b[3]
            quads = ((a[0], a[2], b[0]), (a[2], a[1], b[0]), (a[1], a[0], b[0]))
            inner = (False, False, True)
        else:
            quads = ((a[0], a[2], b[2], b[0]), (a[2], a[1], b[1], b[2]), (a[1], a[0], b[0], b[1]))
            inner = (False, False, True)
        for q, is_inner in zip(quads, inner):
            f = bm.faces.new(q)
            faces.append((f, is_inner))
    start = bm.faces.new((rows[0][0], rows[0][1], rows[0][2]))
    faces.append((start, False))
    for f, is_inner in faces:
        f.normal_update()
        lit = (0.95 if is_inner else 0.78) + 0.22 * max(0.0, f.normal.dot(gt.SUN)) + rng.uniform(-0.04, 0.04)
        for loop in f.loops:
            c = tones[loop.vert] * lit * k
            loop[layer] = (min(1, c.x), min(1, c.y), min(1, c.z), 1.0)


def dragon_bud(bm, rng, base, facing, size):
    """A closed bud like a scaly pointed egg. Returns (dark faces, light faces)."""
    n = facing.normalized()
    u, v = frame(n)
    pts = [base, base + n * size * 2.3]
    for k, (h, r) in enumerate(((0.35, 0.72), (0.9, 1.0), (1.45, 0.82), (1.95, 0.45))):
        for j in range(5):
            ang = j * math.tau / 5 + k * math.pi / 5
            pts.append(base + n * size * h + (u * math.cos(ang) + v * math.sin(ang)) * size * r)
    faces = go.hull(bm, pts)
    bm.normal_update()
    return [f for f in faces if f.normal.dot(n) < 0.15], [f for f in faces if f.normal.dot(n) >= 0.15]


def dragon_flower(seed):
    """Returns (full, half, empty) bmeshes of one dragon flower: a thick scaly stem like a dragon's
    neck, a collar of dark pointed leaves, two scaly buds and one huge flame bloom round an ember heart."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)
        bm = bmesh.new()
        paint_rng = random.Random(seed * 7 + 4)
        paint_all(bm, soil_patch(bm, rng, 0.42), NS_SOIL, paint_rng, 0.12, 0.6)
        cut_dir = rng.uniform(0, math.tau)
        bend = rng.uniform(0, math.tau)
        top = gt.polar(bend, rng.uniform(0.07, 0.11), rng.uniform(0.6, 0.66))
        dark, light, cuts, leaves, hearts, twigs = [], [], [], [], [], []

        def is_cut(a):
            return stage == "empty" or (stage == "half" and math.cos(a - cut_dir) > 0.0)

        def neck(t):
            return V((0, 0, 0.04)).lerp(top, t) + gt.polar(bend + math.pi, 0.1 * math.sin(t * math.pi), 0.0)

        t_end = 0.36 if stage == "empty" else 1.0
        rings = 4 if stage == "empty" else 10
        dn, up_, cap = scaly_stem(bm, [neck(t_end * k / rings) for k in range(rings + 1)], 0.125, 0.125 - 0.055 * t_end, 7)
        dark += dn
        light += up_
        (cuts if stage == "empty" else dark).append(cap)
        for k in range(2):  # two side stems with scaly buds
            a = cut_dir + k * math.pi + rng.uniform(-0.3, 0.3)
            br = random.Random(seed * 131 + k)
            p = neck(0.22 + 0.06 * k)
            elbow = p + gt.polar(a, 0.27, 0.07)
            if stage == "empty" or (stage == "half" and k == 0):
                walls, capf = stem(bm, [p, p + (elbow - p) * 0.6 + UP * 0.03], 0.04, 0.036, 5, 0.3)
                twigs += walls
                cuts.append(capf)
                continue
            walls, capf = stem(bm, [p, elbow, elbow + gt.polar(a, 0.04, 0.11)], 0.04, 0.03, 5, 0.3)
            twigs += walls + [capf]
            bud_at = elbow + gt.polar(a, 0.04, 0.1)
            for q in range(4):  # little sepals under the bud
                leaves += blade(bm, bud_at, gt.polar(a + q * 1.57 + 0.7, 1.0, 0.1), 0.13, 0.07, 0.03)
            d_, l_ = dragon_bud(bm, br, bud_at, (UP + gt.polar(a, 0.3, 0.0)).normalized(), 0.105)
            dark += d_
            light += l_
        collar = random.Random(seed * 7 + 2)
        for k in range(8):  # stiff dark leaves round the foot, like claws
            a = k * math.tau / 8 + collar.uniform(-0.2, 0.2)
            ln = collar.uniform(0.34, 0.42) * (0.5 if is_cut(a) else 1.0)
            leaves += oval_leaf(bm, collar, gt.polar(a, 0.08, 0.06), gt.polar(a, 1.0, 0.45), ln, ln * 0.34, ln * 0.3)
        if stage != "empty":
            centre = top + UP * 0.14
            sep = random.Random(seed * 7 + 5)
            for k in range(6):  # dark sepals under the bloom
                a = k * math.tau / 6 + sep.uniform(-0.2, 0.2)
                leaves += blade(bm, top + UP * 0.03, gt.polar(a, 1.0, -0.1), 0.3, 0.12, 0.07)
            pts = [centre + V((0, 0, 0.18)), centre - V((0, 0, 0.1))]
            for h, r, n in ((0.12, 0.12, 5), (0.02, 0.175, 7), (-0.07, 0.11, 5)):
                pts += [centre + gt.polar(j * math.tau / n + h * 9, r, h) for j in range(n)]
            hearts += go.hull(bm, pts)  # the ember
            pet = random.Random(seed * 7 + 6)
            for n, length, width, e0, e1, start_r, drop, kk in ((8, 0.46, 0.27, 0.1, 1.25, 0.1, -0.09, 0.9), (7, 0.42, 0.25, 0.55, 1.65, 0.1, -0.06, 1.0),
                                                                (5, 0.34, 0.2, 1.0, 1.95, 0.12, -0.02, 1.08)):  # three rings of flames
                for j in range(n):
                    a = j * math.tau / n + pet.uniform(-0.12, 0.12) + n * 0.4
                    ln = length * pet.uniform(0.92, 1.08)
                    if is_cut(a):
                        continue
                    flame_petal(bm, pet, centre + gt.polar(a, start_r, drop), a, ln, width, e0, e1, kk)
        else:  # two cut petals left lying on the soil
            lie = random.Random(seed * 7 + 3)
            a = lie.uniform(0, math.tau)
            for k in range(2):
                flame_petal(bm, lie, gt.polar(a + k * 0.7, 0.2 + 0.04 * k, 0.1), a + k * 0.7 + 0.8, 0.3, 0.17, 0.0, 0.25)
        paint_all(bm, dark, DR_SCALE, paint_rng, 0.08, 0.3, 0.82)
        paint_all(bm, light, DR_SCALE, paint_rng, 0.08, 0.3, 1.12)
        paint_all(bm, twigs, DR_SCALE, paint_rng, 0.08, 0.3)
        paint_all(bm, cuts, STRAW, paint_rng, 0.05, 0.9, 1.1)
        for f in hearts:
            f.material_index = 1
            gt.paint(bm, f, DR_HEART * paint_rng.uniform(0.86, 1.0))
        bm.normal_update()
        for f in leaves:  # near-black green, red towards the tips
            if f.is_valid:
                nn = f.normal if f.normal.z >= 0 else -f.normal
                c = shade(DR_LEAF, nn, paint_rng, 0.1, 0.45)
                far = f.calc_center_median()
                edge = max(0.0, min(1.0, (math.hypot(far.x - (top.x if far.z > 0.3 else 0.0), far.y - (top.y if far.z > 0.3 else 0.0)) - 0.2) / 0.2))
                gt.paint(bm, f, c.lerp(DR_EDGE, 0.55 * edge))
        stages.append(bm)
    return stages


SPECIES = [("Flax", flax, 3, 201), ("Hemp", hemp, 3, 211), ("Cotton", cotton, 3, 221), ("Nettle", nettle, 3, 231),
           ("Nightsilk", nightsilk, 3, 241), ("Starflax", starflax, 3, 251),
           ("Chamomile", chamomile, 3, 301), ("Sage", sage, 3, 311),
           ("Wort", wort, 3, 321), ("Arnica", arnica, 3, 331),
           ("Yarrow", yarrow, 3, 341), ("DragonFlower", dragon_flower, 3, 351)]
PARTS = ("", "_Half", "_Empty")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Plant")
    glow = bpy.data.materials.new("Glow")  # faces with material index 1 (starflax hearts)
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
                if any(p.material_index == 1 for p in mesh.polygons):
                    mesh.materials.append(glow)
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
