"""Small decoration props per biome (scenery, not gathered), each in two variants.

Run headless:  blender -b -P tools/models/gen_biome_details.py -- [out_dir] [name]

One glb per prop and variant k (1..2): <Name>_k.glb, vertex colours "Col" (sRGB), flat shaded, no textures,
Z up, base at z=0. game/data/visuals.json "decor_models" lists them; world.json "decor" says how many per biome.
Meadow: Wildflowers, BerryBush, Beehive, HaySheaf, MossBoulder.
Faces with material index 1 use a second material "Glow": the game lights them from inside (glowing mushrooms,
ice crystals, runes; strength per kind in visuals.json "decor_models" "glow").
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
    pal = {"dark": LEAF[0], "mid": LEAF[1], "light": LEAF[2]}
    core = V((0, 0, 0.36))
    lumps = [(core, 0.42)]
    for i in range(5):  # a few cushions round a core, each shingled with leaves like a tree crown
        a = i * math.tau / 5 + rng.uniform(-0.3, 0.3)
        lumps.append((core + gt.polar(a, rng.uniform(0.24, 0.3), rng.uniform(-0.1, 0.16)), rng.uniform(0.2, 0.25)))
    for c, r in lumps:
        gt.clump(bm, rng, c, r, 1.0, pal)
        gt.leaves(bm, rng, c, r * 0.97, int(270 * r) if r > 0.3 else int(180 * r), 1.0, pal)
    for _ in range(rng.choice((13, 14))):  # berry clusters on the outside
        c, r = rng.choice(lumps)
        d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.0, 0.9))).normalized()
        at = c + d * r * 1.16
        u, v = frame(d)
        for k in range(rng.choice((3, 4, 5))):
            p = at + (u * rng.uniform(-1, 1) + v * rng.uniform(-1, 1)) * 0.05 + d * rng.uniform(0.0, 0.03)
            paint_all(bm, lump(bm, rng, p, rng.uniform(0.04, 0.05), 1.0, 6, 0.05), BERRY, rng, 0.05, 0.45)
    return bm


STRAW = (V((0.50, 0.37, 0.14)), V((0.76, 0.60, 0.26)), V((0.90, 0.76, 0.40)))
STRAW_DARK = (V((0.36, 0.26, 0.10)), V((0.56, 0.42, 0.17)), V((0.68, 0.53, 0.24)))
BARK = (V((0.22, 0.14, 0.08)), V((0.40, 0.27, 0.16)), V((0.54, 0.38, 0.23)))
WOOD = (V((0.48, 0.34, 0.20)), V((0.68, 0.52, 0.32)), V((0.80, 0.65, 0.43)))
HOLE = V((0.10, 0.07, 0.05))


def stump(bm, rng, radius, height, sides=9, bark=BARK, wood=WOOD):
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
        paint_all(bm, go.hull(bm, pts), bark, rng, 0.1, 0.35, rng.uniform(0.9, 1.05))
    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            faces.append(bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i])))
    paint_all(bm, faces, bark, rng, 0.1, 0.35)
    paint_all(bm, [bm.faces.new(rings[-1])], wood, rng, 0.03)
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
            paint_all(bm, lump(bm, rng, V((p.x * 0.74, p.y * 0.74, p.z * 0.86)), rng.uniform(0.13, 0.19), 0.42, 9, 0.16), MOSS, rng, 0.12, 0.6,
                      rng.uniform(0.9, 1.08))
    drip = place(rx * 0.52, ry * rng.uniform(-0.3, 0.3), h * 0.5)
    paint_all(bm, lump(bm, rng, drip, 0.1, 0.6, 8, 0.16), MOSS, rng, 0.12, 0.6)
    small = place(-rx * 0.95, ry * rng.uniform(-0.5, 0.5), 0.0)
    r = rng.uniform(0.15, 0.19)
    paint_all(bm, go.hull(bm, [small + V((math.cos(i * 2.39996) * r * rng.uniform(0.8, 1.1) * math.sqrt(max(0.0, 1 - z * z)),
                                          math.sin(i * 2.39996) * r * rng.uniform(0.8, 1.1) * math.sqrt(max(0.0, 1 - z * z)), max(-0.01, z * r * 1.1)))
                               for i, z in ((i, 1.0 - (i + 0.5) / 10 * 1.2) for i in range(10))]), ROCK, rng, 0.08, 0.55, 0.94)
    paint_all(bm, lump(bm, rng, small + V((0, 0, r * 0.86)), r * 0.62, 0.4, 9, 0.15), MOSS, rng, 0.12, 0.6)
    foot = place(rx * 0.3, -ry * 1.12, 0.0)
    tuft(bm, rng, foot, 0.1, 8, 0.17)
    for k in range(2):
        root = foot + V((rng.uniform(-0.07, 0.07) + (k - 0.5) * 0.12, rng.uniform(-0.04, 0.04), 0.0))
        top = root + V((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), rng.uniform(0.16, 0.22)))
        paint_all(bm, stem(bm, [root, top], 0.011, 0.008), STEM, rng)
        rosette(bm, rng, top, (UP + place(0.2, -0.5, 0.0)).normalized(), rng.uniform(0.07, 0.085), 9, DAISY, 0.05, 0.8, DAISY_HEART, 0.32)
    return bm


# --- forest ----------------------------------------------------------------------------
BARK_F = (V((0.30, 0.20, 0.12)), V((0.47, 0.33, 0.20)), V((0.60, 0.44, 0.28)))
HEART = (V((0.42, 0.30, 0.17)), V((0.66, 0.52, 0.32)), V((0.80, 0.67, 0.45)))
HOLLOW = (V((0.07, 0.045, 0.03)), V((0.13, 0.085, 0.055)), V((0.19, 0.13, 0.085)))
MOSS_F = (V((0.20, 0.36, 0.10)), V((0.34, 0.52, 0.15)), V((0.48, 0.66, 0.23)))
FUNGUS = (V((0.52, 0.38, 0.24)), V((0.76, 0.63, 0.45)), V((0.89, 0.80, 0.63)))
CAP = (V((0.52, 0.09, 0.06)), V((0.78, 0.17, 0.10)), V((0.92, 0.32, 0.18)))
STALK = (V((0.60, 0.56, 0.46)), V((0.80, 0.76, 0.66)), V((0.90, 0.87, 0.78)))
DOT = V((0.88, 0.86, 0.80))
EARTH = (V((0.16, 0.11, 0.06)), V((0.28, 0.20, 0.11)), V((0.38, 0.28, 0.16)))
MOUND = (V((0.32, 0.20, 0.10)), V((0.48, 0.31, 0.15)), V((0.58, 0.39, 0.20)))
NEEDLE = (V((0.44, 0.26, 0.10)), V((0.64, 0.41, 0.17)), V((0.78, 0.54, 0.26)))
CANE = (V((0.30, 0.17, 0.13)), V((0.46, 0.28, 0.20)), V((0.58, 0.38, 0.27)))
BRAMBLE = (V((0.14, 0.32, 0.12)), V((0.26, 0.50, 0.19)), V((0.42, 0.66, 0.28)))
BLACKBERRY = (V((0.12, 0.07, 0.22)), V((0.24, 0.14, 0.38)), V((0.38, 0.26, 0.54)))


def hollow_log(seed):
    """A fallen hollow trunk: open at both ends, one end splintered, a branch stub, moss on top, shelf fungi."""
    rng = random.Random(seed)
    bm = bmesh.new()
    length, radius, sides = rng.uniform(1.25, 1.45), rng.uniform(0.27, 0.31), 9
    cz = radius * 0.86
    rim = [rng.uniform(0.86, 1.14) for _ in range(sides)]
    bow = rng.uniform(-0.09, 0.09)

    def ring(x, r, jag=0.0):
        sway = bow * (1.0 - (2.0 * x / length) ** 2)  # the trunk is a little bowed
        return [bm.verts.new(V((x + rng.uniform(-jag, jag), sway + math.cos(i * math.tau / sides) * r * rim[i] * rng.uniform(0.96, 1.04),
                                cz + math.sin(i * math.tau / sides) * r * rim[i] * 0.92))) for i in range(sides)]

    def band(a, b):
        return [bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i])) for i in range(sides)]

    xs = [-length / 2 + length * k / 4 for k in range(5)]
    outer = [ring(x, radius * (1.08 - 0.05 * k) * rng.uniform(0.94, 1.06), 0.12 if k == 4 else 0.0) for k, x in enumerate(xs)]
    bark, heart, dark = [], [], []
    for a, b in zip(outer, outer[1:]):
        bark += band(a, b)
    for end, sign in ((outer[0], 1.0), (outer[-1], -1.0)):
        x = sum(v.co.x for v in end) / sides
        mouth = ring(x, radius * 0.7, 0.03 if sign < 0 else 0.0)
        deep = ring(x + sign * 0.42, radius * 0.6)
        heart += band(end, mouth)
        dark += band(mouth, deep)
        dark.append(bm.faces.new(deep))
    bmesh.ops.recalc_face_normals(bm, faces=bark + heart + dark)
    paint_all(bm, bark, BARK_F, rng, 0.12, 0.4)
    paint_all(bm, heart, HEART, rng, 0.06, 0.3)
    paint_all(bm, dark, HOLLOW, rng, 0.05, 0.3)
    at = V((length * rng.uniform(0.1, 0.25), rng.uniform(-0.05, 0.05), cz + radius * 0.8))  # a broken branch stub
    paint_all(bm, stem(bm, [at, at + V((rng.uniform(0.02, 0.1), rng.uniform(-0.06, 0.06), rng.uniform(0.2, 0.27)))], 0.065, 0.045, 5), BARK_F, rng, 0.1, 0.4)
    for k in range(4):  # moss cushions sunk into the top of the trunk
        x = -length * 0.38 + k * length * 0.24 + rng.uniform(-0.06, 0.06)
        paint_all(bm, lump(bm, rng, V((x, rng.uniform(-0.1, 0.1), cz + radius * 0.84)), rng.uniform(0.14, 0.2), 0.45, 9, 0.16), MOSS_F, rng, 0.12, 0.6,
                  rng.uniform(0.9, 1.08))
    for side in (-1.0, 1.0):  # shelf fungi growing out of both flanks
        x0 = rng.uniform(-length * 0.25, length * 0.05)
        for k in range(rng.choice((2, 3))):
            x = x0 + k * rng.uniform(0.13, 0.19)
            z = cz + radius * rng.uniform(-0.3, 0.35)
            y = side * math.sqrt(max(0.0, radius * radius - (z - cz) ** 2)) * 0.86
            w = rng.uniform(0.1, 0.15)
            pts = [V((x, y, z + 0.035))]
            for t in range(6):
                a = t * math.pi / 5
                pts.append(V((x + math.cos(a) * w, y + side * math.sin(a) * w * 0.9, z + 0.012)))
                pts.append(V((x + math.cos(a) * w * 0.7, y + side * math.sin(a) * w * 0.6, z - 0.03)))
            paint_all(bm, go.hull(bm, pts), FUNGUS, rng, 0.07, 0.75, rng.uniform(0.92, 1.05))
    return bm


def toadstools(seed):
    """A fairy ring: red white-dotted toadstools of mixed sizes standing in a ring on a patch of moss and earth."""
    rng = random.Random(seed)
    bm = bmesh.new()
    radius = rng.uniform(0.46, 0.54)
    for f in lathe(bm, rng, V((0, 0, -0.01)), [(radius, 0.0), (radius * 0.88, 0.03), (radius * 0.35, 0.045)], 11, 0.22, rng.uniform(0, 1)):
        earth = rng.random() < 0.3
        gt.paint(bm, f, shade(EARTH if earth else MOSS_F, f.normal, rng, 0.12, 0.5))
    count = rng.choice((7, 8))
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.2, 0.2)
        s = rng.uniform(0.95, 1.2) if i % 2 == 0 else rng.uniform(0.5, 0.75)
        foot = gt.polar(a, radius * rng.uniform(0.6, 0.78), 0.02)
        h, cr, turn = 0.2 * s, 0.115 * s, rng.uniform(0, 1)
        paint_all(bm, lathe(bm, rng, foot, [(0.044 * s, 0.0), (0.047 * s, 0.03 * s), (0.03 * s, h)], 5, 0.05, turn), STALK, rng, 0.05, 0.4)
        cap = [(cr * 0.5, h - 0.012 * s), (cr, h + 0.005 * s), (cr * 0.8, h + 0.075 * s), (cr * 0.36, h + 0.128 * s)]
        paint_all(bm, lathe(bm, rng, foot, cap, 8, 0.04, turn), CAP, rng, 0.07, 0.6)
        spots = [(0.0, 0.0, 0.128)] + [(k * math.tau / 4 + rng.uniform(-0.4, 0.4), 0.62, 0.092) for k in range(4)]
        for b, k, z in spots:
            for f in lump(bm, rng, foot + gt.polar(b, cr * k, h + z * s), 0.024 * s, 0.6, 5, 0.1):
                gt.paint(bm, f, DOT * rng.uniform(0.93, 1.0))
    for _ in range(4):
        tuft(bm, rng, gt.polar(rng.uniform(0, math.tau), radius * rng.uniform(0.3, 0.95), 0.02), 0.04, 4, 0.11)
    return bm


def roots(seed):
    """Gnarled roots: thick limbs arching out of a hump and diving into the ground, forked at the ends, moss on top."""
    rng = random.Random(seed)
    bm = bmesh.new()
    hub = V((0, 0, rng.uniform(0.3, 0.36)))
    paint_all(bm, lump(bm, rng, hub - UP * 0.08, 0.26, 0.8, 11, 0.14), BARK_F, rng, 0.12, 0.4)
    count = rng.choice((4, 5))
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.25, 0.25)
        reach, bend = rng.uniform(0.6, 0.82), rng.uniform(-0.45, 0.45)
        crest = hub.z + rng.uniform(-0.04, 0.08)
        pts = [hub - UP * 0.08, gt.polar(a, reach * 0.3, crest), gt.polar(a + bend * 0.5, reach * 0.62, crest * 0.8),
               gt.polar(a + bend, reach * 0.9, crest * 0.34), gt.polar(a + bend * 1.2, reach * 1.05, -0.04)]
        thick = rng.uniform(0.125, 0.155)
        paint_all(bm, stem(bm, pts, thick, 0.045, 6), BARK_F, rng, 0.12, 0.4, rng.uniform(0.9, 1.08))
        first = rng.choice((-1, 1))
        for sgn in (first, -first)[:rng.choice((1, 2, 2))]:  # the end splits into rootlets
            fork = a + bend + sgn * rng.uniform(0.45, 0.8)
            paint_all(bm, stem(bm, [pts[3], gt.polar((a + bend + fork) / 2, reach * 1.02, crest * 0.2), gt.polar(fork, reach * rng.uniform(1.08, 1.2), -0.04)],
                               0.06, 0.025, 4), BARK_F, rng, 0.12, 0.4, rng.uniform(0.9, 1.05))
        if rng.random() < 0.75:  # moss sunk into the crest of the arch
            paint_all(bm, lump(bm, rng, pts[1].lerp(pts[2], rng.uniform(0.0, 0.6)) + UP * thick * 0.45, thick * rng.uniform(0.95, 1.15), 0.5, 8, 0.16),
                      MOSS_F, rng, 0.12, 0.6, rng.uniform(0.9, 1.08))
    paint_all(bm, lump(bm, rng, hub + UP * 0.09, 0.2, 0.5, 9, 0.16), MOSS_F, rng, 0.12, 0.6)
    return bm


def anthill(seed):
    """A forest anthill: a cone of earth thatched with pine needles, dark entrance holes, a skirt of needles."""
    rng = random.Random(seed)
    bm = bmesh.new()
    radius, height = rng.uniform(0.5, 0.58), rng.uniform(0.5, 0.58)
    profile = [(radius, 0.0), (radius * 0.86, height * 0.3), (radius * 0.62, height * 0.66), (radius * 0.34, height * 0.92), (radius * 0.1, height)]
    paint_all(bm, lathe(bm, rng, V((0, 0, -0.01)), profile, 12, 0.07, rng.uniform(0, 1)), MOUND, rng, 0.07, 0.45)

    def surface(a, t):
        z = t * height
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            if z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                n = (gt.polar(a, z1 - z0, r0 - r1)).normalized()
                return gt.polar(a, r, z), n
        return gt.polar(a, profile[-1][0], height), UP

    for _ in range(170):  # needles lying on the slope every which way
        a = rng.uniform(0, math.tau)
        p, n = surface(a, rng.uniform(0.0, 1.0) ** 1.4)
        side = gt.polar(a + math.pi / 2, 1.0, 0.0)
        down = n.cross(side).normalized()
        d = (side * rng.uniform(-1, 1) + down * rng.uniform(-1, 1) + n * rng.uniform(0.0, 0.25)).normalized()
        size = rng.uniform(0.12, 0.2)
        pal = NEEDLE if rng.random() < 0.7 else MOUND
        for f in blade(bm, p + n * 0.012 - d * size * 0.5, d, size, 0.028):
            two_sided(bm, f, pal, rng, n, 0.14, 0.5)
    for _ in range(26):  # the skirt on the ground
        a = rng.uniform(0, math.tau)
        p = gt.polar(a, radius * rng.uniform(0.95, 1.28), 0.012)
        d = gt.polar(a + rng.uniform(-1.3, 1.3), 1.0, 0.0)
        for f in blade(bm, p, d, rng.uniform(0.1, 0.18), 0.022):
            two_sided(bm, f, NEEDLE, rng, UP, 0.14, 0.5)
    spin = rng.uniform(0, math.tau)
    for i in range(rng.choice((5, 6))):  # entrance holes
        a = spin + i * 2.39996
        p, n = surface(a, rng.uniform(0.22, 0.72))
        u, v = frame(n)
        r = rng.uniform(0.04, 0.052)
        f = bm.faces.new([bm.verts.new(p + n * 0.02 + (u * math.cos(k * math.tau / 6) + v * math.sin(k * math.tau / 6)) * r) for k in range(6)])
        f.normal_update()
        if f.normal.dot(n) < 0:
            f.normal_flip()
        gt.paint(bm, f, HOLE)
    return bm


def bramble(seed):
    """A bramble bush: thin arching canes with big leaves along them and clusters of blackberries at the tips."""
    rng = random.Random(seed)
    bm = bmesh.new()
    count = rng.choice((6, 7))
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.3, 0.3)
        h, reach = rng.uniform(0.5, 0.78), rng.uniform(0.34, 0.6)
        pts = [gt.polar(a, 0.04, 0.0), gt.polar(a, reach * 0.3, h * 0.65), gt.polar(a, reach * 0.68, h), gt.polar(a, reach, h * 0.86),
               gt.polar(a, reach * 1.18, h * 0.62)]
        paint_all(bm, stem(bm, pts, 0.022, 0.009, 4), CANE, rng, 0.1, 0.4)
        side = gt.polar(a + math.pi / 2, 1.0, 0.0)
        out = gt.polar(a, 1.0, 0.0)
        for k in range(6):  # leaves in pairs along the cane, one at its tip on the berryless ones
            t = 0.25 + k * 0.145
            j = min(3, int(t * 4))
            p = pts[j].lerp(pts[j + 1], t * 4 - j)
            for sgn in (-1.0, 1.0):
                if rng.random() < 0.15:
                    continue
                d = (side * sgn * rng.uniform(0.7, 1.0) + out * rng.uniform(-0.2, 0.5) + UP * rng.uniform(-0.1, 0.35)).normalized()
                size = rng.uniform(0.2, 0.28)
                for f in blade(bm, p, d, size, size * 0.7, 0.04):
                    two_sided(bm, f, BRAMBLE, rng, UP, 0.12, 0.5)
        if i % 2 == 0:  # blackberries hanging from the tip
            tip = pts[-1]
            for k in range(rng.choice((3, 4))):
                p = tip + V((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), -rng.uniform(0.0, 0.08)))
                paint_all(bm, lump(bm, rng, p, rng.uniform(0.045, 0.056), 1.0, 7, 0.08), BLACKBERRY, rng, 0.06, 0.5)
    for i in range(9):  # low leaves round the foot
        a = i * math.tau / 9 + rng.uniform(-0.3, 0.3)
        size = rng.uniform(0.2, 0.27)
        for f in blade(bm, gt.polar(a, rng.uniform(0.05, 0.14), rng.uniform(0.05, 0.2)), gt.polar(a, 1.0, rng.uniform(0.0, 0.4)), size, size * 0.62, 0.04):
            two_sided(bm, f, BRAMBLE, rng, UP, 0.12, 0.5)
    return bm


def mound(bm, rng, centre, rx, ry, h, points=14, rough=0.1, yaw=0.0, lean=0.0):
    """A low heap (snow, mud, earth): half an ellipsoid with a flat foot; lean pushes its top to one side."""
    c, sn = math.cos(yaw), math.sin(yaw)
    pts = []
    for i in range(points):
        z = 1.0 - (i + 0.5) / points
        a = i * 2.39996
        q = math.sqrt(max(0.0, 1.0 - z * z)) * rng.uniform(1.0 - rough, 1.0 + rough)
        x, y = math.cos(a) * q * rx + lean * z * rx, math.sin(a) * q * ry
        pts.append(centre + V((x * c - y * sn, x * sn + y * c, z * h * rng.uniform(1.0 - rough, 1.0 + rough))))
    for i in range(8):
        a = i * math.tau / 8
        x, y = math.cos(a) * rx * rng.uniform(0.92, 1.08), math.sin(a) * ry * rng.uniform(0.92, 1.08)
        pts.append(centre + V((x * c - y * sn, x * sn + y * c, -0.01)))
    return go.hull(bm, pts)


# --- swamp -----------------------------------------------------------------------------
MUD = (V((0.20, 0.17, 0.10)), V((0.33, 0.29, 0.17)), V((0.44, 0.40, 0.24)))
REED = (V((0.24, 0.40, 0.14)), V((0.40, 0.58, 0.20)), V((0.58, 0.74, 0.30)))
CATTAIL = (V((0.32, 0.17, 0.08)), V((0.50, 0.28, 0.13)), V((0.63, 0.38, 0.19)))
SNAG = (V((0.30, 0.26, 0.21)), V((0.47, 0.41, 0.33)), V((0.60, 0.54, 0.44)))
HANGING = (V((0.34, 0.42, 0.30)), V((0.50, 0.59, 0.43)), V((0.64, 0.72, 0.55)))
ROTTEN = (V((0.22, 0.18, 0.13)), V((0.36, 0.30, 0.22)), V((0.47, 0.40, 0.30)))
ROTTEN_WOOD = (V((0.36, 0.31, 0.22)), V((0.52, 0.46, 0.34)), V((0.63, 0.57, 0.44)))
# Saturated on purpose: the caps add their own light on top (visuals.json "glow"), pale ones burn out to white.
GLOWCAP = (V((0.08, 0.46, 0.46)), V((0.14, 0.64, 0.60)), V((0.28, 0.84, 0.76)))
GLOWSTALK = (V((0.50, 0.72, 0.68)), V((0.68, 0.86, 0.82)), V((0.82, 0.94, 0.90)))
SEDGE = (V((0.36, 0.38, 0.10)), V((0.56, 0.58, 0.17)), V((0.74, 0.74, 0.28)))
MARIGOLD = (V((0.74, 0.50, 0.05)), V((0.93, 0.70, 0.10)), V((0.98, 0.84, 0.24)))
MARIGOLD_HEART = (V((0.60, 0.34, 0.04)), V((0.80, 0.48, 0.08)), V((0.90, 0.60, 0.14)))
ARUM = (V((0.08, 0.24, 0.12)), V((0.17, 0.40, 0.20)), V((0.30, 0.56, 0.30)))
SPATHE = (V((0.26, 0.10, 0.36)), V((0.44, 0.20, 0.58)), V((0.62, 0.36, 0.76)))
SPADIX = (V((0.62, 0.50, 0.20)), V((0.82, 0.70, 0.32)), V((0.92, 0.84, 0.46)))


def cattails(seed):
    """A clump of cattails: long reed leaves and stiff stalks with brown seed heads on a patch of mud."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.3, 0.26, 0.045, 10, 0.12, rng.uniform(0, 3)), MUD, rng, 0.1, 0.5)
    for i in range(20):  # leaves fanning out, the outer ones bending over
        a = i * math.tau / 20 + rng.uniform(-0.25, 0.25)
        out = rng.uniform(0.1, 0.55)
        size = rng.uniform(0.7, 1.05) * (1.0 - out * 0.3)
        d = gt.polar(a, out, 1.0).normalized()
        for f in blade(bm, gt.polar(a, rng.uniform(0.02, 0.12), 0.02), d, size, 0.095, size * out * 0.5):
            two_sided(bm, f, REED, rng, gt.polar(a, 1.0, 0.3), 0.1, 0.4)
    count = rng.choice((5, 6))
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.4, 0.4)
        root = gt.polar(a, rng.uniform(0.02, 0.1), 0.02)
        h = rng.uniform(0.7, 1.05)
        top = root + gt.polar(a, rng.uniform(0.03, 0.14), h)
        paint_all(bm, stem(bm, [root, top], 0.013, 0.01, 3), REED, rng, 0.08, 0.4)
        up = (top - root).normalized()
        paint_all(bm, stem(bm, [top - up * 0.02, top + up * 0.03, top + up * 0.17, top + up * 0.2], 0.03, 0.03, 5)[:-1], CATTAIL, rng, 0.08, 0.4)
        ends = stem(bm, [top + up * 0.2, top + up * 0.3], 0.008, 0.004, 3)
        paint_all(bm, ends, REED, rng, 0.08, 0.4)
    return bm


