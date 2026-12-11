"""Generates the camp kits: bandit camp props, palisade and wolf den.

References: concept-art/referencje/ref_oboz.jpg, ref_palisada.jpg, ref_legowisko.jpg

Run headless:  blender -b -P tools/models/gen_camp.py -- [out dir]
Preview:       blender -b -P tools/models/preview_glb.py -- <kit.glb> <sheet.png>

Writes <out dir>/camp.glb, palisade.glb, den.glb (default game/assets/models). Each object stands
on z = 0 around (0, 0), front towards -Y. Flat shading, vertex colours ("Col", sRGB), material
"Wood"; burning parts (fire, embers) use a second material "Glow" that the game lights.
  camp.glb      Camp_Tent, Camp_Fire, Camp_Crate, Camp_Barrel, Camp_Bench, Camp_Rack
  palisade.glb  Pal_Wall_1, Pal_Wall_2 (3 m, logs along X, braces behind on +Y), Pal_Short (1.2 m end
                of a wall, cut crossbars at +X: stands at a gate), Pal_Tower, Pal_Banner
  den.glb       Den_Cave (mouth towards -Y), Den_Bones, Den_Nest
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_fences as gf  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/models"

V = Vector
CANVAS = V((0.88, 0.80, 0.64))
PATCH = V((0.70, 0.61, 0.46))
POLE = V((0.50, 0.35, 0.22))
ROPE = V((0.74, 0.62, 0.44))
STONE = V((0.60, 0.58, 0.55))
ASH = V((0.20, 0.18, 0.17))
CHAR = V((0.16, 0.12, 0.10))
EMBER = V((1.00, 0.45, 0.12))
FLAME = V((1.00, 0.78, 0.30))
CRATE = V((0.52, 0.35, 0.21))
IRON = V((0.26, 0.25, 0.25))
BARREL = V((0.50, 0.33, 0.20))
CUT = V((0.82, 0.69, 0.52))
BARK = V((0.44, 0.31, 0.21))
LOG = V((0.43, 0.31, 0.21))
LOG_TIP = V((0.74, 0.60, 0.43))
PLANK = V((0.55, 0.42, 0.30))
CLOTH = V((0.62, 0.20, 0.16))
ROCK = V((0.56, 0.56, 0.53))
MOSS = V((0.40, 0.46, 0.25))
DIRT = V((0.50, 0.40, 0.28))
DARK = V((0.07, 0.06, 0.05))
BONE = V((0.86, 0.81, 0.68))
STRAW = V((0.80, 0.66, 0.40))
STRAW_DARK = V((0.58, 0.46, 0.28))
STICK = V((0.42, 0.30, 0.19))


def clamp(c):
    return V((max(0, min(1, c.x)), max(0, min(1, c.y)), max(0, min(1, c.z))))


def paint(bm, f, c):
    gf.paint_face(bm, f, clamp(c))


def lit(c, n, rng=None, var=0.06):
    """Sun from the upper left, painted into the colour (the game's noon sun lights tops alike)."""
    k = 0.74 + 0.3 * max(0.0, n.z) + 0.1 * max(0.0, -n.x) - 0.08 * max(0.0, -n.z)
    if rng:
        k *= rng.uniform(1 - var, 1 + var)
    return c * k


def faces_of(geom):
    return [g for g in geom if isinstance(g, bmesh.types.BMFace)]


def tube(bm, rng, pts, radius, col, sides=7, caps=(True, True), cap_col=None, taper=1.0, wobble=0.0, mat=0,
         radii=None):
    """A round log along a polyline. radii: per point (else radius tapering to radius * taper)."""
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        fwd = (b - a).normalized()
        ref = V((0, 0, 1)) if abs(fwd.z) < 0.9 else V((1, 0, 0))
        s = fwd.cross(ref).normalized()
        u = s.cross(fwd).normalized()
        r = radii[i] if radii else radius * (1 + (taper - 1) * i / max(1, n - 1))
        ring = []
        for k in range(sides):
            ang = k / sides * math.tau
            rr = r * (1 + rng.uniform(-wobble, wobble))
            ring.append(bm.verts.new(p + (s * math.cos(ang) + u * math.sin(ang)) * rr))
        rings.append(ring)
    out = []
    for i in range(n - 1):
        for k in range(sides):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
            out.append(f)
    capf = []
    if caps[0]:
        capf.append(bm.faces.new(list(reversed(rings[0]))))
    if caps[1]:
        capf.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=out + capf)
    for f in out:
        f.material_index = mat
        paint(bm, f, lit(col, f.normal, rng))
    for f in capf:
        f.material_index = mat
        paint(bm, f, lit(cap_col if cap_col is not None else col, f.normal, rng))
    return out + capf, rings


