"""Generates low-poly cliff rocks that stand at the foot of terrain cliffs (G2).

Run headless:  blender -b -P tools/models/gen_rocks.py -- [out dir] [--render sheet.png]

One .glb per model (the decor loader reads the first mesh of a file):
  Cliff_Wall_1..3    highlands (reference concept-art/referencje/ref_klif_wyzyny_*.jpg):
                     three rows of stones (tall blocks leaning back, shorter ones
                     in front, boulders at the foot) and a ragged turf edge on top
  Canyon_Wall_1..3   desert (reference concept-art/referencje/ref_pustynia.jpg): layers of
                     rounded sandstone blocks, a pale slab on top
  Snow_Wall_1..3     snowy mountains: blue-grey columns, a thick snow cap, icicles
Cliff_Wall_S1..2, Canyon_Wall_S1..2, Snow_Wall_S1..2: 1.25 m pieces for short runs.
Every model is one wall segment: 3.75 m of cliff (4.2 m wide, so neighbours overlap),
3 m tall (one plateau level), standing on z = 0 with its face at y = 0 looking along
-Y; the game lifts the terrain to the wall's top and brings its edge to 0.75 m
behind the face, so the top is the ground itself; the model adds only a ragged turf edge. Cap faces are white with
vertex alpha 0: the game tints them with the biome's ground colour (`cap_tint`). Colours are per face in vertex colours ("Col", sRGB values,
flat shaded). Seeded: same output every run.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "game/assets/nature/rocks"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""

GREY = [Vector((0.52, 0.51, 0.49)), Vector((0.60, 0.58, 0.54)), Vector((0.45, 0.45, 0.46))]
STRATA = [Vector((0.50, 0.36, 0.35)), Vector((0.60, 0.44, 0.42)), Vector((0.72, 0.58, 0.53)),
          Vector((0.55, 0.40, 0.38)), Vector((0.66, 0.50, 0.47))]  # terracotta, as in concept-art/referencje/ref_pustynia.jpg
ICE_ROCK = [Vector((0.44, 0.50, 0.58)), Vector((0.52, 0.57, 0.64)), Vector((0.38, 0.44, 0.54))]
ICICLE = Vector((0.78, 0.90, 0.98))


def col_layer(bm):
    return bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")


def paint(bm, face, color, alpha=1.0):
    """alpha 0 marks the cap (plateau top): the game tints it with the biome's ground colour."""
    layer = col_layer(bm)
    for loop in face.loops:
        loop[layer] = (max(0.0, min(1.0, color.x)), max(0.0, min(1.0, color.y)), max(0.0, min(1.0, color.z)), alpha)


def shade(rng, base, normal, jitter=0.07):
    """Painted light: tops lighter, undersides darker, a little change per face."""
    light = 1.0 + 0.16 * normal.z - 0.05 * normal.y
    return base * light * (1.0 + rng.uniform(-jitter, jitter))


def chunk(bm, rng, size, pos, rot=(0.0, 0.0, 0.0), points=16, palette=GREY, color_fn=None, boxy=0.0):
    """A faceted rock: the convex hull of random points in a box of `size`.
    `boxy` pulls the points towards the box surface (blocks instead of lumps)."""
    verts = []
    m = Euler(rot).to_matrix()
    for _ in range(points):
        p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if rng.random() < boxy:
            axis = rng.randrange(3)
            p[axis] = math.copysign(1.0, p[axis])
        p = Vector((p.x * size[0] * 0.5, p.y * size[1] * 0.5, (p.z * 0.5 + 0.5) * size[2]))
        verts.append(bm.verts.new(m @ p + Vector(pos)))
    out = bmesh.ops.convex_hull(bm, input=verts)
    faces = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace)]
    for v in out.get("geom_interior", []) + out.get("geom_unused", []):
        if isinstance(v, bmesh.types.BMVert) and v.is_valid and not v.link_faces:
            bm.verts.remove(v)
    bm.normal_update()
    base = rng.choice(palette)
    for f in faces:
        c = color_fn(f) if color_fn else base
        paint(bm, f, shade(rng, c, f.normal))
    return faces


