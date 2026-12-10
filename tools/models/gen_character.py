"""Generates the modular low-poly humanoid (experiment, not used by the game yet).

Run headless:
    blender -b -P tools/models/gen_character.py -- [out.glb] [--render sheet.png]

Every part is built from the same body cross-sections ("rings"), so clothing and armour
are the body rings pushed outwards: any module fits any body made by this script.
All meshes are skinned to one armature (rigid-ish weights, blended at joints).

Objects (one mesh each, toggled per equipped item in a future game integration):
  Body_Head, Body_Torso, Body_Arms, Body_Hands, Body_Legs, Body_Feet   (body regions,
      hidden under covering items to avoid clipping)
  T1_Shirt, T1_Pants, T1_Boots, T1_Belt, T1_Backpack                  (starter outfit)
  Plate_Helmet, Plate_Cuirass, Plate_Pauldrons, Plate_Gauntlets, Plate_Greaves, Plate_Tabard
Hands are mittens: fingers in one block, the thumb separate.
Front of the character is -Y in Blender (+Z after glTF export).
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

# --- skeleton -------------------------------------------------------------------
ARM_DOWN = math.radians(42)  # A-pose: arms this far below horizontal
SHOULDER = Vector((0.235, 0.0, 1.40))
UPPER_ARM, FOREARM, HAND = 0.27, 0.245, 0.17
HIP = Vector((0.105, 0.0, 0.93))
KNEE_Z, ANKLE_Z = 0.52, 0.10


def arm_dir(side):
    return Vector((side * math.cos(ARM_DOWN), 0.0, -math.sin(ARM_DOWN)))


def bones():
    """name -> (head, tail, parent)."""
    b = {
        "hips": (Vector((0, 0, 0.93)), Vector((0, 0, 1.06)), None),
        "spine": (Vector((0, 0, 1.06)), Vector((0, 0, 1.24)), "hips"),
        "chest": (Vector((0, 0, 1.24)), Vector((0, 0, 1.44)), "spine"),
        "neck": (Vector((0, 0, 1.44)), Vector((0, 0, 1.55)), "chest"),
        "head": (Vector((0, 0, 1.55)), Vector((0, 0, 1.82)), "neck"),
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
        b["foot." + sfx] = (Vector((hp.x, 0, ANKLE_Z)), Vector((hp.x, -0.13, 0.03)), "shin." + sfx)
    return b


BONES = bones()
BONE_NAMES = list(BONES.keys())


# --- rings -----------------------------------------------------------------------
class Ring:
    """One cross-section: centre, side/up axes, radii, skin weights, front/back bulge."""

    def __init__(self, c, s, u, rx, ry, w, front=1.0, back=1.0):
        self.c, self.s, self.u = Vector(c), Vector(s).normalized(), Vector(u).normalized()
        self.rx, self.ry, self.w = rx, ry, dict(w)
        self.front, self.back = front, back

    def grown(self, d, k=1.0, front=None, back=None):
        return Ring(self.c, self.s, self.u, self.rx * k + d, self.ry * k + d, self.w,
                    self.front if front is None else front, self.back if back is None else back)

    def points(self, sides, rot):
        pts = []
        for i in range(sides):
            t = rot + i * math.tau / sides
            x, y = math.cos(t), math.sin(t)
            ry = self.ry * (self.front if y < 0 else self.back)
            pts.append(self.c + self.s * (x * self.rx) + self.u * (y * ry))
        return pts


def blend(z, stops):
    """Weights from piecewise-linear stops [(z, bone)] sorted by z."""
    if z <= stops[0][0]:
        return {stops[0][1]: 1.0}
    for (z0, b0), (z1, b1) in zip(stops, stops[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            return {b0: 1 - t, b1: t} if b0 != b1 else {b0: 1.0}
    return {stops[-1][1]: 1.0}


TORSO_W = [(0.98, "hips"), (1.12, "spine"), (1.30, "chest"), (1.47, "chest"), (1.53, "neck")]
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def torso_rings():
    # z, rx, ry, front, back, y-offset
    spec = [(0.86, 0.160, 0.105, 1.0, 1.05, 0.0), (0.94, 0.178, 0.112, 1.0, 1.15, 0.0),
            (1.02, 0.168, 0.108, 1.0, 1.05, 0.0), (1.12, 0.165, 0.105, 1.05, 0.95, 0.0),
            (1.24, 0.195, 0.118, 1.15, 0.95, 0.0), (1.34, 0.225, 0.125, 1.15, 1.0, 0.0),
            (1.42, 0.235, 0.112, 1.0, 1.0, 0.005), (1.48, 0.150, 0.090, 1.0, 1.0, 0.01)]
    return [Ring((0, yo, z), X, Y, rx, ry, blend(z, TORSO_W), f, b) for z, rx, ry, f, b, yo in spec]


def torso_surface(x, z, side, grow):
    """Point on the torso (grown by `grow`) at height z and offset x; side -1 front, +1 back."""
    tr = torso_rings()
    for a, b in zip(tr, tr[1:]):
        if a.c.z <= z <= b.c.z:
            t = (z - a.c.z) / (b.c.z - a.c.z)
            break
    else:
        a = b = tr[-1] if z > tr[-1].c.z else tr[0]
        t = 0.0
    rx = a.rx + (b.rx - a.rx) * t + grow
    bulge = (a.front + (b.front - a.front) * t) if side < 0 else (a.back + (b.back - a.back) * t)
    ry = (a.ry + (b.ry - a.ry) * t) * bulge + grow
    yo = a.c.y + (b.c.y - a.c.y) * t
    k = min(abs(x) / rx, 1.0)
    return Vector((x, yo + side * ry * math.sqrt(max(0.0, 1 - k * k)), z))


def limb_frame(d):
    s = Y.copy()
    u = d.cross(s).normalized()
    if u.z < 0:
        u = -u
    return s, u


def arm_rings(side):
    d = arm_dir(side)
    s, u = limb_frame(d)
    sh = Vector((side * SHOULDER.x, 0, SHOULDER.z))
    up, fo = "upper_arm.", "forearm."
    sfx = "L" if side > 0 else "R"
    spec = [(-0.04, 0.074, 0.080, {"chest": 0.5, up + sfx: 0.5}), (0.04, 0.080, 0.078, {up + sfx: 1}),
            (0.14, 0.070, 0.068, {up + sfx: 1}), (0.25, 0.056, 0.056, {up + sfx: 0.6, fo + sfx: 0.4}),
            (0.30, 0.062, 0.060, {up + sfx: 0.3, fo + sfx: 0.7}), (0.38, 0.066, 0.058, {fo + sfx: 1}),
            (0.535, 0.046, 0.040, {fo + sfx: 0.5, "hand." + sfx: 0.5})]
    return [Ring(sh + d * t, s, u, rx, ry, w) for t, rx, ry, w in spec]


def hand_rings(side, k=1.3):
    d = arm_dir(side)
    s, u = limb_frame(d)
    wr = Vector((side * SHOULDER.x, 0, SHOULDER.z)) + d * (UPPER_ARM + FOREARM)
    h = {"hand." + ("L" if side > 0 else "R"): 1.0}
    spec = [(-0.01, 0.036, 0.028), (0.03, 0.055, 0.032), (0.075, 0.060, 0.031), (0.11, 0.056, 0.028),
            (0.14, 0.042, 0.021)]
    return [Ring(wr + d * t * 1.05, s, u, rx * k, ry * k, h) for t, rx, ry in spec]


def thumb_path(side, k=1.3):
    d = arm_dir(side)
    s, u = limb_frame(d)
    wr = Vector((side * SHOULDER.x, 0, SHOULDER.z)) + d * (UPPER_ARM + FOREARM)
    start = wr + d * 0.03 - s * 0.035 * k
    direction = (d * 0.55 - s * 0.6 - u * 0.25).normalized()
    return [start, start + direction * 0.045 * k, start + direction * 0.075 * k + d * 0.01]


def leg_rings(side):
    sfx = "L" if side > 0 else "R"
    x = side * HIP.x
    th, sh = "thigh." + sfx, "shin." + sfx
    spec = [(0.95, 0.100, 0.105, 0.0, {"hips": 0.6, th: 0.4}), (0.86, 0.100, 0.102, 0.004, {th: 1}),
            (0.72, 0.086, 0.088, 0.004, {th: 1}), (0.57, 0.068, 0.070, 0.0, {th: 0.7, sh: 0.3}),
            (0.50, 0.066, 0.068, -0.003, {th: 0.3, sh: 0.7}), (0.38, 0.072, 0.072, 0.005, {sh: 1}),
            (0.22, 0.054, 0.056, 0.0, {sh: 1}), (0.12, 0.046, 0.048, 0.0, {sh: 0.6, "foot." + sfx: 0.4})]
    return [Ring((x, yo, z), X, Y, rx, ry, w) for z, rx, ry, yo, w in spec]


def foot_rings(side):
    sfx = "L" if side > 0 else "R"
    x = side * HIP.x
    f = {"foot." + sfx: 1.0}
    nf = -Y
    spec = [(0.06, 0.054, 0.042, 0.045), (0.02, 0.060, 0.058, 0.06), (-0.07, 0.062, 0.048, 0.045),
            (-0.15, 0.058, 0.034, 0.033), (-0.19, 0.046, 0.024, 0.025)]
    return [Ring((x, y, z), X, Z, rx, rz, f) for y, rx, rz, z in spec], nf


HEAD_W = {"head": 1.0}


def head_rings():
    spec = [(1.555, 0.045, 0.045, -0.020), (1.585, 0.070, 0.070, -0.010), (1.630, 0.085, 0.092, -0.003),
            (1.690, 0.092, 0.098, 0.0), (1.745, 0.088, 0.095, 0.005), (1.790, 0.068, 0.078, 0.008),
            (1.820, 0.032, 0.040, 0.008)]
    return [Ring((0, yo, z), X, Y, rx, ry, HEAD_W) for z, rx, ry, yo in spec]


def neck_rings():
    return [Ring((0, 0.005, z), X, Y, 0.052, 0.050, w) for z, w in
            ((1.43, {"chest": 1}), (1.50, {"neck": 1}), (1.575, {"head": 0.5, "neck": 0.5}))]


# --- mesh building ---------------------------------------------------------------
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

    def face(self, verts, outward_from, color=None, flip_in=False):
        f = self.bm.faces.new(verts)
        f.normal_update()
        out = f.calc_center_median() - outward_from
        if (f.normal.dot(out) < 0) != flip_in:
            f.normal_flip()
        self.paint(f, color or self.base)
        return f

    def paint(self, f, base):
        light = Vector((-0.35, -0.55, 0.75)).normalized()
        f.normal_update()
        k = 0.82 + 0.28 * max(0.0, f.normal.dot(light)) + rng.uniform(-0.03, 0.03)
        if f.normal.z < -0.5:
            k *= 0.85
        c = base * k
        for lp in f.loops:
            lp[self.col] = (min(c.x, 1), min(c.y, 1), min(c.z, 1), 1.0)

    def loft(self, rings, sides=8, rot=None, cap_start=True, cap_end=True, color=None, colors=None):
        rot = math.pi / sides if rot is None else rot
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

    def tube(self, path, rx, ry, w, sides=6, hint=Z, color=None, caps=True):
        """Loft along a polyline (straps, thumbs, crests); w: one weight dict or one per point."""
        rings = []
        for i, p in enumerate(path):
            a = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            s = a.cross(hint)
            if s.length < 1e-4:
                s = a.cross(X)
            s.normalize()
            u = s.cross(a).normalized()
            wi = w[i] if isinstance(w, list) else w
            rings.append(Ring(p, s, u, rx[i] if isinstance(rx, list) else rx,
                              ry[i] if isinstance(ry, list) else ry, wi))
        return self.loft(rings, sides, cap_start=caps, cap_end=caps, color=color)

    def box(self, center, size, w, color=None, rot=None):
        """Axis-aligned (optionally rotated) box: eyes, buckles, pouches."""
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


SKIN, SKIN_DARK = C("e0ac86"), C("c98f6c")
HAIR = C("5a3b24")
UNDER = C("a99c88")
LINEN, LINEN_DARK = C("e6dcc6"), C("cbbfa6")
PANTS = C("6e5a40")
LEATHER, LEATHER_DARK = C("7a4f2e"), C("4f3220")
CANVAS = C("a8996a")
BRASS = C("c9a04a")
STEEL, STEEL_DARK = C("a7adb6"), C("6c727c")
RED, RED_DARK = C("9b2a24"), C("6e1c18")
EYE = C("2a1d16")


def sides_of(side):
    return "L" if side > 0 else "R"


# --- body regions -------------------------------------------------------------------
def build_body(arm):
    head = Part("Body_Head", SKIN)
    head.loft(head_rings(), sides=10)
    head.loft(neck_rings(), sides=8, cap_start=False, cap_end=False)
    hw = HEAD_W
    # face: nose, eyes, brows, ears, hair
    head.tube([Vector((0, -0.094, 1.695)), Vector((0, -0.112, 1.655)), Vector((0, -0.104, 1.640))],
              [0.010, 0.016, 0.012], [0.008, 0.012, 0.009], hw, sides=4, hint=X, color=SKIN_DARK)
    for sx in (-1, 1):
        head.box((sx * 0.037, -0.093, 1.692), (0.020, 0.012, 0.014), hw, EYE)
        head.box((sx * 0.040, -0.096, 1.716), (0.034, 0.012, 0.010), hw, HAIR,
                 rot=Matrix.Rotation(sx * -0.18, 3, "Y"))
        head.box((sx * 0.093, 0.006, 1.68), (0.016, 0.030, 0.045), hw, SKIN_DARK)
    hair = [r.grown(0.012, front=0.6 if r.c.z < 1.70 else 1.0) for r in head_rings()[3:]]
    hair[0] = hair[0].grown(0.0, 1.0, front=0.25)
    head.loft(hair, sides=10, cap_start=False, color=HAIR)
    head.loft([r.grown(0.008, front=0.2) for r in head_rings()[1:4]], sides=10, cap_start=False,
              cap_end=False, color=HAIR)  # back of the head down to the nape
    head.finish(arm)

    torso = Part("Body_Torso", SKIN)
    tr = torso_rings()
    torso.loft(tr, sides=10, colors=[UNDER, UNDER] + [SKIN] * 6)
    torso.finish(arm)

    arms, hands, legs, feet = (Part("Body_Arms", SKIN), Part("Body_Hands", SKIN),
                               Part("Body_Legs", SKIN), Part("Body_Feet", SKIN))
    for side in (1, -1):
        arms.loft(arm_rings(side), sides=8)
        hands.loft(hand_rings(side), sides=8)
        hands.tube(thumb_path(side), [0.017, 0.016, 0.011], [0.015, 0.014, 0.010],
                   {"hand." + sides_of(side): 1.0}, sides=6)
        lr = leg_rings(side)
        legs.loft(lr, sides=8, colors=[UNDER, UNDER] + [SKIN] * 6)
        fr, _ = foot_rings(side)
        feet.loft(fr, sides=8)
    # crotch filler so the legs meet the pelvis
    legs.loft([Ring((0, 0, z), X, Y, rx, ry, {"hips": 1.0}) for z, rx, ry in
               ((0.95, 0.15, 0.10), (0.87, 0.12, 0.09), (0.82, 0.05, 0.06))], sides=10, color=UNDER)
    for p in (arms, hands, legs, feet):
        p.finish(arm)


# --- starter outfit (T1) -------------------------------------------------------------
def build_t1(arm):
    shirt = Part("T1_Shirt", LINEN)
    tr = torso_rings()
    hem = [Ring((0, 0, 0.80), X, Y, 0.200, 0.135, {"hips": 1.0}, 1.0, 1.05),
           Ring((0, 0, 0.86), X, Y, 0.188, 0.126, {"hips": 1.0}, 1.0, 1.1)]
    body = hem + [r.grown(0.014) for r in tr[1:7]] + [tr[7].grown(0.010)]
    shirt.loft(body, sides=10, cap_start=False, cap_end=True,
               colors=[LINEN_DARK] + [LINEN] * 8)
    # V-neck lacing
    for sx in (-1, 1):  # V-neck opening with lacing
        p0, p1 = torso_surface(sx * 0.045, 1.45, -1, 0.018), torso_surface(0, 1.36, -1, 0.018)
        shirt.tube([p0, p1], 0.007, 0.003, {"chest": 1.0}, sides=4, hint=Y, color=LEATHER_DARK)
    for side in (1, -1):
        ar = arm_rings(side)
        sleeve = [ar[0].grown(0.014), ar[1].grown(0.014), ar[2].grown(0.013), ar[3].grown(0.012),
                  ar[4].grown(0.012), ar[5].grown(0.020), ar[5].grown(0.020)]
        sleeve[-1].c = sleeve[-1].c + arm_dir(side) * 0.035
        shirt.loft(sleeve, sides=8, cap_start=False, cap_end=False,
                   colors=[LINEN] * 4 + [LINEN_DARK] * 2)
    shirt.finish(arm)

    pants = Part("T1_Pants", PANTS)
    pants.loft([Ring((0, 0, 1.0), X, Y, 0.166, 0.106, {"hips": 1}, 1.0, 1.1),
                Ring((0, 0, 0.92), X, Y, 0.176, 0.112, {"hips": 1}, 1.0, 1.15),
                Ring((0, 0, 0.84), X, Y, 0.13, 0.095, {"hips": 1}),
                Ring((0, 0, 0.80), X, Y, 0.05, 0.06, {"hips": 1})], sides=10, cap_start=False)
    for side in (1, -1):
        lr = leg_rings(side)
        rings = [r.grown(0.014) for r in lr[:7]]
        rings[4] = lr[4].grown(0.018)  # baggy at the knee
        pants.loft(rings, sides=8, cap_start=False, cap_end=False)
    pants.finish(arm)

    boots = Part("T1_Boots", LEATHER)
    for side in (1, -1):
        lr = leg_rings(side)
        sfx = sides_of(side)
        x = side * HIP.x
        cuff = [Ring((x, 0.005, 0.37), X, Y, 0.078, 0.080, {"shin." + sfx: 1}),
                Ring((x, 0.005, 0.40), X, Y, 0.082, 0.084, {"shin." + sfx: 1}),
                Ring((x, 0.005, 0.33), X, Y, 0.070, 0.072, {"shin." + sfx: 1})]
        boots.loft([cuff[1], cuff[0], cuff[2]], sides=8, cap_start=False, cap_end=False, color=LEATHER_DARK)
        shaft = [cuff[2]] + [lr[6].grown(0.016), lr[7].grown(0.018)]
        boots.loft(shaft, sides=8, cap_start=False, cap_end=False)
        fr, _ = foot_rings(side)
        boots.loft([fr[0].grown(0.014)] + [r.grown(0.016) for r in fr[1:]], sides=8,
                   colors=[LEATHER] * 3 + [LEATHER_DARK])
        # sole
        boots.box((x, -0.055, 0.008), (0.12, 0.25, 0.018), {"foot." + sfx: 1}, LEATHER_DARK)
    boots.finish(arm)

    belt = Part("T1_Belt", LEATHER_DARK)
    belt.loft([Ring((0, 0, 0.965), X, Y, 0.188, 0.126, {"hips": 1}, 1.0, 1.1),
               Ring((0, 0, 0.92), X, Y, 0.192, 0.130, {"hips": 1}, 1.0, 1.1)], sides=10,
              cap_start=False, cap_end=False)
    belt.box((0, -0.143, 0.943), (0.055, 0.014, 0.05), {"hips": 1}, BRASS)
    belt.box((0.175, -0.07, 0.90), (0.07, 0.05, 0.08), {"hips": 1}, LEATHER)
    belt.box((0.175, -0.072, 0.925), (0.074, 0.054, 0.03), {"hips": 1}, LEATHER_DARK)
    # bandolier from the left shoulder to the right hip
    g = 0.026
    path = [torso_surface(-0.12, 1.40, 1, g), Vector((-0.16, 0.0, 1.50)), torso_surface(-0.12, 1.40, -1, g),
            torso_surface(-0.03, 1.27, -1, g), torso_surface(0.07, 1.14, -1, g),
            torso_surface(0.15, 1.00, -1, g), Vector((0.20, 0.0, 0.95)), torso_surface(0.15, 1.00, 1, g),
            torso_surface(0.04, 1.14, 1, g), torso_surface(-0.06, 1.27, 1, g), torso_surface(-0.12, 1.40, 1, g)]
    ws = [blend(p.z, TORSO_W) for p in path]
    belt.tube(path, 0.022, 0.006, ws, sides=4, hint=Y, color=LEATHER, caps=False)
    belt.finish(arm)

    pack = Part("T1_Backpack", CANVAS)
    cw = {"chest": 1.0}
    pack.loft([Ring((0, 0.19, z), X, Y, rx, ry, cw) for z, rx, ry in
               ((1.07, 0.11, 0.06), (1.10, 0.13, 0.075), (1.30, 0.13, 0.08), (1.36, 0.11, 0.065))],
              sides=8, rot=math.pi / 8)
    pack.box((0, 0.262, 1.17), (0.14, 0.03, 0.09), cw, CANVAS * 0.9)  # pocket
    pack.box((0, 0.24, 1.33), (0.22, 0.12, 0.05), cw, CANVAS * 0.85,
             rot=Matrix.Rotation(-0.25, 3, "X"))  # flap
    pack.box((0, 0.282, 1.25), (0.025, 0.012, 0.09), cw, LEATHER_DARK)
    for sx in (-1, 1):
        g = 0.03
        path = [Vector((sx * 0.09, 0.17, 1.34)), torso_surface(sx * 0.11, 1.42, 1, g),
                Vector((sx * 0.13, 0.0, 1.51)), torso_surface(sx * 0.13, 1.40, -1, g),
                torso_surface(sx * 0.16, 1.28, -1, g), torso_surface(sx * 0.19, 1.18, -1, g),
                Vector((sx * 0.215, 0.02, 1.15)), Vector((sx * 0.11, 0.17, 1.10))]
        pack.tube(path, 0.02, 0.006, [blend(p.z, TORSO_W) for p in path], sides=4, hint=Y,
                  color=LEATHER)
    pack.finish(arm)


# --- plate armour ----------------------------------------------------------------------
def build_plate(arm):
    helm = Part("Plate_Helmet", STEEL)
    hr = head_rings()
    dome = [hr[3].grown(0.026, front=1.0), hr[4].grown(0.028), hr[5].grown(0.03), hr[6].grown(0.03)]
    helm.loft([hr[3].grown(0.034)] + dome, sides=10)
    # cheek guards + neck guard (open face)
    # cheek and neck guard: rings whose front sinks into the face, so the face stays open
    helm.loft([hr[3].grown(0.034, front=0.55), hr[2].grown(0.036, front=0.45), hr[1].grown(0.04, front=0.3),
               Ring(hr[1].c - Z * 0.04 + Y * 0.02, X, Y, 0.115, 0.115, HEAD_W, 0.2)], sides=10,
              cap_start=False, cap_end=False, color=STEEL_DARK)
    helm.tube([Vector((0, -0.12, 1.70)), Vector((0, -0.118, 1.635))], 0.012, 0.007, HEAD_W, sides=4,
              hint=X, color=STEEL_DARK)  # nasal
    helm.tube([Vector((0, -0.118, 1.77)), Vector((0, -0.06, 1.835)), Vector((0, 0.03, 1.85)),
               Vector((0, 0.11, 1.80))], 0.010, 0.016, HEAD_W, sides=4, hint=X, color=STEEL_DARK)  # ridge
    helm.finish(arm)

    cuir = Part("Plate_Cuirass", STEEL)
    tr = torso_rings()
    rings = [r.grown(0.038, front=1.25 if 1.1 < r.c.z < 1.4 else r.front) for r in tr[2:8]]
    rings[-1] = tr[7].grown(0.045)
    cuir.loft(rings, sides=10, cap_start=False, colors=[STEEL_DARK] + [STEEL] * 5)
    # gorget ring and faulds (hanging lames)
    cuir.loft([Ring((0, 0.01, 1.47), X, Y, 0.10, 0.09, {"chest": 1}), Ring((0, 0.01, 1.52), X, Y, 0.085,
               0.08, {"neck": 1})], sides=10, cap_start=False, cap_end=False, color=STEEL_DARK)
    for i, z in enumerate((1.00, 0.95, 0.90)):
        top = Ring((0, 0, z), X, Y, 0.20 + 0.012 * i, 0.135 + 0.01 * i, {"hips": 1})
        bot = Ring((0, 0, z - 0.065), X, Y, 0.215 + 0.014 * i, 0.15 + 0.01 * i, {"hips": 1})
        cuir.loft([top, bot], sides=10, cap_start=False, cap_end=False,
                  color=STEEL if i % 2 == 0 else STEEL_DARK)
    cuir.box((0, -0.162, 1.04), (0.05, 0.015, 0.04), {"hips": 1}, BRASS)
    cuir.finish(arm)

    tabard = Part("Plate_Tabard", RED)
    for sy in (-1, 1):  # front and back cloth panels below the faulds
        top = Vector((0, sy * 0.16, 0.86))
        tabard.tube([top, top + Vector((0, sy * 0.03, -0.30))], 0.12, 0.006, {"hips": 1}, sides=4,
                    hint=Y, color=RED)
    tabard.loft([Ring((0, 0, 1.12), X, Y, 0.195, 0.14, {"spine": 1}, 1.25),
                 Ring((0, 0, 1.06), X, Y, 0.20, 0.145, {"hips": 0.5, "spine": 0.5}, 1.2)],
                sides=10, cap_start=False, cap_end=False, color=RED_DARK)  # sash
    tabard.finish(arm)

    pauld = Part("Plate_Pauldrons", STEEL)
    for side in (1, -1):
        sfx = sides_of(side)
        d = arm_dir(side)
        axis = (d * 0.55 + Z * 0.8).normalized()
        s = Y
        u = axis.cross(s).normalized()
        base = Vector((side * (SHOULDER.x + 0.03), 0, SHOULDER.z + 0.02))
        w = {"upper_arm." + sfx: 0.7, "chest": 0.3}
        for j, (scale, col) in enumerate(((1.0, STEEL), (0.86, STEEL_DARK))):
            o = base + (d - Z * 0.2).normalized() * (j * 0.065) - axis * (j * 0.03)
            rings = [Ring(o + axis * h, s, u, r * scale, r * 0.95 * scale, w) for h, r in
                     ((-0.05, 0.135), (0.0, 0.13), (0.05, 0.105), (0.085, 0.055), (0.095, 0.01))]
            pauld.loft(rings, sides=10, cap_start=False, color=col)
    pauld.finish(arm)

    gaunt = Part("Plate_Gauntlets", STEEL)
    for side in (1, -1):
        sfx = sides_of(side)
        d = arm_dir(side)
        ar = arm_rings(side)
        cuff_open = ar[5].grown(0.03)
        cuff_open.c = cuff_open.c - d * 0.02
        gaunt.loft([cuff_open, ar[6].grown(0.022)], sides=8, cap_start=False, cap_end=False, color=STEEL_DARK)
        hr2 = [r.grown(0.012) for r in hand_rings(side)]
        gaunt.loft(hr2, sides=8, colors=[STEEL, STEEL, STEEL_DARK, STEEL])
        gaunt.tube(thumb_path(side), [0.024, 0.022, 0.016], [0.021, 0.019, 0.014],
                   {"hand." + sfx: 1.0}, sides=6, color=STEEL)
    gaunt.finish(arm)

    greaves = Part("Plate_Greaves", STEEL)
    for side in (1, -1):
        sfx = sides_of(side)
        lr = leg_rings(side)
        x = side * HIP.x
        greaves.loft([lr[1].grown(0.02), lr[2].grown(0.02), lr[3].grown(0.02)], sides=8,
                     cap_start=False, cap_end=False, color=STEEL_DARK)  # cuisses
        greaves.loft([r.grown(0.024) for r in lr[4:8]], sides=8, cap_start=False, cap_end=False)
        # knee cop: small dome facing forward
        kc = Vector((x, -0.05, 0.535))
        greaves.loft([Ring(kc + Y * h, X, Z, r, r * 0.9, {"thigh." + sfx: 0.5, "shin." + sfx: 0.5})
                      for h, r in ((0.02, 0.055), (-0.015, 0.05), (-0.035, 0.022))], sides=8,
                     cap_start=False, color=STEEL)
        fr, _ = foot_rings(side)
        greaves.loft([r.grown(0.02) for r in fr], sides=8, colors=[STEEL_DARK, STEEL, STEEL, STEEL])
        greaves.box((x, -0.055, 0.008), (0.125, 0.26, 0.018), {"foot." + sfx: 1}, STEEL_DARK)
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