def snag(seed):
    """A dead swamp tree: a short twisted trunk on spread roots, bare broken branches hung with moss."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.36, 0.32, 0.04, 10, 0.12, rng.uniform(0, 3)), MUD, rng, 0.1, 0.5)
    lean = rng.uniform(0, math.tau)
    h = rng.uniform(0.62, 0.74)
    trunk = [V((0, 0, 0.0)), gt.polar(lean, 0.05, h * 0.35), gt.polar(lean + 1.5, 0.06, h * 0.7), gt.polar(lean + 2.5, 0.03, h)]
    paint_all(bm, stem(bm, trunk, 0.15, 0.1, 7), SNAG, rng, 0.12, 0.4)
    for i in range(5):  # roots gripping the mud
        a = i * math.tau / 5 + rng.uniform(-0.3, 0.3)
        paint_all(bm, stem(bm, [V((0, 0, 0.2)), gt.polar(a, 0.2, 0.09), gt.polar(a + rng.uniform(-0.3, 0.3), rng.uniform(0.32, 0.4), -0.02)], 0.075, 0.03, 4),
                  SNAG, rng, 0.12, 0.4, 0.93)
    hole = lean + math.pi  # a dark hollow in the trunk
    n = gt.polar(hole, 1.0, 0.0)
    u, v = frame(n)
    f = bm.faces.new([bm.verts.new(V((0, 0, h * 0.42)) + gt.polar(lean, 0.05, 0.0) + n * 0.135 + u * math.cos(k * math.tau / 6) * 0.045
                                   + v * math.sin(k * math.tau / 6) * 0.075) for k in range(6)])
    f.normal_update()
    if f.normal.dot(n) < 0:
        f.normal_flip()
    gt.paint(bm, f, HOLE)
    count = 3
    spin = rng.uniform(0, math.tau)
    for i in range(count):  # bare branches, each ending in broken twigs
        a = spin + i * math.tau / count + rng.uniform(-0.3, 0.3)
        reach, rise = rng.uniform(0.36, 0.5), rng.uniform(0.38, 0.62)
        base = trunk[-1] - UP * 0.05
        elbow = base + gt.polar(a, reach * 0.55, rise * 0.3)
        tip = base + gt.polar(a + rng.uniform(-0.3, 0.3), reach, rise)
        paint_all(bm, stem(bm, [base, elbow, tip], 0.085, 0.03, 5), SNAG, rng, 0.12, 0.4)
        for sgn in (-1.0, 1.0):
            end = tip.lerp(elbow, 0.35) + gt.polar(a + sgn * rng.uniform(0.7, 1.2), rng.uniform(0.14, 0.22), rng.uniform(0.02, 0.14))
            paint_all(bm, stem(bm, [tip.lerp(elbow, 0.4), end], 0.03, 0.012, 3), SNAG, rng, 0.12, 0.4)
        side = gt.polar(a + math.pi / 2, 1.0, 0.0)
        for k in range(rng.choice((3, 4))):  # strands of moss hanging from the branch
            p = elbow.lerp(tip, rng.uniform(0.1, 0.95)) - UP * 0.02
            w, drop = rng.uniform(0.07, 0.11), rng.uniform(0.24, 0.4)
            d = (side * rng.uniform(-0.6, 0.6) + gt.polar(a, 1.0, 0.0)).normalized()
            vs = [bm.verts.new(q) for q in (p - d * w, p + d * w, p + d * w * 0.7 - UP * drop * 0.6, p + d * rng.uniform(-0.3, 0.3) * w - UP * drop,
                                            p - d * w * 0.7 - UP * drop * 0.55)]
            two_sided(bm, bm.faces.new(vs), HANGING, rng, gt.polar(a + math.pi / 2, 1.0, 0.3), 0.12, 0.3)
    return bm


def glowing(faces):
    """Marks faces as lit from inside (material "Glow"). Returns them."""
    for f in faces:
        if f.is_valid:
            f.material_index = 1
    return faces


def toadstool(bm, rng, foot, s, cap_pal, stalk_pal, lean=None, glow=False):
    """One small mushroom: a stalk and a domed cap; lean tilts the whole thing (growing out of a trunk)."""
    h, cr, turn = 0.2 * s, 0.115 * s, rng.uniform(0, 1)
    off = (lean or V((0, 0, 0))) * h * 0.6
    paint_all(bm, stem(bm, [foot, foot + off * 0.6 + UP * h * 0.5, foot + off + UP * h], 0.04 * s, 0.028 * s, 5), stalk_pal, rng, 0.05, 0.4)
    cap = [(cr * 0.5, h - 0.012 * s), (cr, h + 0.005 * s), (cr * 0.8, h + 0.075 * s), (cr * 0.36, h + 0.128 * s)]
    faces = lathe(bm, rng, foot + off, cap, 7, 0.05, turn)
    paint_all(bm, faces, cap_pal, rng, 0.07, 0.6, rng.uniform(0.92, 1.06))
    if glow:
        glowing(faces)


def glow_stump(seed):
    """A rotting stump with a splintered rim, overgrown with pale blue-green mushrooms whose caps glow."""
    rng = random.Random(seed)
    bm = bmesh.new()
    radius = rng.uniform(0.24, 0.28)
    h = stump(bm, rng, radius, rng.uniform(0.36, 0.44), 9, ROTTEN, ROTTEN_WOOD)
    a = rng.uniform(0, math.tau)  # the splinter left standing where the trunk broke
    pts = [gt.polar(a - 0.5, radius * 0.95, h - 0.02), gt.polar(a + 0.5, radius * 0.95, h - 0.02), gt.polar(a, radius * 0.5, h - 0.02),
           gt.polar(a - 0.15, radius * 0.9, h + rng.uniform(0.12, 0.18)), gt.polar(a + 0.3, radius * 0.88, h + rng.uniform(0.05, 0.09))]
    paint_all(bm, go.hull(bm, pts), ROTTEN, rng, 0.1, 0.35)
    paint_all(bm, lump(bm, rng, gt.polar(a + 2.6, radius * 0.5, h), radius * 0.45, 0.3, 8, 0.16), MOSS_F, rng, 0.12, 0.6)
    for i in range(rng.choice((9, 10))):  # mushrooms climbing the bark
        b = i * 2.39996 + rng.uniform(-0.3, 0.3)
        z = rng.uniform(0.06, h * 0.85)
        out = gt.polar(b, 1.0, 0.0)
        toadstool(bm, rng, out * radius * 1.0 + UP * z, rng.uniform(0.45, 0.85), GLOWCAP, GLOWSTALK, out * 0.9, glow=True)
    for i in range(rng.choice((4, 5))):  # and a few on the ground round it
        b = rng.uniform(0, math.tau)
        toadstool(bm, rng, gt.polar(b, radius * rng.uniform(1.5, 2.0), 0.0), rng.uniform(0.4, 0.75), GLOWCAP, GLOWSTALK, glow=True)
    return bm


def tussock(seed):
    """A sedge tussock: a mound of long drooping yellow-green grass with marsh marigolds on it."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.42, 0.38, 0.07, 10, 0.12, rng.uniform(0, 3)), MUD, rng, 0.1, 0.5)
    paint_all(bm, mound(bm, rng, V((0, 0, 0.02)), 0.27, 0.25, 0.3, 12, 0.12), SEDGE, rng, 0.1, 0.5, 0.82)
    for i in range(84):  # blades springing from the crown and falling outwards
        a = i * 2.39996 + rng.uniform(-0.3, 0.3)
        t = rng.uniform(0.0, 1.0)
        root = gt.polar(a, 0.04 + t * 0.2, 0.3 - t * 0.17)
        size = rng.uniform(0.38, 0.56)
        d = gt.polar(a, 0.35 + t * 0.9, 1.0).normalized()
        for f in blade(bm, root, d, size, 0.07, size * (0.45 + t * 0.4)):
            two_sided(bm, f, SEDGE, rng, gt.polar(a, 1.0, 0.6), 0.12, 0.4)
    for i in range(rng.choice((4, 5))):  # marigolds: some held above the grass, some low at the foot
        a = i * 2.39996 + rng.uniform(-0.4, 0.4)
        high = i % 2 == 0
        root = gt.polar(a, 0.14 if high else 0.38, 0.26 if high else 0.03)
        top = root + gt.polar(a, 0.08, rng.uniform(0.2, 0.28) if high else 0.07)
        paint_all(bm, stem(bm, [root, top], 0.012, 0.009), STEM, rng)
        rosette(bm, rng, top, (UP + gt.polar(a, 0.4, 0.0)).normalized(), rng.uniform(0.08, 0.1), 5, MARIGOLD, 0.3, 1.2, MARIGOLD_HEART, 0.3)
        if not high:
            for f in blade(bm, root, gt.polar(a + 1.2, 1.0, 0.3), 0.11, 0.1, 0.02):
                two_sided(bm, f, ARUM, rng, UP, 0.1, 0.5)
    return bm