def icicle(bm, rng, top, length, radius):
    ring = []
    for k in range(5):
        a = k / 5 * math.tau
        ring.append(bm.verts.new(top + Vector((math.cos(a) * radius, math.sin(a) * radius, 0))))
    tip = bm.verts.new(top + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), -length)))
    for k in range(5):
        f = bm.faces.new((ring[k], tip, ring[(k + 1) % 5]))
        paint(bm, f, ICICLE * rng.uniform(0.9, 1.05))
    paint(bm, bm.faces.new(ring), ICICLE)


def make_object(name, bm, material):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = False
    mesh.color_attributes.active_color = mesh.color_attributes["Col"]
    mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.95
    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    gamma = m.node_tree.nodes.new("ShaderNodeGamma")  # preview only: colours are sRGB values
    gamma.inputs["Gamma"].default_value = 2.2
    m.node_tree.links.new(attr.outputs["Color"], gamma.inputs["Color"])
    m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
    return m


H = 3.0       # wall height: one plateau level (instances are stretched to the real rise)
HALF_W = 2.1  # a segment is 3.75 m of cliff plus overlap with its neighbours
SMALL = False  # building a narrow piece (short runs of cliff): fewer stones
END_TUCK = 0.4  # how far (m) a canyon layer rolls back at the segment's ends
END_OUT = 0.45  # ...and how far it reaches sideways past the segment
EDGE = 0.75  # where the terrain's own top begins behind the face (the game shifts it there)

STONE = {"light": Vector((0.68, 0.64, 0.57)), "mid": Vector((0.51, 0.49, 0.47)), "dark": Vector((0.33, 0.32, 0.37)),
         "crack": Vector((0.24, 0.21, 0.25))}
ICE_STONE = {"light": Vector((0.62, 0.68, 0.76)), "mid": Vector((0.47, 0.53, 0.63)), "dark": Vector((0.32, 0.37, 0.48)),
             "crack": Vector((0.20, 0.23, 0.32))}
GRASS = [Vector((0.52, 0.55, 0.22)), Vector((0.60, 0.58, 0.24)), Vector((0.44, 0.50, 0.20))]
SOIL = Vector((0.36, 0.26, 0.17))
SNOW = Vector((0.90, 0.94, 0.98))
SUN = Vector((-0.45, -0.62, 0.64)).normalized()


def lit(rng, pal, normal, jitter=0.1):
    """Painted light like the reference: warm lit faces, cool shadowed ones."""
    t = max(0.0, min(1.0, normal.dot(SUN) * 0.9 + 0.4))
    c = pal["dark"].lerp(pal["mid"], min(1.0, t * 2.0)) if t < 0.5 else pal["mid"].lerp(pal["light"], (t - 0.5) * 2.0)
    return c * (1.0 + rng.uniform(-jitter, jitter))


def prism(bm, rng, cx, cy, rx, ry, z0, z1, color_fn, sides=6, taper=0.9, lean=(0.0, 0.0)):
    """An angular stone column: an irregular polygon pushed up, a bit narrower on top."""
    angles = sorted((k + rng.uniform(-0.3, 0.3)) / sides * math.tau for k in range(sides))
    low, top = [], []
    for a in angles:
        r = rng.uniform(0.86, 1.0)
        x, y = math.cos(a) * rx * r, math.sin(a) * ry * r
        low.append(bm.verts.new((cx + x, cy + y, z0)))
        top.append(bm.verts.new((cx + x * taper + lean[0], cy + y * taper + lean[1], z1 + rng.uniform(-0.05, 0.05))))
    faces = [bm.faces.new((low[k], low[(k + 1) % sides], top[(k + 1) % sides], top[k])) for k in range(sides)]
    faces.append(bm.faces.new(top))
    bm.normal_update()
    for f in faces:
        paint(bm, f, color_fn(f))
    return faces


