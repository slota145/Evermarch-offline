"""Generates the roadside wagon kit.

Reference: concept-art/referencje/ref_woz.jpg

Run headless:  blender -b -P tools/models/gen_wagons.py -- [out dir]
Preview:       blender -b -P tools/models/preview_glb.py -- game/assets/models/wagons.glb <sheet.png> Wagon_Covered

Writes <out dir>/wagons.glb (default game/assets/models). Each object stands on z = 0 around (0, 0),
the wagons' length along Y with the shafts towards -Y (front). Flat shading, vertex colours ("Col", sRGB).
  Wagon_Covered  four-wheeled merchant wagon with a canvas cover, driver's bench and a pole (~5 m with it)
  Wagon_Hay      two-wheeled cart with flared sides and a heap of hay, shafts resting on the ground
  Wagon_Broken   the cart tipped over a lost wheel, broken boards, planks on the ground
  Wagon_Spare    a loose wheel lying flat
  Wagon_Cargo    two sacks, a barrel and a crate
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
WOOD = V((0.53, 0.40, 0.29))
WOOD_DARK = V((0.40, 0.30, 0.22))
WHEEL = V((0.45, 0.34, 0.25))
IRON = V((0.30, 0.29, 0.28))
CANVAS = V((0.86, 0.79, 0.65))
PATCH = V((0.72, 0.64, 0.50))
INSIDE = V((0.17, 0.13, 0.10))
HAY = V((0.90, 0.75, 0.42))
HAY_DARK = V((0.74, 0.58, 0.31))
SACK = V((0.80, 0.74, 0.62))
ROPE = V((0.70, 0.58, 0.40))


def wheel(bm, rng, centre, radius, axis=V((1, 0, 0)), spokes=8, seg=12, width=0.09):
    """A spoked wheel: wooden felloe with an iron tyre, hub and spokes. axis = the axle direction."""
    axis = axis.normalized()
    ref = V((0, 0, 1)) if abs(axis.z) < 0.9 else V((0, 1, 0))
    u = axis.cross(ref).normalized()
    w = axis.cross(u).normalized()

    def at(a, r, side):
        return centre + (u * math.cos(a) + w * math.sin(a)) * r + axis * side * width / 2

    r_in = radius - 0.085
    rings = {}
    for key, r, side in (("oi", radius, -1), ("oo", radius, 1), ("ii", r_in, -1), ("io", r_in, 1)):
        rings[key] = [bm.verts.new(at(k / seg * math.tau, r, side)) for k in range(seg)]
    faces = []
    for k in range(seg):
        n = (k + 1) % seg
        for a, b, col in (("oi", "oo", IRON), ("io", "ii", WHEEL * 0.8), ("oo", "io", WHEEL), ("ii", "oi", WHEEL)):
            f = bm.faces.new((rings[a][k], rings[a][n], rings[b][n], rings[b][k]))
            faces.append((f, col))
    bmesh.ops.recalc_face_normals(bm, faces=[f for f, _ in faces])
    # the felloe ring faces point outwards from its own centre, not from the mesh's: fix by the ring
    for f, col in faces:
        c = f.calc_center_median()
        radial = (c - centre) - axis * (c - centre).dot(axis)
        if col == IRON and f.normal.dot(radial) < 0:
            f.normal_flip()
        gc.paint(bm, f, gc.lit(col * rng.uniform(0.94, 1.06), f.normal))
    # iron tyre edge: a thin dark band on both sides
    gc.tube(bm, rng, [centre - axis * 0.11, centre + axis * 0.11], 0.1, WOOD_DARK, sides=8, cap_col=IRON)
    for k in range(spokes):
        a = k / spokes * math.tau + 0.2
        gc.tube(bm, rng, [at(a, 0.09, 0), at(a, r_in + 0.01, 0)], 0.024, WHEEL, sides=4, caps=(False, False))


def plank(bm, rng, a, b, width, thick, col=WOOD, up=V((0, 0, 1))):
    """A board from a to b, `width` across along up."""
    d = b - a
    length = d.length
    x = d.normalized()
    z = up - x * up.dot(x)
    z.normalize()
    y = z.cross(x)
    rot = Matrix((x, y, z)).transposed()
    return gc.box(bm, rng, (a + b) / 2, (length, thick, width), col * rng.uniform(0.9, 1.1), rot)


def cart_box(bm, rng, half_w, y0, y1, floor, height, flare=0.0, boards=3, stakes=3, broken=None):
    """An open plank box: floor, two flared sides, front and back boards, stakes outside.
    broken: side (-1 / 1) whose upper boards end short with a gap."""
    plank(bm, rng, V((0, y0, floor)), V((0, y1, floor)), half_w * 2, 0.07, WOOD_DARK, up=V((1, 0, 0)))
    bh = height / boards
    for side in (-1, 1):
        for i in range(boards):
            z = floor + bh * (i + 0.5)
            x = side * (half_w + flare * (z - floor))
            a, b = V((x, y0, z)), V((x, y1, z))
            if broken == side and i >= boards - 2:
                cut = rng.uniform(0.35, 0.55)
                b = a.lerp(b, cut)
                c2 = V((x, y0, z)).lerp(V((x, y1, z)), cut + 0.25)
                plank(bm, rng, c2, V((x, y1, z)), bh - 0.03, 0.05, up=V((-side * flare, 0, 1)))
            plank(bm, rng, a, b, bh - 0.03, 0.05, up=V((-side * flare, 0, 1)))
        for k in range(stakes):
            y = y0 + (k + 0.5) / stakes * (y1 - y0) if stakes > 1 else (y0 + y1) / 2
            for yy in (y,):
                bot = V((side * (half_w + 0.04), yy, floor - 0.05))
                top = V((side * (half_w + 0.04 + flare * height), yy, floor + height + 0.05))
                plank(bm, rng, bot, top, 0.08, 0.07, WOOD_DARK, up=V((0, 1, 0)))
    for y in (y0, y1):
        for i in range(boards):
            z = floor + bh * (i + 0.5)
            w = half_w + flare * (z - floor)
            plank(bm, rng, V((-w, y, z)), V((w, y, z)), bh - 0.03, 0.05, up=V((0, 0, 1)))


def covered(mats):
    rng = random.Random(401)
    bm = bmesh.new()
    hw, y0, y1, floor = 0.66, -1.3, 1.3, 0.72
    cart_box(bm, rng, hw, y0, y1, floor, 0.5, boards=3, stakes=4)
    # axles and four wheels, the rear ones bigger
    for y, r in ((-0.85, 0.45), (0.85, 0.56)):
        gc.tube(bm, rng, [V((-0.82, y, r)), V((0.82, y, r))], 0.05, WOOD_DARK, sides=5)
        for side in (-1, 1):
            wheel(bm, rng, V((side * 0.8, y, r)), r)
        plank(bm, rng, V((0, y, r + 0.05)), V((0, y, floor - 0.04)), 0.2, 0.1, WOOD_DARK, up=V((1, 0, 0)))
    # canvas over hoops: a half-ellipse section along Y, sagging between the hoops
    hoops = [-1.22, -0.6, 0.0, 0.6, 1.22]
    top, base = 2.3, floor + 0.48
    arc = 8

    def section(t, y, sag=0.0):
        a = math.pi * t
        r = 1.0 - sag
        return V((-math.cos(a) * (hw + 0.04) * r, y, base + math.sin(a) * (top - base) * r))

    grid = []
    for i in range(arc + 1):
        row = []
        for j in range(9):
            y = hoops[0] + (hoops[-1] - hoops[0]) * j / 8
            sag = 0.035 if j % 2 else 0.0
            row.append(section(i / arc, y, sag * math.sin(math.pi * i / arc)))
        grid.append(row)
    gc.sheet(bm, rng, grid, CANVAS)
    for y in hoops:  # hoop ribs on the canvas
        pts = [section(i / arc, y) * 1.0 + V((0, 0, 0)) for i in range(arc + 1)]
        pts = [V((p.x * 1.04, p.y, base + (p.z - base) * 1.03)) for p in pts]
        gc.tube(bm, rng, pts, 0.035, CANVAS * 0.88, sides=4, caps=(False, False))
    for _ in range(3):  # patches
        i, j = rng.randint(2, arc - 3), rng.randint(1, 6)
        p = grid[i][j]
        dz = (grid[i + 1][j] - p) * 0.9
        dy = V((0, 0.28, 0))
        n = V((p.x, 0, p.z - base)).normalized() * 0.012
        gc.sheet(bm, rng, [[p + n, p + n + dy], [p + n + dz, p + n + dy + dz]], PATCH)
    # back closed, front opening dark inside an arched rim
    back = [bm.verts.new(section(i / arc, hoops[-1])) for i in range(arc + 1)]
    gc.paint(bm, bm.faces.new(back), gc.lit(CANVAS * 0.9, V((0, 1, 0))))
    front = [bm.verts.new(section(i / arc, hoops[0] + 0.03) * 1.0 + V((0, 0, 0))) for i in range(arc + 1)]
    for v in front:
        v.co = V((v.co.x * 0.8, v.co.y, base + (v.co.z - base) * 0.86))
    gc.paint(bm, bm.faces.new(front), INSIDE)
    # driver's bench on two posts at the front of the box
    for x in (-0.5, 0.5):
        plank(bm, rng, V((x, y0 - 0.16, floor + 0.02)), V((x, y0 - 0.16, floor + 0.58)), 0.08, 0.08, WOOD_DARK)
    plank(bm, rng, V((-0.62, y0 - 0.16, floor + 0.6)), V((0.62, y0 - 0.16, floor + 0.6)), 0.3, 0.07, WOOD,
          up=V((0, 1, 0)))
    # pole with a crossbar, braces to the front axle
    plank(bm, rng, V((0, -0.85, 0.5)), V((0, -3.05, 0.42)), 0.11, 0.1, WOOD, up=V((1, 0, 0)))
    for side in (-1, 1):
        plank(bm, rng, V((side * 0.55, -0.85, 0.48)), V((0, -1.8, 0.47)), 0.08, 0.07, WOOD_DARK, up=V((0, 0, 1)))
    plank(bm, rng, V((-0.35, -2.95, 0.43)), V((0.35, -2.95, 0.43)), 0.08, 0.08, WOOD_DARK)
    return gc.finish("Wagon_Covered", bm, mats)


def hay_cart(bm, rng, broken=None, hay=True):
    hw, y0, y1, floor = 0.56, -0.85, 0.85, 0.62
    cart_box(bm, rng, hw, y0, y1, floor, 0.46, flare=0.3, boards=3, stakes=2, broken=broken)
    gc.tube(bm, rng, [V((-0.74, 0.05, 0.6)), V((0.74, 0.05, 0.6))], 0.05, WOOD_DARK, sides=5)
    wheels = []
    for side in (-1, 1):
        if broken != side:
            wheel(bm, rng, V((side * 0.72, 0.05, 0.6)), 0.6, spokes=8)
    # shafts from under the box to the ground in front (snapped short on a broken cart), a prop leg at the back
    for side in (-1, 1):
        tip = V((side * 0.3, -2.15, 0.05))
        start = V((side * 0.42, y1 - 0.1, floor - 0.06))
        if broken is not None:
            tip = start.lerp(tip, 0.62 if side == 1 else 0.5)
        plank(bm, rng, start, tip, 0.08, 0.08, WOOD_DARK, up=V((1, 0, 0)))
    if broken is None:
        plank(bm, rng, V((0, y1 - 0.05, floor)), V((0, y1 + 0.05, 0.0)), 0.08, 0.08, WOOD_DARK, up=V((1, 0, 0)))
    if hay:
        gc.hull(bm, rng, V((0, 0, floor + 0.42)), (0.6, 0.86, 0.48), npts=26, col=HAY, flat_bottom=True, var=0.04)
        for _ in range(70):  # straws lying on the heap
            a = rng.uniform(0, math.tau)
            rr = rng.uniform(0.0, 1.0)
            p = V((math.cos(a) * 0.55 * rr, math.sin(a) * 0.8 * rr, floor + 0.46 + 0.42 * (1 - rr * rr) ** 0.5))
            d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 0.3))).normalized() * rng.uniform(0.16, 0.3)
            s = d.cross(V((0, 0, 1))).normalized() * 0.02
            f = bm.faces.new([bm.verts.new(q) for q in (p - s, p + s, p + d)])
            gc.paint(bm, f, (HAY if rng.random() < 0.6 else HAY_DARK) * rng.uniform(0.92, 1.1))
    return wheels


def hay(mats):
    rng = random.Random(402)
    bm = bmesh.new()
    hay_cart(bm, rng)
    return gc.finish("Wagon_Hay", bm, mats)


def broken(mats):
    rng = random.Random(403)
    bm = bmesh.new()
    hay_cart(bm, rng, broken=-1, hay=False)
    # tipped onto the side that lost its wheel: turn about the remaining wheel's foot
    pivot = V((0.72 + 0.6, 0, 0))
    rot = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(-13), 4, "Y") @ Matrix.Translation(-pivot)
    bmesh.ops.transform(bm, matrix=rot, verts=list(bm.verts))
    # planks fallen off, a broken spoke and the hub of the lost wheel
    for p, a, ln in ((V((-1.15, -0.4, 0.03)), 0.4, 0.9), (V((-1.05, 0.55, 0.06)), -0.3, 0.75),
                     (V((-1.5, 0.05, 0.03)), 1.3, 0.6)):
        d = V((math.cos(a), math.sin(a), 0)) * ln / 2
        plank(bm, rng, p - d, p + d + V((0, 0, 0.04)), 0.14, 0.045, WOOD)
    gc.tube(bm, rng, [V((-0.9, -0.95, 0.1)), V((-0.9, -0.95, 0.24))], 0.1, WOOD_DARK, sides=8, cap_col=IRON)
    gc.tube(bm, rng, [V((-0.8, -1.05, 0.05)), V((-0.35, -1.25, 0.04))], 0.025, WHEEL, sides=4)
    return gc.finish("Wagon_Broken", bm, mats)


def loose_wheel(mats):
    rng = random.Random(404)
    bm = bmesh.new()
    wheel(bm, rng, V((0, 0, 0.06)), 0.58, axis=V((0.05, 0.08, 1)))
    return gc.finish("Wagon_Spare", bm, mats)


def sack(bm, rng, base, size, lean=V((0, 0, 0))):
    """A pear-shaped sack tied at the neck: a wide body and a narrower top part."""
    gc.hull(bm, rng, base + V((0, 0, size * 0.3)), (size * 0.52, size * 0.44, size * 0.34), npts=18, col=SACK,
            flat_bottom=True, var=0.05)
    gc.hull(bm, rng, base + V((0, 0, size * 0.55)) + lean * 0.5, (size * 0.36, size * 0.3, size * 0.25), npts=14,
            col=SACK * 0.97, flat_bottom=False, var=0.04)
    neck = base + V((0, 0, size * 0.7)) + lean
    gc.tube(bm, rng, [neck, neck + V((0, 0, 0.09)) + lean * 0.5], 0.07, SACK * 0.92, sides=6)
    gc.tube(bm, rng, [neck - V((0, 0, 0.015)), neck + V((0, 0, 0.025))], 0.085, ROPE, sides=6)
    gc.hull(bm, rng, neck + V((0, 0, 0.13)) + lean * 0.6, (0.09, 0.08, 0.06), npts=8, col=SACK * 0.95, var=0.03)


def merge(bm, obj, matrix):
    """Adds another generated object's mesh (with its colours) to bm, then removes it."""
    obj.data.transform(matrix)
    bm.from_mesh(obj.data)
    bpy.data.objects.remove(obj)