def heart_leaf(bm, rng, root, direction, length, width, pal):
    """A big heart-shaped leaf folded along its midrib, growing from root along direction."""
    d = direction.normalized()
    u, w = frame(d)
    if w.z < 0:
        w = -w
    if abs(u.z) > abs(w.z):
        u, w = w, u
        if w.z < 0:
            w = -w

    def at(x, y, lift=0.0):
        return root + d * x * length + u * y * width + w * (abs(y) * width * 0.32 + lift * length)

    tip = at(1.0, 0.0, -0.1)
    for sgn in (1.0, -1.0):
        vs = [bm.verts.new(q) for q in (at(0.06, 0.0), at(-0.12, 0.3 * sgn), at(0.12, 0.52 * sgn), at(0.56, 0.4 * sgn), tip, at(0.5, 0.0, -0.02))]
        two_sided(bm, bm.faces.new(vs if sgn > 0 else list(reversed(vs))), pal, rng, w, 0.1, 0.5)


def marsh_plant(seed):
    """A marsh arum: big glossy heart-shaped leaves on arching stalks round one hooded purple flower."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.2, 0.18, 0.04, 9, 0.12, rng.uniform(0, 3)), MUD, rng, 0.1, 0.5)
    count = rng.choice((5, 6))
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.25, 0.25)
        h, reach = rng.uniform(0.2, 0.38), rng.uniform(0.14, 0.22)
        top = gt.polar(a, reach, h)
        paint_all(bm, stem(bm, [gt.polar(a, 0.03, 0.02), gt.polar(a, reach * 0.4, h * 0.7), top], 0.016, 0.012, 3), STEM, rng)
        size = rng.uniform(0.36, 0.46)
        heart_leaf(bm, rng, top, gt.polar(a, 1.0, rng.uniform(-0.3, 0.0)), size, size * 0.95, ARUM)
    lean = rng.uniform(0, math.tau)
    h = rng.uniform(0.42, 0.5)
    top = gt.polar(lean, 0.05, h)
    paint_all(bm, stem(bm, [V((0, 0, 0.02)), gt.polar(lean, 0.01, h * 0.6), top], 0.018, 0.014, 4), STEM, rng)
    back = gt.polar(lean + math.pi, 1.0, 0.0)
    side = gt.polar(lean + math.pi / 2, 1.0, 0.0)
    r = rng.uniform(0.09, 0.105)  # the hood: a funnel open to the front, its back drawn up into a point
    pts = [top - UP * 0.03, top + back * r * 0.9 + UP * 0.16, top + back * r * 0.5 + UP * 0.3, top - back * r * 0.2 + UP * 0.34,
           top + side * r + UP * 0.12, top - side * r + UP * 0.12, top - back * r * 0.9 + UP * 0.07, top + side * r * 0.7 + back * r * 0.7 + UP * 0.2,
           top - side * r * 0.7 + back * r * 0.7 + UP * 0.2]
    paint_all(bm, go.hull(bm, pts), SPATHE, rng, 0.08, 0.4)
    paint_all(bm, stem(bm, [top + UP * 0.08 - back * r * 0.5, top + UP * 0.2 - back * r * 0.75], 0.016, 0.01, 4), SPADIX, rng, 0.05, 0.4)
    return bm


# --- snow ------------------------------------------------------------------------------
SNOW = (V((0.60, 0.67, 0.78)), V((0.78, 0.82, 0.88)), V((0.88, 0.90, 0.93)))
ICE = (V((0.42, 0.62, 0.78)), V((0.60, 0.78, 0.90)), V((0.80, 0.91, 0.97)))
COLD_ROCK = (V((0.26, 0.28, 0.31)), V((0.42, 0.44, 0.47)), V((0.56, 0.58, 0.61)))
TWIG = (V((0.24, 0.16, 0.12)), V((0.40, 0.28, 0.21)), V((0.52, 0.39, 0.30)))
ROWAN = (V((0.52, 0.07, 0.06)), V((0.80, 0.14, 0.10)), V((0.94, 0.32, 0.22)))
DRY = (V((0.48, 0.40, 0.20)), V((0.68, 0.58, 0.32)), V((0.82, 0.72, 0.44)))


def snow_boulder(seed):
    """A grey boulder under a thick overhanging cap of snow with icicles along the edge, snow heaped at its foot."""
    rng = random.Random(seed)
    bm = bmesh.new()
    rx, ry, h = rng.uniform(0.42, 0.48), rng.uniform(0.34, 0.39), rng.uniform(0.5, 0.58)
    yaw = rng.uniform(0, math.tau)
    c, sn = math.cos(yaw), math.sin(yaw)

    def place(x, y, z):
        return V((x * c - y * sn, x * sn + y * c, z))

    pts, cap, rim = [], [], []
    for i in range(16):
        z = 1.0 - (i + 0.5) / 16 * 1.1
        a = i * 2.39996
        q = math.sqrt(max(0.0, 1.0 - z * z)) * rng.uniform(0.85, 1.12)
        p = place(math.cos(a) * q * rx, math.sin(a) * q * ry, max(0.0, z * h * rng.uniform(0.92, 1.08)))
        pts.append(p)
        if z > 0.5:
            cap.append(V((p.x * 0.9, p.y * 0.9, p.z + rng.uniform(0.09, 0.14))))
    for i in range(9):  # the cap's edge hangs out over the stone
        a = i * math.tau / 9 + rng.uniform(-0.15, 0.15)
        k = rng.uniform(0.74, 0.9)
        z = h * rng.uniform(0.52, 0.68)
        edge = place(math.cos(a) * rx * k, math.sin(a) * ry * k, z)
        rim.append(edge)
        cap += [edge, edge * 0.97 + UP * rng.uniform(0.1, 0.16)]
    for i in range(6):
        a = i * math.tau / 6
        pts.append(place(math.cos(a) * rx * rng.uniform(0.85, 1.0), math.sin(a) * ry * rng.uniform(0.85, 1.0), -0.01))
    paint_all(bm, go.hull(bm, pts), COLD_ROCK, rng, 0.08, 0.55)
    paint_all(bm, go.hull(bm, cap), SNOW, rng, 0.05, 0.6)
    for edge in rim:  # icicles
        for _ in range(rng.choice((0, 1, 1, 2))):
            p = edge * rng.uniform(0.9, 0.98)
            p.z = edge.z + 0.02
            paint_all(bm, stem(bm, [p, p - UP * rng.uniform(0.1, 0.22)], 0.028, 0.004, 4), ICE, rng, 0.06, 0.3)
    paint_all(bm, mound(bm, rng, place(rx * 0.9, ry * rng.uniform(-0.5, 0.5), 0.0), 0.22, 0.17, 0.09, 10, 0.12, rng.uniform(0, 3)), SNOW, rng, 0.05, 0.6)
    small = place(-rx * 0.95, ry * rng.uniform(-0.6, 0.6), 0.0)
    paint_all(bm, lump(bm, rng, small + UP * 0.06, 0.12, 0.8, 9, 0.16), COLD_ROCK, rng, 0.08, 0.55, 0.94)
    paint_all(bm, mound(bm, rng, small + UP * 0.1, 0.1, 0.09, 0.06, 8, 0.12), SNOW, rng, 0.05, 0.6)
    return bm


def frozen_bush(seed):
    """A bare winter bush: dark forked twigs with snow lying on them and bunches of red rowan berries."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.26, 0.22, 0.06, 10, 0.12, rng.uniform(0, 3)), SNOW, rng, 0.05, 0.6)
    count = rng.choice((5, 6))
    hung = 0
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.3, 0.3)
        h, reach = rng.uniform(0.55, 0.85), rng.uniform(0.18, 0.4)
        knee = gt.polar(a, reach * 0.45, h * 0.5)
        tip = gt.polar(a + rng.uniform(-0.3, 0.3), reach, h)
        paint_all(bm, stem(bm, [gt.polar(a, 0.03, 0.02), knee, tip], 0.03, 0.01, 4), TWIG, rng, 0.1, 0.4)
        ends = [tip]
        for sgn in (-1.0, 1.0):
            t = rng.uniform(0.2, 0.75)
            p = knee.lerp(tip, t)
            end = p + gt.polar(a + sgn * rng.uniform(0.6, 1.3), rng.uniform(0.14, 0.26), rng.uniform(0.08, 0.2))
            paint_all(bm, stem(bm, [p, end], 0.016, 0.007, 3), TWIG, rng, 0.1, 0.4)
            ends.append(end)
            if rng.random() < 0.6:  # snow caught in the fork
                paint_all(bm, mound(bm, rng, p.lerp(end, 0.4) + UP * 0.005, 0.075, 0.045, 0.04, 7, 0.14, a + sgn), SNOW, rng, 0.05, 0.6)
        if rng.random() < 0.7:
            paint_all(bm, mound(bm, rng, knee.lerp(tip, 0.5) + UP * 0.01, 0.08, 0.05, 0.045, 7, 0.14, a), SNOW, rng, 0.05, 0.6)
        if i % 2 == 0 and hung < 3:  # rowan berries hanging from a twig end
            hung += 1
            at = ends[rng.randrange(1, 3)]
            for k in range(rng.choice((4, 5))):
                p = at + V((rng.uniform(-0.045, 0.045), rng.uniform(-0.045, 0.045), -rng.uniform(0.02, 0.09)))
                paint_all(bm, lump(bm, rng, p, rng.uniform(0.026, 0.033), 1.0, 6, 0.06), ROWAN, rng, 0.05, 0.45)
    return bm