def stone(bm, rng, cx, cy, rx, ry, z0, z1, color_fn, sides=6, lean=0.0, top=0.6, zmax=None):
    """One hewn block like the reference: an irregular polygon that leans back into
    the wall, bulges a little half-way up and ends in a chamfered, tilted top."""
    angles = sorted((k + rng.uniform(-0.32, 0.32)) / sides * math.tau for k in range(sides))
    radii = [rng.uniform(0.78, 1.0) for _ in range(sides)]
    h = z1 - z0
    chamfer = min(0.4, h * rng.uniform(0.14, 0.26))
    tilt = (rng.uniform(-0.12, 0.12), rng.uniform(-0.1, 0.02))
    off = rng.uniform(-0.12, 0.12) * rx
    levels = [(z0, 1.0, 0.0, 0.0), (z0 + h * rng.uniform(0.4, 0.6), rng.uniform(0.92, 1.03), lean * 0.5, off * 0.4),
              (z1 - chamfer, rng.uniform(0.8, 0.92), lean * 0.9, off * 0.8), (z1, top, lean, off)]
    if h < 1.9:  # short blocks do without the bulge (triangle budget)
        del levels[1]
    rings = []
    for n, (z, scale, dy, dx) in enumerate(levels):
        ring = []
        for a, r in zip(angles, radii):
            x, y = math.cos(a) * rx * r * scale, math.sin(a) * ry * r * scale
            j = 0.0 if n == 0 else 0.035
            zz = z + (x * tilt[0] + y * tilt[1] if n == len(levels) - 1 else rng.uniform(-j, j))
            ring.append(bm.verts.new((cx + dx + x + rng.uniform(-j, j), cy + dy + y + rng.uniform(-j, j), min(zz, H - 0.02 if zmax is None else zmax))))
        rings.append(ring)
    faces = []
    for a, b in zip(rings, rings[1:]):
        faces += [bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k])) for k in range(sides)]
    faces.append(bm.faces.new(rings[-1]))
    bm.normal_update()
    for f in faces:
        paint(bm, f, color_fn(f))
    return faces


def core(bm, rng, color_fn, dim=0.82, back=None, roof=None):
    """The solid rock behind the stones: a faceted sheet that follows the wall's lean
    and wraps round both ends, so no gap between stones shows what is behind the wall."""
    cols = 3 if SMALL else 6
    levels = [-0.3, 0.75, 1.8, H - 0.03]
    grid = []
    back = EDGE + 0.4 if back is None else back
    for z in levels:
        t = (z + 0.3) / (H + 0.3)
        row = [bm.verts.new((-HALF_W, back, z))]
        for k in range(cols + 1):
            x = -HALF_W + 2 * HALF_W * k / cols
            row.append(bm.verts.new((x, -0.04 + (EDGE - 0.1) * t + rng.uniform(-0.05, 0.05), z)))
        row.append(bm.verts.new((HALF_W, back, z)))
        grid.append(row)
    faces = []
    for a, b in zip(grid, grid[1:]):
        for k in range(len(a) - 1):
            faces.append(bm.faces.new((a[k], a[k + 1], b[k + 1])))
            faces.append(bm.faces.new((a[k], b[k + 1], b[k])))
    bm.normal_update()
    for f in faces:
        paint(bm, f, color_fn(f) * dim)
    if roof is not None:  # a lid on the block: a gap between the stones above shows rock, never a hole
        paint(bm, bm.faces.new(grid[-1]), roof)


def quad(bm, pts, color):
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    paint(bm, f, color)
    return f