def stake(bm, rng, base, height, radius, col=LOG, tip_col=LOG_TIP, sides=7, lean=V((0, 0, 0))):
    """A log with a sharpened point."""
    top = base + V((0, 0, height)) + lean
    shaft_top = base.lerp(top, 1 - radius * 2.2 / height)
    pts = [base + V((0, 0, -0.1)), base.lerp(shaft_top, 0.5), shaft_top]
    faces, rings = tube(bm, rng, pts, radius, col, sides=sides, caps=(False, False), wobble=0.06)
    apex = bm.verts.new(top)
    ring = rings[-1]
    cone = [bm.faces.new((ring[k], ring[(k + 1) % sides], apex)) for k in range(sides)]
    bmesh.ops.recalc_face_normals(bm, faces=faces + cone)
    for f in cone:
        paint(bm, f, lit(tip_col, f.normal, rng))
    return faces + cone


def hull(bm, rng, centre, size, npts=14, col=ROCK, moss=0.0, flat_bottom=True, var=0.08, mat=0):
    pts = []
    for i in range(npts):
        d = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        p = centre + V((d.x * size[0], d.y * size[1], d.z * size[2])) * rng.uniform(0.82, 1.08)
        if flat_bottom:
            p.z = max(p.z, centre.z - size[2] * 0.55)
        pts.append(p)
    made = [bm.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=made)
    for v in [g for g in res["geom_interior"] if isinstance(g, bmesh.types.BMVert)]:
        bm.verts.remove(v)
    for v in [g for g in res["geom_unused"] if isinstance(g, bmesh.types.BMVert)]:
        if v.is_valid and not v.link_faces:
            bm.verts.remove(v)
    faces = [f for f in faces_of(res["geom"]) if f.is_valid]
    tone = rng.uniform(1 - var, 1 + var)
    for f in faces:
        f.material_index = mat
        c = col * tone
        if moss and f.normal.z > 0.45 and rng.random() < moss:
            c = MOSS * rng.uniform(0.85, 1.1)
        paint(bm, f, lit(c, f.normal, rng, 0.04))
    return faces


