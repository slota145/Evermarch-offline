"""Tree species of the wood tiers (T1 birch ... T6): the standing tree and the stump left after felling.

blender -b -P tools/models/gen_node_trees.py -- game/assets/nature/trees [species]

Writes <Species>_1..3.glb and <Species>_Stump_1..3.glb; stump k has the same roots and trunk base
as tree k, so the swap on felling stays in place (visuals.json decor_models "stumps", same index;
node_models picks the kind per node id, e.g. tree_t1 -> birch). Same recipe and helpers as
the decor oak (gen_trees.py, D-260): faceted limbs, crown of dark clumps covered in flat leaves,
sRGB vertex colours in "Col", no UVs or textures. Z up, trunk base at the origin on z = 0.
References: concept-art/referencje/ref_drzewo_t<N>_*.jpg. Preview: tools/models/preview_glb.py.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_trees as gt  # noqa: E402  (shared helpers: limb, clump, leaves, bezier, polar, paint)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/trees"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
STUMP_H = 0.5 # height of the cut


# --- T1 birch (ref_drzewo_t1_brzoza.jpg) -------------------------------------------------------
# Deeper than the picked colours: light greens from the picture look pale in the game.
BIRCH_LEAF = {"light": V((0.66, 0.76, 0.30)), "mid": V((0.46, 0.60, 0.24)), "dark": V((0.24, 0.37, 0.15))}
BIRCH_BARK = {"light": V((0.90, 0.89, 0.85)), "mid": V((0.78, 0.76, 0.72)), "dark": V((0.56, 0.54, 0.51))}
BIRCH_BASE = {"light": V((0.45, 0.44, 0.42)), "mid": V((0.34, 0.33, 0.32)), "dark": V((0.22, 0.21, 0.21))}
BIRCH_MARK = V((0.15, 0.14, 0.13))
BIRCH_CUT = (V((0.90, 0.82, 0.68)), V((0.80, 0.69, 0.53))) # sapwood, heartwood


def trunk_at(pts, radii, z):
    """Point and radius where the trunk polyline crosses height z."""
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if a.z <= z <= b.z:
            t = (z - a.z) / max(b.z - a.z, 1e-6)
            return a.lerp(b, t), radii[i] + (radii[i + 1] - radii[i]) * t
    return pts[-1], radii[-1]


def marks(bm, rng, pts, radii, z0, z1, count, color, height=0.08):
    """Birch marks: thin dark dashes standing just off the bark (2 triangles each)."""
    for _ in range(count):
        z = rng.uniform(z0, z1)
        c, r = trunk_at(pts, radii, z)
        a = rng.uniform(0.0, math.tau)
        span = rng.uniform(0.7, 1.5) # radians around the trunk
        h = height * rng.uniform(0.8, 1.3)
        ring = []
        for k in range(3):
            aa = a + span * (k / 2.0 - 0.5)
            d = gt.polar(aa, r * 1.06 + 0.012, 0.0)
            ring.append((c + d + V((0.0, 0.0, -h * 0.5)), c + d + V((0.0, 0.0, h * 0.5 * rng.uniform(0.6, 1.0)))))
        for k in range(2):
            (a0, a1), (b0, b1) = ring[k], ring[k + 1]
            f1 = bm.faces.new((bm.verts.new(a0), bm.verts.new(b0), bm.verts.new(b1)))
            f2 = bm.faces.new((bm.verts.new(a0), bm.verts.new(b1), bm.verts.new(a1)))
            gt.paint(bm, f1, color)
            gt.paint(bm, f2, color * 1.15)


def round_leaves(bm, rng, centre, radius, count, flat, pal):
    """Leaves lying close on a round clump (birch): small scallops instead of the oak's shingle skirt."""
    for _ in range(count):
        d = V((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(0.25, 0.9))).normalized()
        squash = flat if d.z > 0.0 else flat * 0.75
        p = centre + V((d.x * radius, d.y * radius, d.z * radius * squash)) * rng.uniform(0.98, 1.05)
        n = V((d.x, d.y, d.z / squash)).normalized()
        g = V((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(-0.6, 0.5)))
        g = (g - n * g.dot(n)).normalized() # along the surface, mostly downwards
        side = n.cross(g)
        size = radius * rng.uniform(0.3, 0.42)
        width = size * rng.uniform(0.6, 0.8)
        base = bm.verts.new(p - g * size * 0.5 - n * 0.02)
        left = bm.verts.new(p - side * width * 0.5 + n * size * 0.08)
        tip = bm.verts.new(p + g * size * 0.55 + n * size * rng.uniform(0.06, 0.14))
        right = bm.verts.new(p + side * width * 0.5 + n * size * 0.08)
        k = 0.45 * n.dot(gt.SUN) + 0.3 * n.z + 0.4 * (p.z - centre.z) / radius + 0.12 + rng.uniform(-0.3, 0.3)
        k = max(-1.0, min(1.0, k))
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        gt.paint(bm, bm.faces.new((base, left, tip)), c)
        gt.paint(bm, bm.faces.new((base, tip, right)), c * 0.93)