def boulders(bm, rng, pal, count, pebbles):
    if SMALL and count:
        count, pebbles = rng.randint(0, 1), 1
    span = HALF_W - 0.5
    for k in range(count):  # the foot of the wall: big rounded blocks leaning on it
        s = rng.uniform(0.6, 0.8) if SMALL else rng.uniform(0.8, 1.2)
        x = -span + 2 * span * (k + rng.uniform(0.2, 0.8)) / count
        faces = chunk(bm, rng, (s, s * 0.85, s * rng.uniform(1.1, 1.6)), (x, rng.uniform(-0.55, -0.38), -0.12),
                      (math.radians(rng.uniform(-14, -4)), 0, rng.uniform(0, 3.14)), points=12, color_fn=lambda f: pal["mid"])
        for f in faces:
            paint(bm, f, lit(rng, pal, f.normal))
    for _ in range(pebbles):
        s = rng.uniform(0.14, 0.3)
        faces = chunk(bm, rng, (s * 1.3, s, s * 0.7), (rng.uniform(-span, span), rng.uniform(-1.0, -0.65), -0.03),
                      (0, 0, rng.uniform(0, 3.14)), points=7, color_fn=lambda f: pal["mid"])
        for f in faces:
            paint(bm, f, lit(rng, pal, f.normal))


def cap(bm, rng, top_col, side_col, thickness=0.2, overhang=0.12, lumpy=0.0, side_alpha=1.0, ragged=0.16, fringe=0.7):
    """The ragged edge of the plateau's turf: the game brings the terrain itself to
    EDGE behind the face, so this is only a narrow strip in front of it (over the
    columns' tops), dipping under the ground behind, with a fringe hanging down."""
    n = 5 if SMALL else 9
    front_top, front_low, back = [], [], []
    for k in range(n):
        x = (-HALF_W + 0.12 * HALF_W) + (2 * HALF_W - 0.24 * HALF_W) * k / (n - 1)  # no further than the stretch of cliff it covers
        y = EDGE - 0.22 - overhang + rng.uniform(-ragged, ragged)
        z = H + 0.04 + rng.uniform(0, lumpy)
        front_top.append(bm.verts.new((x, y, z)))
        front_low.append(bm.verts.new((x, y + 0.04, z - thickness)))
        back.append(bm.verts.new((x, EDGE + 0.3, H - 0.14)))
    for k in range(n - 1):
        paint(bm, bm.faces.new((front_low[k], front_low[k + 1], front_top[k + 1], front_top[k])), side_col * rng.uniform(0.9, 1.1), side_alpha * 0.75)  # 0.75: earth under the turf, hidden with the cap (hide_cap)
        shade_k = rng.uniform(0.93, 1.0)
        paint(bm, bm.faces.new((front_top[k], front_top[k + 1], back[k + 1])), top_col() * shade_k, 0.0)
        paint(bm, bm.faces.new((front_top[k], back[k + 1], back[k])), top_col() * shade_k, 0.0)
    for k in range(n - 1):  # fringe: grass (or snow) hanging over the edge
        a, b = front_top[k].co, front_top[k + 1].co
        for t in (0.25, 0.75):
            if rng.random() < fringe:
                m = a.lerp(b, t) + Vector((0, 0.02, 0))
                w = (b - a) * rng.uniform(0.12, 0.2)
                tip = m + Vector((rng.uniform(-0.05, 0.05), -rng.uniform(0.04, 0.14), -thickness - rng.uniform(0.1, 0.35)))
                f = bm.faces.new((bm.verts.new(m - w), bm.verts.new(tip), bm.verts.new(m + w)))
                paint(bm, f, Vector((1, 1, 1)) * rng.uniform(0.8, 0.95), 0.0)
    return [v.co.copy() for v in front_top]