def box(bm, rng, centre, size, col, rot=Matrix(), mat=0, var=0.04):
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    corners = [V((x, y, z)) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    vs = [bm.verts.new(centre + rot @ c) for c in corners]
    idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    faces = [bm.faces.new([vs[i] for i in q]) for q in idx]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = mat
        paint(bm, f, lit(col, f.normal, rng, var))
    return faces


def sheet(bm, rng, grid, col, mat=0, var=0.05):
    """Faces from a grid of points [rows][cols] (single sided: the shader draws both)."""
    vs = [[bm.verts.new(p) for p in row] for row in grid]
    faces = []
    for i in range(len(vs) - 1):
        for j in range(len(vs[0]) - 1):
            f = bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
            f.material_index = mat
            faces.append(f)
    for f in faces:
        n = f.normal if f.normal.z >= 0 else -f.normal
        paint(bm, f, lit(col, n, rng, var))
    return faces


def lash(bm, rng, centre, axis, radius):
    """A rope lashing: a short fat ring around a log."""
    axis = axis.normalized()
    tube(bm, rng, [centre - axis * 0.05, centre + axis * 0.05], radius, ROPE, sides=6)


def finish(name, bm, mats):
    obj = gf.make_object(name, bm, mats[0])
    if any(p.material_index == 1 for p in obj.data.polygons):
        obj.data.materials.append(mats[1])
    return obj


# --- camp --------------------------------------------------------------------------------------

def tent(mats):
    rng = random.Random(201)
    bm = bmesh.new()
    half_l, half_w, ridge = 1.3, 1.05, 1.75
    # canvas: two roof slopes, ridge along Y, sagging between the poles
    for side in (-1, 1):
        grid = []
        for i in range(4):  # from the ridge down
            t = i / 3
            row = []
            for j in range(5):
                y = -half_l + j / 4 * 2 * half_l
                sag = 0.05 * math.sin(math.pi * j / 4) * math.sin(math.pi * t)
                x = side * (half_w * t + 0.03) + side * sag * 0.3
                z = ridge * (1 - t) + 0.02 - sag
                row.append(V((x + rng.uniform(-0.02, 0.02) * t, y, max(0.02, z))))
            grid.append(row)
        sheet(bm, rng, grid, CANVAS)
        # patches on the canvas
        for _ in range(2):
            ty, tt = rng.uniform(-0.8, 0.8), rng.uniform(0.3, 0.7)
            p = V((side * (half_w * tt + 0.045), ty, ridge * (1 - tt) + 0.02))
            dz = V((side * half_w, 0, -ridge)).normalized() * 0.2
            dy = V((0, 0.2, 0))
            sheet(bm, rng, [[p - dz - dy, p - dz + dy], [p + dz - dy, p + dz + dy]], PATCH)
    # back wall and the open front: flaps folded aside, dark inside
    back = [bm.verts.new(V((x, half_l, z))) for x, z in ((-half_w, 0.02), (half_w, 0.02), (0, ridge))]
    f = bm.faces.new(back)
    paint(bm, f, lit(CANVAS * 0.88, V((0, 1, 0))))
    inside = [bm.verts.new(V((x, half_l - 0.05, z))) for x, z in ((-half_w * 0.6, 0.03), (half_w * 0.6, 0.03), (0, ridge * 0.75))]
    paint(bm, bm.faces.new(inside), DARK * 2.2)
    for side in (-1, 1):
        flap = [V((0, -half_l, ridge)), V((side * half_w, -half_l, 0.02)), V((side * half_w * 0.62, -half_l - 0.25, 0.02))]
        fl = bm.faces.new([bm.verts.new(p) for p in flap])
        paint(bm, fl, lit(CANVAS * 0.95, V((0, -1, 0.3))))
    dark = [bm.verts.new(p) for p in (V((-half_w * 0.55, -half_l + 0.02, 0.03)), V((half_w * 0.55, -half_l + 0.02, 0.03)), V((0, -half_l + 0.02, ridge * 0.8)))]
    paint(bm, bm.faces.new(dark), DARK * 2.0)
    # crossed poles at both ends and the ridge pole
    for y in (-half_l - 0.04, half_l + 0.04):
        for side in (-1, 1):
            tube(bm, rng, [V((side * (half_w + 0.05), y, -0.05)), V((-side * 0.28, y, ridge + 0.35))], 0.055, POLE, sides=6)
    tube(bm, rng, [V((0, -half_l - 0.2, ridge + 0.02)), V((0, half_l + 0.2, ridge + 0.02))], 0.05, POLE, sides=6)
    # guy ropes to pegs
    for y in (-half_l, half_l):
        for side in (-1, 1):
            top = V((side * half_w * 0.55, y, ridge * 0.48))
            peg = V((side * (half_w + 0.55), y + (0.35 if y > 0 else -0.35), 0.12))
            tube(bm, rng, [top, peg], 0.022, ROPE, sides=4, caps=(False, False))
            tube(bm, rng, [peg - V((0, 0, 0.2)), peg + V((0, 0, 0.06))], 0.045, POLE, sides=5)
    return finish("Camp_Tent", bm, mats)


def campfire(mats):
    rng = random.Random(202)
    bm = bmesh.new()
    for k in range(11):
        a = k / 11 * math.tau + rng.uniform(-0.05, 0.05)
        hull(bm, rng, V((math.cos(a) * 0.56, math.sin(a) * 0.56, 0.1)), (0.17, 0.15, 0.13), npts=16, col=STONE)
    disc = [bm.verts.new(V((math.cos(a) * 0.44, math.sin(a) * 0.44, 0.015))) for a in (k / 8 * math.tau for k in range(8))]
    paint(bm, bm.faces.new(disc), ASH)
    for k in range(4):
        a = k / 4 * math.tau + 0.4
        out = V((math.cos(a) * 0.42, math.sin(a) * 0.42, 0.06))
        inn = V((math.cos(a) * 0.06, math.sin(a) * 0.06, 0.3))
        tube(bm, rng, [out, out.lerp(inn, 0.6)], 0.065, CHAR, sides=6, cap_col=BARK, caps=(True, False))
        tube(bm, rng, [out.lerp(inn, 0.6), inn], 0.06, EMBER, sides=6, caps=(False, True), mat=1)
    # flame: three crossed tongues, glowing
    for k in range(3):
        a = k / 3 * math.pi
        d = V((math.cos(a), math.sin(a), 0))
        h = 0.62 - k * 0.08
        pts = [V((0, 0, 0.1)) - d * 0.2, V((0, 0, 0.1)) + d * 0.2, d * 0.05 + V((0, 0, h))]
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        f.material_index = 1
        paint(bm, f, FLAME)
        inner = [V((0, 0, 0.1)) - d * 0.11, V((0, 0, 0.1)) + d * 0.11, V((0, 0, h * 0.55))]
        f = bm.faces.new([bm.verts.new(p + V((0.0, 0.0, 0.01)) + d.cross(V((0, 0, 1))) * 0.01) for p in inner])
        f.material_index = 1
        paint(bm, f, V((1.0, 0.95, 0.75)))
    return finish("Camp_Fire", bm, mats)


def crate(mats):
    rng = random.Random(203)
    bm = bmesh.new()
    s = 0.78
    box(bm, rng, V((0, 0, s / 2)), (s - 0.04, s - 0.04, s - 0.04), CRATE * 0.75)
    # planks on the four sides and the lid
    for axis in range(4):
        rot = Matrix.Rotation(axis * math.pi / 2, 3, "Z")
        for k in range(3):
            x = (k - 1) * s / 3
            box(bm, rng, rot @ V((x, -s / 2 + 0.01, s / 2)), (s / 3 - 0.02, 0.035, s - 0.06), CRATE * rng.uniform(0.9, 1.1), rot)
        # diagonal brace on two sides
        if axis in (0, 1):
            br = Matrix.Rotation(math.radians(45), 3, "Y")
            box(bm, rng, rot @ V((0, -s / 2 - 0.02, s / 2)), (s * 1.25, 0.035, 0.1), CRATE * 1.1, rot @ br)
    for k in range(3):
        box(bm, rng, V(((k - 1) * s / 3, 0, s - 0.01)), (s / 3 - 0.02, s - 0.06, 0.035), CRATE * rng.uniform(0.95, 1.15))
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (0, 1):
                box(bm, rng, V((x * (s / 2 - 0.02), y * (s / 2 - 0.02), 0.04 + z * (s - 0.08))), (0.13, 0.13, 0.12), IRON)
    return finish("Camp_Crate", bm, mats)


def barrel(mats):
    rng = random.Random(204)
    bm = bmesh.new()
    sides = 12
    h = 0.92
    zs = [0.0, 0.18, 0.46, 0.74, h]
    rs = [0.27, 0.31, 0.335, 0.31, 0.27]
    rings = []
    for z, r in zip(zs, rs):
        rings.append([bm.verts.new(V((math.cos(k / sides * math.tau) * r, math.sin(k / sides * math.tau) * r, z))) for k in range(sides)])
    shades = [rng.uniform(0.85, 1.12) for _ in range(sides)]
    for i in range(len(rings) - 1):
        for k in range(sides):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
    lid = bm.faces.new(rings[-1])
    bot = bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        k = 0
        paint(bm, f, lit(BARREL * shades[hash(tuple(round(v.co.x, 2) for v in f.verts)) % sides], f.normal))
    paint(bm, lid, lit(CUT * 0.8, V((0, 0, 1))))
    for z, r in ((0.12, 0.3), (0.46, 0.345), (0.8, 0.3)):
        tube(bm, rng, [V((0, 0, z - 0.035)), V((0, 0, z + 0.035))], r + 0.012, IRON, sides=sides, caps=(False, False))
    tube(bm, rng, [V((0.1, 0.05, h - 0.01)), V((0.1, 0.05, h + 0.04))], 0.04, BARREL * 0.8, sides=6)
    return finish("Camp_Barrel", bm, mats)


def bench(mats):
    rng = random.Random(205)
    bm = bmesh.new()
    # a half log, flat cut face up, along X
    sides = 6
    r = 0.21
    zc = 0.33
    rings = []
    for x in (-0.85, -0.3, 0.3, 0.85):
        ring = []
        for k in range(sides + 1):
            a = math.pi + k / sides * math.pi  # lower half
            ring.append(bm.verts.new(V((x + rng.uniform(-0.02, 0.02), math.cos(a) * r, zc + math.sin(a) * r * 0.9))))
        rings.append(ring)
    faces = []
    for i in range(3):
        for k in range(sides):
            faces.append(bm.faces.new((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k])))
        top = bm.faces.new((rings[i][0], rings[i + 1][0], rings[i + 1][sides], rings[i][sides]))
        faces.append(top)
    ends = [bm.faces.new(rings[0]), bm.faces.new(list(reversed(rings[-1])))]
    bmesh.ops.recalc_face_normals(bm, faces=faces + ends)
    for f in faces:
        paint(bm, f, lit(CUT if f.normal.z > 0.9 else BARK, f.normal, rng))
    for f in ends:
        paint(bm, f, lit(CUT * 0.9, f.normal))
    for x in (-0.6, 0.6):
        tube(bm, rng, [V((x, -0.3, 0.13)), V((x, 0.3, 0.13))], 0.13, BARK, sides=7, cap_col=CUT)
    return finish("Camp_Bench", bm, mats)


