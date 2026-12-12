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
    """Collects the chunks of one formation: paints them together (creases between chunks go dark, tops go
    light) and remembers the tops so a skin can dress them afterwards (moss, snow, sand)."""

    def __init__(self, seed, pal, mirror=False):
        self.rng = random.Random(seed)
        self.bm = bmesh.new()
        self.pal = pal
        self.mx = -1.0 if mirror else 1.0  # the second variant is the mirror image with other facets
        self.parts = []  # (faces, index of the chunk they belong to or -1)
        self.chunks = []  # (centre, radii) ellipsoids, for the crease shading
        self.tops = []  # (centre of the top, radius x, radius y, yaw) of every mass worth dressing
        self.reach = 0.0
        self.height = 0.1

    def at(self, x, y, z=0.0):
        return V((x * self.mx, y, z))

    def chunk(self, centre, rx, ry, h, points=14, rough=0.16, yaw=0.0, lean=(0.0, 0.0), flat=1.0, top=False):
        faces = rock(self.bm, self.rng, centre, rx, ry, h, points, rough, yaw, lean, flat)
        self.parts.append((faces, len(self.chunks)))
        self.chunks.append((centre + V((0, 0, h * 0.42 * flat)), V((rx, ry, h * 0.62))))
        if top:
            self.tops.append((centre + V((0, 0, h * min(flat, 0.92))), rx * 0.62, ry * 0.62, yaw))
        self.reach = max(self.reach, math.hypot(centre.x, centre.y) + max(rx, ry) * 0.8)
        self.height = max(self.height, centre.z + h * flat)

    def big(self, x, y, rx, ry, h, bulges=4, front=True):
        """A big rock that is not one smooth lump: a core with smaller chunks grown into its flanks and
        shoulder, so planes break and creases run between them."""
        rng = self.rng
        centre = self.at(x, y)
        self.chunk(centre, rx, ry, h, 18, 0.13, rng.uniform(0, 3), top=True)
        spin = rng.uniform(0, math.tau)
        for k in range(bulges):
            a = spin + k * math.tau / bulges + rng.uniform(-0.35, 0.35)
            if front and math.sin(a) > 0.5:  # the back is hidden from the camera most of the time; keep it plain
                a = -a
            low = k % 2 == 0
            q = rng.uniform(0.5, 0.66)
            off = V((math.cos(a) * rx * rng.uniform(0.5, 0.62), math.sin(a) * ry * rng.uniform(0.5, 0.62), 0.0 if low else h * rng.uniform(0.22, 0.36)))
            self.chunk(centre + off, rx * q, ry * q, h * (rng.uniform(0.55, 0.72) if low else rng.uniform(0.5, 0.62)), 12, 0.17, rng.uniform(0, 3))

    def small(self, x, y, r, tall=1.4):
        rng = self.rng
        centre = self.at(x, y)
        self.chunk(centre, r * rng.uniform(0.95, 1.1), r * rng.uniform(0.8, 0.95), r * tall, 12, 0.18, rng.uniform(0, 3))
        if r > 0.4:
            a = rng.uniform(0, math.tau)
            self.chunk(centre + gt.polar(a, r * 0.6, 0.0), r * 0.6, r * 0.55, r * tall * 0.65, 10, 0.2, rng.uniform(0, 3))

    def raw(self, faces):
        self.parts.append((faces, -1))

    def pebbles(self, count, r0, r1, size=(0.12, 0.24)):
        for _ in range(count):
            a = self.rng.uniform(math.pi, math.tau)  # in front and to the sides
            r = self.rng.uniform(*size)
            self.chunk(gt.polar(a, self.rng.uniform(r0, r1), 0.0), r, r * 0.85, r * 1.3, 9, 0.2)

    def finish(self):
        """Painted light: sun on the facets, lighter towards the top, dark where a face sits in a crease."""
        self.bm.normal_update()
        for faces, own in self.parts:
            tint = self.rng.uniform(0.95, 1.05)
            for f in faces:
                if not f.is_valid:
                    continue
                p = f.calc_center_median()
                crease = 0.0
                for j, (c, r) in enumerate(self.chunks):
                    if j == own:
                        continue
                    d = math.sqrt(((p.x - c.x) / r.x) ** 2 + ((p.y - c.y) / r.y) ** 2 + ((p.z - c.z) / r.z) ** 2)
                    crease = max(crease, min(1.0, (1.14 - d) / 0.4))
                k = (0.9 + 0.18 * min(1.0, p.z / self.height)) * (1.0 - 0.24 * crease) * tint
                gt.paint(self.bm, f, gd.shade(self.pal, f.normal, self.rng, 0.06, 0.5) * k)


def boulder(b):
    """One massive rounded boulder, broken into planes, with two smaller boulders against its foot."""
    rng = b.rng
    b.big(0.0, 0.1, rng.uniform(1.5, 1.6), rng.uniform(1.25, 1.35), rng.uniform(2.35, 2.55), 5)
    b.small(-1.3, -0.95, rng.uniform(0.5, 0.58), 1.35)
    b.small(1.15, -1.05, rng.uniform(0.58, 0.66), 1.4)
    b.small(-0.75, -1.5, 0.2)
    b.pebbles(2, 1.7, 2.0)