def wall(rng, pal, color_fn=None, columns=(4, 5), ledges=0.6, sides=5):
    """Three rows of stones, like the reference's profile: tall blocks leaning back
    into the plateau, shorter ones stacked in front of them, boulders at the foot
    (added by the caller). A dark backing shows in the cracks."""
    bm = bmesh.new()
    fn = color_fn or (lambda f: lit(rng, pal, f.normal))
    core(bm, rng, fn)
    count = rng.randint(1, 2) if SMALL else rng.randint(*columns)
    widths = [rng.uniform(0.6, 1.5) for _ in range(count)]
    total = sum(widths)
    x = -HALF_W
    for w in widths:  # back row: full height
        w = w / total * 2 * HALF_W
        cx = x + w * 0.5
        cy = rng.uniform(0.3, 0.42)
        if rng.random() < ledges:  # two stacked blocks, the upper one set back
            split = H * rng.uniform(0.3, 0.62)
            stone(bm, rng, cx, cy - rng.uniform(0.08, 0.2), w * 0.68, 0.55, -0.3, split, fn, sides, 0.16, 0.7)
            stone(bm, rng, cx + rng.uniform(-0.08, 0.08), cy + 0.16, w * 0.64, 0.5, split - 0.25, H - rng.uniform(0.02, 0.12), fn, sides, 0.14, 0.72)
        else:
            stone(bm, rng, cx, cy, w * 0.66, 0.55, -0.3, H - rng.uniform(0.02, 0.1), fn, sides, 0.28, 0.72)
        x += w
    count = 1 if SMALL else rng.randint(3, 4)
    for k in range(count):  # middle row: shorter blocks leaning on the wall
        cx = -HALF_W + 2 * HALF_W * (k + rng.uniform(0.25, 0.75)) / count
        stone(bm, rng, cx, rng.uniform(-0.3, -0.12), min(rng.uniform(0.4, 0.62), HALF_W * 0.7), 0.42, -0.3, H * rng.uniform(0.38, 0.72), fn, 5,
              rng.uniform(0.18, 0.3), rng.uniform(0.45, 0.65))
    return bm


def rim(bm, rng, pal):
    """The top edge without turf: a row of low blocks astride the line where the
    plateau's ground begins, standing a little proud of it, so no strip of the
    terrain's own face shows between the tops of the tall stones."""
    fn = lambda f: lit(rng, pal, f.normal)
    count = 2 if SMALL else 5
    step = 2 * HALF_W / count
    for k in range(count):
        cx = -HALF_W + step * (k + 0.5) + rng.uniform(-0.12, 0.12) * step
        top = H + rng.uniform(0.05, 0.22)
        stone(bm, rng, cx, EDGE - rng.uniform(0.05, 0.25), step * rng.uniform(0.62, 0.78), rng.uniform(0.42, 0.55),
              H - rng.uniform(0.7, 1.0), top, fn, 5, rng.uniform(0.0, 0.08), rng.uniform(0.7, 0.85), zmax=top + 0.06)


def cliff_wall(seed):
    rng = random.Random(seed)
    bm = wall(rng, STONE)
    rim(bm, rng, STONE)
    boulders(bm, rng, STONE, rng.randint(2, 3), 6)
    cap(bm, rng, lambda: Vector((1.0, 1.0, 1.0)), SOIL)
    return bm