def rack(mats):
    rng = random.Random(206)
    bm = bmesh.new()
    W = POLE * 0.85
    for x in (-0.72, 0.72):
        for y in (-0.28, 0.28):
            tube(bm, rng, [V((x, y, 0.0)), V((x, y * 0.15, 1.15))], 0.05, W, sides=6)
        tube(bm, rng, [V((x, -0.32, 0.06)), V((x, 0.32, 0.06))], 0.05, W, sides=6)
    tube(bm, rng, [V((-0.85, 0, 1.08)), V((0.85, 0, 1.08))], 0.055, W, sides=6)
    tube(bm, rng, [V((-0.75, 0.05, 0.45)), V((0.75, 0.05, 0.45))], 0.045, W, sides=6)
    for x in (-0.45, -0.15, 0.15, 0.45):
        tube(bm, rng, [V((x, 0, 1.08)), V((x, -0.12, 1.14))], 0.025, W, sides=5)
    # two spears leaning on the top bar
    for x in (-0.25, 0.05):
        base = V((x - 0.05, 0.18, 0.0))
        top = V((x + 0.05, -0.08, 1.75))
        tube(bm, rng, [base, top], 0.035, POLE, sides=5)
        d = (top - base).normalized()
        side = d.cross(V((0, 1, 0))).normalized()
        tip = top + d * 0.32
        mid = top + d * 0.12
        pts = [top, mid + side * 0.07, tip, mid - side * 0.07]
        vs = [bm.verts.new(p) for p in pts]
        front = bm.verts.new(mid + V((0, -0.03, 0)))
        back = bm.verts.new(mid + V((0, 0.03, 0)))
        fs = [bm.faces.new((vs[k], vs[(k + 1) % 4], front)) for k in range(4)] + [bm.faces.new((vs[(k + 1) % 4], vs[k], back)) for k in range(4)]
        bmesh.ops.recalc_face_normals(bm, faces=fs)
        for f in fs:
            paint(bm, f, lit(V((0.55, 0.56, 0.58)), f.normal))
    # round shield leaning against the front
    c = V((0.4, -0.3, 0.38))
    tilt = Matrix.Rotation(math.radians(-14), 3, "X")
    n = 12
    rim = [c + tilt @ V((math.cos(k / n * math.tau) * 0.34, 0, math.sin(k / n * math.tau) * 0.34)) for k in range(n)]
    face = bm.faces.new([bm.verts.new(p) for p in rim])
    paint(bm, face, lit(V((0.42, 0.29, 0.18)), V((0, -1, 0.3))))
    pts = rim + [rim[0]]
    tube(bm, rng, [p + tilt @ V((0, -0.01, 0)) for p in pts], 0.03, IRON, sides=4, caps=(False, False))
    hull(bm, rng, c + tilt @ V((0, -0.05, 0)), (0.08, 0.05, 0.08), npts=10, col=IRON * 1.3, flat_bottom=False)
    return finish("Camp_Rack", bm, mats)