def cluster(b):
    """Three tall boulders of different heights leaning together, small ones at their feet."""
    rng = b.rng
    b.big(0.25, 0.55, 0.95, 0.85, rng.uniform(2.9, 3.1), 3)
    b.big(-0.9, -0.2, 0.9, 0.8, rng.uniform(2.25, 2.45), 3)
    b.big(0.85, -0.45, 0.85, 0.75, rng.uniform(2.1, 2.3), 3)
    b.small(-1.55, -0.95, 0.36)
    b.small(-0.1, -1.25, 0.42)
    b.small(1.45, -1.15, 0.38)
    b.small(1.0, -1.6, 0.2)
    b.pebbles(2, 1.9, 2.2, (0.1, 0.18))


def crag(b):
    """A jagged crag: one sharp spire with lower teeth crowding it in tiers."""
    rng = b.rng
    h = rng.uniform(4.3, 4.7)
    b.raw(spire(b.bm, rng, V((0, 0, 0)), rng.uniform(1.0, 1.1), h, b.at(rng.uniform(0.05, 0.2), 0.1), 7))
    b.chunks.append((V((0, 0, h * 0.3)), V((0.95, 0.95, h * 0.45))))
    tiers = ((5, 0.66, 0.82, (2.1, 2.8), (0.4, 0.5)), (7, 1.15, 1.4, (1.3, 1.9), (0.36, 0.46)), (9, 1.75, 2.05, (0.7, 1.15), (0.3, 0.4)))
    for count, d0, d1, heights, radii in tiers:
        spin = rng.uniform(0, math.tau)
        for i in range(count):
            a = spin + i * math.tau / count + rng.uniform(-0.2, 0.2)
            d, th, r = rng.uniform(d0, d1), rng.uniform(*heights), rng.uniform(*radii)
            b.raw(spire(b.bm, rng, gt.polar(a, d, 0.0), r, th, gt.polar(a, rng.uniform(0.1, 0.3), 0.0), 5))
            b.chunks.append((gt.polar(a, d, th * 0.3), V((r, r, th * 0.45))))
            if d0 > 1.7 and i % 3 == 0:
                b.tops.append((gt.polar(a, d + 0.3, 0.25), 0.4, 0.3, a))
    b.reach, b.height = 2.2, h
    b.pebbles(3, 2.2, 2.4, (0.12, 0.2))


def plate(bm, rng, centre, rx, ry, th, yaw, tilt=(0.0, 0.0), points=10):
    """A broken slab of rock: a ragged outline with bitten-out corners, a wedge-shaped thickness, an uneven
    top with a ridge across it and edges knocked off by a different amount at every corner. Returns faces."""
    c, sn = math.cos(yaw), math.sin(yaw)
    bite = {rng.randrange(points), rng.randrange(points)}
    ridge_a = rng.uniform(0, math.pi)
    rings = [[], [], [], []]
    for k in range(points):
        a = k * math.tau / points + rng.uniform(-0.24, 0.24)
        q = rng.uniform(0.62, 0.74) if k in bite else rng.uniform(0.84, 1.12)
        x, y = math.cos(a) * rx * q, math.sin(a) * ry * q
        top = th * (0.5 + tilt[0] * x / rx + tilt[1] * y / ry) + rng.uniform(-0.03, 0.03)
        bot = -th * 0.5 + rng.uniform(-0.02, 0.02)
        belly = bot + (top - bot) * rng.uniform(0.3, 0.6)
        for ring, (inset, z) in zip(rings, ((rng.uniform(0.8, 0.9), bot), (1.0, belly), (rng.uniform(0.93, 0.99), top - rng.uniform(0.03, 0.07)),
                                           (rng.uniform(0.72, 0.86), top))):
            ring.append(bm.verts.new(centre + V(((x * c - y * sn) * inset, (x * sn + y * c) * inset, z))))
    # the top breaks along a line through the middle: one half sits a little higher than the other
    step = rng.uniform(0.03, 0.07)
    for k, v in enumerate(rings[3]):
        d = v.co - centre
        if math.cos(ridge_a) * d.x + math.sin(ridge_a) * d.y > 0:
            v.co.z += step
    mid_top = bm.verts.new(centre + V((rng.uniform(-0.15, 0.15) * rx, rng.uniform(-0.15, 0.15) * ry, th * 0.5 + step * 0.5)))
    mid_bot = bm.verts.new(centre + V((0, 0, -th * 0.5)))
    faces = []
    for k in range(points):
        n = (k + 1) % points
        for lo, hi in ((rings[0], rings[1]), (rings[1], rings[2]), (rings[2], rings[3])):
            faces.append(bm.faces.new((lo[k], lo[n], hi[k])))
            faces.append(bm.faces.new((lo[n], hi[n], hi[k])))
        faces.append(bm.faces.new((mid_top, rings[3][k], rings[3][n])))
        faces.append(bm.faces.new((mid_bot, rings[0][n], rings[0][k])))
    return faces