def ice_shards(seed):
    """A cluster of pale blue ice spikes of mixed heights leaning out of a heap of snow."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.36, 0.3, 0.12, 12, 0.14, rng.uniform(0, 3)), SNOW, rng, 0.05, 0.6)
    count = rng.choice((6, 7))
    for i in range(count):
        main = i == 0
        a = i * math.tau / (count - 1) + rng.uniform(-0.3, 0.3)
        foot = V((0, 0, 0.03)) if main else gt.polar(a, rng.uniform(0.12, 0.2), 0.03)
        h = rng.uniform(0.62, 0.74) if main else rng.uniform(0.22, 0.48)
        r = h * rng.uniform(0.15, 0.19)
        axis = (UP + (V((0, 0, 0)) if main else gt.polar(a, rng.uniform(0.25, 0.55), 0.0))).normalized()
        u, v = frame(axis)
        sides = rng.choice((5, 6))
        turn = rng.uniform(0, 1)
        pts = [foot + axis * h + (u * rng.uniform(-0.3, 0.3) + v * rng.uniform(-0.3, 0.3)) * r]  # an off-centre point
        for k in range(sides):
            ring = u * math.cos(turn + k * math.tau / sides) + v * math.sin(turn + k * math.tau / sides)
            pts.append(foot + ring * r * 0.8)
            pts.append(foot + axis * h * rng.uniform(0.62, 0.78) + ring * r * rng.uniform(0.95, 1.1))
        paint_all(bm, go.hull(bm, pts), ICE, rng, 0.1, 0.35, rng.uniform(0.93, 1.05))
    for _ in range(3):
        paint_all(bm, mound(bm, rng, gt.polar(rng.uniform(0, math.tau), rng.uniform(0.2, 0.3), 0.02), 0.11, 0.09, 0.07, 8, 0.14), SNOW, rng, 0.05, 0.6)
    return bm


def snowdrift(seed):
    """A wind-shaped drift of snow, steeper on one side, with tufts of dry grass poking through."""
    rng = random.Random(seed)
    bm = bmesh.new()
    yaw = rng.uniform(0, math.tau)
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.52, 0.34, 0.26, 18, 0.1, yaw, 0.35), SNOW, rng, 0.05, 0.6)
    paint_all(bm, mound(bm, rng, gt.polar(yaw + math.pi, 0.36, 0.0) + gt.polar(yaw + 1.57, rng.uniform(-0.12, 0.12), 0.0), 0.32, 0.24, 0.1, 10, 0.12, yaw),
              SNOW, rng, 0.05, 0.6, 0.97)
    for i in range(rng.choice((3, 4))):
        a = yaw + i * math.tau / 4 + rng.uniform(0.3, 1.0)
        tuft(bm, rng, gt.polar(a, rng.uniform(0.3, 0.46), 0.04), 0.04, 7, 0.32, DRY)
    return bm


def cairn(seed):
    """A trail cairn: flat stones stacked into a small leaning tower, snow on the top stone and the ledges."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, gt.polar(rng.uniform(0, 6), 0.1, 0.0), 0.36, 0.3, 0.05, 10, 0.12, rng.uniform(0, 3)), SNOW, rng, 0.05, 0.6)
    z, r = 0.0, rng.uniform(0.26, 0.3)
    at = V((0, 0, 0))
    count = 6
    for i in range(count):
        th = rng.uniform(0.11, 0.15) * (1.0 - i * 0.05)
        centre = V((at.x, at.y, z + th * 0.5))
        yaw = rng.uniform(0, math.tau)
        c, sn = math.cos(yaw), math.sin(yaw)
        rx, ry = r * rng.uniform(1.0, 1.15), r * rng.uniform(0.8, 0.95)
        pts = []
        sides = rng.choice((5, 6))
        for k in range(sides):  # a slab: two uneven rings, the edges knocked off
            a = k * math.tau / sides + rng.uniform(-0.2, 0.2)
            x, y = math.cos(a) * rx * rng.uniform(0.9, 1.08), math.sin(a) * ry * rng.uniform(0.9, 1.08)
            for q, dz in ((0.86, -0.5), (1.0, -0.12), (0.95, 0.2), (0.78, 0.5)):
                pts.append(centre + V(((x * c - y * sn) * q, (x * sn + y * c) * q, dz * th + rng.uniform(-0.008, 0.008))))
        paint_all(bm, go.hull(bm, pts), COLD_ROCK, rng, 0.08, 0.55, rng.uniform(0.9, 1.08))
        z += th * 0.96
        if i == count - 1:
            paint_all(bm, mound(bm, rng, V((at.x, at.y, z - 0.01)), rx * 0.8, ry * 0.8, 0.07, 9, 0.12, yaw), SNOW, rng, 0.05, 0.6)
        elif rng.random() < 0.9:  # snow on the ledge the next stone leaves free
            b = rng.uniform(0, math.tau)
            paint_all(bm, mound(bm, rng, V((at.x, at.y, z - 0.015)) + gt.polar(b, r * 0.66, 0.0), r * 0.5, r * 0.32, 0.055, 8, 0.14, b + 1.57), SNOW, rng, 0.05, 0.6)
        at = at + gt.polar(rng.uniform(0, math.tau), r * 0.12, 0.0)
        r *= rng.uniform(0.8, 0.9)
    paint_all(bm, lump(bm, rng, gt.polar(rng.uniform(0, 6), 0.4, 0.04), 0.07, 0.7, 8, 0.16), COLD_ROCK, rng, 0.08, 0.55)
    return bm