# --- palisade ----------------------------------------------------------------------------------

def palisade(mats, name, seed, n_logs, cut_end=False):
    rng = random.Random(seed)
    bm = bmesh.new()
    width = n_logs * 0.3
    x0 = -width / 2 + 0.15
    for k in range(n_logs):
        h = rng.uniform(2.2, 2.75)
        stake(bm, rng, V((x0 + k * 0.3 + rng.uniform(-0.02, 0.02), rng.uniform(-0.03, 0.03), 0)), h,
              rng.uniform(0.135, 0.16), col=LOG * rng.uniform(0.88, 1.1), lean=V((rng.uniform(-0.04, 0.04), 0, 0)))
    for z in (0.6, 1.7):
        xa = -width / 2 - 0.15
        xb = width / 2 + (0.05 if cut_end else 0.15)
        tube(bm, rng, [V((xa, -0.2, z)), V((xb, -0.2, z + rng.uniform(-0.05, 0.05)))], 0.075, LOG * 0.95, sides=6,
             cap_col=LOG_TIP)
        for k in range(0, n_logs, 2):
            lash(bm, rng, V((x0 + k * 0.3, -0.2, z)), V((1, 0, 0)), 0.095)
    # braces behind (+Y), from the upper crossbar down to the ground
    for x in ((-width / 2 + 0.3, width / 2 - 0.3) if n_logs > 5 else (0.0,)):
        tube(bm, rng, [V((x, 0.12, 1.75)), V((x + 0.05, 1.05, -0.05))], 0.08, LOG * 0.9, sides=6, cap_col=LOG_TIP)
    return finish(name, bm, mats)


