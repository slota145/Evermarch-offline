"""Ore nodes per tier (T1 copper ...), each with its three mining stages.

Run headless:  blender -b -P tools/models/gen_node_ores.py -- [out_dir] [species]

Per species and variant k (1..3), one glb each (vertex colours "Col", sRGB, flat shaded, no textures):
  <Species>_k.glb        full node: rock mound with veins and every nugget
  <Species>_Half_k.glb   half mined: the big top nuggets are gone, fresh pale rock where they were
  <Species>_Empty_k.glb  mined out: a low ring of rock around a shallow crater, a few chips
Z up, base at z=0. game/data/visuals.json "node_models" maps ore_t<N> to these (models / half / stumps).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ore_node as go  # noqa: E402  (hull, rock_block)
import gen_trees as gt  # noqa: E402  (paint, polar, SUN)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/ores"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector


def shade(pal, normal, jitter, rng, top=0.5):
    """Painted light like the trees: towards sun / sky -> light, undersides -> dark."""
    k = top * normal.z + (1.0 - top) * normal.dot(gt.SUN) + rng.uniform(-jitter, jitter)
    k = max(-1.0, min(1.0, k))
    return pal[1].lerp(pal[2], k) if k > 0.0 else pal[1].lerp(pal[0], -k)


def nugget(bm, rng, centre, r, squash=0.85, points=14):
    """A faceted, roughly round lump of metal (convex hull of a jittered sphere)."""
    pts = []
    rot = rng.uniform(0, math.tau)
    for i in range(points):
        z = 1.0 - 2.0 * (i + 0.5) / points
        a = rot + i * 2.39996
        s = math.sqrt(max(0.0, 1.0 - z * z))
        k = r * rng.uniform(0.86, 1.1)
        pts.append(centre + V((math.cos(a) * s * k, math.sin(a) * s * k, z * k * squash)))
    return go.hull(bm, pts)


# --- T1 copper -------------------------------------------------------------------------
CU_ROCK = (V((0.34, 0.32, 0.30)), V((0.55, 0.52, 0.48)), V((0.71, 0.68, 0.63)))
CU_FRESH = (V((0.50, 0.47, 0.42)), V((0.66, 0.62, 0.56)), V((0.80, 0.76, 0.69)))
CU_METAL = (V((0.48, 0.25, 0.15)), V((0.80, 0.48, 0.31)), V((1.0, 0.78, 0.62)))
CU_PATINA = V((0.28, 0.60, 0.52))


def seams(bm, rng, centres, width=0.036, rise=0.014):
    """Y-shaped metal cracks lying on the stones: each centre is (stone centre, outward direction, size).
    Points are dropped onto the surface by ray casts, then joined by thin raised strips.
    Returns (faces, points on the cracks)."""
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    faces, pts_all = [], []

    def drop(p, d):
        hit = tree.ray_cast(p + d * 0.6, -d, 1.2)
        return (hit[0], hit[1]) if hit[0] is not None else (None, None)

    for c, d, size in centres:
        t1 = d.cross(V((0, 0, 1)))
        t1 = t1.normalized() if t1.length > 1e-4 else V((1, 0, 0))
        t2 = d.cross(t1).normalized()
        start = rng.uniform(0, math.tau)
        hub = c + (t1 * rng.uniform(-0.2, 0.2) + t2 * rng.uniform(-0.2, 0.2)) * size
        for b in range(3):
            a = start + b * math.tau / 3 + rng.uniform(-0.35, 0.35)
            arm = t1 * math.cos(a) + t2 * math.sin(a)
            length = size * rng.uniform(1.0, 1.3)
            kink = (t1 * -math.sin(a) + t2 * math.cos(a)) * rng.uniform(-0.12, 0.12) * size
            line = [drop(hub + arm * length * t + (kink if 0 < t < 1 else V((0, 0, 0))), d) for t in (0.0, 0.5, 1.0)]
            line = [(p, n) for p, n in line if p is not None]
            for (a0, n0), (a1, n1) in zip(line, line[1:]):
                run = a1 - a0
                if run.length < 1e-3:
                    continue
                w0 = run.cross(n0).normalized() * width * 0.5
                w1 = run.cross(n1).normalized() * width * 0.5
                faces += go.hull(bm, [a0 - w0 - n0 * 0.02, a0 + w0 - n0 * 0.02, a1 - w1 - n1 * 0.02, a1 + w1 - n1 * 0.02,
                                      a0 - w0 + n0 * rise, a0 + w0 + n0 * rise, a1 - w1 + n1 * rise, a1 + w1 + n1 * rise])
                pts_all += [a0, a1]
    return faces, pts_all


def stone(bm, rng, centre, r, h):
    """A chunky, slightly rounded rock: hull of a squashed jittered sphere (fewer points = blockier)."""
    return nugget(bm, rng, centre, r, h / r, rng.choice((12, 13, 14)))


def copper(seed):
    """Returns (full, half, empty) bmeshes of one copper node: a dome of stones on a copper core
    (the core shows as veins in the cracks), big nuggets on top, small ones on the sides."""
    stages = []
    for stage in ("full", "half", "empty"):
        rng = random.Random(seed)  # the same stones in every stage
        bm = bmesh.new()
        rock, fresh, metal, core = [], [], [], []
        crack_pts = []
        rot = rng.uniform(0, math.tau)
        low = [(rot + i * math.tau / 7 + rng.uniform(-0.12, 0.12), rng.uniform(0.42, 0.47), rng.uniform(0.29, 0.33),
                rng.uniform(0.22, 0.26)) for i in range(7)]
        up = [(rot + 0.4 + i * math.tau / 4 + rng.uniform(-0.15, 0.15), rng.uniform(0.18, 0.22), rng.uniform(0.26, 0.29),
               rng.uniform(0.18, 0.21)) for i in range(4)]
        cap = (rng.uniform(0.24, 0.27), rng.uniform(0.14, 0.16))
        if stage == "empty":
            for a, r, sr, sh in low:
                for f in stone(bm, rng, gt.polar(a, r + 0.06, 0.06), sr * 0.82, sh * 0.85):
                    c = f.calc_center_median()
                    inner = f.normal.dot(-V((c.x, c.y, 0)).normalized()) > 0.35 or f.normal.z > 0.75
                    (fresh if inner else rock).append(f)
            floor = []
            for i in range(10):
                a = i * math.tau / 10
                floor.append(gt.polar(a, 0.42, 0.0))
                floor.append(gt.polar(a, 0.32, 0.06 + rng.uniform(-0.015, 0.015)))
            fresh += go.hull(bm, floor)
            big = random.Random(seed * 7 + 1)
            for _ in range(5):
                metal += nugget(bm, big, gt.polar(big.uniform(0, math.tau), big.uniform(0.05, 0.28), 0.075),
                                big.uniform(0.025, 0.04), 0.6, 8)
        else:
            # Copper core: seen between the stones as veins.
            core = nugget(bm, rng, V((0, 0, 0.2)), 0.48, 0.64, 16)
            for a, r, sr, sh in low:
                rock += stone(bm, rng, gt.polar(a, r, sh * 0.75), sr, sh)
            for a, r, sr, sh in up:
                c = gt.polar(a, r, 0.45 if stage == "full" else 0.4)
                fs = stone(bm, rng, c, sr, sh if stage == "full" else sh * 0.8)
                (rock if stage == "full" else fresh).extend(fs)
            if stage == "half":  # broken top: a flat lid of fresh stone over the core
                fresh += stone(bm, random.Random(seed * 7 + 5), V((0, 0, 0.45)), 0.3, 0.12)
            big = random.Random(seed * 7 + 1)
            if stage == "full":
                rock += stone(bm, rng, V((0, 0, 0.62)), cap[0], cap[1])
                n_big = 3 + (big.random() < 0.6)
                for i in range(n_big):
                    a = rot + i * math.tau / n_big + big.uniform(-0.4, 0.4)
                    rr = 0.04 if i == 0 else big.uniform(0.2, 0.26)
                    size = big.uniform(0.2, 0.23) if i == 0 else big.uniform(0.15, 0.18)
                    z = 0.82 if i == 0 else 0.7 + big.uniform(-0.03, 0.03)
                    metal += nugget(bm, big, gt.polar(a, rr, z), size, 0.92)
            else:
                for _ in range(3):  # small bits left in the broken top
                    metal += nugget(bm, big, gt.polar(big.uniform(0, math.tau), big.uniform(0.0, 0.22), 0.58),
                                    big.uniform(0.04, 0.06), 0.7, 10)
            # Copper cracks branching over the outer stones.
            crack = random.Random(seed * 7 + 6)
            centres = []
            for a, r, sr, sh in low:
                if crack.random() < 0.7:
                    d = (gt.polar(a, 1.0, 0.0) + V((0, 0, 0.35))).normalized()
                    centres.append((gt.polar(a, r, sh * 0.75), d, sr * 0.75))
            if stage == "full":
                for a, r, sr, sh in up[:2]:
                    d = (gt.polar(a, 1.0, 0.0) + V((0, 0, 0.9))).normalized()
                    centres.append((gt.polar(a, r, 0.45), d, sr * 0.6))
            got, crack_pts = seams(bm, crack, centres)
            metal += got
            side = random.Random(seed * 7 + 2)
            n_side = 4 + side.randrange(2)
            for i in range(n_side):
                a, r, sr, sh = low[(i * 2 + 1) % len(low)]
                c = gt.polar(a + side.uniform(-0.25, 0.25), r + sr * 0.55, sh * side.uniform(1.0, 1.45))
                faces = nugget(bm, side, c, side.uniform(0.07, 0.1))
                if stage == "half" and i % 2 == 0:
                    bmesh.ops.delete(bm, geom=faces, context="FACES")  # mined
                    continue
                metal += faces
        pebbles = random.Random(seed * 7 + 3)
        for _ in range(6):
            s = pebbles.uniform(0.035, 0.06)
            rock += stone(bm, pebbles, gt.polar(pebbles.uniform(0, math.tau), pebbles.uniform(0.7, 0.85), s * 0.5), s, s * 0.8)
        rng = random.Random(seed * 7 + 4)
        for f in rock:
            if not f.is_valid:
                continue
            col = shade(CU_ROCK, f.normal, 0.18, rng)
            c = f.calc_center_median()
            near = min(((c - p).length for p in crack_pts), default=9.0)
            if near < 0.07 and rng.random() < 0.25:  # a hint of patina along the cracks
                col = col.lerp(CU_PATINA, rng.uniform(0.2, 0.32))
            elif rng.random() < 0.05:
                col = col.lerp(CU_PATINA, rng.uniform(0.15, 0.25))
            if f.calc_center_median().z < 0.05:
                col = col * 0.85
            gt.paint(bm, f, col)
        for f in fresh:
            gt.paint(bm, f, shade(CU_FRESH, f.normal, 0.12, rng))
        for f in metal:
            if not f.is_valid:
                continue
            col = shade(CU_METAL, f.normal, 0.15, rng, top=0.35)
            if f.normal.z < 0.1 and rng.random() < 0.18:  # patina on the shaded, older sides
                col = col.lerp(CU_PATINA, rng.uniform(0.5, 0.75))
            gt.paint(bm, f, col)
        for f in core:  # veins between the stones: darker copper, patina in the deep cracks
            if f.is_valid:
                col = shade(CU_METAL, f.normal, 0.1, rng, top=0.6) * 0.92
                gt.paint(bm, f, col.lerp(CU_PATINA, 0.3) if rng.random() < 0.15 else col)
        stages.append(bm)
    return stages


SPECIES = [("Copper", copper, 3, 101)]
PARTS = ("", "_Half", "_Empty")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Ore")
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