def slab(bm, rng, centre, rx, ry, th, yaw, sides=6, bevel=0.86):
    """A flat angular stone: an uneven polygon with knocked-off edges; centre is its middle. Returns faces."""
    c, sn = math.cos(yaw), math.sin(yaw)
    pts = []
    for k in range(sides):
        a = k * math.tau / sides + rng.uniform(-0.2, 0.2)
        x, y = math.cos(a) * rx * rng.uniform(0.9, 1.08), math.sin(a) * ry * rng.uniform(0.9, 1.08)
        for q, dz in ((bevel, -0.5), (1.0, -0.15), (0.96, 0.2), (bevel * 0.92, 0.5)):
            pts.append(centre + V(((x * c - y * sn) * q, (x * sn + y * c) * q, dz * th + rng.uniform(-0.008, 0.008))))
    return go.hull(bm, pts)


def turned(bm, rng, origin, axis, profile, sides, wobble=0.0):
    """Like lathe, but round any axis: profile is (radius, distance along the axis). Returns (side faces, end cap)."""
    n = axis.normalized()
    u, v = frame(n)
    rim = [1.0 + rng.uniform(-wobble, wobble) for _ in range(sides)]
    rings = [[bm.verts.new(origin + n * t + (u * math.cos(i * math.tau / sides) + v * math.sin(i * math.tau / sides)) * r * rim[i]) for i in range(sides)]
             for r, t in profile]
    faces = []
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            faces.append(bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i])))
    foot = bm.faces.new(list(reversed(rings[0])))
    cap = bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=faces + [foot, cap])
    return faces + [foot], cap


# --- highlands -------------------------------------------------------------------------
HEATHER_LEAF = {"light": V((0.46, 0.60, 0.30)), "mid": V((0.33, 0.47, 0.23)), "dark": V((0.20, 0.31, 0.16))}
HEATHER = (V((0.58, 0.32, 0.58)), V((0.76, 0.48, 0.74)), V((0.88, 0.66, 0.86)))
MENHIR = (V((0.30, 0.31, 0.33)), V((0.47, 0.48, 0.50)), V((0.61, 0.62, 0.63)))
LICHEN = (V((0.62, 0.42, 0.08)), V((0.80, 0.58, 0.14)), V((0.90, 0.72, 0.24)))
THISTLE_LEAF = (V((0.24, 0.36, 0.26)), V((0.38, 0.52, 0.38)), V((0.54, 0.66, 0.50)))
THISTLE = (V((0.42, 0.14, 0.44)), V((0.62, 0.24, 0.62)), V((0.78, 0.42, 0.78)))
PINE_BARK = (V((0.28, 0.21, 0.17)), V((0.43, 0.34, 0.27)), V((0.55, 0.45, 0.37)))
PINE = {"light": V((0.34, 0.52, 0.24)), "mid": V((0.21, 0.38, 0.18)), "dark": V((0.11, 0.23, 0.12))}


def heather(seed):
    """A clump of heather: a low twiggy green cushion bristling with purple-pink flower spikes."""
    rng = random.Random(seed)
    bm = bmesh.new()
    core = V((0, 0, 0.16))
    lumps = [(core, 0.3)] + [(core + gt.polar(i * math.tau / 4 + rng.uniform(-0.3, 0.3), 0.2, rng.uniform(-0.06, 0.04)), rng.uniform(0.17, 0.21)) for i in range(4)]
    for c, r in lumps:
        gt.clump(bm, rng, c, r, 0.8, HEATHER_LEAF)
        gt.leaves(bm, rng, c, r * 0.97, int(110 * r), 0.8, HEATHER_LEAF)
    for i in range(34):  # flower spikes standing out all over the cushion
        z = 1.0 - (i + 0.5) / 34 * 0.95
        a = i * 2.39996 + rng.uniform(-0.2, 0.2)
        q = math.sqrt(max(0.0, 1.0 - z * z))
        d = V((math.cos(a) * q * 0.55, math.sin(a) * q * 0.55, z + 0.9)).normalized()
        root = core + V((math.cos(a) * q * 0.36, math.sin(a) * q * 0.36, z * 0.22))
        size = rng.uniform(0.13, 0.2)
        paint_all(bm, stem(bm, [root, root + d * size * 0.55, root + d * size], 0.036, 0.01, 4), HEATHER, rng, 0.12, 0.5, rng.uniform(0.9, 1.08))
    return bm