def tower(mats):
    rng = random.Random(211)
    bm = bmesh.new()
    deck = 3.0
    b, t = 1.05, 0.88
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    tops = []
    for sx, sy in corners:
        base = V((sx * b, sy * b, -0.1))
        top = V((sx * t, sy * t, deck + 0.95))
        tube(bm, rng, [base, base.lerp(top, 0.5), top], 0.11, LOG * rng.uniform(0.85, 1.05), sides=7, cap_col=LOG_TIP)
        tops.append((sx, sy))
    def at(sx, sy, z):
        k = (z + 0.1) / (deck + 1.05)
        r = b + (t - b) * k
        return V((sx * r, sy * r, z))
    # frame bars, X braces on every side, lashings
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        tube(bm, rng, [at(ax, ay, 0.35), at(bx, by, 0.35)], 0.07, LOG * 0.9, sides=6)
        tube(bm, rng, [at(ax, ay, deck - 0.12), at(bx, by, deck - 0.12)], 0.08, LOG * 0.9, sides=6)
        tube(bm, rng, [at(ax, ay, 0.45), at(bx, by, deck - 0.25)], 0.06, LOG * 0.95, sides=6)
        tube(bm, rng, [at(bx, by, 0.45), at(ax, ay, deck - 0.25)], 0.06, LOG * 0.95, sides=6)
        for z in (deck + 0.45, deck + 0.85):
            tube(bm, rng, [at(ax, ay, z), at(bx, by, z)], 0.055, LOG * 1.05, sides=6)
        lash(bm, rng, at(ax, ay, deck - 0.12), V((0, 0, 1)), 0.135)
        lash(bm, rng, at(ax, ay, 0.35), V((0, 0, 1)), 0.14)
    # plank deck
    for k in range(8):
        x = -1.0 + (k + 0.5) * 0.25
        box(bm, rng, V((x, 0, deck)), (0.23, 2.15, 0.07), PLANK * rng.uniform(0.88, 1.1))
    # ladder at the front (-Y)
    foot, head = -1.85, -1.05
    for x in (-0.25, 0.25):
        tube(bm, rng, [V((x, foot, -0.05)), V((x, head, deck + 0.5))], 0.045, LOG * 1.1, sides=5)
    for k in range(8):
        tt = (k + 1) / 9
        p = V((0, foot + (head - foot) * tt, -0.05 + (deck + 0.55) * tt))
        tube(bm, rng, [p + V((-0.27, 0, 0)), p + V((0.27, 0, 0))], 0.03, PLANK, sides=5)
    return finish("Pal_Tower", bm, mats)


def banner(mats):
    rng = random.Random(212)
    bm = bmesh.new()
    pole = [V((0, 0, -0.05)), V((0.04, 0.02, 1.2)), V((-0.03, 0.0, 2.3)), V((0.02, 0.0, 3.3))]
    tube(bm, rng, pole, 0.07, LOG, sides=7, taper=0.8, cap_col=LOG_TIP)
    tube(bm, rng, [V((-0.18, 0, 3.05)), V((1.05, 0, 3.0))], 0.05, LOG, sides=6, cap_col=LOG_TIP)
    lash(bm, rng, V((0.0, 0, 3.04)), V((0, 0, 1)), 0.1)
    lash(bm, rng, V((0.0, 0, 0.35)), V((0, 0, 1)), 0.1)
    # torn red cloth: a grid with a ragged bottom, a little wind in it
    cols, rows = 5, 5
    grid = []
    for i in range(rows):
        row = []
        for j in range(cols):
            x = 0.32 + j / (cols - 1) * 0.6
            t = i / (rows - 1)
            z = 2.98 - t * (1.15 + (0.22 if j % 2 else 0.0) * (i == rows - 1))
            y = -0.015 + 0.08 * math.sin(j * 1.3 + t * 2.0) * t
            row.append(V((x, y, z)))
        grid.append(row)
    sheet(bm, rng, grid, CLOTH)
    for x in (0.34, 0.9):
        lash(bm, rng, V((x, 0, 3.0)), V((1, 0, 0)), 0.07)
    for k in range(5):
        a = k / 5 * math.tau
        hull(bm, rng, V((math.cos(a) * 0.24, math.sin(a) * 0.24, 0.05)), (0.11, 0.1, 0.08), npts=9, col=STONE)
    return finish("Pal_Banner", bm, mats)