def ledge(b):
    """A layered ledge: thick broken slabs of different size and thickness stacked askew like steps, each layer
    cracked into pieces, the top one hanging over one side."""
    rng = b.rng
    yaw = 0.2 * b.mx
    fwd = gt.polar(yaw, 1.0, 0.0)
    side = gt.polar(yaw + math.pi / 2, 1.0, 0.0)
    z = 0.0
    layers = [(2.1, 1.5, -0.3, 0.5), (1.8, 1.3, -0.05, 0.36), (1.6, 1.15, 0.1, 0.58), (1.85, 1.2, 0.7, 0.46)]
    for i, (rx, ry, shift, th) in enumerate(layers):
        th *= rng.uniform(0.92, 1.08)
        sgn = 1 if i % 2 == 0 else -1
        # a main slab, a broken-off end beside it and a thin shard wedged at the other end
        pieces = [(-0.14, 0.0, 0.84, 1.0, 1.0, 0.0), (0.62 * sgn, rng.uniform(-0.15, 0.15), 0.46, 0.8, rng.uniform(0.7, 0.9), -0.07),
                  (-0.7 * sgn, rng.uniform(-0.5, -0.2), 0.34, 0.55, rng.uniform(0.45, 0.6), -0.02)]
        for j, (along, across, kx, ky, kt, drop) in enumerate(pieces):
            if j == 2 and i == 3:
                continue
            t = th * kt
            off = fwd * (shift + along * rx) + side * (across * ry + rng.uniform(-0.1, 0.1) - 0.22 * (3 - i))
            centre = V((off.x, off.y, z + t * 0.5 + drop - (0.06 if i == 0 else 0.0)))
            b.raw(plate(b.bm, rng, centre, rx * kx * rng.uniform(0.95, 1.05), ry * ky * rng.uniform(0.9, 1.05), t, yaw + rng.uniform(-0.45, 0.45),
                        (rng.uniform(-0.14, 0.14), rng.uniform(-0.12, 0.12)), rng.choice((9, 10, 11)) if j == 0 else rng.choice((6, 7, 8))))
            b.chunks.append((centre - UP * t * 1.2, V((rx * kx * 0.85, ry * ky * 0.85, t))))  # shades the step below the overhang
        z += th * 0.93
        if i in (0, 3):
            at = fwd * shift - (fwd * rx * 0.6 if i == 0 else V((0, 0, 0)))
            b.tops.append((V((at.x, at.y, z)), rx * (0.3 if i == 0 else 0.6), ry * (0.5 if i == 0 else 0.6), yaw))
    # a small slab lying on the top one and fallen pieces around the foot
    off = fwd * (layers[3][2] - 0.5) + side * 0.25
    b.raw(plate(b.bm, rng, V((off.x, off.y, z + 0.1)), 0.7, 0.5, 0.24, rng.uniform(0, 3), (0.1, 0.0), 7))
    for i in range(4):
        a = yaw + math.pi + rng.uniform(-1.3, 1.3)
        th = rng.uniform(0.22, 0.34)
        b.raw(plate(b.bm, rng, gt.polar(a, rng.uniform(2.0, 2.4), th * 0.45), rng.uniform(0.35, 0.6), rng.uniform(0.28, 0.42), th, rng.uniform(0, 3),
                    (rng.uniform(-0.2, 0.2), 0.0), 6))
    b.reach, b.height = 2.4, z + 0.2


def ridge(b):
    """A long low ridge: a broken spine of blocky rocks climbing towards one end, loose blocks along its side."""
    rng = b.rng
    yaw = 0.5
    along, across = b.at(math.cos(yaw), math.sin(yaw)), b.at(-math.sin(yaw), math.cos(yaw))
    count = 6
    for i in range(count):
        t = i / (count - 1)
        h = (0.45 + 1.5 * t ** 1.25) * rng.uniform(0.92, 1.08)
        r = 0.62 + 0.4 * t
        centre = along * (-2.4 + t * 4.6) + across * rng.uniform(-0.15, 0.15)
        b.chunk(centre, r * rng.uniform(1.0, 1.2), r * rng.uniform(0.8, 0.95), h, 13, 0.2, yaw * b.mx + rng.uniform(-0.4, 0.4), (rng.uniform(-0.15, 0.15), 0.0),
                rng.uniform(0.62, 0.78), top=t > 0.35)
        if t > 0.2:  # a second, lower block on the near side makes the flank step down
            b.chunk(centre - across * r * rng.uniform(0.7, 0.9) + along * rng.uniform(-0.2, 0.2), r * 0.7, r * 0.6, h * rng.uniform(0.5, 0.68), 11, 0.2,
                    rng.uniform(0, 3), flat=rng.uniform(0.75, 0.95))
    for i in range(5):
        t = rng.uniform(0.0, 0.9)
        r = rng.uniform(0.26, 0.42)
        b.chunk(along * (-2.6 + t * 3.4) - across * rng.uniform(0.9, 1.35), r, r * 0.85, r * 1.2, 9, 0.2, rng.uniform(0, 3), flat=0.85)
    b.reach = 2.7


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
                b = Build(seed + k, pal, k == 1)  # the same seed for every skin: same stone, different coat
                build(b)
                b.finish()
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
