"""Small decoration props per biome (scenery, not gathered), each in two variants.

Run headless:  blender -b -P tools/models/gen_biome_details.py -- [out_dir] [name]

One glb per prop and variant k (1..2): <Name>_k.glb, vertex colours "Col" (sRGB), flat shaded, no textures,
Z up, base at z=0. game/data/visuals.json "decor_models" lists them; world.json "decor" says how many per biome.
Meadow: Wildflowers, BerryBush, Beehive, HaySheaf, MossBoulder.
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
OUT = ARGS[0] if ARGS else "game/assets/nature/details"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
UP = V((0, 0, 1))


def shade(pal, normal, rng, jitter=0.08, top=0.5):
    """Painted light like the trees: towards sun / sky -> light, undersides -> dark."""
    k = top * normal.z + (1.0 - top) * normal.dot(gt.SUN) + rng.uniform(-jitter, jitter)
    k = max(-1.0, min(1.0, k))
    return pal[1].lerp(pal[2], k) if k > 0.0 else pal[1].lerp(pal[0], -k)


def paint_all(bm, faces, pal, rng, jitter=0.08, top=0.5, k=1.0):
    bm.normal_update()
    for f in faces:
        if f.is_valid:
            gt.paint(bm, f, shade(pal, f.normal, rng, jitter, top) * k)


def two_sided(bm, f, pal, rng, facing, jitter=0.06, top=0.4):
    """Paints a thin leaf or petal as if lit from the side it shows."""
    f.normal_update()
    n = f.normal if f.normal.dot(facing) > 0 else -f.normal
    gt.paint(bm, f, shade(pal, n, rng, jitter, top))


def frame(d):
    d = d.normalized()
    u = d.cross(UP if abs(d.z) < 0.95 else V((1, 0, 0))).normalized()
    return u, d.cross(u)


def stem(bm, pts, r0, r1, sides=3):
    """A thin prism along a polyline, tapering from r0 to r1; returns its faces."""
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u, v = frame(d)
        r = r0 + (r1 - r0) * i / (len(pts) - 1)
        rings.append([bm.verts.new(p + (u * math.cos(j * math.tau / sides) + v * math.sin(j * math.tau / sides)) * r) for j in range(sides)])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            faces.append(bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j])))
    faces.append(bm.faces.new(rings[-1]))
    return faces


def blade(bm, root, direction, length, width, droop=0.0):
    """A flat leaf: a narrow diamond from root along direction, bent in the middle."""
    d = direction.normalized()
    u, _ = frame(d)
    mid = root + d * length * 0.45 + UP * droop * 0.3
    tip = root + d * length - UP * droop
    a, l, r, t = (bm.verts.new(p) for p in (root, mid - u * width * 0.5, mid + u * width * 0.5, tip))
    return [bm.faces.new((a, r, l)), bm.faces.new((l, r, t))]


def lathe(bm, rng, centre, profile, sides, wobble=0.0, turn=0.0, squash=1.0):
    """Turns a profile of (radius, height) around the vertical axis; closed at both ends. Returns faces."""
    rim = [1.0 + rng.uniform(-wobble, wobble) for _ in range(sides)]
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new(centre + V((math.cos(turn + i * math.tau / sides) * r * rim[i],
                                               math.sin(turn + i * math.tau / sides) * r * rim[i] * squash, z))) for i in range(sides)])
    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            faces.append(bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i])))
    faces.append(bm.faces.new(rings[-1]))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    return faces


def lump(bm, rng, centre, r, squash=0.8, points=11, rough=0.14):
    """A faceted, roughly round lump (leaf mass, rock, berry): hull of a jittered sphere."""
    rot = rng.uniform(0, math.tau)
    pts = []
    for i in range(points):
        z = 1.0 - 2.0 * (i + 0.5) / points
        a = rot + i * 2.39996
        s = math.sqrt(max(0.0, 1.0 - z * z))
        k = r * rng.uniform(1.0 - rough, 1.0 + rough)
        pts.append(centre + V((math.cos(a) * s * k, math.sin(a) * s * k, z * k * squash)))
    return go.hull(bm, pts)


def rosette(bm, rng, centre, facing, size, petals, pal, cup=0.3, width=0.8, heart=None, heart_size=0.25):
    """A flower head: a ring of petals around a small domed heart. cup lifts the petal tips, width 0..1."""
    n = facing.normalized()
    u, v = frame(n)
    rot = rng.uniform(0, math.tau)
    step = math.tau / petals

    def at(angle, r, lift):
        return centre + (u * math.cos(angle) + v * math.sin(angle)) * r + n * lift

    for i in range(petals):
        a = rot + i * step
        k = rng.uniform(0.88, 1.1)
        f = bm.faces.new([bm.verts.new(p) for p in (
            at(a - step * 0.3, size * heart_size, 0.0), at(a - step * 0.5 * width, size * 0.72 * k, size * cup * 0.6),
            at(a, size * k, size * cup), at(a + step * 0.5 * width, size * 0.72 * k, size * cup * 0.6), at(a + step * 0.3, size * heart_size, 0.0))])
        two_sided(bm, f, pal, rng, n)
    if heart:
        pts = [centre + n * size * heart_size * 1.1] + [at(rot + i * math.tau / 5, size * heart_size * 1.15, 0.0) for i in range(5)]
        paint_all(bm, go.hull(bm, pts), heart, rng, 0.05)


# --- meadow ----------------------------------------------------------------------------
GRASS = (V((0.16, 0.33, 0.12)), V((0.30, 0.52, 0.20)), V((0.47, 0.68, 0.30)))
STEM = (V((0.15, 0.30, 0.12)), V((0.25, 0.44, 0.18)), V((0.36, 0.55, 0.24)))
POPPY = (V((0.55, 0.10, 0.06)), V((0.82, 0.20, 0.10)), V((0.95, 0.36, 0.18)))
POPPY_HEART = (V((0.08, 0.08, 0.08)), V((0.16, 0.15, 0.14)), V((0.26, 0.24, 0.20)))
CORN = (V((0.14, 0.22, 0.58)), V((0.24, 0.38, 0.80)), V((0.42, 0.56, 0.92)))
CORN_HEART = (V((0.16, 0.12, 0.40)), V((0.28, 0.20, 0.55)), V((0.40, 0.30, 0.66)))
BELL = (V((0.32, 0.20, 0.55)), V((0.50, 0.36, 0.76)), V((0.66, 0.52, 0.88)))


def tuft(bm, rng, centre, radius, count, height, pal=GRASS):
    """A tuft of grass blades fanning out of a spot."""
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.3, 0.3)
        root = centre + gt.polar(a, radius * rng.uniform(0.1, 0.9), 0.0)
        d = (gt.polar(a, rng.uniform(0.15, 0.6), 1.0)).normalized()
        h = height * rng.uniform(0.6, 1.1)
        for f in blade(bm, root, d, h, h * 0.24, h * rng.uniform(0.0, 0.25)):
            two_sided(bm, f, pal, rng, UP, 0.1)


def wildflowers(seed):
    """A clump of meadow flowers in a tuft of grass: poppies, cornflowers and drooping bellflowers."""
    rng = random.Random(seed)
    bm = bmesh.new()
    tuft(bm, rng, V((0, 0, 0)), 0.22, 20, 0.27)
    kinds = ["poppy", "poppy", "corn", "corn", "bell", "bell"]
    if rng.random() < 0.5:
        kinds.append(rng.choice(("poppy", "corn")))
    rng.shuffle(kinds)
    for i, kind in enumerate(kinds):
        a = i * math.tau / len(kinds) + rng.uniform(-0.3, 0.3)
        root = gt.polar(a, rng.uniform(0.04, 0.16), 0.0)
        h = rng.uniform(0.36, 0.56) if kind != "bell" else rng.uniform(0.26, 0.4)
        lean = gt.polar(a, rng.uniform(0.04, 0.12), 0.0)
        top = root + lean + UP * h
        if kind == "bell":  # the stem arches over and the bell hangs from its tip
            over = top + gt.polar(a, 0.07, -0.03)
            paint_all(bm, stem(bm, [root, root.lerp(top, 0.55) + lean * 0.2, top, over], 0.012, 0.008), STEM, rng)
            n = (gt.polar(a, 0.5, -1.0)).normalized()
            u, v = frame(n)
            size = rng.uniform(0.062, 0.078)
            pts = [over - n * size * 0.15] + [over + n * size * 0.7 + (u * math.cos(k * math.tau / 5) + v * math.sin(k * math.tau / 5)) * size * 0.62 for k in range(5)]
            pts += [over + n * size * 1.45 + (u * math.cos(k * math.tau / 5 + 0.6) + v * math.sin(k * math.tau / 5 + 0.6)) * size * 0.95 for k in range(5)]
            paint_all(bm, go.hull(bm, pts), BELL, rng, 0.06, 0.3)
            continue
        paint_all(bm, stem(bm, [root, root.lerp(top, 0.5) + lean * 0.3, top], 0.013, 0.009), STEM, rng)
        for f in blade(bm, root.lerp(top, 0.35), gt.polar(a + rng.uniform(1, 5), 1.0, 0.6), 0.1, 0.03, 0.02):
            two_sided(bm, f, STEM, rng, UP)
        facing = (UP + gt.polar(a, rng.uniform(0.2, 0.6), 0.0)).normalized()
        if kind == "poppy":
            rosette(bm, rng, top, facing, rng.uniform(0.105, 0.125), 5, POPPY, 0.42, 1.25, POPPY_HEART, 0.24)
        else:
            rosette(bm, rng, top, facing, rng.uniform(0.085, 0.1), 9, CORN, 0.25, 0.7, CORN_HEART, 0.28)
    return bm


LEAF = (V((0.12, 0.30, 0.10)), V((0.24, 0.47, 0.16)), V((0.42, 0.64, 0.26)))
BERRY = (V((0.48, 0.05, 0.06)), V((0.76, 0.11, 0.10)), V((0.93, 0.30, 0.24)))


def berry_bush(seed):
    """A round bush: lumps of foliage with leaves sticking out and clusters of red berries."""
    rng = random.Random(seed)
    bm = bmesh.new()
    core = V((0, 0, 0.38))
    lumps = [(core, 0.36)]
    for i in range(11):  # smaller lumps all over a round core make the ball bumpy, not blocky
        z = 0.9 - i / 10 * 1.1
        a = i * 2.39996 + rng.uniform(-0.3, 0.3)
        q = math.sqrt(max(0.0, 1.0 - z * z))
        lumps.append((core + V((math.cos(a) * q, math.sin(a) * q, z)) * rng.uniform(0.24, 0.3), rng.uniform(0.15, 0.2)))
    for i, (c, r) in enumerate(lumps):
        paint_all(bm, lump(bm, rng, c, r, 0.92, 18 if i == 0 else 10, 0.1), LEAF, rng, 0.1, 0.55, rng.uniform(0.9, 1.08))
    for _ in range(44):  # leaves poking out of the mass
        c, r = rng.choice(lumps)
        d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.1, 1))).normalized()
        root = c + d * r * 0.86
        for f in blade(bm, root, (d + V((0, 0, rng.uniform(-0.2, 0.3)))).normalized(), rng.uniform(0.11, 0.16), 0.085, 0.02):
            two_sided(bm, f, LEAF, rng, d, 0.1, 0.4)
    for _ in range(rng.choice((9, 10))):  # berry clusters on the outside
        c, r = rng.choice(lumps)
        d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.0, 0.9))).normalized()
        at = c + d * r * 1.06
        u, v = frame(d)
        for k in range(rng.choice((3, 4, 5))):
            p = at + (u * rng.uniform(-1, 1) + v * rng.uniform(-1, 1)) * 0.05 + d * rng.uniform(0.0, 0.03)
            paint_all(bm, lump(bm, rng, p, rng.uniform(0.034, 0.044), 1.0, 6, 0.05), BERRY, rng, 0.05, 0.45)
    return bm


STRAW = (V((0.50, 0.37, 0.14)), V((0.76, 0.60, 0.26)), V((0.90, 0.76, 0.40)))
STRAW_DARK = (V((0.36, 0.26, 0.10)), V((0.56, 0.42, 0.17)), V((0.68, 0.53, 0.24)))
BARK = (V((0.22, 0.14, 0.08)), V((0.40, 0.27, 0.16)), V((0.54, 0.38, 0.23)))
WOOD = (V((0.48, 0.34, 0.20)), V((0.68, 0.52, 0.32)), V((0.80, 0.65, 0.43)))
HOLE = V((0.10, 0.07, 0.05))


def stump(bm, rng, radius, height, sides=9):
    """A short tree stump with flaring roots and a pale cut top; returns the height of the cut."""
    turn = rng.uniform(0, math.tau)
    rings = []
    for k, z in ((1.14, 0.0), (1.04, height * 0.35), (1.0, height)):
        rings.append([bm.verts.new(V((math.cos(turn + i * math.tau / sides) * radius * k * rng.uniform(0.96, 1.04),
                                      math.sin(turn + i * math.tau / sides) * radius * k * rng.uniform(0.96, 1.04), z))) for i in range(sides)])
    roots = rng.choice((4, 5))
    for i in range(roots):  # root buttresses: wedges running from the trunk down into the ground
        a = turn + i * math.tau / roots + rng.uniform(-0.25, 0.25)
        w, reach, up = rng.uniform(0.3, 0.4), rng.uniform(1.6, 1.95), height * rng.uniform(0.45, 0.65)
        pts = [gt.polar(a - w, radius * 0.9, -0.01), gt.polar(a + w, radius * 0.9, -0.01), gt.polar(a, radius * 0.92, up),
               gt.polar(a + rng.uniform(-0.12, 0.12), radius * reach, -0.01), gt.polar(a, radius * (1.0 + (reach - 1.0) * 0.55), up * 0.3)]
        paint_all(bm, go.hull(bm, pts), BARK, rng, 0.1, 0.35, rng.uniform(0.9, 1.05))
    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            faces.append(bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i])))
    paint_all(bm, faces, BARK, rng, 0.1, 0.35)
    paint_all(bm, [bm.faces.new(rings[-1])], WOOD, rng, 0.03)
    return height


def beehive(seed):
    """A straw skep (a dome of coiled straw rope with a dark doorway) standing on a tree stump."""
    rng = random.Random(seed)
    bm = bmesh.new()
    top = stump(bm, rng, rng.uniform(0.33, 0.36), rng.uniform(0.34, 0.42))
    coils = 7
    r0, h = rng.uniform(0.28, 0.31), rng.uniform(0.46, 0.52)
    profile = []
    for i in range(coils):
        t0, t1 = i / coils, (i + 1) / coils
        ra, rb = r0 * (1.0 - t0 ** 2.6) ** 0.55, r0 * (1.0 - min(0.985, t1) ** 2.6) ** 0.55
        za, zb = top + h * t0, top + h * t1
        profile += [(ra * 0.93, za), ((ra + rb) / 2 * 1.04, (za + zb) / 2)]  # each coil bulges, grooves between
    profile.append((r0 * 0.12, top + h))
    turn = rng.uniform(0, math.tau)
    faces = lathe(bm, rng, V((0, 0, 0)), profile, 10, 0.02, turn)
    bm.normal_update()
    for f in faces:
        z = f.calc_center_median().z
        coil = int((z - top) / h * coils)
        groove = f.normal.z < -0.05
        gt.paint(bm, f, shade(STRAW_DARK if groove else STRAW, f.normal, rng, 0.07, 0.45) * (0.95 if coil % 2 else 1.03))
    # the doorway: a dark arch at the foot, facing one way
    a = turn + math.pi / 10 + rng.randrange(10) * math.tau / 10
    out = gt.polar(a, 1.0, 0.0)
    side = gt.polar(a + math.pi / 2, 1.0, 0.0)
    base = out * (r0 * 0.9) + UP * (top + 0.005)

    def arch_at(w, hgt):
        return [base - side * w, base + side * w, base + side * w + UP * hgt * 0.6, base + side * w * 0.5 + UP * hgt,
                base - side * w * 0.5 + UP * hgt, base - side * w + UP * hgt * 0.6]

    arch = [p + out * 0.115 for p in arch_at(0.075, 0.15)]
    porch = [p - out * 0.06 for p in arch_at(0.115, 0.2)] + [p + out * 0.11 for p in arch_at(0.105, 0.185)]
    paint_all(bm, go.hull(bm, porch), STRAW, rng, 0.07, 0.45, 0.94)  # a straw rim round the doorway
    f = bm.faces.new([bm.verts.new(p) for p in arch])
    f.normal_update()
    if f.normal.dot(out) < 0:
        f.normal_flip()
    gt.paint(bm, f, HOLE)
    return bm


CORD = (V((0.28, 0.18, 0.09)), V((0.45, 0.31, 0.16)), V((0.58, 0.42, 0.24)))


def hay_sheaf(seed):
    """A sheaf of straw tied round the middle: splayed foot, pinched waist, a ragged crown of stalks."""
    rng = random.Random(seed)
    bm = bmesh.new()
    h = rng.uniform(0.85, 0.98)
    waist = h * rng.uniform(0.5, 0.56)
    foot, neck, crown = rng.uniform(0.27, 0.31), rng.uniform(0.11, 0.13), rng.uniform(0.2, 0.24)
    body = lathe(bm, rng, V((0, 0, 0)), [(foot, 0.0), (foot * 0.8, waist * 0.45), (neck, waist), (crown * 0.8, h * 0.8), (crown * 0.5, h * 0.86)],
                 9, 0.08, rng.uniform(0, 1))
    paint_all(bm, body, STRAW, rng, 0.1, 0.4)
    for i in range(22):  # bundles of stalks lying on the body and sticking out at both ends
        a = i * math.tau / 22 + rng.uniform(-0.12, 0.12)
        b = a + rng.uniform(-0.25, 0.25)
        k = rng.uniform(0.9, 1.12)
        pts = [gt.polar(a, foot * 1.04 * k, 0.0), gt.polar(a, foot * 0.84, waist * 0.45), gt.polar((a + b) / 2, neck * 1.08, waist),
               gt.polar(b, crown * 0.86, h * 0.78), gt.polar(b, crown * rng.uniform(1.0, 1.35), h * rng.uniform(0.92, 1.12))]
        paint_all(bm, stem(bm, pts, 0.022, 0.012, 3), STRAW_DARK if i % 3 == 0 else STRAW, rng, 0.1, 0.4, rng.uniform(0.92, 1.08))
    for i in range(7):  # a few stalks standing in the middle of the crown
        a = rng.uniform(0, math.tau)
        root = gt.polar(a, crown * rng.uniform(0.0, 0.5), h * 0.8)
        paint_all(bm, stem(bm, [root, root + gt.polar(a, rng.uniform(0.0, 0.08), h * rng.uniform(0.18, 0.3))], 0.014, 0.008, 3), STRAW, rng, 0.1, 0.4)
    cord = lathe(bm, rng, V((0, 0, 0)), [(neck * 1.12, waist - 0.035), (neck * 1.3, waist - 0.02), (neck * 1.3, waist + 0.02), (neck * 1.12, waist + 0.035)], 8, 0.03)
    paint_all(bm, cord, CORD, rng, 0.06)
    knot = rng.uniform(0, math.tau)
    paint_all(bm, lump(bm, rng, gt.polar(knot, neck * 1.32, waist), 0.035, 1.0, 7), CORD, rng, 0.06)
    paint_all(bm, stem(bm, [gt.polar(knot, neck * 1.3, waist), gt.polar(knot + 0.2, neck * 1.45, waist - 0.12)], 0.012, 0.008, 3), CORD, rng, 0.06)
    for i in range(rng.choice((3, 4))):  # loose stalks on the ground
        a = rng.uniform(0, math.tau)
        p = gt.polar(a, foot * rng.uniform(1.15, 1.5), 0.012)
        d = gt.polar(a + rng.uniform(1.0, 2.2), rng.uniform(0.12, 0.2), 0.0)
        paint_all(bm, stem(bm, [p - d, p + d], 0.012, 0.008, 3), STRAW, rng, 0.08, 0.5)
    return bm


ROCK = (V((0.28, 0.29, 0.32)), V((0.47, 0.48, 0.51)), V((0.63, 0.64, 0.66)))
MOSS = (V((0.20, 0.36, 0.10)), V((0.36, 0.55, 0.16)), V((0.52, 0.70, 0.26)))
DAISY = (V((0.66, 0.66, 0.62)), V((0.84, 0.84, 0.80)), V((0.93, 0.93, 0.90)))
DAISY_HEART = (V((0.66, 0.46, 0.08)), V((0.88, 0.66, 0.14)), V((0.97, 0.80, 0.26)))


def moss_boulder(seed):
    """A grey field boulder with a smaller stone beside it, a cap of moss on top, two daisies at its foot."""
    rng = random.Random(seed)
    bm = bmesh.new()
    rx, ry, h = rng.uniform(0.36, 0.42), rng.uniform(0.28, 0.33), rng.uniform(0.46, 0.55)
    yaw = rng.uniform(0, math.tau)
    c, s_ = math.cos(yaw), math.sin(yaw)

    def place(x, y, z):
        return V((x * c - y * s_, x * s_ + y * c, z))

    pts, cap = [], []
    count = 16
    for i in range(count):
        z = 1.0 - (i + 0.5) / count * 1.15
        a = i * 2.39996
        q = math.sqrt(max(0.0, 1.0 - z * z)) * rng.uniform(0.82, 1.12)
        p = place(math.cos(a) * q * rx, math.sin(a) * q * ry, max(0.0, z * h * rng.uniform(0.9, 1.1)))
        pts.append(p)
        if z > 0.42:  # the moss sits on the upper faces, a little proud of the stone, and hangs over one side
            cap.append(V((p.x * 1.09, p.y * 1.09, p.z + 0.035)))
            cap.append(V((p.x * 0.85, p.y * 0.85, p.z + 0.07)))
    for i in range(6):
        a = i * math.tau / 6
        pts.append(place(math.cos(a) * rx * rng.uniform(0.85, 1.0), math.sin(a) * ry * rng.uniform(0.85, 1.0), -0.01))
    paint_all(bm, go.hull(bm, pts), ROCK, rng, 0.08, 0.55)
    for p in cap[::2]:  # the moss: soft cushions on the upper faces instead of one hard sheet
        if rng.random() < 0.85:
            paint_all(bm, lump(bm, rng, V((p.x * 0.86, p.y * 0.86, p.z * 0.97)), rng.uniform(0.13, 0.19), 0.5, 9, 0.16), MOSS, rng, 0.12, 0.6,
                      rng.uniform(0.9, 1.08))
    drip = place(rx * 0.7, ry * rng.uniform(-0.3, 0.3), h * 0.5)
    paint_all(bm, lump(bm, rng, drip, 0.1, 0.6, 8, 0.16), MOSS, rng, 0.12, 0.6)
    small = place(-rx * 0.95, ry * rng.uniform(-0.5, 0.5), 0.0)
    r = rng.uniform(0.15, 0.19)
    paint_all(bm, go.hull(bm, [small + V((math.cos(i * 2.39996) * r * rng.uniform(0.8, 1.1) * math.sqrt(max(0.0, 1 - z * z)),
                                          math.sin(i * 2.39996) * r * rng.uniform(0.8, 1.1) * math.sqrt(max(0.0, 1 - z * z)), max(-0.01, z * r * 1.1)))
                               for i, z in ((i, 1.0 - (i + 0.5) / 10 * 1.2) for i in range(10))]), ROCK, rng, 0.08, 0.55, 0.94)
    paint_all(bm, lump(bm, rng, small + V((0, 0, r * 1.02)), r * 0.62, 0.45, 9, 0.15), MOSS, rng, 0.12, 0.6)
    foot = place(rx * 0.3, -ry * 1.12, 0.0)
    tuft(bm, rng, foot, 0.1, 8, 0.17)
    for k in range(2):
        root = foot + V((rng.uniform(-0.07, 0.07) + (k - 0.5) * 0.12, rng.uniform(-0.04, 0.04), 0.0))
        top = root + V((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), rng.uniform(0.16, 0.22)))
        paint_all(bm, stem(bm, [root, top], 0.011, 0.008), STEM, rng)
        rosette(bm, rng, top, (UP + place(0.2, -0.5, 0.0)).normalized(), rng.uniform(0.07, 0.085), 9, DAISY, 0.05, 0.8, DAISY_HEART, 0.32)
    return bm


PROPS = (
    ("Wildflowers", wildflowers, 2, 501),
    ("BerryBush", berry_bush, 2, 511),
    ("Beehive", beehive, 2, 521),
    ("HaySheaf", hay_sheaf, 2, 531),
    ("MossBoulder", moss_boulder, 2, 541),
)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Detail")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, count, seed in PROPS:
        if ONLY and ONLY.lower() != name.lower():
            continue
        for k in range(count):
            bm = build(seed + k)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
            mesh = bpy.data.meshes.new("%s_%d" % (name, k + 1))
            bm.to_mesh(mesh)
            bm.free()
            for p in mesh.polygons:
                p.use_smooth = False
            mesh.color_attributes.active_color = mesh.color_attributes["Col"]
            mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(mesh.name, mesh)
            bpy.context.collection.objects.link(obj)
            print("%-16s tris: %d" % (obj.name, sum(len(p.vertices) - 2 for p in mesh.polygons)))
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB", use_selection=True,
                                      export_yup=True, export_colors=True, export_normals=True, export_texcoords=False, export_apply=True)
            bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
