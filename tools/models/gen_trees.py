"""Trees built from code: faceted trunk with a root flare, forked branches, crown of separate leaf clumps.

blender -b -P tools/models/gen_trees.py -- game/assets/nature/trees

Reference: concept-art/referencje/ref_drzewo_dab.jpg. Flat shading, sRGB vertex colours in "Col"
(alpha 1 everywhere), no UVs or textures, so leaves need no alpha and cost nothing extra on phones.
Z is up here, the trunk stands on z = 0 at the origin. Preview: tools/models/preview_glb.py.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/trees"

BARK = {"light": Vector((0.60, 0.41, 0.27)), "mid": Vector((0.45, 0.30, 0.20)), "dark": Vector((0.31, 0.21, 0.15))}
WOOD = Vector((0.80, 0.64, 0.42)) # fresh cut on a stump
LEAF = {"light": Vector((0.58, 0.72, 0.28)), "mid": Vector((0.38, 0.56, 0.22)), "dark": Vector((0.19, 0.33, 0.15))}
SUN = Vector((-0.45, -0.62, 0.64)).normalized()


def paint(bm, face, color):
    layer = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")
    for loop in face.loops:
        loop[layer] = (min(1.0, max(0.0, color.x)), min(1.0, max(0.0, color.y)), min(1.0, max(0.0, color.z)), 1.0)


def tone(rng, pal, normal, jitter, top_weight):
    """Painted light: faces towards the sun / sky take the light colour, undersides the dark one."""
    k = top_weight * normal.z + (1.0 - top_weight) * normal.dot(SUN)
    k = max(-1.0, min(1.0, k + rng.uniform(-jitter, jitter)))
    return pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)


def bezier(a, b, c, steps):
    """Points of a quadratic curve from a to c, pulled towards b."""
    return [a.lerp(b, t).lerp(b.lerp(c, t), t) for t in (i / steps for i in range(steps + 1))]


def limb(bm, rng, pts, radii, sides, twist=0.0, rough=0.12, squash=None, pal=BARK, base=None):
    """A faceted tube along pts; the last point is a tip. Paints bark (`base`: (height, palette) below it)."""
    rings = []
    for i, p in enumerate(pts[:-1]):
        t = (pts[i + 1] - pts[max(i - 1, 0)]).normalized()
        ref = Vector((0.0, 1.0, 0.0)) if abs(t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        u = t.cross(ref).normalized()
        v = t.cross(u)
        if squash is not None and i == 0: # the first ring lies flat (trunk base, root top)
            u, v = squash
        ring = []
        for k in range(sides):
            a = math.tau * k / sides + twist * i
            r = radii[i] * (1.0 + rng.uniform(-rough, rough))
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r))
        rings.append(ring)
    tip = bm.verts.new(pts[-1])
    faces = []
    for i in range(len(rings) - 1):
        for k in range(sides):
            a, b = rings[i][k], rings[i][(k + 1) % sides]
            c, d = rings[i + 1][(k + 1) % sides], rings[i + 1][k]
            faces.append(bm.faces.new((a, b, c)))
            faces.append(bm.faces.new((a, c, d)))
    for k in range(sides):
        faces.append(bm.faces.new((rings[-1][k], rings[-1][(k + 1) % sides], tip)))
    bm.normal_update()
    for f in faces:
        n = f.normal if f.normal.dot(f.calc_center_median() - pts[len(pts) // 2]) >= 0.0 else -f.normal
        low = base is not None and f.calc_center_median().z < base[0] * rng.uniform(0.75, 1.25)
        paint(bm, f, tone(rng, base[1] if low else pal, n, 0.22, 0.25))


def clump(bm, rng, centre, radius, flat=0.74, pal=LEAF):
    """A leaf cushion: a bumpy faceted blob, domed on top, flatter and darker below."""
    made = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    spin = rng.uniform(0.0, math.tau)
    cs, sn = math.cos(spin), math.sin(spin)
    rx, ry = radius * rng.uniform(0.95, 1.1), radius * rng.uniform(0.85, 1.0)
    for v in made["verts"]:
        d = v.co.normalized()
        bump = 1.0 + rng.uniform(-0.17, 0.2)
        z = d.z * radius * (flat if d.z > 0.0 else flat * 0.6) * bump
        x, y = d.x * rx * bump, d.y * ry * bump
        v.co = centre + Vector((x * cs - y * sn, x * sn + y * cs, z))
    bm.normal_update()
    shade = rng.uniform(0.9, 1.06) # each cushion a little different
    for f in {f for v in made["verts"] for f in v.link_faces}:
        n = f.normal if f.normal.dot(f.calc_center_median() - centre) >= 0.0 else -f.normal
        # painted light carries the shape: the game's midday sun lights every top face alike
        k = 0.5 * n.dot(SUN) + 0.35 * n.z + 0.35 * (f.calc_center_median().z - centre.z) / radius
        k = max(-1.0, min(1.0, k - 0.5 + rng.uniform(-0.2, 0.2))) # the core is the shade between the leaves
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        paint(bm, f, c * shade)


def leaves(bm, rng, centre, radius, count, flat=0.74, pal=LEAF):
    """Flat leaves laid on a cushion like shingles, tips pointing out and down; their edges make the outline."""
    spin = rng.uniform(0.0, math.tau)
    for _ in range(count):
        d = Vector((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(0.35, 0.8))).normalized()
        squash = flat if d.z > 0.0 else flat * 0.6
        p = centre + Vector((d.x * radius, d.y * radius, d.z * radius * squash)) * rng.uniform(0.97, 1.08)
        n = Vector((d.x, d.y, d.z / squash)).normalized() # the cushion's outward normal here
        out = Vector((d.x, d.y, -0.45)) if abs(d.z) < 0.97 else polar(spin, 1.0, -0.2)
        g = (out - n * out.dot(n)).normalized() # along the surface, outwards and down
        side = n.cross(g)
        size = radius * rng.uniform(0.33, 0.5)
        width = size * rng.uniform(0.55, 0.75)
        base = bm.verts.new(p - g * size * 0.45 + n * 0.02)
        left = bm.verts.new(p - side * width * 0.5 + n * size * 0.14)
        tip = bm.verts.new(p + g * size * 0.6 + n * size * rng.uniform(0.18, 0.36))
        right = bm.verts.new(p + side * width * 0.5 + n * size * 0.14)
        k = 0.45 * n.dot(SUN) + 0.3 * n.z + 0.4 * (p.z - centre.z) / radius + 0.1 + rng.uniform(-0.3, 0.3)
        k = max(-1.0, min(1.0, k))
        c = pal["mid"].lerp(pal["light"], k) if k > 0.0 else pal["mid"].lerp(pal["dark"], -k)
        paint(bm, bm.faces.new((base, left, tip)), c)
        paint(bm, bm.faces.new((base, tip, right)), c * 0.93)


def polar(angle, r, z):
    return Vector((math.cos(angle) * r, math.sin(angle) * r, z))


def oak(seed, stump=False):
    """stump=True: what is left after felling, the same roots as the tree of that seed."""
    rng = random.Random(seed)
    bm = bmesh.new()
    height = rng.uniform(6.6, 7.2)
    lean = polar(rng.uniform(0.0, math.tau), rng.uniform(0.25, 0.5), 0.0)
    fork = lean + Vector((0.0, 0.0, height * rng.uniform(0.36, 0.40)))
    belly = Vector((-lean.x * 0.9, -lean.y * 0.9, fork.z * 0.5))
    flat = (Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)))

    trunk = bezier(Vector((0.0, 0.0, -0.05)), belly, fork, 5)
    trunk_r = [0.74, 0.58, 0.51, 0.46, 0.43, 0.39]
    top_at = fork + Vector((lean.x * 0.6, lean.y * 0.6, height * 0.41))
    leader = bezier(fork, fork + Vector((-lean.x, -lean.y, height * 0.18)), top_at, 3)
    whole = bmesh.new() if stump else bm # the stump still spends the trunk's random numbers
    limb(whole, rng, trunk + leader[1:], trunk_r + [0.29, 0.2, 0.0], 7, twist=0.42, squash=flat)
    if stump:
        whole.free()
        cut = trunk[1].lerp(trunk[2], 0.7) # above where the roots leave the trunk
        limb(bm, random.Random(seed + 500), [trunk[0], trunk[1], cut, cut + Vector((0.0, 0.0, 0.03))],
             [0.74, 0.58, 0.53, 0.0], 7, twist=0.42, squash=flat)
        bm.normal_update()
        for f in bm.faces:
            if f.calc_center_median().z > cut.z - 0.02:
                paint(bm, f, WOOD * random.Random(seed + f.index).uniform(0.9, 1.05))

    roots = rng.choice((4, 5))
    start = rng.uniform(0.0, math.tau)
    for k in range(roots):
        a = start + math.tau * k / roots + rng.uniform(-0.3, 0.3)
        reach = rng.uniform(1.05, 1.4)
        end = polar(a + rng.uniform(-0.3, 0.3), reach, 0.0)
        pts = bezier(polar(a, 0.28, 0.6), polar(a, 0.72, 0.1), end + Vector((0.0, 0.0, 0.07)), 3)
        limb(bm, rng, pts + [end + polar(a, 0.22, -0.04)], [0.4, 0.3, 0.2, 0.11, 0.0], 6, rough=0.1)

    if stump:
        return bm
    clumps = [(top_at + Vector((0.0, 0.0, 0.25)), rng.uniform(1.35, 1.5))]
    arms = 3
    start = rng.uniform(0.0, math.tau)
    for k in range(arms):
        a = start + math.tau * k / arms + rng.uniform(-0.25, 0.25)
        split = fork + polar(a, rng.uniform(0.85, 1.05), rng.uniform(0.55, 0.8))
        arm = bezier(fork + Vector((0.0, 0.0, -0.25)), fork + polar(a, 0.35, 0.05), split, 2)
        low_a = a - rng.uniform(0.35, 0.6)
        low = Vector((fork.x, fork.y, 0.0)) + polar(low_a, rng.uniform(1.75, 2.0), height * rng.uniform(0.47, 0.54))
        high_a = a + rng.uniform(0.3, 0.55)
        high = Vector((fork.x, fork.y, 0.0)) + polar(high_a, rng.uniform(1.3, 1.5), height * rng.uniform(0.63, 0.70))
        mid = split.lerp(low, 0.5) + Vector((0.0, 0.0, -0.12))
        limb(bm, rng, arm + [mid, low], [0.3, 0.25, 0.19, 0.12, 0.0], 5, twist=0.3)
        limb(bm, rng, bezier(split - (split - fork) * 0.15, split + Vector((0.0, 0.0, 0.6)), high, 2), [0.17, 0.11, 0.0], 4)
        clumps.append((low + Vector((0.0, 0.0, 0.2)), rng.uniform(1.0, 1.2)))
        clumps.append((high + Vector((0.0, 0.0, 0.2)), rng.uniform(0.95, 1.1)))
    for centre, radius in clumps:
        clump(bm, rng, centre, radius * 0.86)
        leaves(bm, rng, centre, radius * 0.9, int(100 * radius))
    return bm


MODELS = [("Oak", oak, 3, 11), ("Oak_Stump", lambda seed: oak(seed, True), 3, 11)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Tree")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    for name, build, count, seed in MODELS:
        for k in range(count):
            bm = build(seed + k)
            mesh = bpy.data.meshes.new("%s_%d" % (name, k + 1))
            bm.to_mesh(mesh)
            bm.free()
            for p in mesh.polygons:
                p.use_smooth = False
            mesh.color_attributes.active_color = mesh.color_attributes["Col"]
            mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(mesh.name, mesh)
            bpy.context.collection.objects.link(obj)
            print("%-10s tris: %d" % (obj.name, len(mesh.polygons)))
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), export_format="GLB",
                                      use_selection=True, export_yup=True, export_colors=True, export_normals=True,
                                      export_texcoords=False, export_apply=True)


if __name__ == "__main__":
    main()