def standing_stone(seed):
    """A weathered standing stone: one rough leaning slab with lichen on its faces, moss and pebbles at the foot."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.42, 0.34, 0.05, 10, 0.14, rng.uniform(0, 3)), MOSS_F, rng, 0.1, 0.5, 0.9)
    h, rx, ry = rng.uniform(1.1, 1.25), rng.uniform(0.32, 0.37), rng.uniform(0.2, 0.24)
    yaw = rng.uniform(0, math.tau)
    c, sn = math.cos(yaw), math.sin(yaw)
    lean = V((rng.uniform(0.06, 0.12) * rng.choice((-1, 1)), rng.uniform(-0.04, 0.04), 0.0))
    pts, skin = [], []
    for t, k in ((0.0, 1.0), (0.3, 1.08), (0.62, 0.98), (0.86, 0.8), (1.0, 0.5)):
        ring = []
        for i in range(6):
            a = i * math.tau / 6 + rng.uniform(-0.22, 0.22)
            x, y = math.cos(a) * rx * k * rng.uniform(0.88, 1.1), math.sin(a) * ry * k * rng.uniform(0.88, 1.1)
            ring.append(V((x * c - y * sn, x * sn + y * c, 0.0)) + lean * t + UP * (t * h + (rng.uniform(-0.05, 0.05) if 0 < t else -0.01)))
        pts += ring
        if 0.2 < t < 0.9:
            skin += ring
    paint_all(bm, go.hull(bm, pts), MENHIR, rng, 0.1, 0.45)
    axis = lean + UP * h
    for p in rng.sample(skin, 9):  # lichen: flat crusts sunk into the stone
        mid = axis * (p.z / h)
        out = (p - mid).normalized()
        q = mid + (p - mid) * rng.uniform(0.86, 0.96) + UP * rng.uniform(-0.1, 0.1)
        u, v = frame(out)
        r = rng.uniform(0.1, 0.16)
        crust = [q + out * 0.035] + [q + (u * math.cos(k * 1.257) + v * math.sin(k * 1.257)) * r * rng.uniform(0.7, 1.2) - out * 0.04 for k in range(5)]
        paint_all(bm, go.hull(bm, crust), LICHEN, rng, 0.1, 0.4, rng.uniform(0.9, 1.06))
    for i in range(3):
        a = rng.uniform(0, math.tau)
        paint_all(bm, lump(bm, rng, gt.polar(a, rng.uniform(0.3, 0.4), 0.03), rng.uniform(0.045, 0.085), 0.7, 8, 0.18), MENHIR, rng, 0.1, 0.45, 0.95)
    for i in range(3):
        tuft(bm, rng, gt.polar(rng.uniform(0, math.tau), rng.uniform(0.25, 0.36), 0.03), 0.04, 5, 0.16)
    return bm


def spiky_leaf(bm, rng, root, direction, length, pal, droop=0.0):
    """A thistle leaf: a narrow blade with pairs of side spikes."""
    d = direction.normalized()
    side, _ = frame(d)
    if abs(side.z) > 0.5:
        side = _
    for f in blade(bm, root, d, length, length * 0.26, droop):
        two_sided(bm, f, pal, rng, UP, 0.1, 0.5)
    for k in range(3):
        t = 0.25 + k * 0.24
        at = root + d * length * t - UP * droop * t * t
        for sgn in (-1.0, 1.0):
            for f in blade(bm, at, (side * sgn + d * 0.6).normalized(), length * (0.34 - k * 0.05), length * 0.13, 0.0):
                two_sided(bm, f, pal, rng, UP, 0.1, 0.5)


def thistle(seed):
    """A thistle: a rosette of spiky grey-green leaves and stiff stems with round purple heads."""
    rng = random.Random(seed)
    bm = bmesh.new()
    for i in range(8):
        a = i * math.tau / 8 + rng.uniform(-0.2, 0.2)
        spiky_leaf(bm, rng, gt.polar(a, 0.02, 0.02), gt.polar(a, 1.0, rng.uniform(0.2, 0.45)), rng.uniform(0.36, 0.46), THISTLE_LEAF, 0.08)
    count = 3
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.4, 0.4)
        h = rng.uniform(0.62, 0.78) if i == 0 else rng.uniform(0.4, 0.58)
        lean = 0.02 if i == 0 else rng.uniform(0.12, 0.2)
        top = gt.polar(a, lean, h)
        paint_all(bm, stem(bm, [V((0, 0, 0.02)), gt.polar(a, lean * 0.4, h * 0.5), top], 0.026, 0.02, 4), THISTLE_LEAF, rng, 0.08, 0.4, 0.9)
        for k in range(2):
            spiky_leaf(bm, rng, gt.polar(a, lean * (0.3 + k * 0.3), h * (0.3 + k * 0.28)), gt.polar(a + 1.6 + k * 3.0 + rng.uniform(-0.5, 0.5), 1.0, 0.5), rng.uniform(0.15, 0.2),
                       THISTLE_LEAF, 0.02)
        up = (top - gt.polar(a, lean * 0.4, h * 0.5)).normalized()
        paint_all(bm, lump(bm, rng, top + up * 0.035, 0.068, 1.0, 8, 0.1), THISTLE_LEAF, rng, 0.08, 0.5, 0.85)
        u, v = frame(up)
        crown = [top + up * 0.06] + [top + up * 0.08 + (u * math.cos(k * math.tau / 6) + v * math.sin(k * math.tau / 6)) * 0.045 for k in range(6)]
        crown += [top + up * rng.uniform(0.16, 0.19) + (u * math.cos(k * math.tau / 7) + v * math.sin(k * math.tau / 7)) * rng.uniform(0.075, 0.1) for k in range(7)]
        crown.append(top + up * 0.2)
        paint_all(bm, go.hull(bm, crown), THISTLE, rng, 0.1, 0.5)
    return bm


def dwarf_pine(seed):
    """A wind-bent dwarf pine: a short twisted trunk leaning hard over, flat pads of needles swept the same way."""
    rng = random.Random(seed)
    bm = bmesh.new()
    wind = rng.uniform(0, math.tau)
    w = gt.polar(wind, 1.0, 0.0)
    cross = gt.polar(wind + math.pi / 2, 1.0, 0.0)
    h = rng.uniform(0.62, 0.74)
    trunk = [V((0, 0, 0.0)), -w * 0.1 + UP * h * 0.3, w * 0.02 + cross * 0.06 + UP * h * 0.62, w * 0.2 + UP * h * 0.9, w * 0.42 + UP * h]
    paint_all(bm, stem(bm, trunk, 0.12, 0.05, 6), PINE_BARK, rng, 0.12, 0.4)
    for i in range(5):
        a = i * math.tau / 5 + rng.uniform(-0.3, 0.3)
        paint_all(bm, stem(bm, [V((0, 0, 0.14)), gt.polar(a, 0.16, 0.06), gt.polar(a + rng.uniform(-0.3, 0.3), rng.uniform(0.26, 0.34), -0.02)], 0.06, 0.025, 4),
                  PINE_BARK, rng, 0.12, 0.4, 0.93)
    stub = trunk[2] + cross * rng.choice((-1, 1)) * 0.02  # a dead broken branch pointing into the wind
    paint_all(bm, stem(bm, [stub, stub - w * 0.14 + UP * 0.12], 0.03, 0.012, 3), PINE_BARK, rng, 0.12, 0.4)
    pads = [(trunk[4], 0.34, 0.5, 0.06), (trunk[3], 0.26, 0.42, -0.16), (trunk[4], 0.2, 0.95, 0.0)]
    for k, (base, r, reach, dz) in enumerate(pads[:rng.choice((2, 3, 3))]):
        side = cross * (0.0 if k != 1 else rng.choice((-1, 1)) * 0.12)
        centre = base + w * reach * 0.6 + side + UP * dz
        paint_all(bm, stem(bm, [base, centre - UP * 0.04], 0.04, 0.02, 4), PINE_BARK, rng, 0.12, 0.4)
        for j in range(2):  # two overlapping cushions stretched downwind
            c = centre + w * (j - 0.3) * r * 0.75 + UP * rng.uniform(-0.02, 0.03)
            gt.clump(bm, rng, c, r * (0.95 - j * 0.18), 0.42, PINE)
            gt.leaves(bm, rng, c, r * (0.95 - j * 0.18) * 0.97, int(95 * r), 0.42, PINE)
    return bm


def scree(seed):
    """A small scree pile: angular grey rocks of mixed sizes heaped together, dry grass and tiny flowers between."""
    rng = random.Random(seed)
    bm = bmesh.new()
    big = rng.uniform(0.24, 0.28)
    spots = [(V((0, 0.05, big * 0.7)), big)]
    for i in range(rng.choice((5, 6))):
        a = i * math.tau / 5.5 + rng.uniform(-0.3, 0.3)
        r = rng.uniform(0.11, 0.19)
        spots.append((gt.polar(a, big + r * rng.uniform(0.3, 0.6), r * 0.62), r))
    for c, r in spots:
        paint_all(bm, lump(bm, rng, c, r, 0.82, 9, 0.22), MENHIR, rng, 0.1, 0.5, rng.uniform(0.9, 1.08))
    for i in range(3):
        a = rng.uniform(0, math.tau)
        paint_all(bm, lump(bm, rng, gt.polar(a, big + rng.uniform(0.3, 0.4), 0.03), rng.uniform(0.04, 0.06), 0.7, 7, 0.2), MENHIR, rng, 0.1, 0.5)
    a = rng.uniform(0, math.tau)
    foot = gt.polar(a, big * 1.25, 0.02)
    tuft(bm, rng, foot, 0.05, 8, 0.24, DRY)
    for k in range(2):
        root = foot + gt.polar(a + 1.57, (k - 0.5) * 0.13, 0.0) + gt.polar(a, 0.05, 0.0)
        top = root + V((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), rng.uniform(0.13, 0.19)))
        paint_all(bm, stem(bm, [root, top], 0.01, 0.007), STEM, rng)
        rosette(bm, rng, top, (UP + gt.polar(a, 0.4, 0.0)).normalized(), rng.uniform(0.06, 0.07), 5, DAISY, 0.1, 1.1, DAISY_HEART, 0.3)
    return bm


# --- desert ----------------------------------------------------------------------------
SAND = (V((0.62, 0.57, 0.48)), V((0.78, 0.73, 0.63)), V((0.86, 0.82, 0.73)))
BONE = (V((0.60, 0.58, 0.53)), V((0.78, 0.76, 0.71)), V((0.88, 0.87, 0.83)))
HORN = (V((0.30, 0.25, 0.19)), V((0.46, 0.40, 0.31)), V((0.60, 0.53, 0.42)))
AGAVE = (V((0.22, 0.38, 0.36)), V((0.38, 0.55, 0.50)), V((0.58, 0.72, 0.64)))
AGAVE_BLOOM = (V((0.68, 0.52, 0.08)), V((0.88, 0.72, 0.14)), V((0.95, 0.84, 0.28)))
PEAR = (V((0.20, 0.36, 0.14)), V((0.36, 0.54, 0.22)), V((0.50, 0.68, 0.32)))
PEAR_FRUIT = (V((0.52, 0.10, 0.26)), V((0.76, 0.20, 0.40)), V((0.88, 0.38, 0.54)))
CLAY = (V((0.46, 0.27, 0.18)), V((0.64, 0.41, 0.28)), V((0.75, 0.53, 0.38)))
BANDS = ((V((0.50, 0.36, 0.26)), V((0.66, 0.50, 0.37)), V((0.76, 0.60, 0.46))),
         (V((0.55, 0.45, 0.33)), V((0.71, 0.60, 0.46)), V((0.80, 0.70, 0.56))),
         (V((0.62, 0.56, 0.46)), V((0.78, 0.72, 0.61)), V((0.86, 0.81, 0.71))))


def bones(seed):
    """Sun-bleached bones in a heap of sand: a horned skull and a short curved row of ribs along a spine."""
    rng = random.Random(seed)
    bm = bmesh.new()
    yaw = rng.uniform(0, math.tau)
    fwd, side = gt.polar(yaw, 1.0, 0.0), gt.polar(yaw + math.pi / 2, 1.0, 0.0)
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.6, 0.36, 0.07, 12, 0.12, yaw), SAND, rng, 0.06, 0.6)
    head = fwd * 0.3 + UP * 0.15
    pts = []
    for x, wdt, zlo, zhi in ((-0.13, 0.085, -0.06, 0.1), (0.0, 0.11, -0.08, 0.12), (0.12, 0.08, -0.08, 0.07), (0.27, 0.05, -0.1, -0.01)):  # skull to snout
        for sgn in (-1.0, 1.0):
            pts += [head + fwd * x + side * sgn * wdt + UP * zlo, head + fwd * x + side * sgn * wdt * 0.75 + UP * zhi]
    paint_all(bm, go.hull(bm, pts), BONE, rng, 0.06, 0.55)
    for sgn in (-1.0, 1.0):
        eye = head + fwd * 0.07 + side * sgn * 0.094 + UP * 0.02  # eye sockets
        n = (side * sgn + UP * 0.25 + fwd * 0.2).normalized()
        u, v = frame(n)
        f = bm.faces.new([bm.verts.new(eye + n * 0.012 + (u * math.cos(k * math.tau / 5) + v * math.sin(k * math.tau / 5)) * 0.032) for k in range(5)])
        f.normal_update()
        if f.normal.dot(n) < 0:
            f.normal_flip()
        gt.paint(bm, f, HOLE)
        root = head - fwd * 0.08 + side * sgn * 0.07 + UP * 0.08  # horns sweeping out and up
        horn = [root, root + side * sgn * 0.14 + UP * 0.04, root + side * sgn * 0.22 + UP * 0.14 + fwd * 0.03, root + side * sgn * 0.2 + UP * 0.27 + fwd * 0.07]
        paint_all(bm, stem(bm, horn, 0.038, 0.008, 5), HORN, rng, 0.08, 0.5)
    spine = [fwd * 0.1 + UP * 0.2, -fwd * 0.2 + UP * 0.25, -fwd * 0.5 + UP * 0.17]
    paint_all(bm, stem(bm, spine, 0.03, 0.02, 4), BONE, rng, 0.06, 0.55)
    for i in range(5):
        t = i / 4
        at = spine[1].lerp(spine[0], 0.75 - t * 0.75) if t < 0.5 else spine[1].lerp(spine[2], (t - 0.5) * 1.7)
        at = at - fwd * 0.0
        w = 0.2 - abs(t - 0.4) * 0.12
        for sgn in (-1.0, 1.0):
            if sgn > 0 and rng.random() < 0.15:
                continue
            rib = [at, at + side * sgn * w * 0.75 - UP * 0.01, at + side * sgn * w - UP * 0.11, at + side * sgn * w * 0.85 - UP * (at.z - 0.01)]
            paint_all(bm, stem(bm, rib, 0.02, 0.012, 3), BONE, rng, 0.06, 0.55, rng.uniform(0.93, 1.03))
    return bm


def agave(seed):
    """An agave: a rosette of thick pointed blue-green leaves, one tall flower stalk with yellow blossoms."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.3, 0.27, 0.04, 9, 0.12, rng.uniform(0, 3)), SAND, rng, 0.06, 0.6)
    for ring_, (count, tilt, size) in enumerate(((8, 0.25, 0.42), (7, 0.75, 0.38), (5, 1.6, 0.3))):
        for i in range(count):
            a = i * math.tau / count + ring_ * 0.4 + rng.uniform(-0.15, 0.15)
            d = gt.polar(a, 1.0, tilt * rng.uniform(0.85, 1.15)).normalized()
            side = gt.polar(a + math.pi / 2, 1.0, 0.0)
            up = side.cross(d)
            if up.z < 0:
                up = -up
            length = size * rng.uniform(0.9, 1.1)
            root = gt.polar(a, 0.03, 0.04)
            wd = length * 0.17
            pts = [root - side * wd * 0.7, root + side * wd * 0.7, root + up * wd * 0.5,
                   root + d * length * 0.45 - side * wd + up * wd * 0.25, root + d * length * 0.45 + side * wd + up * wd * 0.25, root + d * length * 0.45 - up * wd * 0.3,
                   root + d * length + up * length * 0.06]
            paint_all(bm, go.hull(bm, pts), AGAVE, rng, 0.07, 0.5, rng.uniform(0.92, 1.06))
    h = rng.uniform(0.85, 1.0)
    paint_all(bm, stem(bm, [V((0, 0, 0.1)), V((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), h))], 0.022, 0.012, 4), STEM, rng)
    for i in range(9):  # blossoms on short side twigs near the top
        z = h * (0.62 + i * 0.045)
        a = i * 2.39996
        tip = gt.polar(a, 0.11 - i * 0.008, z + 0.03)
        paint_all(bm, stem(bm, [V((0, 0, z - 0.02)), tip], 0.008, 0.006, 3), STEM, rng)
        paint_all(bm, lump(bm, rng, tip + UP * 0.02, rng.uniform(0.032, 0.04), 1.0, 6, 0.08), AGAVE_BLOOM, rng, 0.06, 0.5)
    paint_all(bm, lump(bm, rng, V((0, 0, h + 0.03)), 0.04, 1.2, 6, 0.08), AGAVE_BLOOM, rng, 0.06, 0.5)
    return bm


