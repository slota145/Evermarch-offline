"""Large rock formations (landmarks that ore and quarry nodes gather round), five shapes in two variants,
each in four skins: plain grey, mossy (forest, swamp), snowy (snow mountains), sandstone (desert).

Run headless:  blender -b -P tools/models/gen_big_rocks.py -- [out_dir] [name]

One glb per shape, variant k (1..2) and skin: <Name>_k.glb, <Name>_Moss_k.glb, <Name>_Snow_k.glb, <Name>_Sand_k.glb.
Vertex colours "Col" (sRGB), flat shaded, no textures, Z up, base at z=0, real size in metres (a person is 1.8).
Reference: concept-art/referencje/ref_duze_skaly.jpg. Shapes: Boulder, Cluster, Crag, Ledge, Ridge.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_biome_details as gd  # noqa: E402  (shade, paint_all, lump, mound, slab)
import gen_ore_node as go  # noqa: E402  (hull)
import gen_trees as gt  # noqa: E402  (polar)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/rocks_big"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
UP = V((0, 0, 1))

GREY = (V((0.30, 0.31, 0.34)), V((0.47, 0.48, 0.51)), V((0.62, 0.63, 0.65)))
MOSSY = (V((0.27, 0.29, 0.28)), V((0.42, 0.44, 0.42)), V((0.56, 0.58, 0.55)))
COLD = (V((0.28, 0.30, 0.34)), V((0.44, 0.46, 0.50)), V((0.58, 0.60, 0.64)))
SANDSTONE = (V((0.55, 0.49, 0.42)), V((0.71, 0.65, 0.56)), V((0.81, 0.76, 0.67)))
SKINS = {"": GREY, "Moss": MOSSY, "Snow": COLD, "Sand": SANDSTONE}
MOSS = (V((0.20, 0.36, 0.10)), V((0.33, 0.51, 0.15)), V((0.47, 0.65, 0.23)))
SNOW = (V((0.60, 0.67, 0.78)), V((0.78, 0.82, 0.88)), V((0.88, 0.90, 0.93)))
SAND = (V((0.62, 0.57, 0.48)), V((0.78, 0.73, 0.63)), V((0.86, 0.82, 0.73)))


def rock(bm, rng, centre, rx, ry, h, points=14, rough=0.16, yaw=0.0, lean=(0.0, 0.0), flat=1.0):
    """A big faceted rock standing on the ground: few points, so the facets stay large. flat < 1 cuts the top."""
    c, s = math.cos(yaw), math.sin(yaw)
    rot = rng.uniform(0, math.tau)
    pts = []
    for i in range(points):
        z = 1.0 - (i + 0.5) / points * 1.05
        a = rot + i * 2.39996
        q = math.sqrt(max(0.0, 1.0 - z * z)) * rng.uniform(1.0 - rough, 1.0 + rough)
        zz = min(flat, max(0.0, z * rng.uniform(1.0 - rough, 1.0 + rough)))
        x, y = math.cos(a) * q * rx + lean[0] * zz, math.sin(a) * q * ry + lean[1] * zz
        pts.append(centre + V((x * c - y * s, x * s + y * c, zz * h)))
    for i in range(6):
        a = rot + i * math.tau / 6
        x, y = math.cos(a) * rx * rng.uniform(0.82, 1.0), math.sin(a) * ry * rng.uniform(0.82, 1.0)
        pts.append(centre + V((x * c - y * s, x * s + y * c, -0.05)))
    return go.hull(bm, pts)


def spire(bm, rng, centre, r, h, lean, sides=6):
    """A pointed tooth of rock: an angular column tapering to an off-centre tip."""
    rot = rng.uniform(0, math.tau)
    pts = [centre + lean + V((rng.uniform(-0.1, 0.1) * r, rng.uniform(-0.1, 0.1) * r, h))]
    for t, k in ((0.0, 1.0), (0.35, 0.88), (0.7, 0.55)):
        for i in range(sides):
            a = rot + i * math.tau / sides + rng.uniform(-0.25, 0.25)
            q = r * k * rng.uniform(0.82, 1.12)
            pts.append(centre + lean * t + V((math.cos(a) * q, math.sin(a) * q, t * h * rng.uniform(0.92, 1.08) - (0.05 if t == 0 else 0.0))))
    return go.hull(bm, pts)


class Build:
    """Collects the masses of one formation so a skin can dress them afterwards (moss, snow, sand)."""

    def __init__(self, seed, pal):
        self.rng = random.Random(seed)
        self.bm = bmesh.new()
        self.pal = pal
        self.tops = []  # (centre of the top, radius x, radius y, yaw) of every mass worth dressing
        self.reach = 0.0

    def paint(self, faces, k=1.0):
        gd.paint_all(self.bm, faces, self.pal, self.rng, 0.07, 0.5, k * self.rng.uniform(0.93, 1.06))

    def rock(self, centre, rx, ry, h, points=14, rough=0.16, yaw=0.0, lean=(0.0, 0.0), flat=1.0):
        self.paint(rock(self.bm, self.rng, centre, rx, ry, h, points, rough, yaw, lean, flat))
        c, s = math.cos(yaw), math.sin(yaw)
        lx, ly = lean[0] * flat, lean[1] * flat
        if rx > 0.45:
            self.tops.append((centre + V((lx * c - ly * s, lx * s + ly * c, h * min(flat, 0.92))), rx * 0.62, ry * 0.62, yaw))
        self.reach = max(self.reach, math.hypot(centre.x, centre.y) + max(rx, ry))

    def pebbles(self, count, r0, r1, size=(0.12, 0.26)):
        for _ in range(count):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(*size)
            self.paint(rock(self.bm, self.rng, gt.polar(a, self.rng.uniform(r0, r1), 0.0), r, r * 0.85, r * 1.3, 9, 0.2), 0.96)


def boulder(b):
    """One massive rounded boulder with two smaller ones against its foot."""
    rng = b.rng
    rx, ry, h = rng.uniform(1.45, 1.6), rng.uniform(1.25, 1.4), rng.uniform(2.3, 2.6)
    b.rock(V((0, 0, 0)), rx, ry, h, 20, 0.13, rng.uniform(0, 3))
    a = rng.uniform(0, math.tau)
    for k, da in enumerate((0.0, rng.uniform(1.6, 2.3))):
        r = rng.uniform(0.55, 0.75) * (1.0 - k * 0.15)
        b.rock(gt.polar(a + da, rx * 0.95, 0.0), r, r * 0.9, r * 1.5, 12, 0.16, rng.uniform(0, 3))
    b.pebbles(3, rx * 1.1, rx * 1.4)


def cluster(b):
    """Three tall boulders of different heights leaning together, small ones at their feet."""
    rng = b.rng
    spin = rng.uniform(0, math.tau)
    for i, (h, r) in enumerate(((3.0, 0.95), (2.4, 0.9), (2.1, 0.85))):
        a = spin + i * math.tau / 3 + rng.uniform(-0.2, 0.2)
        at = gt.polar(a, rng.uniform(0.7, 0.85), 0.0)
        inward = -at.normalized() * rng.uniform(0.15, 0.3)
        b.rock(at, r * rng.uniform(0.95, 1.08), r * rng.uniform(0.8, 0.92), h * rng.uniform(0.94, 1.06), 16, 0.13, a, (0.0, 0.0), 1.0)
        b.tops[-1] = (b.tops[-1][0] + inward * 0.0, b.tops[-1][1], b.tops[-1][2], b.tops[-1][3])
    for i in range(4):
        a = spin + i * math.tau / 4 + rng.uniform(0.3, 0.9)
        r = rng.uniform(0.4, 0.6)
        b.rock(gt.polar(a, rng.uniform(1.5, 1.75), 0.0), r, r * 0.9, r * 1.5, 11, 0.18, rng.uniform(0, 3))
    b.pebbles(3, 1.9, 2.2)


def crag(b):
    """A jagged crag: one sharp spire with lower teeth crowding its foot."""
    rng = b.rng
    h = rng.uniform(4.2, 4.7)
    b.paint(spire(b.bm, rng, V((0, 0, 0)), rng.uniform(0.95, 1.1), h, gt.polar(rng.uniform(0, 6), 0.25, 0.0), 7))
    count = rng.choice((7, 8))
    spin = rng.uniform(0, math.tau)
    for i in range(count):
        a = spin + i * math.tau / count + rng.uniform(-0.25, 0.25)
        inner = i % 2 == 0
        d = rng.uniform(0.75, 0.95) if inner else rng.uniform(1.2, 1.45)
        th = rng.uniform(2.2, 3.0) if inner else rng.uniform(1.0, 1.7)
        b.paint(spire(b.bm, rng, gt.polar(a, d, 0.0), rng.uniform(0.42, 0.55) if inner else rng.uniform(0.3, 0.42), th, gt.polar(a, rng.uniform(0.1, 0.35), 0.0), 5))
        if not inner:
            b.tops.append((gt.polar(a, d + 0.25, 0.25), 0.4, 0.3, a))
    b.reach = 1.8
    b.pebbles(4, 1.6, 1.9, (0.14, 0.24))


def ledge(b):
    """A layered ledge: thick flat slabs stacked like steps, the top one hanging over one side."""
    rng = b.rng
    yaw = rng.uniform(0, math.tau)
    fwd = gt.polar(yaw, 1.0, 0.0)
    z = 0.0
    sizes = [(2.0, 1.5), (1.75, 1.3), (1.45, 1.1), (1.7, 1.15)]
    for i, (rx, ry) in enumerate(sizes[:rng.choice((3, 4, 4))] if False else sizes):
        th = rng.uniform(0.42, 0.56)
        shift = fwd * (-0.25 + i * 0.12 if i < 3 else 0.55) + gt.polar(yaw + 1.57, rng.uniform(-0.15, 0.15), 0.0)
        centre = V((shift.x, shift.y, z + th * 0.5 - (0.06 if i == 0 else 0.0)))
        b.paint(gd.slab(b.bm, rng, centre, rx * rng.uniform(0.95, 1.05), ry * rng.uniform(0.95, 1.05), th, yaw + rng.uniform(-0.25, 0.25), rng.choice((6, 7)), 0.9))
        z += th * 0.94
        if i == 3 or i == 0:
            b.tops.append((V((shift.x, shift.y, z)) - (fwd * rx * 0.55 if i == 0 else V((0, 0, 0))), rx * (0.3 if i == 0 else 0.6), ry * (0.5 if i == 0 else 0.6), yaw))
    for i in range(3):
        a = yaw + rng.uniform(1.0, 5.2)
        th = rng.uniform(0.25, 0.36)
        b.paint(gd.slab(b.bm, rng, gt.polar(a, rng.uniform(2.1, 2.4), th * 0.45), rng.uniform(0.4, 0.6), rng.uniform(0.3, 0.42), th, rng.uniform(0, 3), 5, 0.88), 0.96)
    b.reach = 2.4


def ridge(b):
    """A long low ridge: a broken spine of angular blocks rising towards one end, loose blocks along its side."""
    rng = b.rng
    yaw = rng.uniform(0, math.tau)
    along, across = gt.polar(yaw, 1.0, 0.0), gt.polar(yaw + math.pi / 2, 1.0, 0.0)
    count = 8
    for i in range(count):
        t = i / (count - 1)
        at = along * (-2.3 + t * 4.6) + across * rng.uniform(-0.2, 0.2)
        h = 0.55 + (1.35 * t ** 0.8) * rng.uniform(0.85, 1.1)
        r = 0.5 + 0.4 * t
        b.rock(at, r * rng.uniform(1.0, 1.25), r * rng.uniform(0.75, 0.95), h, 12, 0.2, yaw + rng.uniform(-0.5, 0.5), (rng.uniform(-0.2, 0.2), 0.0), rng.uniform(0.8, 1.0))
    for i in range(6):
        t = rng.uniform(0.1, 1.0)
        side = rng.choice((-1.0, 1.0))
        r = rng.uniform(0.22, 0.4)
        b.rock(along * (-2.3 + t * 4.6) + across * side * rng.uniform(0.95, 1.35), r, r * 0.85, r * 1.3, 9, 0.2, rng.uniform(0, 3))
    b.reach = 2.6


def dress(b, skin, seed):
    """Moss cushions sunk into the tops, snow caps and drifts, or sand banked against the foot."""
    rng = random.Random(seed * 13 + 5)
    if skin == "Moss":
        for top, rx, ry, yaw in b.tops:
            for _ in range(rng.choice((2, 3))):
                off = V((rng.uniform(-0.5, 0.5) * rx, rng.uniform(-0.5, 0.5) * ry, 0.0))
                r = max(rx, ry) * rng.uniform(0.5, 0.75)
                gd.paint_all(b.bm, gd.lump(b.bm, rng, top + off - UP * r * 0.22, r, 0.4, 10, 0.16), MOSS, rng, 0.12, 0.6, rng.uniform(0.9, 1.08))
        for _ in range(5):
            a = rng.uniform(0, math.tau)
            gd.paint_all(b.bm, gd.mound(b.bm, rng, gt.polar(a, b.reach * rng.uniform(0.6, 0.95), 0.0), rng.uniform(0.4, 0.7), rng.uniform(0.3, 0.5), rng.uniform(0.12, 0.2),
                                        9, 0.14, a), MOSS, rng, 0.12, 0.6, 0.94)
    elif skin == "Snow":
        for top, rx, ry, yaw in b.tops:
            gd.paint_all(b.bm, gd.mound(b.bm, rng, top - UP * max(rx, ry) * 0.38, rx * 1.4, ry * 1.4, max(rx, ry) * 0.85, 12, 0.12, yaw), SNOW, rng, 0.05, 0.6)
        for _ in range(5):
            a = rng.uniform(0, math.tau)
            gd.paint_all(b.bm, gd.mound(b.bm, rng, gt.polar(a, b.reach * rng.uniform(0.7, 1.0), 0.0), rng.uniform(0.6, 1.0), rng.uniform(0.45, 0.7), rng.uniform(0.2, 0.34),
                                        10, 0.12, a), SNOW, rng, 0.05, 0.6)
    elif skin == "Sand":
        for _ in range(5):
            a = rng.uniform(0, math.tau)
            gd.paint_all(b.bm, gd.mound(b.bm, rng, gt.polar(a, b.reach * rng.uniform(0.6, 0.95), 0.0), rng.uniform(0.7, 1.1), rng.uniform(0.5, 0.8), rng.uniform(0.14, 0.24),
                                        10, 0.12, a), SAND, rng, 0.06, 0.6)


SHAPES = (("Boulder", boulder, 1101), ("Cluster", cluster, 1111), ("Crag", crag, 1121), ("Ledge", ledge, 1131), ("Ridge", ridge, 1141))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Rock")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, seed in SHAPES:
        if ONLY and ONLY.lower() != name.lower():
            continue
        for k in range(2):
            for skin, pal in SKINS.items():
                b = Build(seed + k, pal)  # the same seed for every skin: same stone, different coat
                build(b)
                dress(b, skin, seed + k)
                bm = b.bm
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
                mesh = bpy.data.meshes.new("%s%s_%d" % (name, "_" + skin if skin else "", k + 1))
                bm.to_mesh(mesh)
                bm.free()
                for p in mesh.polygons:
                    p.use_smooth = False
                mesh.color_attributes.active_color = mesh.color_attributes["Col"]
                mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
                mesh.materials.append(mat)
                obj = bpy.data.objects.new(mesh.name, mesh)
                bpy.context.collection.objects.link(obj)
                print("%-18s tris: %d" % (obj.name, sum(len(p.vertices) - 2 for p in mesh.polygons)))
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB", use_selection=True,
                                          export_yup=True, export_colors=True, export_normals=True, export_texcoords=False, export_apply=True)
                bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
