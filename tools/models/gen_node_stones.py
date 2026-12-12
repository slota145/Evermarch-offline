"""Stone nodes per tier (T1 limestone ...), each with its three quarrying stages.

Run headless:  blender -b -P tools/models/gen_node_stones.py -- [out_dir] [species]

Per species and variant k (1..3), one glb each (vertex colours "Col", sRGB, flat shaded, no textures):
  <Species>_k.glb        full node
  <Species>_Half_k.glb   half quarried: the upper part is gone, fresh pale faces, loose blocks
  <Species>_Empty_k.glb  quarried out: a low base with rubble
Z up, base at z=0. game/data/visuals.json "node_models" maps rock_t<N> to these (models / half / stumps).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ore_node as go  # noqa: E402  (hull)
import gen_trees as gt  # noqa: E402  (paint, polar, SUN)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "game/assets/nature/stones"
ONLY = ARGS[1] if len(ARGS) > 1 else ""

V = Vector
PARTS = ("", "_Half", "_Empty")


def shade(pal, normal, jitter, rng, top=0.5):
    """Painted light like the trees: towards sun / sky -> light, undersides -> dark."""
    k = top * normal.z + (1.0 - top) * normal.dot(gt.SUN) + rng.uniform(-jitter, jitter)
    k = max(-1.0, min(1.0, k))
    return pal[1].lerp(pal[2], k) if k > 0.0 else pal[1].lerp(pal[0], -k)


def clip(poly, point, normal):
    """Convex 2D polygon (list of (x, y)) cut by a line: keeps the side the normal points to."""
    out = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        da = (a[0] - point[0]) * normal[0] + (a[1] - point[1]) * normal[1]
        db = (b[0] - point[0]) * normal[0] + (b[1] - point[1]) * normal[1]
        if da >= 0.0:
            out.append(a)
        if (da >= 0.0) != (db >= 0.0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def inside(poly, p, margin=0.0):
    """True when p lies inside the convex counter-clockwise polygon, at least margin from its edges."""
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        d = (ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / max(1e-6, math.hypot(ex, ey))
        if d < margin:
            return False
    return True


def slab(bm, rng, poly, z0, thick, bevel=0.05, gap=0.01):
    """A thick stone slab over a convex footprint: flat top, bevelled top and bottom edges."""
    cx, cy = centroid(poly)

    def ring(inset, z, wobble=0.0):
        pts = []
        for x, y in poly:
            d = math.hypot(cx - x, cy - y)
            k = min(0.45, (inset + gap) / max(d, 1e-4))
            pts.append(V((x + (cx - x) * k, y + (cy - y) * k, z + rng.uniform(-wobble, wobble))))
        return pts

    pts = ring(bevel * 0.9, z0) + ring(0.0, z0 + thick * 0.28, thick * 0.07)
    pts += ring(0.0, z0 + thick * 0.66, thick * 0.07) + ring(bevel, z0 + thick)
    return go.hull(bm, pts)


def spiral(bm, centre, r, turn, color):
    """An ammonite drawn on a flat top: a spiral ribbon with short ribs on the outer whorl."""
    steps, turns, w = 30, 2.2, r * 0.11
    prev = None
    for i in range(steps + 1):
        t = i / steps
        a = turn + t * turns * math.tau
        rr = r * (0.12 + 0.88 * t)
        ww = w * (0.6 + 0.6 * t)
        cur = (centre + gt.polar(a, rr - ww, 0.0), centre + gt.polar(a, rr + ww, 0.0))
        if prev:
            gt.paint(bm, bm.faces.new([bm.verts.new(p) for p in (prev[0], prev[1], cur[1], cur[0])]), color)
        prev = cur
        if t > 0.6 and i % 3 == 0:  # ribs across the outer whorl
            gap = r * 0.88 / turns
            p0, p1 = centre + gt.polar(a, rr - gap * 0.8, 0.0), centre + gt.polar(a, rr, 0.0)
            side = gt.polar(a + math.pi / 2, ww * 0.55, 0.0)
            gt.paint(bm, bm.faces.new([bm.verts.new(p) for p in (p0 - side, p0 + side, p1 + side, p1 - side)]), color)


def chip(bm, rng, centre, size):
    """A loose block of rubble."""
    return go.rock_block(bm, rng, centre, (size * rng.uniform(0.8, 1.2), size * rng.uniform(0.7, 1.0),
                                           size * rng.uniform(0.9, 1.4)), rng.uniform(0, math.tau))


# --- T1 limestone ----------------------------------------------------------------------
LS_ROCK = (V((0.46, 0.41, 0.33)), V((0.74, 0.69, 0.60)), V((0.85, 0.81, 0.72)))
LS_FRESH = (V((0.56, 0.51, 0.42)), V((0.80, 0.76, 0.66)), V((0.89, 0.86, 0.77)))
LS_FOSSIL = V((0.52, 0.42, 0.28))


def limestone(seed):
    """A stepped stack of thick cream slabs, each cut into a few blocks; ammonites on the treads."""
    rng = random.Random(seed)
    back = rng.uniform(0, math.tau)  # the stack leans back this way, the stairs face the other
    radii = (0.64, 0.57, 0.46, 0.35, 0.25)
    layers, z = [], 0.0
    for i, r in enumerate(radii):
        off = (radii[0] - r) * rng.uniform(0.7, 0.9)
        skew = back + rng.uniform(-0.35, 0.35)
        cx, cy = math.cos(skew) * off, math.sin(skew) * off
        sides = rng.choice((6, 7, 8))
        rot = rng.uniform(0, math.tau)
        poly = []
        for s in range(sides):
            a = rot + s * math.tau / sides + rng.uniform(-0.14, 0.14)
            rr = r * rng.uniform(0.86, 1.1)
            x, y = math.cos(a) * rr * 0.88, math.sin(a) * rr * 1.04  # a little wider than deep
            c, s_ = math.cos(back), math.sin(back)
            poly.append((cx + x * c - y * s_, cy + x * s_ + y * c))
        thick = rng.uniform(0.15, 0.18) * (1.25 if i == 0 else 1.0)
        # cut the layer into blocks: one cut near the middle, the wide layers once more across
        cut = rng.uniform(0, math.pi)
        n = (math.cos(cut), math.sin(cut))
        p = (cx + rng.uniform(-0.2, 0.2) * r, cy + rng.uniform(-0.2, 0.2) * r)
        pieces = [poly] if i == len(radii) - 1 else [clip(poly, p, n), clip(poly, p, (-n[0], -n[1]))]
        if i <= 2:
            m = (-n[1], n[0])
            big = max(pieces, key=lambda q: abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(q, q[1:] + q[:1]))))
            pieces.remove(big)
            q = centroid(big)
            q = (q[0] + rng.uniform(-0.1, 0.1) * r, q[1] + rng.uniform(-0.1, 0.1) * r)
            pieces += [clip(big, q, m), clip(big, q, (-m[0], -m[1]))]
        pieces = [(q, thick * rng.uniform(0.86, 1.08)) for q in pieces if len(q) >= 3]
        layers.append({"poly": poly, "z": z, "thick": thick, "pieces": pieces, "c": (cx, cy)})
        z += thick * 0.88
    # ammonites on the treads: on a layer's top, outside the layer above
    fossils = []
    for i in (1, 2, 1, 2, 0):
        if len(fossils) >= 2:
            break
        lay, up = layers[i], layers[i + 1]
        for _ in range(200):
            a = back + math.pi + rng.uniform(-1.3, 1.3)
            d = radii[i] * rng.uniform(0.3, 0.8)
            p = (lay["c"][0] + math.cos(a) * d, lay["c"][1] + math.sin(a) * d)
            r = rng.uniform(0.068, 0.082)
            piece = next((q for q in lay["pieces"] if inside(q[0], p)), None)
            if piece and inside(lay["poly"], p, r + 0.04) and not inside(up["poly"], p, -r - 0.015) and all((V(p) - V(f[1])).length > 0.2 for f in fossils):
                fossils.append((i, p, r, lay["z"] + piece[1] + 0.004, rng.uniform(0, math.tau)))
                break
    rubble = []
    for _ in range(9):
        a = rng.uniform(0, math.tau)
        rubble.append((a, radii[0] * rng.uniform(1.02, 1.22), rng.uniform(0.035, 0.085)))

    out = []
    for stage in range(3):
        bm = bmesh.new()
        r2 = random.Random(seed * 7 + stage)
        keep = (5, 3, 1)[stage]
        for i, lay in enumerate(layers[:keep]):
            pieces = lay["pieces"]
            if stage == 1 and i == keep - 1:  # the top layer left is already broken: one block is gone
                pieces = pieces[:-1]
            for poly, thick in pieces:
                top_z = lay["z"] + thick
                tint = r2.uniform(0.93, 1.04)  # each block a touch different, so the joints read
                for f in slab(bm, r2, poly, lay["z"], thick):
                    c = f.calc_center_median()
                    covered = stage > 0 and f.normal.z > 0.6 and c.z > top_z - 0.02 and (
                        i == keep - 1 or inside(layers[i + 1]["poly"], (c.x, c.y), -0.02))
                    cut_side = stage == 1 and i == keep - 1 and f.normal.z < 0.5 and len(pieces) < len(lay["pieces"]) \
                        and inside(lay["pieces"][-1][0], (c.x, c.y), -0.04)
                    pal = LS_FRESH if covered or cut_side else LS_ROCK
                    gt.paint(bm, f, shade(pal, f.normal, 0.07, r2, 0.62) * tint)
        for i, p, r, zz, turn in fossils:
            if i < keep - (1 if stage else 0):
                spiral(bm, V((p[0], p[1], zz)), r, turn, LS_FOSSIL)
        for a, d, size in rubble[:(3, 6, 9)[stage]]:
            size *= (1.0, 1.25, 1.35)[stage]
            for f in chip(bm, r2, gt.polar(a, d, 0.0), size):
                gt.paint(bm, f, shade(LS_FRESH if stage else LS_ROCK, f.normal, 0.07, r2, 0.62))
        out.append(bm)
    return out


SPECIES = (
    ("Limestone", limestone, 3, 401),
)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Stone")
    glow = bpy.data.materials.new("Glow")  # faces with material index 1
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
                if any(p.material_index == 1 for p in mesh.polygons):
                    mesh.materials.append(glow)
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