def cargo(mats):
    rng = random.Random(405)
    bm = bmesh.new()
    merge(bm, gc.barrel(mats), Matrix.Translation(V((0.05, 0.25, 0))) @ Matrix.Scale(0.85, 4))
    merge(bm, gc.crate(mats), Matrix.Translation(V((0.62, 0.05, 0))) @ Matrix.Rotation(0.3, 4, "Z") @ Matrix.Scale(0.72, 4))
    sack(bm, rng, V((-0.5, -0.05, 0)), 0.62, V((-0.04, -0.03, 0)))
    sack(bm, rng, V((-0.3, -0.42, 0)), 0.55, V((0.03, -0.05, 0)))
    return gc.finish("Wagon_Cargo", bm, mats)


BUILDS = [covered, hay, broken, loose_wheel, cargo]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = (gf.material("Wood"), bpy.data.materials.new("Glow"))
    for build in BUILDS:
        o = build(mats)
        d = o.dimensions
        print("%-14s tris: %4d  size %.2f x %.2f x %.2f" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons),
                                                             d.x, d.y, d.z))
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    path = os.path.join(OUT, "wagons.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_colors=True,
                              export_normals=True, export_texcoords=False, export_apply=True)
    print("wrote", path)


if __name__ == "__main__":
    main()
