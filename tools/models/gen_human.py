"""A human from a template mesh built in code (D-380): the trial of the new way to make people and armour.

blender -b -P tools/models/gen_human.py -- <out.glb> [--render sheet.png]

Not rings along a path (gen_humanoids.py) but a sculpted body:
1. a graph of joints with a thickness each (pelvis, waist, chest, shoulders, elbows, hands, fingers, hips,
   knees, feet, jaw, skull) wrapped by Blender's skin modifier: one closed quad mesh that branches well at the
   shoulders and hips;
2. smoothed (subdivision) and sculpted by "blobs": soft bumps and dents pushed along the normals (chest,
   shoulder muscles, shoulder blades, buttocks, calves, the jaw, cheekbones, brow, nose);
3. collapsed to the triangle budget, flat shaded: the facets of the references come from the collapse;
4. every face takes the bone its centre is nearest to (bone segments of humanoid_rig's skeleton).
Proportions are stylised for the top-down camera (Albion Online): head 1/5 of the height, big hands and feet.
Coordinates: metres, front is -Y, up is +Z, the figure's left is +X, T-pose.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "build/human.glb"
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else ""
GAME = "--game" in ARGS  # skeleton and the player's clips, as assets/characters/player.glb has them
CHECK = "--check" in ARGS
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def hexc(h):
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]  # stored linear, like the player's model (the game shows them as drawn)
    return Vector([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c])


PAL = {"skin": hexc("e0aa86"), "skin_dark": hexc("c48e6c"), "lip": hexc("a8634e"), "eye": hexc("2a1d17"), "white": hexc("efe9e2"),
       "brow": hexc("4a3020"), "hair": hexc("5a3a24"), "shirt": hexc("7d6853"), "trousers": hexc("6e5a47"),
       "steel": hexc("9aa1a9"), "steel_edge": hexc("cdd2d7"), "steel_dark": hexc("5d636b"), "leather": hexc("7a4a2c"),
       "leather_dark": hexc("5c3620"), "boot": hexc("4a2e1e"), "buckle": hexc("9aa0a6")}

# ---- the skeleton: humanoid_rig.PARENT names -> (head, tail), metres, T-pose ----------------------------------
PTS = {
    "root": ((0, 0.0, 0.84), (0, 0.0, 0.95)), "spine": ((0, 0.0, 0.95), (0, 0.0, 1.10)),
    "chest": ((0, 0.0, 1.10), (0, 0.005, 1.28)), "neck": ((0, 0.010, 1.29), (0, 0.006, 1.42)),
    "head": ((0, 0.004, 1.42), (0, 0.010, 1.66)), "ear_l": ((0.140, 0.012, 1.57), (0.162, 0.020, 1.60)),
    "arm_upper_l": ((0.165, 0.008, 1.255), (0.368, 0.010, 1.255)), "arm_lower_l": ((0.368, 0.010, 1.255), (0.552, 0.008, 1.255)),
    "hand_l": ((0.552, 0.008, 1.255), (0.660, 0.006, 1.253)), "fingers_l": ((0.660, 0.006, 1.253), (0.775, 0.005, 1.250)),
    "thumb_l": ((0.595, -0.045, 1.248), (0.664, -0.098, 1.240)),
    "leg_upper_l": ((0.100, 0.0, 0.80), (0.110, -0.004, 0.47)), "leg_lower_l": ((0.110, -0.004, 0.47), (0.120, 0.020, 0.10)),
    "leg_foot_l": ((0.120, 0.020, 0.10), (0.128, -0.180, 0.035)),
}
for _n in list(PTS):
    if _n.endswith("_l"):
        a, b = PTS[_n]
        PTS[_n[:-2] + "_r"] = ((-a[0], a[1], a[2]), (-b[0], b[1], b[2]))
PTS = {n: (Vector(a), Vector(b)) for n, (a, b) in PTS.items()}
NAMES = list(PTS)  # the face layer "bone" indexes this list
SEGS = {n: ab for n, ab in PTS.items() if not n.startswith("ear")}


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def bone_of(p):
    """The bone a point of the body belongs to: the nearest bone segment (the head and the hands win close calls)."""
    if p.z > 1.43 and abs(p.x) < 0.2:
        return "head"
    return min(SEGS, key=lambda n: seg_dist(p, *SEGS[n]) * (0.8 if n.startswith(("head", "fingers", "hand")) else 1.0))


K = 1.0 / 0.57  # a metaball alone shows 0.57 of its radius (threshold 0.6, stiffness 2)

# The body as metaballs (visible half sizes in metres): ("e", centre, (x, y, z)) ellipsoid, ("c", a, b, radius)
# capsule from a to b; mirrored to the right side when the centre lies on the left (x > 0.01); "neg" dents.
SHAPES = [
    # trunk
    ("e", (0, 0.01, 0.86), (0.150, 0.110, 0.100)), ("e", (0, 0.0, 0.99), (0.130, 0.098, 0.100)),
    ("e", (0, 0.0, 1.13), (0.160, 0.112, 0.120)), ("e", (0, 0.008, 1.245), (0.200, 0.108, 0.070)),
    ("e", (0.075, -0.072, 1.18), (0.075, 0.040, 0.058)),       # chest muscles
    ("e", (0.080, 0.078, 1.19), (0.068, 0.036, 0.080)),        # shoulder blades
    ("e", (0.070, 0.072, 0.84), (0.075, 0.055, 0.080)),        # buttocks
    ("e", (0.090, 0.020, 1.29), (0.085, 0.050, 0.040)),        # the muscle from neck to shoulder
    ("c", (0, 0.014, 1.27), (0, 0.004, 1.42), 0.066),            # neck
    # head (a fifth of the height)
    ("e", (0, 0.012, 1.630), (0.142, 0.155, 0.145)), ("e", (0, -0.032, 1.515), (0.112, 0.110, 0.092)),
    ("e", (0, -0.092, 1.452), (0.050, 0.040, 0.032)),          # chin
    ("e", (0.076, -0.070, 1.565), (0.044, 0.044, 0.034)),      # cheekbones
    ("e", (0, -0.142, 1.548), (0.022, 0.034, 0.044)),          # nose
    ("e", (0, -0.118, 1.625), (0.105, 0.032, 0.024)),          # brow
    ("e", (0.145, 0.012, 1.570), (0.018, 0.034, 0.050)),       # ears
    ("neg", (0.053, -0.138, 1.590), (0.033, 0.022, 0.020)),    # eye sockets
    # arms (T-pose along +X)
    ("e", (0.190, 0.005, 1.255), (0.082, 0.078, 0.082)),       # shoulder muscle
    ("c", (0.190, 0.008, 1.255), (0.365, 0.010, 1.255), 0.056), ("e", (0.275, -0.010, 1.262), (0.075, 0.058, 0.058)),
    ("c", (0.370, 0.010, 1.255), (0.545, 0.008, 1.255), 0.048), ("e", (0.430, 0.0, 1.258), (0.075, 0.055, 0.052)),
    ("e", (0.615, 0.005, 1.255), (0.060, 0.066, 0.032)),       # palm (big hands)
    ("e", (0.712, 0.005, 1.250), (0.060, 0.060, 0.028)),       # fingers together
    ("c", (0.600, -0.048, 1.248), (0.660, -0.094, 1.240), 0.024),  # thumb
    # legs
    ("e", (0.100, 0.0, 0.66), (0.088, 0.092, 0.170)), ("e", (0.110, -0.004, 0.47), (0.056, 0.058, 0.060)),
    ("e", (0.115, 0.022, 0.32), (0.060, 0.064, 0.110)), ("c", (0.112, 0.0, 0.47), (0.120, 0.020, 0.10), 0.045),
    ("e", (0.120, 0.020, 0.10), (0.046, 0.046, 0.046)),
    ("e", (0.125, -0.055, 0.048), (0.062, 0.140, 0.048)),     # big feet
]


def _element(mb, kind, a, b, c=None):
    e = mb.elements.new()
    e.stiffness = 2.0
    if kind in ("e", "neg"):
        r = max(b)
        e.type = "ELLIPSOID"
        e.co = a
        e.radius = r * K
        e.size_x, e.size_y, e.size_z = (x / r for x in b)
        e.use_negative = kind == "neg"
    else:  # capsule from a to b
        a, b = Vector(a), Vector(b)
        e.type = "CAPSULE"
        e.co = (a + b) / 2
        e.radius = c * K
        e.size_x = (b - a).length / 2
        e.rotation = Vector((1, 0, 0)).rotation_difference((b - a).normalized())


def body(name="Body", budget=2600):
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = mb.render_resolution = 0.008
    mb.threshold = 0.6
    for sh in SHAPES:
        kind = sh[0]
        left = (sh[1][0] if kind != "c" else max(sh[1][0], sh[2][0])) > 0.01
        for sx in ((1, -1) if left else (1,)):
            m = lambda p: (p[0] * sx, p[1], p[2])
            if kind == "c":
                _element(mb, kind, m(sh[1]), m(sh[2]), sh[3])
            else:
                _element(mb, kind, m(sh[1]), sh[2])
    ball = bpy.data.objects.new(name + "_mb", mb)
    bpy.context.collection.objects.link(ball)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ball.evaluated_get(dg))
    bpy.data.objects.remove(ball)
    me.name = name
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    sm = o.modifiers.new("smooth", "SMOOTH")  # the metaballs' seams and creases, before the collapse picks its facets
    sm.factor, sm.iterations = 0.6, 4
    bpy.ops.object.modifier_apply(modifier="smooth")
    dec = o.modifiers.new("dec", "DECIMATE")
    dec.ratio = min(1.0, budget / max(1, sum(len(p.vertices) - 2 for p in me.polygons)))
    bpy.ops.object.modifier_apply(modifier="dec")
    for p in me.polygons:
        p.use_smooth = False
    return o


def tag(o, bone=None):
    """The face layer "bone" (index in NAMES): one bone for the whole piece, or each face its nearest."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    layer = bm.faces.layers.int.get("bone") or bm.faces.layers.int.new("bone")
    for f in bm.faces:
        f[layer] = NAMES.index(bone(f) if callable(bone) else bone or bone_of(f.calc_center_median()))
    bm.to_mesh(o.data)
    bm.free()