# --- den ---------------------------------------------------------------------------------------

def cave(mats):
    rng = random.Random(221)
    bm = bmesh.new()
    # the dark hole: an arch-shaped back wall, dark ground inside, dirt spilling out of the mouth
    arch = [V((-0.5, 0.3, 0.02)), V((0.5, 0.3, 0.02)), V((0.55, 0.3, 0.6)), V((0.3, 0.3, 0.95)), V((-0.3, 0.3, 0.95)),
            V((-0.55, 0.3, 0.6))]
    paint(bm, bm.faces.new([bm.verts.new(p) for p in arch]), DARK)
    inner = [V((-0.6, 0.3, 0.021)), V((0.6, 0.3, 0.021)), V((0.6, -0.4, 0.021)), V((-0.6, -0.4, 0.021))]
    paint(bm, bm.faces.new([bm.verts.new(p) for p in inner]), DARK * 1.8)
    floor = [V((math.cos(a) * 0.9, -0.75 + math.sin(a) * 0.55, 0.02)) for a in (k / 9 * math.tau for k in range(9))]
    paint(bm, bm.faces.new([bm.verts.new(p) for p in floor]), DIRT)
    # big boulders in a horseshoe round the mouth (walls as high as the roof), smaller ones in front
    walls = [(-1.15, -0.2, 0.62), (-0.95, 0.55, 0.66), (-0.3, 0.95, 0.7), (0.4, 0.95, 0.7), (1.0, 0.55, 0.66),
             (1.15, -0.2, 0.62)]
    for x, y, r in walls:
        hull(bm, rng, V((x, y, r * 0.8)), (r, r * 0.9, r * 0.85), npts=16, col=ROCK, moss=0.35)
    for x, y, r in ((-1.0, -0.8, 0.36), (1.0, -0.8, 0.38), (-1.55, 0.3, 0.4), (1.55, 0.3, 0.42)):
        hull(bm, rng, V((x, y, r * 0.75)), (r, r * 0.9, r * 0.8), npts=14, col=ROCK, moss=0.3)
    # two flat slabs resting on the walls make the roof over the mouth
    hull(bm, rng, V((-0.45, 0.25, 1.22)), (0.95, 0.8, 0.24), npts=16, col=ROCK * 1.06, moss=0.4, flat_bottom=False)
    hull(bm, rng, V((0.5, 0.3, 1.28)), (0.85, 0.75, 0.22), npts=16, col=ROCK * 1.06, moss=0.4, flat_bottom=False)
    for _ in range(6):
        p = V((rng.uniform(-0.8, 0.8), rng.uniform(-1.2, -0.5), 0.04))
        hull(bm, rng, p, (0.08, 0.07, 0.05), npts=8, col=ROCK)
    return finish("Den_Cave", bm, mats)


def bone(bm, rng, a, b, r=0.04):
    tube(bm, rng, [a, b], r, BONE, sides=5, caps=(False, False))
    for p in (a, b):
        d = (b - a).normalized()
        s = d.cross(V((0, 0, 1))).normalized()
        for o in (-1, 1):
            hull(bm, rng, p + s * o * r * 0.9 + (d * r * 0.5 if p == b else -d * r * 0.5), (r * 1.2, r * 1.2, r * 1.1),
                 npts=8, col=BONE, flat_bottom=False, var=0.03)