def shelf(bm, rng, x0, x1, y, z0, z1, back, color, top_color, bulge=0.16, joint=0.13, back_z=None):
    """One rounded block of a sandstone layer: its face swells between two joints and
    rolls in at the top and bottom edge; a flat ledge on top runs back to `back`."""
    ts = (0.0, 0.5, 1.0) if x1 - x0 < 0.9 else (0.0, 0.18, 0.5, 0.82, 1.0)
    swell = bulge * rng.uniform(0.7, 1.2)
    skew = rng.uniform(-0.06, 0.06)
    rows = []
    at_end = (abs(x0 + HALF_W) < 0.01, abs(x1 - HALF_W) < 0.01)
    round_top = min(0.12, (z1 - z0) * 0.3)
    for z, tuck in ((z0, 0.07), ((z0 + z1) * 0.5 + rng.uniform(-0.05, 0.05), 0.0), (z1 - round_top, 0.03), (z1, 0.05 + round_top)):
        row = []
        for t in ts:
            round_ = math.sin(math.pi * t) ** 0.6
            yy = y + joint * (1.0 - round_) - swell * round_ + tuck + skew * (t - 0.5) + rng.uniform(-0.015, 0.015)
            if (t == 0.0 and at_end[0]) or (t == 1.0 and at_end[1]):
                yy += END_TUCK  # the segment's end rolls back: neighbours meet in a groove
            xx = x0 + (x1 - x0) * t
            if t == 0.0 and at_end[0]:  # ...and reaches past it, filling the wedge at an outer corner
                xx -= END_OUT
            elif t == 1.0 and at_end[1]:
                xx += END_OUT
            row.append(bm.verts.new((xx, yy, z)))
        rows.append(row)
    ledge = [bm.verts.new((x0 + (x1 - x0) * t, back, z1 if back_z is None else back_z)) for t in ts]
    faces = []
    for a, b in zip(rows, rows[1:]):
        faces += [bm.faces.new((a[k], a[k + 1], b[k + 1], b[k])) for k in range(len(ts) - 1)]
    tops = [bm.faces.new((rows[-1][k], rows[-1][k + 1], ledge[k + 1], ledge[k])) for k in range(len(ts) - 1)]
    for k, x in ((0, x0), (-1, x1)):  # every block is closed at both ends: no hollow shows between blocks
        faces.append(bm.faces.new([r[k] for r in rows] + [ledge[k], bm.verts.new((x, back, z0))]))
    bm.normal_update()
    tone = rng.uniform(0.94, 1.06)
    for f in faces:
        paint(bm, f, shade(rng, color, f.normal, 0.025) * tone)
    for f in tops:
        paint(bm, f, top_color * tone * rng.uniform(0.97, 1.03))


def canyon_wall(seed):
    """Sandstone like concept-art/referencje/ref_pustynia.jpg: horizontal layers of
    rounded blocks, each layer set back from the one below, thin dark seams between
    them and a thick slab on top whose pale rock rim shows before the sand begins."""
    rng = random.Random(seed)
    first = rng.randrange(len(STRATA))
    pale = Vector((0.80, 0.66, 0.60))
    bm = bmesh.new()
    core(bm, rng, lambda f: STRATA[3], 0.9, roof=pale * 0.92)
    layers = []  # (z0, z1, recessed)
    z = -0.3
    slab = rng.uniform(0.36, 0.46)
    while z < H - slab - 0.3:
        t = min(rng.uniform(0.55, 0.9), H - slab - z)
        layers.append((z, z + t, False))
        z += t
        if z < H - slab - 0.35 and rng.random() < 0.6:  # a thin seam, tucked in
            t = rng.uniform(0.14, 0.22)
            layers.append((z, z + t, True))
            z += t
    layers.append((z, H - 0.02, False))
    for k, (z0, z1, recessed) in enumerate(layers):
        last = k == len(layers) - 1
        lean = max(0.0, z0) / H
        y = -0.42 + 0.5 * lean + (0.14 if recessed else 0.0) - (0.12 if last else 0.0) + rng.uniform(-0.03, 0.03)
        color = STRATA[0] * 0.88 if recessed else STRATA[(first + k) % len(STRATA)]
        back = EDGE + 0.35 if last else y + 0.75
        x = -HALF_W
        while x < HALF_W - 0.01:  # blocks of the layer, joints never line up
            w = HALF_W - x if (SMALL or recessed) else min(rng.uniform(0.8, 1.4) if last else rng.uniform(1.1, 2.1), HALF_W - x)
            if HALF_W - x - w < 0.7:
                w = HALF_W - x
            if last:  # the rim: slabs of uneven reach and height, so the outline is not a ruler line
                shelf(bm, rng, x, x + w, y + rng.uniform(-0.1, 0.12), z0, H + rng.uniform(0.02, 0.14), back, color,
                      pale * rng.uniform(0.9, 1.04), 0.22, 0.16)
            else:
                shelf(bm, rng, x, x + w, y, z0, z1, back, color, color.lerp(pale, 0.45),
                      0.05 if recessed else 0.16, 0.04 if recessed else 0.13)
            x += w
    pal = {"light": STRATA[2], "mid": STRATA[1], "dark": STRATA[0], "crack": STRATA[0]}
    for k in range(0 if SMALL else rng.randint(1, 2)):  # fallen slabs at the foot
        sz = rng.uniform(0.7, 1.1)
        faces = chunk(bm, rng, (sz * 1.3, sz, sz * 0.45), (rng.uniform(-1.5, 1.5), rng.uniform(-0.85, -0.6), -0.08),
                      (math.radians(rng.uniform(-8, 8)), math.radians(rng.uniform(-8, 8)), rng.uniform(0, 3.14)), points=10, boxy=0.7)
        for f in faces:
            paint(bm, f, lit(rng, pal, f.normal))
    boulders(bm, rng, pal, 0, 1 if SMALL else 3)
    # Sand drifting from the plateau onto the rim, in tongues: hides the straight edge of the terrain.
    cap(bm, rng, lambda: Vector((1.0, 1.0, 1.0)), Vector((0.85, 0.85, 0.85)), thickness=0.05, overhang=0.02, side_alpha=0.0,
        ragged=0.3, fringe=0.0)
    return bm