def cut_top(bm, rng, centre, radius, sides, colors):
    """Flat cut on a stump: light sapwood ring around a darker heart."""
    outer = [bm.verts.new(centre + gt.polar(math.tau * k / sides, radius * 1.02, 0.0)) for k in range(sides)]
    inner = [bm.verts.new(centre + gt.polar(math.tau * k / sides + 0.3, radius * 0.55, 0.01)) for k in range(sides)]
    mid = bm.verts.new(centre + V((0.0, 0.0, 0.015)))
    for k in range(sides):
        n = (k + 1) % sides
        for f in (bm.faces.new((outer[k], outer[n], inner[n])), bm.faces.new((outer[k], inner[n], inner[k]))):
            gt.paint(bm, f, colors[0] * rng.uniform(0.95, 1.03))
        gt.paint(bm, bm.faces.new((inner[k], inner[n], mid)), colors[1] * rng.uniform(0.95, 1.05))


def birch(seed):
    """Slender white birch, ~6 m: wavy trunk with black dashes, dark rough foot, 5-6 round clumps
    on short rising branches, alternating sides, the biggest on top."""
    lay = random.Random(seed) # layout only, so tree and stump agree
    height = lay.uniform(5.8, 6.3)
    lean = gt.polar(lay.uniform(0.0, math.tau), lay.uniform(0.15, 0.3), 0.0)
    side = V((-lean.y, lean.x, 0.0)).normalized() * lay.uniform(0.12, 0.2) # the S-wave
    top = lean + V((0.0, 0.0, height - 1.0))
    trunk = [V((0.0, 0.0, -0.05))]
    for t in [0.25 / top.z, STUMP_H / top.z] + [k / 8.0 for k in range(1, 9)]: # extra rings at the stump
        wave = math.sin(t * math.pi * 1.6) * (1.0 - t * 0.4)
        trunk.append(V((0.0, 0.0, 0.0)).lerp(top, t) + side * wave * min(1.0, t * 6.0))
    trunk_r = [0.27, 0.22, 0.2, 0.19, 0.17, 0.155, 0.14, 0.125, 0.11, 0.09, 0.07]
    flat = (V((1.0, 0.0, 0.0)), V((0.0, 1.0, 0.0)))
    roots = []
    n_roots = lay.choice((4, 5))
    start = lay.uniform(0.0, math.tau)
    for k in range(n_roots):
        a = start + math.tau * k / n_roots + lay.uniform(-0.3, 0.3)
        reach = lay.uniform(0.5, 0.7)
        end = gt.polar(a + lay.uniform(-0.25, 0.25), reach, 0.0)
        pts = gt.bezier(gt.polar(a, 0.12, 0.24), gt.polar(a, 0.32, 0.04), end + V((0.0, 0.0, 0.05)), 3)
        roots.append((pts + [end + gt.polar(a, 0.16, -0.04)], [0.15, 0.12, 0.09, 0.05, 0.0]))

    # Crown: the top clump on the leader, the rest on branches turning around the trunk.
    clumps = [(top + V((0.0, 0.0, 0.55)), lay.uniform(0.95, 1.05), None)]
    n = lay.choice((5, 6, 6))
    a = lay.uniform(0.0, math.tau)
    for k in range(n - 1):
        f = k / (n - 2) # 0 = highest side clump, 1 = lowest
        a += math.pi * lay.uniform(0.62, 0.85) # alternate sides, a slow spiral
        z = height * (0.73 - 0.27 * f) + lay.uniform(-0.15, 0.15)
        reach = lay.uniform(0.85, 1.05) + 0.35 * f
        r = lay.uniform(0.6, 0.72) + 0.05 * (1.0 - f)
        base_z = z - lay.uniform(0.7, 1.0)
        c, _ = trunk_at(trunk, trunk_r, base_z)
        centre = V((c.x, c.y, 0.0)) + gt.polar(a, reach, z)
        clumps.append((centre, r, c))

    def build_roots(bm):
        rr = random.Random(seed + 1000)
        for pts, radii in roots:
            gt.limb(bm, rr, pts, radii, 6, rough=0.1, pal=BIRCH_BASE)

    tree = bmesh.new()
    rng = random.Random(seed + 2000)
    gt.limb(tree, rng, trunk + [top + V((0.0, 0.0, 0.8))], trunk_r + [0.0], 7, twist=0.25, rough=0.08,
            squash=flat, pal=BIRCH_BARK, base=(0.45, BIRCH_BASE))
    build_roots(tree)
    marks(tree, rng, trunk, trunk_r, 0.6, height - 1.2, 30, BIRCH_MARK, height=0.1)
    for centre, r, at in clumps[1:]:
        tip = centre + (at - centre).normalized() * r * 0.3
        mid = at.lerp(tip, 0.5) + V((0.0, 0.0, 0.25))
        gt.limb(tree, rng, gt.bezier(at, mid, tip, 3) + [centre], [0.085, 0.07, 0.055, 0.045, 0.0], 5,
                rough=0.06, pal=BIRCH_BARK)
    for centre, r, _ in clumps:
        gt.clump(tree, rng, centre, r * 0.9, flat=0.9, pal=BIRCH_LEAF)
        round_leaves(tree, rng, centre, r * 0.93, int(95 * r), 0.9, BIRCH_LEAF)

    stump = bmesh.new()
    rng = random.Random(seed + 3000)
    c, r = trunk_at(trunk, trunk_r, STUMP_H)
    pts = [p for p in trunk if p.z < STUMP_H - 0.02] + [c]
    radii = trunk_r[:len(pts) - 1] + [r]
    gt.limb(stump, rng, pts + [c + V((0.0, 0.0, 0.001))], radii + [r], 7, twist=0.25, rough=0.08,
            squash=flat, pal=BIRCH_BARK, base=(0.2, BIRCH_BASE))
    build_roots(stump)
    marks(stump, rng, trunk, trunk_r, 0.3, STUMP_H - 0.1, 2, BIRCH_MARK, height=0.06)
    cut_top(stump, rng, c, r, 7, BIRCH_CUT)
    return tree, stump


SPECIES = [("Birch", birch, 3, 31)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Tree")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, count, seed in SPECIES:
        if ONLY and ONLY.lower() != name.lower():
            continue
        for k in range(count):
            for part, bm in zip((name, name + "_Stump"), build(seed + k)):
                mesh = bpy.data.meshes.new("%s_%d" % (part, k + 1))
                bm.to_mesh(mesh)
                bm.free()
                for p in mesh.polygons:
                    p.use_smooth = False
                mesh.color_attributes.active_color = mesh.color_attributes["Col"]
                mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
                mesh.materials.append(mat)
                obj = bpy.data.objects.new(mesh.name, mesh)
                bpy.context.collection.objects.link(obj)
                print("%-14s tris: %d" % (obj.name, len(mesh.polygons)))
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB",
                                          use_selection=True, export_yup=True, export_colors=True,
                                          export_normals=True, export_texcoords=False, export_apply=True)
                bpy.data.objects.remove(obj)


if __name__ == "__main__":
    main()