def bones(mats):
    rng = random.Random(222)
    bm = bmesh.new()
    # spine with vertebrae, ribs arching down to the ground on both sides
    spine = [V((-0.55 + k * 0.17, 0.0, 0.42 + 0.06 * math.sin(k * 0.6))) for k in range(8)]
    for p in spine:
        box(bm, rng, p, (0.1, 0.12, 0.1), BONE)
        box(bm, rng, p + V((0, 0, 0.09)), (0.05, 0.04, 0.12), BONE)
    tube(bm, rng, spine, 0.035, BONE, sides=5)
    for k in range(1, 7):
        p = spine[k]
        for side in (-1, 1):
            pts = []
            for i in range(5):
                t = i / 4
                a = t * math.pi * 0.58
                size = 1.0 - 0.12 * abs(k - 3.5)
                pts.append(p + V((0.03 * t, side * math.sin(a) * 0.48 * size, (-t * 0.42 + 0.1 * math.sin(a)) * size)))
            tube(bm, rng, pts, 0.042, BONE, sides=4, taper=0.6)
    bone(bm, rng, V((-0.95, -0.55, 0.05)), V((-0.35, -0.75, 0.05)))
    bone(bm, rng, V((0.2, -0.75, 0.05)), V((0.8, -0.5, 0.05)))
    bone(bm, rng, V((-0.9, 0.55, 0.05)), V((-0.4, 0.7, 0.05)))
    bone(bm, rng, V((0.55, 0.6, 0.04)), V((0.8, 0.5, 0.04)), r=0.03)
    hull(bm, rng, V((0.85, 0.15, 0.07)), (0.08, 0.08, 0.07), npts=10, col=BONE, var=0.03)
    return finish("Den_Bones", bm, mats)


def nest(mats):
    rng = random.Random(223)
    bm = bmesh.new()
    base = [bm.verts.new(V((math.cos(a) * 0.62, math.sin(a) * 0.62, 0.03))) for a in (k / 12 * math.tau for k in range(12))]
    paint(bm, bm.faces.new(base), STRAW_DARK * 0.8)
    # the rim: a thick ring of straw lumps
    for k in range(10):
        a = k / 10 * math.tau + rng.uniform(-0.1, 0.1)
        hull(bm, rng, V((math.cos(a) * 0.72, math.sin(a) * 0.72, 0.12)), (0.3, 0.3, 0.16), npts=12,
             col=STRAW_DARK * 1.05, flat_bottom=True)
    # straw blades lying round the rim (along it, a little outwards) and loose in the hollow
    for k in range(130):
        a = rng.uniform(0, math.tau)
        rim = rng.random() < 0.75
        r = rng.uniform(0.55, 0.98) if rim else rng.uniform(0.0, 0.42)
        out = V((math.cos(a), math.sin(a), 0))
        tang = V((-math.sin(a), math.cos(a), 0))
        if rim:
            z = 0.12 + 0.14 * math.cos((r - 0.75) / 0.25 * math.pi / 2) ** 2
            d = (tang * rng.choice((-1, 1)) + out * rng.uniform(-0.2, 0.6) + V((0, 0, rng.uniform(-0.1, 0.25)))).normalized()
            length = rng.uniform(0.25, 0.42)
        else:
            z = 0.05
            b = rng.uniform(0, math.tau)
            d = V((math.cos(b), math.sin(b), 0.05)).normalized()
            length = rng.uniform(0.2, 0.32)
        root = V((math.cos(a) * r, math.sin(a) * r, z))
        side = d.cross(V((0, 0, 1))).normalized() * 0.028
        f = bm.faces.new([bm.verts.new(p) for p in (root - side, root + side, root + d * length)])
        paint(bm, f, (STRAW if rng.random() < 0.65 else STRAW_DARK) * rng.uniform(0.9, 1.12))
    for k in range(5):
        a = k / 5 * math.tau + rng.uniform(-0.3, 0.3)
        p = V((math.cos(a) * 0.78, math.sin(a) * 0.78, 0.26))
        d = V((-math.sin(a), math.cos(a), 0)) * 0.45
        tube(bm, rng, [p - d + V((0, 0, -0.08)), p + d], 0.03, STICK, sides=4)
    return finish("Den_Nest", bm, mats)


KITS = {
    "camp": [tent, campfire, crate, barrel, bench, rack],
    "palisade": [lambda m: palisade(m, "Pal_Wall_1", 207, 10), lambda m: palisade(m, "Pal_Wall_2", 208, 10),
                 lambda m: palisade(m, "Pal_Short", 209, 4, cut_end=True), tower, banner],
    "den": [cave, bones, nest],
}


def main():
    for kit, builds in KITS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = (gf.material("Wood"), bpy.data.materials.new("Glow"))
        for build in builds:
            o = build(mats)
            print("%-12s tris: %d" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)))
        os.makedirs(os.path.abspath(OUT), exist_ok=True)
        path = os.path.join(OUT, kit + ".glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_colors=True,
                                  export_normals=True, export_texcoords=False, export_apply=True)
        print("wrote", path)


if __name__ == "__main__":
    main()