def snow_wall(seed):
    rng = random.Random(seed)
    bm = wall(rng, ICE_STONE, ledges=0.65)
    boulders(bm, rng, ICE_STONE, rng.randint(1, 2), 3)
    edge = cap(bm, rng, lambda: Vector((1.0, 1.0, 1.0)), SNOW * 0.9, thickness=0.42, overhang=0.3, lumpy=0.15)
    for _ in range(2 if SMALL else rng.randint(4, 6)):  # icicles under the snow's overhang
        p = rng.choice(edge)
        icicle(bm, rng, Vector((p.x + rng.uniform(-0.15, 0.15), p.y + rng.uniform(0.0, 0.12), H - 0.2)),
               rng.uniform(0.35, 1.0), rng.uniform(0.04, 0.08))
    return bm


def narrow(build):
    """The same wall as a 1.25 m piece (1.4 m wide) for short runs of cliff: corners
    and the steps of diagonal edges. Far fewer triangles than a squeezed segment."""
    def make(seed):
        global HALF_W, SMALL
        keep = HALF_W
        HALF_W, SMALL = 0.7, True
        try:
            return build(seed)
        finally:
            HALF_W, SMALL = keep, False
    return make


MODELS = [("Cliff_Wall", cliff_wall, 3, 100), ("Canyon_Wall", canyon_wall, 3, 200), ("Snow_Wall", snow_wall, 3, 300),
          ("Cliff_Wall_S", narrow(cliff_wall), 2, 150), ("Canyon_Wall_S", narrow(canyon_wall), 2, 250),
          ("Snow_Wall_S", narrow(snow_wall), 2, 350)]


def render(path, objects):
    for k, o in enumerate(objects):
        o.location = ((k % 3) * 6.0 - 6.0, (k // 3) * 9.0 - 6.0, 0) if k < 9 else (9.0 + ((k - 9) % 2) * 2.5, ((k - 9) // 2) * 9.0 - 6.0, 0)
        o.rotation_euler = (0, 0, math.radians(-25))
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.86, 0.86, 0.87, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(50), math.radians(-10), math.radians(-30))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 24.0
    cam.location = (0, -22, 24)
    cam.rotation_euler = (math.radians(48), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1500
    scene.render.resolution_y = 1300
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material("Rock")
    os.makedirs(os.path.abspath(OUT), exist_ok=True)
    objects = []
    for name, build, count, seed in MODELS:
        for k in range(count):
            o = make_object("%s%d" % (name if name.endswith("_S") else name + "_", k + 1), build(seed + k), mat)
            objects.append(o)
            print("%-14s tris: %d" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)))
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, o.name + ".glb"), export_format="GLB",
                                      use_selection=True, export_yup=True, export_colors=True, export_normals=True,
                                      export_texcoords=False, export_apply=True)
    if RENDER:
        render(RENDER, objects)


if __name__ == "__main__":
    main()
