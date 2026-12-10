"""Generates the modular low-poly humanoid (experiment, not used by the game yet).

Run headless:
    blender -b -P tools/models/gen_character.py -- [out.glb] [--render sheet.png]

Every part is built from the same body cross-sections ("rings"), so clothing and armour
are the body rings pushed outwards: any module fits any body made by this script.
A ring is a superellipse (boxy when n > 2) with optional per-angle pushes, which give
muscles, jaw, cheekbones, brows and eye sockets. All meshes share one armature.

Objects (one mesh each, toggled per equipped item in a future game integration):
  Body_Head, Body_Hair, Body_Torso, Body_Arms, Body_Hands, Body_Legs, Body_Feet   (body
      regions, hidden under covering items to avoid clipping; helmets hide the hair)
  T1_Shirt, T1_Pants, T1_Boots, T1_Belt, T1_Backpack                  (starter outfit)
  Plate_Helmet, Plate_Cuirass, Plate_Pauldrons, Plate_Gauntlets, Plate_Greaves, Plate_Tabard
Hands are mittens: fingers in one block, the thumb separate.
Front of the character is -Y in Blender (+Z after glTF export). Ring angle 0 = character's
left (+X), 90 = back (+Y), 270 = front (-Y).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "concept-art/models/character_modular.glb"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""

rng = random.Random(7)
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
FRONT = 270.0

# --- skeleton -------------------------------------------------------------------
ARM_DOWN = math.radians(45)  # A-pose: arms this far below horizontal
SHOULDER = Vector((0.245, 0.0, 1.395))
UPPER_ARM, FOREARM, HAND = 0.27, 0.245, 0.17
HIP = Vector((0.108, 0.0, 0.93))
KNEE_Z, ANKLE_Z = 0.52, 0.10


def arm_dir(side):
    return Vector((side * math.cos(ARM_DOWN), 0.0, -math.sin(ARM_DOWN)))


def bones():
    """name -> (head, tail, parent)."""
    b = {
        "hips": (Vector((0, 0, 0.93)), Vector((0, 0, 1.06)), None),
        "spine": (Vector((0, 0, 1.06)), Vector((0, 0, 1.24)), "hips"),
        "chest": (Vector((0, 0, 1.24)), Vector((0, 0, 1.45)), "spine"),
        "neck": (Vector((0, 0, 1.45)), Vector((0, 0, 1.56)), "chest"),
        "head": (Vector((0, 0, 1.56)), Vector((0, 0, 1.83)), "neck"),
    }
    for side, sfx in ((1, "L"), (-1, "R")):
        sh = Vector((side * SHOULDER.x, 0, SHOULDER.z))
        d = arm_dir(side)
        el = sh + d * UPPER_ARM
        wr = el + d * FOREARM
        b["upper_arm." + sfx] = (sh, el, "chest")
        b["forearm." + sfx] = (el, wr, "upper_arm." + sfx)
        b["hand." + sfx] = (wr, wr + d * HAND, "forearm." + sfx)
        hp = Vector((side * HIP.x, 0, HIP.z))
        b["thigh." + sfx] = (hp, Vector((hp.x, 0, KNEE_Z)), "hips")
        b["shin." + sfx] = (Vector((hp.x, 0, KNEE_Z)), Vector((hp.x, 0, ANKLE_Z)), "thigh." + sfx)
        b["foot." + sfx] = (Vector((hp.x, 0, ANKLE_Z)), Vector((hp.x, -0.14, 0.03)), "shin." + sfx)
    return b


BONES = bones()
BONE_NAMES = list(BONES.keys())


# --- rings -----------------------------------------------------------------------
def bump(deg, centre, width, amount):
    """Smooth bump of `amount` around angle `centre` (degrees), zero outside +-width."""
    d = (deg - centre + 180) % 360 - 180
    if abs(d) >= width:
        return 0.0
    return amount * 0.5 * (1 + math.cos(math.pi * d / width))


class Ring:
    """One cross-section: centre, side/up axes, radii, skin weights, front/back scale,
    superellipse exponent n and pushes [(angle, width, amount)] along the radius."""

    def __init__(self, c, s, u, rx, ry, w, front=1.0, back=1.0, n=2.0, push=()):
        self.c, self.s, self.u = Vector(c), Vector(s).normalized(), Vector(u).normalized()
        self.rx, self.ry, self.w = rx, ry, dict(w)
        self.front, self.back, self.n, self.push = front, back, n, list(push)

    def grown(self, d, k=1.0, front=None, back=None, smooth=False, n=None):
        return Ring(self.c, self.s, self.u, self.rx * k + d, self.ry * k + d, self.w,
                    self.front if front is None else front, self.back if back is None else back,
                    self.n if n is None else n, [] if smooth else self.push)

    def point(self, deg, grow=0.0):
        t = math.radians(deg)
        cx, cy = math.cos(t), math.sin(t)
        e = 2.0 / self.n
        x = math.copysign(abs(cx) ** e, cx)
        y = math.copysign(abs(cy) ** e, cy)
        ry = self.ry * (self.front if cy < 0 else self.back)
        p = self.s * (x * self.rx) + self.u * (y * ry)
        extra = sum(bump(deg, a, w, amt) for a, w, amt in self.push) + grow
        if p.length > 1e-6:
            p = p + p.normalized() * extra
        return self.c + p

    def points(self, sides, rot_deg):
        return [self.point(rot_deg + i * 360.0 / sides) for i in range(sides)]


def surf(rings, deg, z, grow=0.0):
    """Point on a vertical stack of rings at angle deg and height z (lerped between rings)."""
    for a, b in zip(rings, rings[1:]):
        if a.c.z <= z <= b.c.z:
            t = (z - a.c.z) / (b.c.z - a.c.z)
            return a.point(deg, grow).lerp(b.point(deg, grow), t)
    r = rings[-1] if z > rings[-1].c.z else rings[0]
    return r.point(deg, grow)


def blend(z, stops):
    """Weights from piecewise-linear stops [(z, bone)] sorted by z."""
    if z <= stops[0][0]:
        return {stops[0][1]: 1.0}
    for (z0, b0), (z1, b1) in zip(stops, stops[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            return {b0: 1 - t, b1: t} if b0 != b1 else {b0: 1.0}
    return {stops[-1][1]: 1.0}


TORSO_W = [(0.98, "hips"), (1.12, "spine"), (1.30, "chest"), (1.48, "chest"), (1.55, "neck")]


def torso_rings():
    """Heroic torso: broad lats and shoulders, pecs, narrow waist, round glutes."""
    pecs = [(FRONT - 26, 26, 0.014), (FRONT + 26, 26, 0.014), (FRONT, 10, -0.004)]
    blades = [(90 - 35, 30, 0.010), (90 + 35, 30, 0.010)]
    glutes = [(90 - 30, 32, 0.012), (90 + 30, 32, 0.012)]
    abs_ = [(FRONT, 30, 0.006)]
    spec = [  # z, rx, ry, front, back, n, pushes
        (0.86, 0.158, 0.102, 1.0, 1.05, 2.2, glutes),
        (0.94, 0.176, 0.110, 1.0, 1.12, 2.3, glutes),
        (1.04, 0.152, 0.098, 1.05, 1.0, 2.4, abs_),
        (1.14, 0.172, 0.108, 1.08, 0.95, 2.5, abs_),
        (1.25, 0.222, 0.124, 1.12, 1.0, 2.6, pecs + blades),
        (1.34, 0.252, 0.128, 1.10, 1.05, 2.7, pecs + blades),
        (1.42, 0.262, 0.112, 1.0, 1.0, 2.8, []),
        (1.48, 0.175, 0.092, 1.0, 1.0, 2.4, []),
        (1.52, 0.085, 0.072, 1.0, 1.0, 2.0, []),
    ]
    return [Ring((0, 0.004 if z > 1.4 else 0.0, z), X, Y, rx, ry, blend(z, TORSO_W), f, b, n, p)
            for z, rx, ry, f, b, n, p in spec]


def limb_frame(d):
    s = Y.copy()
    u = d.cross(s).normalized()
    if u.z < 0:
        u = -u
    return s, u


def sfx_of(side):
    return "L" if side > 0 else "R"


def arm_rings(side):
    """Deltoid cap, bicep, slim elbow, chunky forearm, wrist."""
    d = arm_dir(side)
    s, u = limb_frame(d)
    sh = Vector((side * SHOULDER.x, 0, SHOULDER.z))
    sfx = sfx_of(side)
    up, fo, ha = "upper_arm." + sfx, "forearm." + sfx, "hand." + sfx
    # angle 90 here is +u (top of the arm), 0 is +Y (back of the arm)
    spec = [(-0.05, 0.080, 0.090, {"chest": 0.6, up: 0.4}, [(90, 60, 0.012)]),
            (0.03, 0.092, 0.094, {"chest": 0.2, up: 0.8}, [(90, 70, 0.010)]),
            (0.11, 0.080, 0.078, {up: 1}, [(180, 50, 0.008)]),
            (0.19, 0.074, 0.072, {up: 1}, []),
            (0.255, 0.058, 0.060, {up: 0.6, fo: 0.4}, []),
            (0.30, 0.068, 0.066, {up: 0.3, fo: 0.7}, []),
            (0.36, 0.074, 0.064, {fo: 1}, [(90, 60, 0.006)]),
            (0.45, 0.060, 0.050, {fo: 1}, []),
            (0.535, 0.048, 0.040, {fo: 0.5, ha: 0.5}, [])]
    return [Ring(sh + d * t, s, u, rx, ry, w, n=2.3, push=p) for t, rx, ry, w, p in spec]


def hand_rings(side, k=1.4):
    """Mitten: the four fingers are one block."""
    d = arm_dir(side)
    s, u = limb_frame(d)
    wr = Vector((side * SHOULDER.x, 0, SHOULDER.z)) + d * (UPPER_ARM + FOREARM)
    h = {"hand." + sfx_of(side): 1.0}
    spec = [(-0.01, 0.034, 0.026), (0.03, 0.052, 0.031), (0.07, 0.058, 0.031), (0.105, 0.055, 0.028),
            (0.13, 0.046, 0.023), (0.145, 0.030, 0.016)]
    return [Ring(wr + d * t, s, u, rx * k, ry * k, h, n=2.6) for t, rx, ry in spec]


def thumb_path(side, k=1.4):
    d = arm_dir(side)
    s, u = limb_frame(d)
    wr = Vector((side * SHOULDER.x, 0, SHOULDER.z)) + d * (UPPER_ARM + FOREARM)
    start = wr + d * 0.025 - s * 0.03 * k
    direction = (d * 0.5 - s * 0.65 - u * 0.2).normalized()
    return [start, start + direction * 0.04 * k, start + direction * 0.068 * k + d * 0.012 * k]


def leg_rings(side):
    sfx = sfx_of(side)
    x = side * HIP.x
    th, sh = "thigh." + sfx, "shin." + sfx
    quad = [(FRONT + side * 20, 40, 0.010)]
    calf = [(90, 50, 0.012)]
    spec = [(0.95, 0.105, 0.108, 0.0, {"hips": 0.6, th: 0.4}, []),
            (0.86, 0.108, 0.106, 0.004, {th: 1}, quad),
            (0.72, 0.090, 0.090, 0.004, {th: 1}, quad),
            (0.585, 0.070, 0.070, 0.0, {th: 0.75, sh: 0.25}, []),
            (0.51, 0.066, 0.068, -0.004, {th: 0.25, sh: 0.75}, []),
            (0.40, 0.072, 0.072, 0.006, {sh: 1}, calf),
            (0.25, 0.054, 0.056, 0.0, {sh: 1}, []),
            (0.12, 0.046, 0.048, 0.0, {sh: 0.6, "foot." + sfx: 0.4}, [])]
    return [Ring((x, yo, z), X, Y, rx, ry, w, n=2.2, push=p) for z, rx, ry, yo, w, p in spec]


def foot_rings(side):
    x = side * HIP.x
    f = {"foot." + sfx_of(side): 1.0}
    spec = [(0.06, 0.054, 0.044, 0.046), (0.02, 0.060, 0.058, 0.06), (-0.07, 0.064, 0.048, 0.045),
            (-0.15, 0.060, 0.034, 0.033), (-0.195, 0.046, 0.024, 0.026)]
    return [Ring((x, y, z), X, Z, rx, rz, f, n=2.6) for y, rx, rz, z in spec]


HEAD_W = {"head": 1.0}


def head_rings():
    """Square jaw, cheekbones, brow ridge and eye sockets via pushes (12 sides)."""
    F = FRONT
    spec = [  # z, rx, ry, y-offset, front, n, pushes
        (1.545, 0.040, 0.040, -0.030, 1.0, 2.6, []),
        (1.565, 0.068, 0.060, -0.018, 1.15, 3.2, [(F, 25, 0.006)]),                       # chin
        (1.600, 0.083, 0.080, -0.006, 1.05, 3.0, [(F - 50, 25, 0.008), (F + 50, 25, 0.008)]),  # jaw
        (1.640, 0.088, 0.092, -0.002, 1.0, 2.6, [(F - 48, 22, 0.010), (F + 48, 22, 0.010)]),   # cheek
        (1.685, 0.092, 0.098, 0.0, 0.97, 2.4, [(F - 28, 14, -0.009), (F + 28, 14, -0.009)]),   # eyes
        (1.712, 0.094, 0.100, 0.002, 1.0, 2.4, [(F - 25, 22, 0.009), (F + 25, 22, 0.009)]),    # brow
        (1.760, 0.090, 0.098, 0.006, 0.98, 2.3, []),
        (1.805, 0.072, 0.082, 0.008, 1.0, 2.2, []),
        (1.835, 0.036, 0.044, 0.008, 1.0, 2.0, []),
    ]
    return [Ring((0, yo, z), X, Y, rx, ry, HEAD_W, f, 1.0, n, p) for z, rx, ry, yo, f, n, p in spec]


def neck_rings():
    return [Ring((0, 0.008, z), X, Y, rx, ry, w, n=2.2) for z, rx, ry, w in
            ((1.44, 0.075, 0.064, {"chest": 1}), (1.51, 0.066, 0.060, {"neck": 1}),
             (1.585, 0.060, 0.056, {"head": 0.5, "neck": 0.5}))]


# --- mesh building ---------------------------------------------------------------
LIGHT = Vector((-0.35, -0.55, 0.75)).normalized()


class Part:
    """Collects geometry for one output object."""

    def __init__(self, name, base):
        self.name, self.base = name, Vector(base)
        self.bm = bmesh.new()
        self.dl = self.bm.verts.layers.deform.verify()
        self.col = self.bm.loops.layers.float_color.new("Col")

    def vert(self, p, w):
        v = self.bm.verts.new(p)
        for bone, wt in w.items():
            v[self.dl][BONE_NAMES.index(bone)] = wt
        return v

    def face(self, verts, outward_from, color=None):
        f = self.bm.faces.new(verts)
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - outward_from) < 0:
            f.normal_flip()
        self.paint(f, color if color is not None else self.base)
        return f

    def paint(self, f, base):
        """Hand-painted look: soft key light, darker undersides, slight per-face jitter."""
        f.normal_update()
        k = 0.80 + 0.30 * max(0.0, f.normal.dot(LIGHT)) + rng.uniform(-0.025, 0.025)
        if f.normal.z < -0.4:
            k *= 0.82
        c = base * k
        for lp in f.loops:
            lp[self.col] = (min(c.x, 1), min(c.y, 1), min(c.z, 1), 1.0)

    def loft(self, rings, sides=8, rot=None, cap_start=True, cap_end=True, color=None, colors=None):
        rot = 180.0 / sides if rot is None else rot
        rows = [[self.vert(p, r.w) for p in r.points(sides, rot)] for r in rings]
        for i in range(len(rows) - 1):
            mid = (rings[i].c + rings[i + 1].c) / 2
            col = colors[i] if colors else color
            for k in range(sides):
                a, b = rows[i][k], rows[i][(k + 1) % sides]
                c, d = rows[i + 1][(k + 1) % sides], rows[i + 1][k]
                self.face([a, b, c, d], mid, col)
        if cap_start:
            self.face(rows[0], rings[1].c, colors[0] if colors else color)
        if cap_end:
            self.face(rows[-1], rings[-2].c, colors[-1] if colors else color)
        return rows

    def tube(self, path, rx, ry, w, sides=6, hint=Z, color=None, caps=True, n=2.0):
        """Loft along a polyline (straps, thumbs, hair locks); rx/ry/w: value or one per point."""
        rings = []
        for i, p in enumerate(path):
            a = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            s = a.cross(hint)
            if s.length < 1e-4:
                s = a.cross(X)
            s.normalize()
            u = s.cross(a).normalized()
            pick = lambda v: v[i] if isinstance(v, list) else v
            rings.append(Ring(p, s, u, pick(rx), pick(ry), pick(w), n=n))
        return self.loft(rings, sides, cap_start=caps, cap_end=caps, color=color)

    def box(self, center, size, w, color=None, rot=None):
        m = rot or Matrix.Identity(3)
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        corners = [Vector(center) + m @ Vector((sx * hx, sy * hy, sz * hz))
                   for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        vs = [self.vert(p, w) for p in corners]
        c = Vector(center)
        for idx in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
            self.face([vs[i] for i in idx], c, color)

    def finish(self, arm_obj):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for p in mesh.polygons:
            p.use_smooth = False
        mesh.color_attributes.active_color = mesh.color_attributes["Col"]
        mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
        mesh.materials.append(MATERIAL)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for b in BONE_NAMES:
            obj.vertex_groups.new(name=b)
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        return obj


def C(hexstr):
    h = hexstr.lstrip("#")
    return Vector(tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))


SKIN, SKIN_DARK, SKIN_LIGHT = C("e3ab84"), C("c48a66"), C("f0c4a0")
LIPS = C("b8735c")
HAIR, HAIR_LIGHT = C("5a3a22"), C("74502f")
EYE, EYE_WHITE = C("2a1c14"), C("e8e2d8")
UNDER = C("a99c88")
LINEN, LINEN_DARK = C("e8dcc2"), C("c9bc9f")
PANTS, PANTS_DARK = C("715b3f"), C("5a4831")
LEATHER, LEATHER_DARK = C("7d5130"), C("4f3220")
CANVAS, CANVAS_DARK = C("ad9d6c"), C("8d7f55")
BRASS = C("cfa54c")
STEEL, STEEL_DARK, STEEL_EDGE = C("aab1bb"), C("6f7680"), C("d8dde4")
RED, RED_DARK = C("9e2a24"), C("6c1b17")


# --- body regions -------------------------------------------------------------------
def build_head(arm):
    head = Part("Body_Head", SKIN)
    hr = head_rings()
    head.loft(hr, sides=12, colors=[SKIN_DARK, SKIN] + [SKIN] * 7)
    head.loft(neck_rings(), sides=10, cap_start=False, cap_end=False, color=SKIN)
    hw = HEAD_W
    F = FRONT
    # nose: bridge -> tip -> base, a narrow wedge
    nb = surf(hr, F, 1.700, -0.004)
    nt = surf(hr, F, 1.645, 0.026)
    nn = surf(hr, F, 1.630, 0.006)
    head.tube([nb, nb.lerp(nt, 0.55), nt, nn], [0.007, 0.010, 0.015, 0.012], [0.006, 0.009, 0.012, 0.008],
              hw, sides=4, hint=X, color=SKIN, caps=True)
    # eyes in the sockets: white + dark iris, eyebrows on the brow ridge
    for sx in (-1, 1):
        a = F + sx * 28
        eye = surf(hr, a, 1.685, 0.002)
        rz = Matrix.Rotation(sx * 0.45, 3, "Z")
        head.box(eye, (0.026, 0.005, 0.012), hw, EYE_WHITE, rot=rz)
        head.box(eye + rz @ Vector((-sx * 0.002, -0.0025, 0)), (0.013, 0.005, 0.013), hw, EYE, rot=rz)
        head.box(eye + rz @ Vector((0, -0.002, 0.007)), (0.03, 0.006, 0.004), hw, SKIN_DARK, rot=rz)  # lid
        b0, b1 = surf(hr, F + sx * 12, 1.712, 0.010), surf(hr, F + sx * 42, 1.716, 0.006)
        head.tube([b0, b1 + Vector((0, 0, 0.004))], [0.006, 0.004], [0.004, 0.003], hw, sides=4, hint=Y,
                  color=HAIR)
        # ears
        e = surf(hr, 0 if sx > 0 else 180, 1.675, 0.002)
        head.tube([e + Vector((0, -0.006, 0.028)), e + Vector((sx * 0.012, 0.004, 0.0)),
                   e + Vector((sx * 0.004, 0.0, -0.025))], [0.010, 0.016, 0.008], [0.004, 0.005, 0.004],
                  hw, sides=4, hint=X, color=SKIN_DARK)
    # mouth: lips line, slight smirk
    m0, m1 = surf(hr, F - 14, 1.608, 0.002), surf(hr, F + 14, 1.610, 0.002)
    head.tube([m0, surf(hr, F, 1.607, 0.004), m1], 0.0035, 0.002, hw, sides=4, hint=Y, color=LIPS)
    head.finish(arm)
    # hair: own object so helmets can hide it; cap + chunky locks swept to the side
    head = Part("Body_Hair", HAIR)
    cap = [r.grown(0.012, smooth=True) for r in hr[5:]]
    cap[0] = hr[5].grown(0.010, smooth=True, front=0.55)
    cap[-1].c = cap[-1].c + Z * 0.016  # lift the crown above the scalp (no z-fighting)
    cap[-2].c = cap[-2].c + Z * 0.008
    head.loft([hr[3].grown(0.008, smooth=True, front=0.15), hr[4].grown(0.010, smooth=True, front=0.3)] + cap,
              sides=12, cap_start=False, colors=[HAIR] * 2 + [HAIR, HAIR_LIGHT, HAIR, HAIR])
    locks = [  # (start angle, start z, end angle, end z, width)
        (F - 5, 1.80, F + 40, 1.735, 0.030), (F + 20, 1.81, F + 60, 1.745, 0.028),
        (F - 25, 1.80, F - 55, 1.75, 0.028), (F + 50, 1.80, F + 85, 1.74, 0.026),
        (F - 60, 1.79, F - 95, 1.72, 0.026), (130, 1.80, 110, 1.66, 0.03), (50, 1.80, 70, 1.66, 0.03),
        (90, 1.82, 90, 1.64, 0.032), (FRONT, 1.83, 90, 1.83, 0.035), (FRONT + 40, 1.83, 60, 1.81, 0.03),
        (FRONT - 40, 1.83, 120, 1.81, 0.03)]
    for a0, z0, a1, z1, wd in locks:
        p0 = surf(hr, a0, z0, 0.018)
        p1 = surf(hr, a1, z1, 0.013)
        mid = surf(hr, (a0 + a1) / 2, (z0 + z1) / 2 + 0.01, 0.024)
        head.tube([p0, mid, p1], [wd, wd * 0.85, 0.004], [0.010, 0.009, 0.003], hw, sides=4,
                  hint=(mid - Vector((0, 0, 1.70))).normalized(), color=HAIR_LIGHT if a0 < F else HAIR)
    head.finish(arm)


def build_body(arm):
    build_head(arm)
    torso = Part("Body_Torso", SKIN)
    torso.loft(torso_rings(), sides=12, cap_end=False, colors=[UNDER, UNDER] + [SKIN] * 7)
    torso.finish(arm)

    arms, hands, legs, feet = (Part("Body_Arms", SKIN), Part("Body_Hands", SKIN),
                               Part("Body_Legs", SKIN), Part("Body_Feet", SKIN))
    for side in (1, -1):
        arms.loft(arm_rings(side), sides=8)
        hands.loft(hand_rings(side), sides=8, colors=[SKIN, SKIN, SKIN, SKIN_DARK, SKIN])
        hands.tube(thumb_path(side), [0.024, 0.022, 0.015], [0.020, 0.019, 0.013],
                   {"hand." + sfx_of(side): 1.0}, sides=6)
        legs.loft(leg_rings(side), sides=8, colors=[UNDER, UNDER] + [SKIN] * 6)
        feet.loft(foot_rings(side), sides=8)
    legs.loft([Ring((0, 0, z), X, Y, rx, ry, {"hips": 1.0}, n=2.2) for z, rx, ry in
               ((0.95, 0.155, 0.10), (0.87, 0.125, 0.09), (0.82, 0.05, 0.06))], sides=10, color=UNDER)
    for p in (arms, hands, legs, feet):
        p.finish(arm)


# --- starter outfit (T1) -------------------------------------------------------------
def build_t1(arm):
    tr = torso_rings()
    shirt = Part("T1_Shirt", LINEN)
    hem = [Ring((0, 0, 0.79), X, Y, 0.205, 0.138, {"hips": 1.0}, 1.0, 1.05, 2.3),
           Ring((0, 0, 0.86), X, Y, 0.190, 0.128, {"hips": 1.0}, 1.0, 1.1, 2.3)]
    body = hem + [r.grown(0.014, smooth=r.c.z < 1.2) for r in tr[1:8]]
    shirt.loft(body, sides=12, cap_start=False, cap_end=True, colors=[LINEN_DARK] + [LINEN] * 8)
    for sx in (-1, 1):  # V-neck with lacing
        p0, p1 = surf(tr, FRONT + sx * 10, 1.475, 0.018), surf(tr, FRONT, 1.40, 0.020)
        shirt.tube([p0, p1], 0.006, 0.003, {"chest": 1.0}, sides=4, hint=Y, color=LEATHER_DARK)
    for i, z in enumerate((1.455, 1.43)):
        shirt.tube([surf(tr, FRONT - 5, z, 0.02), surf(tr, FRONT + 5, z - 0.01, 0.02)], 0.003, 0.002,
                   {"chest": 1.0}, sides=4, hint=Y, color=LEATHER_DARK)
    for side in (1, -1):  # sleeves rolled up below the elbow
        ar = arm_rings(side)
        sleeve = [r.grown(0.014, smooth=True) for r in ar[:6]]
        roll = ar[6].grown(0.026, smooth=True)
        roll2 = Ring(roll.c + arm_dir(side) * 0.03, roll.s, roll.u, roll.rx, roll.ry, roll.w, n=2.3)
        shirt.loft(sleeve + [roll, roll2], sides=8, cap_start=False, cap_end=False,
                   colors=[LINEN] * 6 + [LINEN_DARK] * 2)
    shirt.finish(arm)

    pants = Part("T1_Pants", PANTS)
    pants.loft([Ring((0, 0, 1.0), X, Y, 0.165, 0.106, {"hips": 1}, 1.0, 1.1, 2.3),
                Ring((0, 0, 0.92), X, Y, 0.182, 0.118, {"hips": 1}, 1.0, 1.15, 2.3),
                Ring((0, 0, 0.84), X, Y, 0.135, 0.098, {"hips": 1}),
                Ring((0, 0, 0.80), X, Y, 0.05, 0.06, {"hips": 1})], sides=12, cap_start=False)
    for side in (1, -1):
        lr = leg_rings(side)
        rings = [r.grown(0.016, smooth=True) for r in lr[:7]]
        rings[4] = lr[4].grown(0.022, smooth=True)
        pants.loft(rings, sides=8, cap_start=False, cap_end=False,
                   colors=[PANTS] * 3 + [PANTS_DARK, PANTS] + [PANTS] * 2)
    pants.finish(arm)

    boots = Part("T1_Boots", LEATHER)
    for side in (1, -1):
        lr = leg_rings(side)
        sfx = sfx_of(side)
        x = side * HIP.x
        sw = {"shin." + sfx: 1}
        top = Ring((x, 0.006, 0.43), X, Y, 0.094, 0.096, sw, n=2.3)
        fold = Ring((x, 0.006, 0.40), X, Y, 0.090, 0.092, sw, n=2.3)
        under = Ring((x, 0.006, 0.36), X, Y, 0.078, 0.080, sw, n=2.3)
        boots.loft([top, fold, under], sides=8, cap_start=False, cap_end=False, color=LEATHER_DARK)
        boots.loft([under, lr[6].grown(0.018, smooth=True), lr[7].grown(0.020)], sides=8, cap_start=False,
                   cap_end=False)
        fr = foot_rings(side)
        boots.loft([fr[0].grown(0.016)] + [r.grown(0.018) for r in fr[1:]], sides=8,
                   colors=[LEATHER] * 3 + [LEATHER_DARK])
        boots.box((x, -0.06, 0.009), (0.135, 0.27, 0.02), {"foot." + sfx: 1}, LEATHER_DARK)
    boots.finish(arm)

    belt = Part("T1_Belt", LEATHER_DARK)
    belt.loft([Ring((0, 0, 0.97), X, Y, 0.190, 0.124, {"hips": 1}, 1.0, 1.12, 2.3),
               Ring((0, 0, 0.925), X, Y, 0.196, 0.130, {"hips": 1}, 1.0, 1.12, 2.3)], sides=12,
              cap_start=False, cap_end=False)
    belt.box((0, -0.140, 0.948), (0.058, 0.016, 0.052), {"hips": 1}, BRASS)
    belt.box((0, -0.147, 0.948), (0.034, 0.006, 0.028), {"hips": 1}, LEATHER_DARK)
    for px in (0.17, -0.12):  # pouches
        belt.box((px, -0.085, 0.895), (0.075, 0.055, 0.085), {"hips": 1}, LEATHER)
        belt.box((px, -0.088, 0.925), (0.08, 0.06, 0.032), {"hips": 1}, LEATHER_DARK)
    # bandolier: left shoulder -> across the chest -> right hip -> back
    g = 0.03
    path = [surf(tr, 60, 1.39, g), Vector((0.165, 0.0, 1.50)), surf(tr, FRONT + 55, 1.40, g),
            surf(tr, FRONT + 18, 1.28, g), surf(tr, FRONT - 22, 1.15, g), surf(tr, FRONT - 55, 1.03, g),
            surf(tr, 180, 0.98, g), surf(tr, 125, 1.06, g), surf(tr, 95, 1.20, g), surf(tr, 70, 1.33, g)]
    path.append(path[0])
    belt.tube(path, 0.024, 0.006, [blend(p.z, TORSO_W) for p in path], sides=4, hint=Y, color=LEATHER,
              caps=False)
    belt.finish(arm)

    pack = Part("T1_Backpack", CANVAS)
    cw = {"chest": 1.0}
    pack.loft([Ring((0, 0.205, z), X, Y, rx, ry, cw, n=3.0) for z, rx, ry in
               ((1.06, 0.10, 0.055), (1.09, 0.13, 0.075), (1.30, 0.135, 0.082), (1.36, 0.115, 0.068))],
              sides=8, colors=[CANVAS_DARK, CANVAS, CANVAS])
    pack.box((0, 0.285, 1.16), (0.15, 0.035, 0.10), cw, CANVAS_DARK)  # pocket
    pack.box((0, 0.288, 1.195), (0.155, 0.04, 0.035), cw, CANVAS)  # pocket flap
    pack.box((0, 0.255, 1.335), (0.24, 0.13, 0.05), cw, CANVAS_DARK, rot=Matrix.Rotation(-0.3, 3, "X"))
    pack.box((0, 0.302, 1.27), (0.026, 0.012, 0.10), cw, LEATHER_DARK)
    pack.box((0, 0.307, 1.235), (0.03, 0.008, 0.02), cw, BRASS)
    for side in (1, -1):
        g = 0.032
        a = lambda deg: deg if side > 0 else 180 - deg
        path = [Vector((side * 0.09, 0.19, 1.35)), surf(tr, a(70), 1.43, g), Vector((side * 0.15, 0.0, 1.515)),
                surf(tr, a(FRONT + 62), 1.40, g), surf(tr, a(FRONT + 72), 1.27, g),
                surf(tr, a(355), 1.17, g), Vector((side * 0.13, 0.16, 1.09))]
        pack.tube(path, 0.021, 0.006, [blend(p.z, TORSO_W) for p in path], sides=4, hint=Y, color=LEATHER)
    pack.finish(arm)


# --- plate armour ----------------------------------------------------------------------
def build_plate(arm):
    hr = head_rings()
    helm = Part("Plate_Helmet", STEEL)
    dome = [hr[5].grown(0.032, smooth=True), hr[6].grown(0.034, smooth=True),
            hr[7].grown(0.034, smooth=True), hr[8].grown(0.034, smooth=True)]
    dome[-1].c = dome[-1].c + Z * 0.022
    dome[-2].c = dome[-2].c + Z * 0.01
    rim = hr[5].grown(0.044, smooth=True, front=1.06)
    rim.c = rim.c - Z * 0.012
    helm.loft([rim] + dome, sides=12, colors=[STEEL_EDGE, STEEL, STEEL, STEEL])
    helm.loft([hr[5].grown(0.036, smooth=True, front=0.5), hr[4].grown(0.038, smooth=True, front=0.42),
               hr[3].grown(0.04, smooth=True, front=0.36),
               hr[2].grown(0.046, smooth=True, front=0.25),
               Ring(hr[1].c - Z * 0.02 + Y * 0.03, X, Y, 0.13, 0.12, HEAD_W, 0.1, n=2.4)],
              sides=12, cap_start=False, cap_end=False, color=STEEL_DARK)  # cheeks + neck guard
    helm.tube([surf(hr, FRONT, 1.705, 0.045), surf(hr, FRONT, 1.665, 0.034)], 0.011, 0.009, HEAD_W, sides=4,
              hint=X, color=STEEL_EDGE)  # nasal
    helm.tube([surf(hr, FRONT, 1.80, 0.046), Vector((0, 0.0, 1.872)),
               surf(hr, 90, 1.80, 0.046), surf(hr, 90, 1.73, 0.05)], 0.011, 0.011, HEAD_W, sides=4, hint=X,
              color=STEEL_DARK)  # ridge
    helm.finish(arm)

    tr = torso_rings()
    cuir = Part("Plate_Cuirass", STEEL)
    rings = [Ring((0, 0, 0.985), X, Y, 0.20, 0.135, {"hips": 1}, n=2.4), tr[2].grown(0.045, smooth=True),
             tr[3].grown(0.045, smooth=True, front=1.2),
             tr[4].grown(0.044, smooth=True, front=1.28), tr[5].grown(0.042, smooth=True, front=1.22),
             tr[6].grown(0.045, smooth=True), tr[7].grown(0.05, smooth=True)]
    cuir.loft(rings, sides=12, cap_start=False, colors=[STEEL_DARK, STEEL_DARK] + [STEEL] * 5)
    cuir.loft([Ring((0, 0.01, 1.48), X, Y, 0.12, 0.10, {"chest": 1}, n=2.2),
               Ring((0, 0.01, 1.535), X, Y, 0.092, 0.084, {"neck": 1}, n=2.2)], sides=12, cap_start=False,
              cap_end=False, color=STEEL_DARK)  # gorget
    for i, z in enumerate((1.00, 0.945, 0.89)):  # faulds
        top = Ring((0, 0, z), X, Y, 0.205 + 0.012 * i, 0.14 + 0.01 * i, {"hips": 1}, n=2.4)
        bot = Ring((0, 0, z - 0.07), X, Y, 0.222 + 0.014 * i, 0.156 + 0.01 * i, {"hips": 1}, n=2.4)
        cuir.loft([top, bot], sides=12, cap_start=False, cap_end=False,
                  color=STEEL if i % 2 == 0 else STEEL_DARK)
    cuir.box((0, -0.168, 1.045), (0.055, 0.016, 0.045), {"hips": 1}, BRASS)
    cuir.finish(arm)

    tabard = Part("Plate_Tabard", RED)
    for sy in (-1, 1):
        top = Vector((0, sy * 0.17, 0.85))
        tabard.tube([top, top + Vector((0, sy * 0.025, -0.16)), top + Vector((0, sy * 0.04, -0.32))],
                    [0.11, 0.115, 0.12], 0.006, {"hips": 1}, sides=4, hint=Y, color=RED)
    tabard.loft([Ring((0, 0, 1.13), X, Y, 0.205, 0.15, {"spine": 1}, 1.3, n=2.4),
                 Ring((0, 0, 1.065), X, Y, 0.21, 0.152, {"hips": 0.5, "spine": 0.5}, 1.25, n=2.4)],
                sides=12, cap_start=False, cap_end=False, color=RED_DARK)
    tabard.finish(arm)

    pauld = Part("Plate_Pauldrons", STEEL)
    for side in (1, -1):
        sfx = sfx_of(side)
        d = arm_dir(side)
        axis = (d * 0.5 + Z * 0.85).normalized()
        s = Y
        u = axis.cross(s).normalized()
        base = Vector((side * (SHOULDER.x + 0.02), 0, SHOULDER.z + 0.03))
        w = {"upper_arm." + sfx: 0.7, "chest": 0.3}
        for j, (scale, col) in enumerate(((1.0, STEEL), (0.86, STEEL_DARK), (0.74, STEEL))):
            o = base + (d - Z * 0.25).normalized() * (j * 0.06) - axis * (j * 0.035)
            rings = [Ring(o + axis * h, s, u, r * scale, r * 0.95 * scale, w, n=2.2) for h, r in
                     ((-0.055, 0.140), (-0.04, 0.142), (0.01, 0.134), (0.055, 0.105), (0.082, 0.055), (0.092, 0.01))]
            pauld.loft(rings, sides=12, cap_start=False,
                       colors=[STEEL_EDGE, col, col, col, col])
    pauld.finish(arm)

    gaunt = Part("Plate_Gauntlets", STEEL)
    for side in (1, -1):
        sfx = sfx_of(side)
        d = arm_dir(side)
        ar = arm_rings(side)
        cuff = ar[6].grown(0.036, smooth=True)
        mid = ar[7].grown(0.026, smooth=True)
        gaunt.loft([cuff, mid, ar[8].grown(0.022, smooth=True)], sides=8, cap_start=False, cap_end=False,
                   colors=[STEEL_EDGE, STEEL_DARK])
        gaunt.loft([r.grown(0.012) for r in hand_rings(side)], sides=8,
                   colors=[STEEL, STEEL, STEEL_DARK, STEEL, STEEL])
        gaunt.tube(thumb_path(side), [0.032, 0.029, 0.021], [0.028, 0.025, 0.018], {"hand." + sfx: 1.0},
                   sides=6, color=STEEL)
    gaunt.finish(arm)

    greaves = Part("Plate_Greaves", STEEL)
    for side in (1, -1):
        sfx = sfx_of(side)
        lr = leg_rings(side)
        x = side * HIP.x
        greaves.loft([lr[1].grown(0.022, smooth=True), lr[2].grown(0.022, smooth=True),
                      lr[3].grown(0.022, smooth=True)], sides=8, cap_start=False, cap_end=False, color=STEEL_DARK)
        greaves.loft([r.grown(0.026, smooth=True) for r in lr[4:8]], sides=8, cap_start=False, cap_end=False)
        kc = Vector((x, -0.06, 0.54))
        greaves.loft([Ring(kc + Y * h, X, Z, r, r * 0.9, {"thigh." + sfx: 0.5, "shin." + sfx: 0.5})
                      for h, r in ((0.03, 0.062), (-0.01, 0.058), (-0.035, 0.03))], sides=8, cap_start=False,
                     colors=[STEEL_EDGE, STEEL])
        greaves.loft([r.grown(0.022) for r in foot_rings(side)], sides=8,
                     colors=[STEEL_DARK, STEEL, STEEL, STEEL])
        greaves.box((x, -0.06, 0.009), (0.14, 0.28, 0.02), {"foot." + sfx: 1}, STEEL_DARK)
    greaves.finish(arm)


# --- assembly ------------------------------------------------------------------------
def make_armature():
    data = bpy.data.armatures.new("Rig")
    obj = bpy.data.objects.new("Rig", data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail, parent) in BONES.items():
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = head, tail
        if parent:
            eb.parent = data.edit_bones[parent]
            eb.use_connect = (data.edit_bones[parent].tail - head).length < 1e-4
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def make_material():
    m = bpy.data.materials.new("Character")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.8
    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    gamma = m.node_tree.nodes.new("ShaderNodeGamma")  # colours are stored as sRGB values
    gamma.inputs["Gamma"].default_value = 2.2
    m.node_tree.links.new(attr.outputs["Color"], gamma.inputs["Color"])
    m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
    return m


MATERIAL = None


def main():
    global MATERIAL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATERIAL = make_material()
    arm = make_armature()
    build_body(arm)
    build_t1(arm)
    build_plate(arm)
    total = {}
    for o in bpy.data.objects:
        if o.type == "MESH":
            total[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    body = sum(v for k, v in total.items() if k.startswith("Body"))
    print("tris:", total)
    print("body %d, body+T1 %d, body+plate %d" % (
        body, body + sum(v for k, v in total.items() if k.startswith("T1")),
        body + sum(v for k, v in total.items() if k.startswith("Plate"))))
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_colors=True,
                              export_texcoords=False, export_skins=True, export_apply=False)
    print("wrote", OUT)
    if RENDER:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import render_character
        render_character.render(arm, RENDER)


if __name__ == "__main__":
    main()