def bones_of(o):
    layer = o.data.attributes["bone"].data
    return [NAMES[layer[i].value] for i in range(len(o.data.polygons))]


def colour(o, pick):
    """Flat colours per face: pick(polygon) -> rgb."""
    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0
    for p in me.polygons:
        c = pick(p)
        for li in p.loop_indices:
            col.data[li].color = tuple(c) + (1.0,)


def new_object(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = False
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for x in objs:
        x.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = objs[0].data.name = name
    return objs[0]


# ---- face: flat painted features lying on the skin ------------------------------------------------------------
def _decal(bm, tree, cx, z, w, h, col_layer, color, lift=0.002, tilt=0.0, n=6):
    """A small flat oval (n points) laid on the face where a ray from the front meets it."""
    hit = tree.ray_cast(Vector((cx, -0.5, z)), Vector((0, 1, 0)))
    if hit[0] is None:
        return
    p0, nrm = hit[0], hit[1]
    side = Vector((1, 0, 0))
    up = nrm.cross(side).normalized()
    side = up.cross(nrm).normalized()
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = math.cos(a) * w, math.sin(a) * h
        y += tilt * x
        q = p0 + side * x + up * y
        h2 = tree.ray_cast(q - nrm * 0.03 + Vector((0, -0.05, 0)), Vector((0, 1, 0)))
        base = h2[0] if h2[0] is not None else q
        pts.append(bm.verts.new(base + nrm * lift))
    f = bm.faces.new(pts)
    f.normal_update()
    if f.normal.dot(nrm) < 0:
        f.normal_flip()
    f[col_layer] = NAMES.index("head")
    return f


def features(body, mat):
    """Eyes (white, dark iris), brows and lips: their own small faces, joined into the body."""
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    layer = bm.faces.layers.int.new("bone")
    paint = []
    for sx in (1, -1):
        paint.append((_decal(bm, tree, sx * 0.049, 1.591, 0.015, 0.017, layer, None, 0.004, 0, 6), PAL["eye"]))
        paint.append((_decal(bm, tree, sx * 0.054, 1.628, 0.032, 0.008, layer, None, 0.005, -sx * 0.15, 6), PAL["brow"]))
    paint.append((_decal(bm, tree, 0.0, 1.494, 0.024, 0.006, layer, None, 0.003, 0, 6), PAL["lip"]))
    faces = {f.index: c for f, c in paint if f is not None}
    bm.faces.index_update()
    faces = {f.index: c for f, c in paint if f is not None}
    o = new_object("Face", bm, mat)
    colour(o, lambda p: faces.get(p.index, PAL["skin"]))
    return o


def hair(body, mat):
    """Short cropped hair: the scalp's faces lifted off the skin and given thickness."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    gone = []
    for f in bm.faces:
        c = f.calc_center_median()
        keep = c.z > 1.665 or (c.y > -0.045 and c.z > 1.53 - 0.5 * max(0.0, c.y)) or (c.y > 0.04 and c.z > 1.47)
        if abs(c.x) > 0.128 and c.z < 1.62 and c.y < 0.06:  # the ears stay bare
            keep = False
        if c.z < 1.44:
            keep = False
        if not keep:
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.010
    o = new_object("Hair", bm, mat)
    so = o.modifiers.new("thick", "SOLIDIFY")
    so.thickness, so.offset = 0.012, -1
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="thick")
    colour(o, lambda p: PAL["hair"] * (1.0 if p.normal.z > -0.2 else 0.85))
    tag(o, "head")
    return o


def undercloth(body, mat):
    """Shirt and trousers: the body without head, hands and feet, a few millimetres out."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    layer = bm.faces.layers.int["bone"]
    bare = {NAMES.index(n) for n in NAMES if n.startswith(("head", "hand", "fingers", "thumb", "ear"))}
    gone = [f for f in bm.faces if f[layer] in bare or (f[layer] == NAMES.index("neck") and f.calc_center_median().z > 1.33)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.007
    o = new_object("Undercloth", bm, mat)

    def pick(p):
        c = p.center
        base = PAL["boot"] if c.z < 0.14 else (PAL["trousers"] if c.z < 0.93 and abs(c.x) < 0.25 else PAL["shirt"])
        return base * (0.85 if p.normal.z < -0.5 else 1.0)
    colour(o, pick)
    return o


# ---- plate armour: rigid shells fitted to what they cover ------------------------------------------------------
class Shell:
    """A grid of rays (origin, outward direction); each ray finds the surface it covers, the plate lies `gap` above
    it (plus extra(i, j) for a ridge, a flare, a dome). Kept quads become a plate with thickness; the rim faces and
    the outer quads along the rim take the bright edge colour."""

    def __init__(self, tree, rays, gap, thick, keep=None, extra=None, cap=None, smooth=1, closed=False, reach=0.3, lip=1):
        self.rows, self.cols = len(rays), len(rays[0])
        self.closed = closed
        self.lip = lip
        r = []
        for i, row in enumerate(rays):
            rr = []
            for j, (o, d) in enumerate(row):
                d = Vector(d).normalized()
                far = Vector(o) + d * reach
                hit = tree.ray_cast(far, -d, reach)
                dist = (hit[0] - Vector(o)).dot(d) if hit[0] is not None else 0.0
                if cap is not None:
                    dist = min(dist, cap(i, j))
                rr.append(dist)
            r.append(rr)
        raw = [row[:] for row in r]
        for _ in range(smooth):  # a plate does not follow every bump of what it covers (but never sinks into one)
            r = [[(r[i][j] * 2 + r[i][(j - 1) % self.cols if closed else max(0, j - 1)] + r[i][(j + 1) % self.cols if closed else min(self.cols - 1, j + 1)]
                   + r[max(0, i - 1)][j] + r[min(self.rows - 1, i + 1)][j]) / 6 for j in range(self.cols)] for i in range(self.rows)]
            r = [[max(r[i][j], raw[i][j]) for j in range(self.cols)] for i in range(self.rows)]
        self.out, self.inn = [], []
        for i, row in enumerate(rays):
            ro, ri = [], []
            for j, (o, d) in enumerate(row):
                d = Vector(d).normalized()
                dist = r[i][j] + gap + (extra(i, j) if extra else 0.0)
                ro.append(Vector(o) + d * dist)
                ri.append(Vector(o) + d * (dist - thick))
            self.out.append(ro)
            self.inn.append(ri)
        nq = self.cols if closed else self.cols - 1
        self.keep = {(i, j) for i in range(self.rows - 1) for j in range(nq) if keep is None or keep(i, j)}

    def build(self, bm, layer_bone, bone, layer_col, body_col, edge_col):
        """Adds the plate to bm; the int layer `layer_col` gets 0 body, 1 edge."""
        cols = self.cols
        vo = [[bm.verts.new(p) for p in row] for row in self.out]
        vi = [[bm.verts.new(p) for p in row] for row in self.inn]
        J = lambda j: j % cols
        made = []

        def face(vs, kind):
            try:
                f = bm.faces.new(vs)
            except ValueError:
                return
            f[layer_bone] = NAMES.index(bone(f) if callable(bone) else bone)
            f[layer_col] = kind
            made.append(f)
        rim_edges = []
        for (i, j) in self.keep:
            q = [(i, j), (i, J(j + 1)), (i + 1, J(j + 1)), (i + 1, j)]
            lip = (i + 1, j) not in self.keep if self.lip > 0 else (i - 1, j) not in self.keep  # the rolled edge
            face([vo[a][b] for a, b in q], 1 if lip else 0)
            face([vi[a][b] for a, b in reversed(q)], 0)
            for k in range(4):  # rims where the neighbour across this side is not kept
                a, b = q[k], q[(k + 1) % 4]
                di, dj = (a[0] + b[0] + 1) // 2 - i, 0
                if k == 0:
                    other = (i - 1, j)
                elif k == 1:
                    other = (i, (j + 1) % cols if self.closed else j + 1)
                elif k == 2:
                    other = (i + 1, j)
                else:
                    other = (i, (j - 1) % cols if self.closed else j - 1)
                if other not in self.keep:
                    face([vo[a[0]][a[1]], vi[a[0]][a[1]], vi[b[0]][b[1]], vo[b[0]][b[1]]], 2)
        loose = [v for row in vo + vi for v in row if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        return made


def frame(axis):
    """Two directions square to an axis (the second one as near to +Z, or -Y for an upright axis, as can be)."""
    axis = Vector(axis).normalized()
    ref = Vector((0, -1, 0)) if abs(axis.z) > 0.9 else Vector((0, 0, 1))
    v = (ref - axis * ref.dot(axis)).normalized()
    return v.cross(axis).normalized(), v


def tube_rays(a, b, stations, angles):
    """Rays square to the segment a-b: rows at the shares `stations`, columns at `angles` (degrees, 0 = the
    frame's second direction: up for a limb lying along X, the front for an upright one; + turns toward the first)."""
    a, b = Vector(a), Vector(b)
    u, v = frame(b - a)
    return [[(a + (b - a) * t, (v * math.cos(math.radians(g)) + u * math.sin(math.radians(g)))) for g in angles] for t in stations]


def dome_rays(c, elevations, azimuths):
    """Rays from a centre: azimuth 0 = the front (-Y), + to the figure's left (+X); elevation up from level."""
    out = []
    for e in elevations:
        row = []
        for az in azimuths:
            ce, se = math.cos(math.radians(e)), math.sin(math.radians(e))
            row.append((c, (ce * math.sin(math.radians(az)), -ce * math.cos(math.radians(az)), se)))
        out.append(row)
    return out


def span(lo, hi, n):
    return [lo + (hi - lo) * k / (n - 1) for k in range(n)]


def lipspan(n):
    """n stations from 0 to 0.8 and one more at the end: the last row is the plate's narrow rolled edge."""
    return span(0, 0.8, n) + [1.0]


def surface(objs):
    verts, polys = [], []
    for o in objs:
        n = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def plates(cover, mat):
    """The plate armour of the sample (after ref_humanoid_gracz_a_plyty.jpg), one object per game slot."""
    tree = surface(cover)
    slots = {}

    def piece(slot, shell, bone, look="steel"):
        bm = slots.setdefault(slot, bmesh.new())
        lb = bm.faces.layers.int.get("bone") or bm.faces.layers.int.new("bone")
        lc = bm.faces.layers.int.get("look") or bm.faces.layers.int.new("look")
        lk = bm.faces.layers.int.get("kind") or bm.faces.layers.int.new("kind")
        made = shell.build(bm, lb, bone, lc, 0, 1)
        for f in made:
            f[lk] = f[lc]
            f[lc] = LOOKS.index(look)
        return made

    torso = lambda f: "chest" if f.calc_center_median().z > 1.12 else ("spine" if f.calc_center_median().z > 0.95 else "root")
    # breastplate and backplate in one: arm holes, a ridge down the front
    az = span(-180, 180, 25)[:-1]
    top = lambda g: 1.17 + 0.135 * math.cos(math.radians(g)) ** 2
    rows = []
    for t in span(0, 0.93, 8) + [1.0]:
        row = []
        for g in az:
            z = 0.935 + t * (top(g) - 0.935)
            row.append(((0, 0.0, z), (math.sin(math.radians(g)), -math.cos(math.radians(g)), 0)))
        rows.append(row)

    def ridge(i, j):
        g = az[j]
        front = max(0.0, 1 - abs(g) / 22.0)
        chest = math.sin(math.pi * min(1.0, i / 7.0))
        return 0.016 * front * chest + 0.010 * math.sin(math.pi * min(i, 7) / 7) + (0.006 if i == 0 else 0.0)
    piece("Chest", Shell(tree, rows, 0.012, 0.010, extra=ridge, closed=True, cap=lambda i, j: 0.23, smooth=2), torso)
    # belt over the plate's lower edge, with a buckle
    belt = tube_rays((0, 0, 0.915), (0, 0, 0.965), [0, 1], az)
    piece("Chest", Shell(tree, belt, 0.026, 0.012, closed=True, cap=lambda i, j: 0.23), "spine", "leather")
    buckle = tube_rays((0, 0, 0.92), (0, 0, 0.96), [0, 1], span(-14, 14, 3))
    piece("Chest", Shell(tree, buckle, 0.040, 0.010, smooth=0), "spine", "buckle")
    # tassets: three lames, front and back, each wider than the one above
    for k in range(3):
        z0, z1 = 0.925 - 0.072 * k, 0.925 - 0.072 * k - 0.085
        for lo, hi in ((-78, 78), (102, 258)):
            ring = [[((0, 0.0, z), (math.sin(math.radians(g)), -math.cos(math.radians(g)), 0)) for g in span(lo, hi, 9)] for z in (z0, z0 + 0.8 * (z1 - z0), z1)]
            hip = tube_rays((0, 0, 0.87), (0, 0, 0.88), [0, 0], span(lo, hi, 9))
            cap_r = [((Vector(o) + Vector(d) * 0.6) - Vector(o)).length for o, d in hip[0]]
            hips = []
            for o, d in hip[0]:
                hh = tree.ray_cast(Vector(o) + Vector(d) * 0.6, -Vector(d), 0.6)
                hips.append((hh[0] - Vector(o)).length if hh[0] is not None else 0.15)
            ring = [[(o, d) for o, d in row] for row in ring]
            sh = Shell(tree, ring, 0.0, 0.008, cap=lambda i, j, h=hips: 0.0, smooth=0,
                       extra=lambda i, j, h=hips, k=k: h[j] + 0.030 + 0.014 * k + 0.009 * i)
            piece("Chest", sh, "root")
    # pauldrons: a domed cap and two lames down the upper arm
    for sx, side in ((1, "l"), (-1, "r")):
        for k, (x0, x1, reach, grow) in enumerate(((0.125, 0.285, 118, 0.026), (0.268, 0.330, 104, 0.030), (0.315, 0.370, 96, 0.026))):
            n = 6 if k == 0 else 3
            rays = tube_rays((sx * x0, 0.008, 1.255), (sx * x1, 0.008, 1.255), span(0, 1, n), span(-reach, reach, 13))
            dome = (lambda i, j, n=n: 0.026 + 0.028 * math.sin(math.pi * (0.15 + 0.85 * i / (n - 1))) * (1 - abs(j - 6) / 14)) if k == 0 else (lambda i, j, g=grow: g + 0.006 * i)
            piece("Chest", Shell(tree, rays, 0.0, 0.009, extra=dome, smooth=1, reach=0.14), "arm_upper_" + side)
        # elbow cop, vambrace
        rays = tube_rays((sx * 0.338, 0.010, 1.255), (sx * 0.398, 0.010, 1.255), lipspan(3), span(-180, 180, 13)[:-1])
        piece("Hands", Shell(tree, rays, 0.016, 0.008, extra=lambda i, j: 0.012 * math.sin(math.pi * i / 3), closed=True, reach=0.12), "arm_lower_" + side)
        rays = tube_rays((sx * 0.405, 0.009, 1.255), (sx * 0.545, 0.008, 1.255), lipspan(4), span(-180, 180, 13)[:-1])
        piece("Hands", Shell(tree, rays, 0.012, 0.008, extra=lambda i, j: 0.004 * i + (0.006 if i == 4 else 0), closed=True, reach=0.12), "arm_lower_" + side)
        # gauntlet: cuff, the back of the hand, finger lames
        rays = tube_rays((sx * 0.548, 0.008, 1.255), (sx * 0.600, 0.008, 1.255), lipspan(2), span(-180, 180, 13)[:-1])
        piece("Hands", Shell(tree, rays, 0.020, 0.007, extra=lambda i, j: 0.010 * (1 - i / 2), closed=True, reach=0.12), "hand_" + side)
        rays = tube_rays((sx * 0.595, 0.007, 1.255), (sx * 0.668, 0.006, 1.253), lipspan(3), span(-120, 120, 9))
        piece("Hands", Shell(tree, rays, 0.008, 0.007, smooth=1, reach=0.12), "hand_" + side)
        for k in range(3):
            a, b = 0.662 + 0.036 * k, 0.662 + 0.036 * k + 0.040
            rays = tube_rays((sx * a, 0.006, 1.253), (sx * b, 0.005, 1.251), lipspan(2), span(-110, 110, 7))
            piece("Hands", Shell(tree, rays, 0.006 + 0.002 * (2 - k), 0.006, smooth=0, reach=0.12), "fingers_" + side)
        # knee cop, greave, sabaton
        knee, ankle = Vector((sx * 0.110, -0.004, 0.47)), Vector((sx * 0.120, 0.020, 0.10))
        axis = (ankle - knee).normalized()
        rays = tube_rays(knee - axis * 0.065, knee + axis * 0.06, lipspan(4), span(-100, 100, 9))
        piece("Feet", Shell(tree, rays, 0.014, 0.009, extra=lambda i, j: 0.018 * math.sin(math.pi * i / 4) * math.cos(math.radians(span(-100, 100, 9)[j]) * 0.7), reach=0.12), "leg_lower_" + side)
        rays = tube_rays(knee + axis * 0.065, ankle + axis * 0.02, lipspan(5), span(-180, 180, 13)[:-1])
        piece("Feet", Shell(tree, rays, 0.012, 0.008, extra=lambda i, j: 0.010 * (1 - i / 5) ** 2, closed=True, cap=lambda i, j: 0.09, reach=0.12), "leg_lower_" + side)
        rays = [[((sx * 0.124, y, 0.035), (math.sin(math.radians(g)) * sx, 0, math.cos(math.radians(g)))) for g in span(-110, 110, 9)]
                for y in span(0.07, -0.215, 6)]
        piece("Feet", Shell(tree, rays, 0.010, 0.008, extra=lambda i, j: 0.004 * (i % 2), cap=lambda i, j: 0.09, reach=0.12), "leg_foot_" + side)
    # helmet: a round skull with a pointed brow, cheek plates and a flared neck guard; the face stays open
    el = span(-42, 89, 11)
    azs = span(-180, 180, 25)[:-1]
    rays = dome_rays((0, 0.012, 1.585), el, azs)

    def open_face(i, j):
        g = abs(azs[j]) if abs(azs[j]) <= 180 else 0
        e = (el[i] + el[i + 1]) / 2
        a = abs(azs[j] + 7.5)
        return not (a < 52 and e < 16 - 0.15 * max(0.0, a - 30))

    def helm(i, j):
        e, g = el[i], azs[j]
        brow = max(0.0, 1 - abs(g) / 45.0) * max(0.0, 1 - abs(e - 22) / 18.0) * 0.040
        guard = max(0.0, -e - 5) / 37.0 * 0.035
        comb = max(0.0, 1 - min(abs(g), 180 - abs(g)) / 16.0) * min(1.0, max(0.0, e - 10) / 30) * 0.016
        return 0.016 + brow + guard + comb
    piece("Head", Shell(tree, rays, 0.0, 0.010, keep=open_face, extra=helm, closed=True, smooth=2, reach=0.2, lip=-1), "head")
    out = {}
    for slot, bm in slots.items():
        o = new_object(slot + "_plate", bm, mat)
        lk = o.data.attributes["kind"].data
        lc = o.data.attributes["look"].data

        def pick(p, lk=lk, lc=lc):
            look, kind = LOOKS[lc[p.index].value], lk[p.index].value
            base = PAL[look]
            if look == "steel":
                base = PAL["steel_dark"] if kind == 2 else (PAL["steel_edge"] if kind == 1 else base)
            elif kind == 2:
                base = PAL["leather_dark"] if look == "leather" else base * 0.8
            return base
        colour(o, pick)
        out[slot] = o
    return out


LOOKS = ["steel", "leather", "buckle"]


def material():
    mat = bpy.data.materials.new("Human")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes["Principled BSDF"]
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    mat.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    return mat


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material()
    o = body()
    o.data.materials.append(mat)
    tag(o)
    colour(o, lambda p: PAL["skin_dark"] if p.normal.z < -0.6 and p.center.z > 1.3 else PAL["skin"])
    face = features(o, mat)
    o = join([o, face], "Body")
    pieces = {"Body": o, "Hair": hair(o, mat), "Undercloth": undercloth(o, mat)}
    pieces.update(plates(list(pieces.values()), mat))
    for n, x in pieces.items():
        print("%-12s tris %5d  size %.2f x %.2f x %.2f" % (n, tris(x), *x.dimensions))
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    chosen = list(pieces.values())
    anim = {}
    if GAME:
        argv, sys.argv = sys.argv, sys.argv[:1]  # gen_animals reads its own arguments on import
        import animal_rig
        import gen_animals as ga
        import humanoid_check
        import humanoid_clips
        import humanoid_rig
        sys.argv = argv
        arm = humanoid_rig.rig("Player", PTS)
        humanoid_rig.attach(arm, pieces["Body"], NAMES, PTS)
        clips = humanoid_clips.CLIPS["player"]
        speeds = ga.game_speeds("player") or {"walk": 1.6, "run": 4.4}
        actions = animal_rig.animate(arm, clips, speeds)
        for n, x in pieces.items():
            if n != "Body":
                humanoid_rig.attach(arm, x, NAMES, PTS, loose=0.35 if n == "Chest" else 0.0, cloth=n in ("Chest", "Undercloth"))
        print("clips: %s" % ", ".join(actions))
        if CHECK:
            numbers = humanoid_check.measure(arm, list(pieces.values()), actions, clips)
            wrong = humanoid_check.verdict(numbers, clips)
            print("plate clips: %d of %d pass" % (sum(1 for w in wrong.values() if not w), len(wrong)))
            for line in humanoid_check.report(numbers, wrong):
                print("  CHECK " + line)
        chosen.append(arm)
        anim = dict(export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_animations=True, export_optimize_animation_size=True)
    bpy.ops.object.select_all(action="DESELECT")
    for x in chosen:
        x.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_colors=True, export_texcoords=False,
                              export_normals=True, export_apply=not GAME, export_yup=True, **anim)


if __name__ == "__main__":
    main()
