"""Generates the stone ruins kit.

Reference: concept-art/referencje/ref_ruiny.jpg

Run headless:  blender -b -P tools/models/gen_ruins.py -- [out dir]
Preview:       blender -b -P tools/models/preview_glb.py -- game/assets/models/ruins.glb <sheet.png> Ruin_Arch

Writes <out dir>/ruins.glb and ruins_sand.glb (sandstone for the desert, no moss or ivy;
default game/assets/models). Each object stands on z = 0 around (0, 0),
front towards -Y. Flat shading, vertex colours ("Col", sRGB), one material.
  Ruin_Arch          ~4 m arch of cut blocks, keystone above the ring, right side broken away
  Ruin_Wall          ~3.8 m broken wall, jagged top, end pier on +X, fallen blocks in front
  Ruin_Pillar        column on a square plinth, shaft snapped off at a slant
  Ruin_Pillar_Fallen the same column lying in two pieces
  Ruin_Corner        low L-shaped corner of a building with steps in front
  Ruin_Rubble        a heap of loose blocks
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_camp as gc  # noqa: E402
import gen_fences as gf  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/models"

V = Vector
STONE = V((0.60, 0.59, 0.54))
STONE_DARK = V((0.47, 0.46, 0.42))
MOSS = V((0.42, 0.50, 0.27))
IVY = V((0.30, 0.46, 0.20))
IVY_LIGHT = V((0.44, 0.58, 0.26))
GAP = 0.03
SAND = False  # desert kit: sandstone, no moss or ivy


def paint_block(bm, rng, faces, tone, moss):
    mossy = rng.random() < moss  # the whole top of a block, not single triangles
    for f in faces:
        c = STONE * tone
        if f.normal.z > 0.5 and mossy:
            c = MOSS * rng.uniform(0.88, 1.1)
        gc.paint(bm, f, gc.lit(c, f.normal, rng, 0.03))


def block(bm, rng, centre, size, rot=Matrix(), moss=0.25, tone=None, chamfer=0.06, jitter=0.015):
    """A cut stone block with worn (chamfered) top edges, centre at its middle."""
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    c = min(chamfer, sx * 0.4, sy * 0.4, sz * 0.6)
    pts = []
    for x in (-sx, sx):
        for y in (-sy, sy):
            pts.append(V((x, y, -sz)))
            pts.append(V((x, y, sz - c)))
            pts.append(V((x - math.copysign(c, x), y - math.copysign(c, y), sz)))
    made = [bm.verts.new(centre + rot @ (p + V((rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter),
                                                 rng.uniform(-jitter, jitter))))) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=made)
    for v in [g for g in res["geom_interior"] if isinstance(g, bmesh.types.BMVert)]:
        bm.verts.remove(v)
    faces = [f for f in gc.faces_of(res["geom"]) if f.is_valid]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    paint_block(bm, rng, faces, tone if tone is not None else rng.uniform(0.86, 1.1), moss)
    return faces


def masonry(bm, rng, x0, x1, top, keep, depth=0.62, course=0.36, y=0.0, moss=0.3, axis="x"):
    """Courses of blocks between x0 and x1 (along X, or along Y with axis="y"), up to top(x); keep(x, z)
    says whether a block centre is solid. Returns the block centres."""
    z = 0.0
    row = 0
    placed = []
    while True:
        h = course * rng.uniform(0.85, 1.1)
        x = x0 - (rng.uniform(0.15, 0.3) if row % 2 else 0.0)
        any_block = False
        while x < x1 - 0.1:
            length = rng.uniform(0.42, 0.66)
            a, b = max(x, x0), min(x + length, x1)
            mid = (a + b) / 2
            if b - a > 0.16 and z + h * 0.5 < top(mid) and keep(mid, z + h * 0.5):
                size = (b - a - GAP, depth * rng.uniform(0.94, 1.0), h - GAP)
                centre = V((mid, y + rng.uniform(-0.02, 0.02), z + h / 2))
                if axis == "y":
                    size = (size[1], size[0], size[2])
                    centre = V((y + rng.uniform(-0.02, 0.02), mid, z + h / 2))
                block(bm, rng, centre, size, moss=moss if z + h * 1.5 > top(mid) else 0.05)
                placed.append(centre)
                any_block = True
            x += length
        z += h
        row += 1
        if not any_block and z > 0.5:
            break
    return placed


def ivy(bm, rng, start, normal, length, spread=0.18):
    """A strand of ivy hanging down a wall face from start: small diamond leaves along a wobbly line."""
    if SAND:
        return
    n = normal.normalized()
    side = n.cross(V((0, 0, 1))).normalized()
    p = start.copy()
    steps = int(length / 0.07)
    for i in range(steps):
        p = p + V((0, 0, -0.07)) + side * rng.uniform(-0.035, 0.035)
        for _ in range(2):
            c = p + side * rng.uniform(-spread, spread) * (0.4 + 0.6 * i / steps) + n * rng.uniform(0.015, 0.04)
            s = rng.uniform(0.06, 0.1)
            a = rng.uniform(0, math.tau)
            u = side * math.cos(a) + V((0, 0, 1)) * math.sin(a)
            w = side * -math.sin(a) + V((0, 0, 1)) * math.cos(a)
            quad = [c + u * s, c + w * s * 0.6 + n * 0.02, c - u * s, c - w * s * 0.6 + n * 0.02]
            f = bm.faces.new([bm.verts.new(q) for q in quad])
            col = (IVY_LIGHT if rng.random() < 0.4 else IVY) * rng.uniform(0.85, 1.12)
            gc.paint(bm, f, gc.clamp(col))


def moss_top(bm, rng, centre, size):
    """A thin mossy cushion lying on a top surface."""
    gc.hull(bm, rng, centre, size, npts=10, col=MOSS, flat_bottom=True, var=0.06)


# --- objects -----------------------------------------------------------------------------------

def arch(mats):
    rng = random.Random(301)
    bm = bmesh.new()
    spring, r_in, r_out = 2.35, 0.9, 1.5

    def top(x):
        if x < 0.0:
            return 3.95  # squared fill up to the keystone on the left
        if x < 1.6:
            return 3.3 - x * 0.45 + rng.uniform(-0.15, 0.15)
        # broken right side: the outer masonry steps down
        return 2.4 - (x - 1.6) * 2.6 + rng.uniform(-0.2, 0.2)

    def keep(x, z):
        if abs(x) < r_in + 0.02 and z < spring:
            return False
        if z >= spring - 0.05 and math.hypot(x, z - spring) < r_out + 0.05:
            return False
        return True

    masonry(bm, rng, -1.95, 2.25, top, keep, depth=0.66)
    # voussoirs: wedges round the opening, the keystone taller
    n = 9
    for k in range(n):
        a0 = math.pi - k / n * math.pi
        a1 = math.pi - (k + 1) / n * math.pi
        key = k == n // 2
        ro = r_out + (0.28 if key else 0.0)
        pts = []
        for a in (a0 - 0.012, a1 + 0.012):
            for r in (r_in, ro):
                for yy in (-0.36 if key else -0.34, 0.36 if key else 0.34):
                    pts.append(V((math.cos(a) * r, yy, spring + math.sin(a) * r)))
        if key:  # flat top on the keystone
            for p in pts:
                if p.z > spring + r_out:
                    p.z = spring + ro
        made = [bm.verts.new(p) for p in pts]
        res = bmesh.ops.convex_hull(bm, input=made)
        faces = [f for f in gc.faces_of(res["geom"]) if f.is_valid]
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        paint_block(bm, rng, faces, rng.uniform(0.95, 1.12) * (1.06 if key else 1.0), 0.35)
    # fallen blocks at the broken foot
    for p, s, t in ((V((2.5, -0.35, 0.17)), (0.5, 0.45, 0.34), 0.4), (V((2.35, 0.5, 0.15)), (0.42, 0.38, 0.3), -0.3)):
        block(bm, rng, p, s, rot=Matrix.Rotation(t, 3, "Z") @ Matrix.Rotation(0.12, 3, "X"))
    moss_top(bm, rng, V((-1.2, 0.0, 3.97)), (0.4, 0.28, 0.07))
    ivy(bm, rng, V((-1.55, -0.35, 3.9)), V((0, -1, 0)), 1.1)
    ivy(bm, rng, V((-0.85, -0.35, 3.85)), V((0, -1, 0)), 0.5)
    ivy(bm, rng, V((-1.25, -0.35, 2.4)), V((0, -1, 0)), 0.7)
    return gc.finish("Ruin_Arch", bm, mats)


def wall(mats):
    rng = random.Random(302)
    bm = bmesh.new()
    profile = [(-1.9, 0.75), (-1.3, 1.1), (-0.8, 1.45), (-0.3, 1.1), (0.2, 1.4), (0.8, 1.75), (1.3, 2.05), (1.9, 2.05)]

    def top(x):
        for (xa, za), (xb, zb) in zip(profile, profile[1:]):
            if xa <= x <= xb:
                return za + (zb - za) * (x - xa) / (xb - xa) + rng.uniform(-0.12, 0.12)
        return 0.0

    masonry(bm, rng, -1.9, 1.9, top, lambda x, z: True, depth=0.6)
    for p, s, t, tilt in ((V((-0.1, -0.75, 0.18)), (0.55, 0.42, 0.36), 0.35, 0.18),
                          (V((0.5, -0.82, 0.15)), (0.45, 0.38, 0.3), -0.5, -0.1),
                          (V((0.2, -1.2, 0.13)), (0.36, 0.3, 0.26), 1.1, 0.25)):
        block(bm, rng, p, s, rot=Matrix.Rotation(t, 3, "Z") @ Matrix.Rotation(tilt, 3, "X"))
    ivy(bm, rng, V((1.45, -0.33, 2.0)), V((0, -1, 0)), 1.1)
    ivy(bm, rng, V((-1.25, -0.33, 1.05)), V((0, -1, 0)), 0.8)
    moss_top(bm, rng, V((1.6, 0.0, 2.08)), (0.25, 0.25, 0.06))
    return gc.finish("Ruin_Wall", bm, mats)


def column_rings(bm, rng, rings, sides, col_tone, moss=0.0):
    """Rings [(radius, z or [z per vertex])] joined into a closed column."""
    vs = []
    off = rng.uniform(0, math.tau)
    for r, z in rings:
        ring = []
        for k in range(sides):
            a = off + k / sides * math.tau
            zz = z[k] if isinstance(z, list) else z
            ring.append(bm.verts.new(V((math.cos(a) * r, math.sin(a) * r, zz))))
        vs.append(ring)
    faces = []
    for i in range(len(vs) - 1):
        for k in range(sides):
            faces.append(bm.faces.new((vs[i][k], vs[i][(k + 1) % sides], vs[i + 1][(k + 1) % sides], vs[i + 1][k])))
    faces.append(bm.faces.new(list(reversed(vs[0]))))
    faces.append(bm.faces.new(vs[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        c = STONE * col_tone * rng.uniform(0.96, 1.04)
        if moss and f.normal.z > 0.3 and rng.random() < moss:
            c = MOSS
        gc.paint(bm, f, gc.lit(c, f.normal, rng, 0.03))
    return faces


def snapped_top(rng, sides, z, tilt):
    """Per-vertex heights of a slanted, jagged break."""
    return [z + tilt * math.cos(k / sides * math.tau) + rng.uniform(-0.06, 0.06) for k in range(sides)]


def pillar_parts(bm, rng, shaft_h):
    block(bm, rng, V((0, 0, 0.1)), (0.8, 0.8, 0.2), moss=0.2, tone=1.0, chamfer=0.04)
    column_rings(bm, rng, [(0.36, 0.18), (0.38, 0.24), (0.36, 0.3), (0.31, 0.32), (0.32, 0.38), (0.27, 0.42)], 10, 1.04)
    sides = 10
    column_rings(bm, rng, [(0.26, 0.4), (0.255, 1.1), (0.24, 1.14)], sides, 0.98)
    column_rings(bm, rng, [(0.24, 1.14), (0.25, 1.18), (0.245, shaft_h - 0.2),
                           (0.245, snapped_top(rng, sides, shaft_h, 0.2))], sides, 1.02, moss=0.6)


def pillar(mats):
    rng = random.Random(303)
    bm = bmesh.new()
    pillar_parts(bm, rng, 2.15)
    ivy(bm, rng, V((0.0, -0.27, 1.6)), V((0, -1, 0)), 0.6, spread=0.08)
    return gc.finish("Ruin_Pillar", bm, mats)


def fallen_pillar(mats):
    rng = random.Random(304)
    bm = bmesh.new()
    sides = 10
    for sign, length, rot in ((-1, 1.05, 0.12), (1, 0.95, -0.1)):
        start = len(bm.verts)
        # lying along X: the flared end outside, the broken end in the middle
        column_rings(bm, rng, [(0.32, 0.0), (0.34, 0.1), (0.28, 0.16), (0.26, 0.2), (0.255, length - 0.15),
                               (0.25, snapped_top(rng, sides, length, 0.1))], sides, rng.uniform(0.95, 1.05), moss=0.15)
        bm.verts.ensure_lookup_table()
        verts = [bm.verts[i] for i in range(start, len(bm.verts))]
        # column axis z -> -sign X (flared end out), then turn a little
        tr = Matrix.Translation(V((sign * (length + 0.08), sign * 0.06, 0.3))) @ Matrix.Rotation(rot, 4, "Z") \
            @ Matrix.Rotation(-sign * math.pi / 2, 4, "Y")
        bmesh.ops.transform(bm, matrix=tr, verts=verts)
    # chips between the pieces
    for p in (V((0.0, -0.35, 0.05)), V((0.15, 0.3, 0.04)), V((-0.2, 0.42, 0.04))):
        gc.hull(bm, rng, p, (0.09, 0.08, 0.06), npts=8, col=STONE)
    return gc.finish("Ruin_Pillar_Fallen", bm, mats)


def corner(mats):
    rng = random.Random(305)
    bm = bmesh.new()
    # back wall along X at y = +1.0, stepping down to the right
    masonry(bm, rng, -1.4, 1.4, lambda x: 1.45 - max(0.0, x + 0.2) * 0.55 + rng.uniform(-0.1, 0.1),
            lambda x, z: True, depth=0.5, course=0.32, y=1.05)
    # left wall along Y at x = -1.4 (in front of the back wall), lower towards the front
    masonry(bm, rng, -1.2, 0.8, lambda y: 0.6 + (y + 1.2) * 0.4 + rng.uniform(-0.1, 0.1),
            lambda y, z: True, depth=0.5, course=0.32, y=-1.4, axis="y")
    # floor slabs and three steps down to the front
    for i, (y0, y1, h) in enumerate(((-0.1, 0.8, 0.48), (-0.45, -0.1, 0.33), (-0.8, -0.45, 0.2), (-1.15, -0.8, 0.09))):
        x = -1.15
        while x < 0.9:
            length = rng.uniform(0.4, 0.6)
            b = min(x + length, 0.9 + rng.uniform(-0.2, 0.0) * i)
            if b - x > 0.15:
                block(bm, rng, V(((x + b) / 2, (y0 + y1) / 2, h / 2)), (b - x - GAP, y1 - y0 - GAP, h),
                      moss=0.15, chamfer=0.04)
            x += length
    ivy(bm, rng, V((-0.6, 0.78, 1.45)), V((0, -1, 0)), 0.9)
    ivy(bm, rng, V((0.4, 0.78, 1.0)), V((0, -1, 0)), 0.6)
    ivy(bm, rng, V((-1.13, -0.4, 0.75)), V((1, 0, 0)), 0.5)
    moss_top(bm, rng, V((-1.0, 0.95, 1.5)), (0.3, 0.2, 0.06))
    return gc.finish("Ruin_Corner", bm, mats)


def rubble(mats):
    rng = random.Random(306)
    bm = bmesh.new()
    spots = [(-0.35, -0.2, 0, 0.5), (0.3, -0.25, 0, 0.45), (0.05, 0.3, 0, 0.5), (-0.4, 0.35, 0, 0.36),
             (0.5, 0.3, 0, 0.34), (-0.1, -0.05, 1, 0.45), (0.25, 0.1, 1, 0.38), (0.05, 0.0, 2, 0.34)]
    for x, y, layer, s in spots:
        h = s * 0.62
        block(bm, rng, V((x, y, layer * 0.27 + h / 2 - 0.02)), (s, s * rng.uniform(0.65, 0.85), h),
              rot=Matrix.Rotation(rng.uniform(-0.6, 0.6), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.2, 0.2), 3, "X"),
              moss=0.25)
    for _ in range(5):
        a = rng.uniform(0, math.tau)
        gc.hull(bm, rng, V((math.cos(a) * 0.75, math.sin(a) * 0.7, 0.05)), (0.09, 0.08, 0.06), npts=8, col=STONE)
    return gc.finish("Ruin_Rubble", bm, mats)


BUILDS = [arch, wall, pillar, fallen_pillar, corner, rubble]


def use_sand():
    global SAND, STONE, MOSS
    SAND = True
    STONE = V((0.80, 0.74, 0.64))
    MOSS = V((0.86, 0.79, 0.66))  # wind-blown sand on the tops


def main():
    export("ruins.glb")
    use_sand()
    export("ruins_sand.glb")


def export(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = (gf.material("Stone"), bpy.data.materials.new("Glow"))
    for build in BUILDS:
        o = build(mats)
        dims = o.dimensions
        print("%-20s tris: %4d  size %.2f x %.2f x %.2f" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons),
                                                             dims.x, dims.y, dims.z))
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    path = os.path.join(OUT, name)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_colors=True,
                              export_normals=True, export_texcoords=False, export_apply=True)
    print("wrote", path)


if __name__ == "__main__":
    main()