def pad(bm, rng, foot, up, face, height, width, thick):
    """A prickly pear pad: a flat oval standing on foot, growing along up, its flat side towards face. Returns its top."""
    up = up.normalized()
    side = up.cross(face).normalized()
    n = side.cross(up)
    centre = foot + up * height * 0.5
    pts = []
    for k in range(8):
        a = k * math.tau / 8 + rng.uniform(-0.1, 0.1)
        x, y = math.cos(a) * width * 0.5 * rng.uniform(0.93, 1.07), math.sin(a) * height * 0.5 * (1.0 if math.sin(a) > 0 else 0.92)
        rim = centre + side * x + up * y
        pts += [rim, centre + (rim - centre) * 0.72 + n * thick * 0.5, centre + (rim - centre) * 0.72 - n * thick * 0.5]
    paint_all(bm, go.hull(bm, pts), PEAR, rng, 0.08, 0.45, rng.uniform(0.92, 1.07))
    return centre, side


def prickly_pear(seed):
    """A prickly pear: flat oval pads growing out of each other, pink fruits along the top edges."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.34, 0.28, 0.05, 10, 0.12, rng.uniform(0, 3)), SAND, rng, 0.06, 0.6)
    yaw = rng.uniform(0, math.tau)
    tops = []

    def grow(foot, up, face, size, depth):
        centre, side = pad(bm, rng, foot, up, face, size, size * 0.72, size * 0.2)
        upn = up.normalized()
        if depth == 0:
            tops.append((centre, upn, side, size))
            return
        kids = rng.choice((1, 2, 2)) if depth == 1 else 2
        signs = [-1.0, 1.0] if kids == 2 else [rng.choice((-1.0, 1.0))]
        for sgn in signs:
            ang = sgn * rng.uniform(0.5, 0.95)
            at = centre + (upn * math.cos(ang) + side * math.sin(ang)) * size * 0.42
            nup = (upn * math.cos(ang * 0.9) + side * math.sin(ang * 0.9) + face * rng.uniform(-0.25, 0.25)).normalized()
            nface = (face + side * rng.uniform(-0.6, 0.6)).normalized()
            grow(at, nup, nface, size * rng.uniform(0.74, 0.86), depth - 1)

    grow(V((0, 0, -0.02)), UP + gt.polar(yaw, 0.08, 0.0), gt.polar(yaw + math.pi / 2, 1.0, 0.0), rng.uniform(0.38, 0.44), 2)
    grow(gt.polar(yaw, rng.choice((-1, 1)) * 0.17, -0.02), UP + gt.polar(yaw + 1.0, 0.25, 0.0), gt.polar(yaw + 1.2, 1.0, 0.0), rng.uniform(0.26, 0.3), 0)
    for centre, upn, side, size in tops:  # fruits sitting on the rim of the youngest pads
        for k in range(rng.choice((1, 2, 3))):
            ang = rng.uniform(-0.8, 0.8)
            d = upn * math.cos(ang) + side * math.sin(ang)
            paint_all(bm, lump(bm, rng, centre + d * (size * 0.5 + 0.025), rng.uniform(0.04, 0.05), 1.0, 7, 0.08), PEAR_FRUIT, rng, 0.06, 0.5)
    return bm


def amphora(seed):
    """A broken clay amphora lying half buried in sand: one handle, a dark mouth, a hole in its side, loose shards."""
    rng = random.Random(seed)
    bm = bmesh.new()
    yaw = rng.uniform(0, math.tau)
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.48, 0.36, 0.09, 12, 0.12, yaw), SAND, rng, 0.06, 0.6)
    axis = gt.polar(yaw, 1.0, rng.uniform(0.3, 0.45)).normalized()
    origin = -gt.polar(yaw, 0.26, 0.0) + UP * 0.07
    k = rng.uniform(0.95, 1.08)
    profile = [(0.06, 0.0), (0.17, 0.1), (0.215, 0.26), (0.19, 0.42), (0.1, 0.54), (0.082, 0.62), (0.115, 0.68), (0.085, 0.69)]
    faces, cap = turned(bm, rng, origin, axis, [(r * k, t * k) for r, t in profile], 9, 0.04)
    paint_all(bm, faces, CLAY, rng, 0.08, 0.5)
    gt.paint(bm, cap, HOLE)
    u, v = frame(axis)
    out = u if u.z > v.z else v
    if out.z < 0:
        out = -out
    neck, shoulder = origin + axis * 0.64 * k + out * 0.09 * k, origin + axis * 0.4 * k + out * 0.19 * k
    paint_all(bm, stem(bm, [neck, neck.lerp(shoulder, 0.3) + out * 0.11, neck.lerp(shoulder, 0.75) + out * 0.1, shoulder], 0.024, 0.024, 4), CLAY, rng, 0.08, 0.5, 0.92)
    cross = axis.cross(out).normalized()  # the hole: a dark jagged patch on the flank
    n = (cross * rng.choice((-1, 1)) + out * 0.5).normalized()
    centre = origin + axis * 0.27 * k + n * 0.2 * k
    uu, vv = frame(n)
    f = bm.faces.new([bm.verts.new(centre + n * 0.012 + (uu * math.cos(i * math.tau / 7) + vv * math.sin(i * math.tau / 7)) * rng.uniform(0.04, 0.085)) for i in range(7)])
    f.normal_update()
    if f.normal.dot(n) < 0:
        f.normal_flip()
    gt.paint(bm, f, HOLE)
    for i in range(rng.choice((2, 3))):  # shards on the sand
        a = yaw + math.pi * 0.5 * rng.choice((-1, 1)) + rng.uniform(-0.6, 0.6)
        paint_all(bm, slab(bm, rng, gt.polar(a, rng.uniform(0.3, 0.4), 0.06), rng.uniform(0.05, 0.08), rng.uniform(0.04, 0.06), 0.02, rng.uniform(0, 3), 4), CLAY, rng, 0.08,
                  0.5)
    return bm


def hoodoo(seed):
    """A wind-carved sandstone rock: banded layers narrowing to a neck that carries a wider flat cap."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.48, 0.42, 0.06, 12, 0.12, rng.uniform(0, 3)), SAND, rng, 0.06, 0.6)
    radii = [0.36, 0.31, 0.25, 0.19, 0.15, 0.17, 0.3, 0.37, 0.31]
    z = 0.02
    at = V((0, 0, 0))
    for i, r in enumerate(radii):
        th = rng.uniform(0.1, 0.14)
        r *= rng.uniform(0.93, 1.07)
        faces = slab(bm, rng, V((at.x, at.y, z + th * 0.5)), r, r * rng.uniform(0.82, 0.95), th, rng.uniform(0, math.tau), rng.choice((6, 7)), 0.9)
        paint_all(bm, faces, BANDS[(i + (i // 3)) % 3], rng, 0.07, 0.5, rng.uniform(0.94, 1.05))
        z += th * 0.93
        at = at + gt.polar(rng.uniform(0, math.tau), 0.02, 0.0)
    for i in range(3):
        a = rng.uniform(0, math.tau)
        paint_all(bm, slab(bm, rng, gt.polar(a, rng.uniform(0.38, 0.46), 0.05), rng.uniform(0.07, 0.1), rng.uniform(0.05, 0.08), 0.07, rng.uniform(0, 3), 5), BANDS[i % 3], rng,
                  0.07, 0.5)
    return bm


# --- glowing and strewn details (G3 step 3) ----------------------------------------------
CRYSTAL = (V((0.26, 0.62, 0.82)), V((0.46, 0.82, 0.95)), V((0.78, 0.95, 1.0)))
RUNE = V((0.56, 0.88, 0.96))
RUNE_ROCK = (V((0.27, 0.28, 0.31)), V((0.44, 0.45, 0.48)), V((0.59, 0.60, 0.62)))
LITTER = ((V((0.50, 0.26, 0.08)), V((0.72, 0.42, 0.14)), V((0.86, 0.58, 0.22))),
          (V((0.36, 0.20, 0.09)), V((0.52, 0.31, 0.14)), V((0.64, 0.42, 0.20))),
          (V((0.62, 0.50, 0.12)), V((0.82, 0.68, 0.20)), V((0.92, 0.82, 0.34))),
          (V((0.50, 0.14, 0.08)), V((0.70, 0.24, 0.12)), V((0.84, 0.38, 0.18))))
# Rune strokes (x0, z0, x1, z1) in a cell 1 wide and 1.6 high.
GLYPHS = (
    ((0.3, 0.0, 0.3, 1.6), (0.3, 0.7, 0.8, 1.1), (0.3, 1.1, 0.8, 1.5)),
    ((0.2, 0.0, 0.2, 1.6), (0.2, 1.6, 0.8, 1.1), (0.8, 1.1, 0.8, 0.0)),
    ((0.3, 0.0, 0.3, 1.6), (0.3, 1.25, 0.75, 0.9), (0.75, 0.9, 0.3, 0.55)),
    ((0.25, 0.0, 0.25, 1.6), (0.25, 1.6, 0.75, 1.25), (0.75, 1.25, 0.25, 0.9), (0.25, 0.9, 0.8, 0.0)),
    ((0.75, 1.45, 0.25, 0.8), (0.25, 0.8, 0.75, 0.15)),
    ((0.15, 0.15, 0.85, 1.45), (0.85, 0.15, 0.15, 1.45)),
    ((0.5, 0.0, 0.5, 1.6), (0.5, 0.85, 0.15, 1.5), (0.5, 0.85, 0.85, 1.5)),
    ((0.5, 0.0, 0.5, 1.6), (0.5, 1.6, 0.15, 1.15), (0.5, 1.6, 0.85, 1.15)),
    ((0.5, 0.25, 0.85, 0.8), (0.85, 0.8, 0.5, 1.35), (0.5, 1.35, 0.15, 0.8), (0.15, 0.8, 0.5, 0.25)),
    ((0.7, 1.5, 0.3, 1.0), (0.3, 1.0, 0.7, 0.6), (0.7, 0.6, 0.3, 0.1)),
)


def glow_shrooms(seed):
    """A troop of pale blue-green mushrooms of mixed sizes on a patch of moss; their caps glow."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.3, 0.25, 0.045, 10, 0.14, rng.uniform(0, 3)), MOSS_F, rng, 0.1, 0.5, 0.85)
    count = rng.choice((6, 7))
    for i in range(count):
        main = i < 2
        a = i * 2.39996 + rng.uniform(-0.4, 0.4)
        foot = gt.polar(a, rng.uniform(0.03, 0.08) if main else rng.uniform(0.13, 0.26), 0.02)
        size = rng.uniform(1.5, 1.9) if main else rng.uniform(0.6, 1.1)
        toadstool(bm, rng, foot, size, GLOWCAP, GLOWSTALK, gt.polar(a, rng.uniform(0.1, 0.35), 0.0), glow=True)
    for i in range(2):
        tuft(bm, rng, gt.polar(rng.uniform(0, math.tau), rng.uniform(0.2, 0.3), 0.02), 0.04, 5, 0.14, SEDGE)
    return bm


def crystal(bm, rng, foot, axis, h, r):
    """One six-sided crystal with an off-centre point. Returns its faces."""
    u, v = frame(axis)
    turn = rng.uniform(0, 1)
    pts = [foot + axis * h + (u * rng.uniform(-0.25, 0.25) + v * rng.uniform(-0.25, 0.25)) * r]
    for k in range(6):
        ring = u * math.cos(turn + k * math.tau / 6) + v * math.sin(turn + k * math.tau / 6)
        w = rng.uniform(0.9, 1.1)
        pts.append(foot + ring * r * 0.85 * w)
        pts.append(foot + axis * h * rng.uniform(0.7, 0.8) + ring * r * w)
    return go.hull(bm, pts)


def ice_crystal(seed):
    """A cluster of tall blue ice crystals rising out of a heap of snow; the crystals glow faintly."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.44, 0.37, 0.13, 12, 0.14, rng.uniform(0, 3)), SNOW, rng, 0.05, 0.6)
    count = rng.choice((5, 6))
    for i in range(count):
        main = i == 0
        a = i * math.tau / (count - 1) + rng.uniform(-0.3, 0.3)
        foot = V((0, 0, 0.03)) if main else gt.polar(a, rng.uniform(0.13, 0.24), 0.03)
        h = rng.uniform(0.95, 1.1) if main else rng.uniform(0.34, 0.7)
        lean = gt.polar(rng.uniform(0, math.tau), 0.08, 0.0) if main else gt.polar(a, rng.uniform(0.22, 0.5), 0.0)
        faces = crystal(bm, rng, foot, (UP + lean).normalized(), h, h * rng.uniform(0.13, 0.16))
        paint_all(bm, faces, CRYSTAL, rng, 0.1, 0.35, rng.uniform(0.93, 1.05))
        glowing(faces)
    for _ in range(3):
        paint_all(bm, mound(bm, rng, gt.polar(rng.uniform(0, math.tau), rng.uniform(0.24, 0.34), 0.02), 0.12, 0.1, 0.07, 8, 0.14), SNOW, rng, 0.05, 0.6)
    return bm


def rune_stone(seed):
    """A tall standing stone with a flat front (-Y) carved with three runes that glow faintly; moss and pebbles at the foot."""
    rng = random.Random(seed)
    bm = bmesh.new()
    paint_all(bm, mound(bm, rng, V((0, 0, 0)), 0.5, 0.4, 0.05, 10, 0.14, rng.uniform(0, 3)), MOSS_F, rng, 0.1, 0.5, 0.9)
    h, rx, ry = rng.uniform(1.4, 1.55), rng.uniform(0.33, 0.37), rng.uniform(0.15, 0.18)
    lean = V((rng.uniform(-0.05, 0.05), rng.uniform(0.1, 0.16), 0.0))  # leans back: the carved face looks up a little
    profile = ((0.0, 1.0), (0.3, 1.04), (0.65, 0.95), (0.88, 0.78), (1.0, 0.5))

    def width(t):
        for (t0, k0), (t1, k1) in zip(profile, profile[1:]):
            if t <= t1:
                return k0 + (k1 - k0) * (t - t0) / (t1 - t0)
        return profile[-1][1]

    def front(x, z, out=0.0):
        t = z / h
        return V((x, -ry * width(t) - out, z)) + lean * t

    pts = []
    slant = rng.uniform(0.12, 0.22) * rng.choice((-1, 1))  # the top is knocked off to one side
    for t, k in profile:
        z = t * h + (rng.uniform(-0.04, 0.04) if 0 < t else -0.01)
        for x, y, fixed in ((-0.8, -1.0, True), (0.8, -1.0, True), (1.0, 0.0, False), (0.7, 1.0, False), (-0.7, 1.0, False), (-1.0, 0.0, False)):
            j = 0.0 if fixed else rng.uniform(-0.06, 0.06)
            pts.append(V((x * rx * k * (1.0 + j), y * ry * k * (1.0 + j), z + (x * rx * slant if t > 0.8 else 0.0))) + lean * t)
    paint_all(bm, go.hull(bm, pts), RUNE_ROCK, rng, 0.1, 0.45)
    cell = rx * 0.62  # glyph width; three glyphs down the face
    glyphs = rng.sample(GLYPHS, 3)
    for row, strokes in enumerate(glyphs):
        z0 = h * 0.8 - row * cell * 1.5
        for x0, s0, x1, s1 in strokes:
            a = V(((x0 - 0.5) * cell, 0.0, z0 + (s0 - 0.8) * cell * 0.62))
            b = V(((x1 - 0.5) * cell, 0.0, z0 + (s1 - 0.8) * cell * 0.62))
            d = (b - a).normalized()
            n = V((-d.z, 0.0, d.x)) * 0.02
            a, b = a - d * 0.012, b + d * 0.012
            quad = [bm.verts.new(front(q.x, q.z, 0.012)) for q in (a - n, b - n, b + n, a + n)]
            f = bm.faces.new(quad)
            f.normal_update()
            if f.normal.y > 0.0:
                f.normal_flip()
            gt.paint(bm, f, RUNE * rng.uniform(0.92, 1.04))
            glowing([f])
    for p, r in ((V((rx * 0.5, ry * 0.6, h * 0.5)), 0.13), (V((-rx * 0.75, 0.0, h * 0.3)), 0.11)):  # lichen on the side and back
        out = V((p.x, p.y, 0.0)).normalized()
        q = V((p.x * width(p.z / h), p.y * width(p.z / h), p.z)) + lean * (p.z / h) + out * 0.03
        u, v = frame(out)
        crust = [q + out * 0.03] + [q + (u * math.cos(k * 1.257) + v * math.sin(k * 1.257)) * r * rng.uniform(0.7, 1.2) - out * 0.05 for k in range(5)]
        paint_all(bm, go.hull(bm, crust), LICHEN, rng, 0.1, 0.4, rng.uniform(0.9, 1.06))
    for i in range(4):
        a = rng.uniform(0, math.tau)
        paint_all(bm, lump(bm, rng, gt.polar(a, rng.uniform(0.36, 0.46), 0.03), rng.uniform(0.05, 0.09), 0.7, 8, 0.18), RUNE_ROCK, rng, 0.1, 0.45, 0.95)
    for i in range(3):
        tuft(bm, rng, gt.polar(rng.uniform(0, math.tau), rng.uniform(0.3, 0.42), 0.03), 0.04, 5, 0.18)
    return bm


def leaf_litter(seed):
    """Fallen leaves strewn over a patch of forest floor: flat, a little curled, in autumn colours."""
    rng = random.Random(seed)
    bm = bmesh.new()
    for i in range(rng.choice((28, 32))):
        root = gt.polar(rng.uniform(0, math.tau), 0.85 * math.sqrt(rng.random()), rng.uniform(0.025, 0.05))
        length = rng.uniform(0.11, 0.17)
        direction = gt.polar(rng.uniform(0, math.tau), 1.0, rng.uniform(-0.05, 0.22))
        pal = rng.choice(LITTER)
        for f in blade(bm, root, direction, length, length * 0.62, rng.uniform(-0.015, 0.02)):
            two_sided(bm, f, pal, rng, UP, 0.12)
    return bm


PROPS = (    ("Wildflowers", wildflowers, 2, 501),
    ("BerryBush", berry_bush, 2, 511),
    ("Beehive", beehive, 2, 521),
    ("HaySheaf", hay_sheaf, 2, 531),
    ("MossBoulder", moss_boulder, 2, 541),
    ("HollowLog", hollow_log, 2, 601),
    ("Toadstools", toadstools, 2, 611),
    ("Roots", roots, 2, 621),
    ("Anthill", anthill, 2, 631),
    ("Bramble", bramble, 2, 641),
    ("Cattails", cattails, 2, 701),
    ("Snag", snag, 2, 711),
    ("GlowStump", glow_stump, 2, 721),
    ("Tussock", tussock, 2, 731),
    ("MarshPlant", marsh_plant, 2, 741),
    ("SnowBoulder", snow_boulder, 2, 801),
    ("FrozenBush", frozen_bush, 2, 811),
    ("IceShards", ice_shards, 2, 821),
    ("Snowdrift", snowdrift, 2, 831),
    ("Cairn", cairn, 2, 841),
    ("Heather", heather, 2, 901),
    ("StandingStone", standing_stone, 2, 911),
    ("Thistle", thistle, 2, 921),
    ("DwarfPine", dwarf_pine, 2, 931),
    ("Scree", scree, 2, 941),
    ("Bones", bones, 2, 951),
    ("Agave", agave, 2, 961),
    ("PricklyPear", prickly_pear, 2, 971),
    ("Amphora", amphora, 2, 981),
    ("Hoodoo", hoodoo, 2, 991),
    ("GlowShrooms", glow_shrooms, 2, 1101),
    ("IceCrystal", ice_crystal, 2, 1111),
    ("RuneStone", rune_stone, 2, 1121),
    ("LeafLitter", leaf_litter, 2, 1131),
)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Detail")
    glow = bpy.data.materials.new("Glow")  # faces with material index 1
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
            mesh.materials.append(glow)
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
