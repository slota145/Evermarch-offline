"""Tools, weapons and off-hand items held by characters (axe, pickaxe, sickle, sword, dagger, shield, torch,
book), tiers T1..T6, after the item icons.

Run headless:  blender -b -P tools/models/gen_held_items.py -- [out.glb] [--render sheet.png] [--only sword,dagger]

References: game/assets/icons/items/<kind>_t<N>.png (copper, iron, cobalt, silver, star iron,
mythril; ornaments grow with the tier). One glb with one object per tool, named axe_t1 .. dagger_t6.

Tool-socket space (the place "hand" of CharacterModel.PLACES in the right fist of assets/characters/player.glb):
the handle runs along +Y with the head at the +Y end, the working edge (axe blade, long pick point) looks
along -Z, X is the flat side of the blade, the origin is the middle of the two-handed grip (one-handed tools
like the sickle and swords: the middle of their grip; the bone lies in the right fist; blades point along +Y
with the edges towards -Z / +Z). Off-hand items (left hand) use the same space mirrored by the game: the
torch handle runs along +Y with the flame up; the shield and the book have the grip at the origin and are
turned into place by CharacterModel.PLACES. Shapes are built in metres and
scaled by 1 / CHARACTER_HEIGHT on export (the first character model was 1 unit tall; the game scales them back).
Flat shading, sRGB vertex colours in "Col", no UVs or textures. Faces with material index 1 use the
material "Glow" (gems of the top tiers): the game makes them shine.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None  # kinds on the sheet
POS = [a for i, a in enumerate(ARGS) if not a.startswith("--") and (i == 0 or ARGS[i - 1] not in ("--render", "--only"))]
OUT = POS[0] if POS else "game/assets/models/held_items.glb"

CHARACTER_HEIGHT = 1.8
V = Vector
LIGHT = V((0.35, 0.55, 0.75)).normalized()  # mild painted light in tool space; the game lights the rest


def hexc(h):
    return V((int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0))


# Metals per tier, from the icons: (dark, mid, light, sharpened edge). Pale metals are darker than on
# the icons: in the game's sun they burn out to white.
METAL = {
    1: [hexc(h) for h in ("7a4026", "b8683a", "d89060", "f0b488")],  # copper
    2: [hexc(h) for h in ("383b3e", "55595d", "6e7276", "9a9ea2")],  # iron
    3: [hexc(h) for h in ("22386a", "3a5694", "5674b0", "c98a4a")],  # cobalt, bronze edge
    4: [hexc(h) for h in ("4a4c62", "72748c", "9294aa", "c2c4d4")],  # silver
    5: [hexc(h) for h in ("2a2858", "443e86", "6260b4", "a89ce8")],  # star iron
    6: [hexc(h) for h in ("3e6496", "6890c4", "8cb4e0", "c4e2fa")],  # mythril
}
WOOD = [hexc(h) for h in ("6a3e22", "94643a", "b48454")]
PALE_WOOD = [hexc(h) for h in ("8a7458", "b09878", "c8b494")]  # T6 handle
LEATHER = [hexc(h) for h in ("3a2018", "5c3022", "74402a")]
PURPLE_LEATHER = [hexc(h) for h in ("2c1a30", "46284a", "5c3862")]  # T5 pickaxe grip
CORD = [hexc(h) for h in ("8a7450", "b49c6c", "cdb88a")]
GOLD = [hexc(h) for h in ("9a7424", "d0a640", "f0d070")]
GEM = {5: hexc("c8b8ff"), 6: hexc("9ee8ff")}
TRIM = {1: None, 2: METAL[2], 3: GOLD, 4: METAL[4], 5: GOLD, 6: GOLD}  # rings, langets, caps


class Paint:
    def __init__(self, bm, rng):
        self.bm, self.rng = bm, rng
        self.layer = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")

    def face(self, f, pal, jitter=0.04, glow=False):
        """pal: [dark, mid, light] (or a single colour); lit by the face normal."""
        f.normal_update()
        if isinstance(pal, Vector):
            c = pal * (1.0 + self.rng.uniform(-jitter, jitter))
        else:
            k = max(-1.0, min(1.0, f.normal.dot(LIGHT) + self.rng.uniform(-jitter, jitter) * 3))
            c = pal[1].lerp(pal[2], k) if k > 0 else pal[1].lerp(pal[0], -k * 0.8)
        for loop in f.loops:
            loop[self.layer] = (min(1, max(0, c.x)), min(1, max(0, c.y)), min(1, max(0, c.z)), 1.0)
        if glow:
            f.material_index = 1


def frame(d):
    """Side axes of a path running along d (paths lie in the Y-Z plane, X is always a side)."""
    u = V((1, 0, 0))
    w = d.cross(u).normalized()
    return u, w


def tube(p, pts, radii, sides, pal, squash=1.0, phase=0.0, caps=(True, True), wobble=None, glow=False):
    """Faceted tube along pts. radii per point; squash scales the X side; wobble(i, angle) -> offset along
    the path (tilted bands of a wrap)."""
    bm = p.bm
    rings = []
    for i, c in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u, w = frame(d)
        ring = []
        for s in range(sides):
            a = phase + s * math.tau / sides
            off = d * wobble(i, a) if wobble and 0 < i < len(pts) - 1 else V((0, 0, 0))
            ring.append(bm.verts.new(c + u * math.cos(a) * radii[i] * squash + w * math.sin(a) * radii[i] + off))
        rings.append(ring)
    faces = []
    for i in range(len(rings) - 1):
        for s in range(sides):
            f = bm.faces.new((rings[i][s], rings[i][(s + 1) % sides], rings[i + 1][(s + 1) % sides], rings[i + 1][s]))
            faces.append((i, f))
    for i, f in faces:
        p.face(f, pal(i) if callable(pal) else pal, glow=glow)
    if caps[0]:
        f = bm.faces.new(list(reversed(rings[0])))
        p.face(f, pal(0) if callable(pal) else pal, glow=glow)
    if caps[1]:
        f = bm.faces.new(rings[-1])
        p.face(f, pal(len(rings) - 2) if callable(pal) else pal, glow=glow)
    return rings


def hull(p, pts, pal, glow=False):
    bm = p.bm
    before = set(bm.faces)
    verts = [bm.verts.new(q) for q in pts]
    res = bmesh.ops.convex_hull(bm, input=verts)
    junk = {g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(junk), context="VERTS")
    new = [f for f in bm.faces if f not in before]
    for f in new:
        p.face(f, pal, glow=glow)
    return new


def gem(p, centre, rx, ry, rz, pal, glow=False):
    """Octahedron (a cut stone / diamond cap)."""
    return hull(p, [centre + V((rx, 0, 0)), centre - V((rx, 0, 0)), centre + V((0, ry, 0)),
                    centre - V((0, ry, 0)), centre + V((0, 0, rz)), centre - V((0, 0, rz))], pal, glow)


def box(p, lo, hi, pal):
    return hull(p, [V((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)], pal)


def loft(p, cols, pal_for_col, glow_for_col=None):
    """Blade loft: cols = [(z, [y per row bottom->top], half_thickness, [z offset per row])]; the blade is
    the surface through these columns, mirrored on +X / -X. Column strips are painted by pal_for_col(i)."""
    bm = p.bm
    grid = []
    for z, ys, t, dz in cols:
        grid.append([(bm.verts.new(V((t, y, z + o))), bm.verts.new(V((-t, y, z + o)))) for y, o in zip(ys, dz)])
    rows = len(cols[0][1])
    for i in range(len(cols) - 1):
        pal = pal_for_col(i)
        glow = bool(glow_for_col and glow_for_col(i))
        a, b = grid[i], grid[i + 1]
        for r in range(rows - 1):
            p.face(bm.faces.new((a[r][0], b[r][0], b[r + 1][0], a[r + 1][0])), pal, glow=glow)  # +X side
            p.face(bm.faces.new((a[r + 1][1], b[r + 1][1], b[r][1], a[r][1])), pal, glow=glow)  # -X side
        p.face(bm.faces.new((a[-1][0], b[-1][0], b[-1][1], a[-1][1])), pal)  # top
        p.face(bm.faces.new((a[0][1], b[0][1], b[0][0], a[0][0])), pal)  # bottom
    for idx, flip in ((0, False), (len(grid) - 1, True)):
        ring = [v for v, _ in grid[idx]] + [v for _, v in reversed(grid[idx])]
        p.face(bm.faces.new(ring if flip else list(reversed(ring))), pal_for_col(min(idx, len(cols) - 2)))
    return grid


def star(p, centre, size, normal_x, pal):
    """A four-point sparkle lying on a blade cheek (+X or -X side)."""
    bm = p.bm
    x = centre.x
    pts = []
    for k in range(8):
        a = k * math.tau / 8
        r = size if k % 2 == 0 else size * 0.3
        pts.append(bm.verts.new(V((x, centre.y + math.cos(a) * r, centre.z + math.sin(a) * r))))
    mid = bm.verts.new(V((x + 0.002 * normal_x, centre.y, centre.z)))
    for k in range(8):
        f = bm.faces.new((mid, pts[k], pts[(k + 1) % 8]) if normal_x > 0 else (mid, pts[(k + 1) % 8], pts[k]))
        p.face(f, pal, jitter=0.0, glow=True)


# --- handle and its fittings -------------------------------------------------------------------
BUTT, TOP = -0.19, 0.74  # handle ends along Y (m); grip middle at 0
HEAD_Y = 0.645  # middle of the head


def handle_path(curve):
    """Points of the handle; curve > 0 bends the butt forward (towards -Z) like the icons."""
    pts = []
    for i in range(13):
        t = i / 12
        y = BUTT + (TOP - BUTT) * t
        z = -curve * (1 - t) ** 2 + curve * 0.25 * math.sin(t * math.pi)
        pts.append(V((0, y, z)))
    return pts


def handle_z(curve, y):
    t = (y - BUTT) / (TOP - BUTT)
    return -curve * (1 - t) ** 2 + curve * 0.25 * math.sin(t * math.pi)


def handle(p, tier, kind, curve):
    wood = PALE_WOOD if tier == 6 else WOOD
    pts = handle_path(curve)
    radii = []
    for q in pts:
        t = (q.y - BUTT) / (TOP - BUTT)
        r = 0.026 + 0.005 * (1 - t)  # thicker at the butt
        radii.append(r)
    tube(p, pts, radii, 7, wood, squash=0.86, phase=0.2)


def band(p, curve, y0, y1, r, pal, sides=8, steps=1, wobble=None):
    pts = [V((0, y, handle_z(curve, y))) for y in (y0 + (y1 - y0) * k / steps for k in range(steps + 1))]
    return tube(p, pts, [r] * len(pts), sides, pal, squash=0.88, wobble=wobble)


def grip(p, tier, curve, kind):
    """Wrap where the hands hold: cord just under the head on T1, leather grip and metal rings above."""
    if tier == 1:
        if kind == "axe":
            band(p, curve, HEAD_Y - 0.13, HEAD_Y - 0.075, 0.0305, lambda i: CORD, steps=4,
                 wobble=lambda i, a: 0.006 * math.cos(a))
        else:
            band(p, curve, -0.17, -0.04, 0.0335, lambda i: CORD if i % 2 == 0 else [c * 0.85 for c in CORD],
                 steps=6, wobble=lambda i, a: 0.008 * math.cos(a))
        return
    if tier == 2 and kind == "axe":
        return  # plain hickory handle on the icon
    leather = PURPLE_LEATHER if (tier == 5 and kind == "pickaxe") else LEATHER
    if tier == 6:
        leather = PALE_WOOD
    y0, y1 = -0.17, 0.12 if kind == "pickaxe" else 0.06
    band(p, curve, y0, y1, 0.0325, lambda i: leather if i % 2 == 0 else [c * 1.18 for c in leather],
         steps=10, wobble=lambda i, a: 0.009 * math.cos(a))
    trim = TRIM[tier]
    band(p, curve, y1, y1 + 0.022, 0.0355, trim)  # ring above the grip
    if tier >= 4:
        band(p, curve, -0.13, -0.11, 0.0355, trim)  # a second ring low on the grip
    if tier == 6:  # gold filigree: a few thin rings up the pale handle
        for y in (0.24, 0.33, 0.42, 0.51):
            band(p, curve, y, y + 0.012, 0.0295, GOLD)


def pommel(p, tier, curve, butt=BUTT):
    z = handle_z(curve, butt)
    c = V((0, butt, z))
    if tier == 3:  # flared wooden knob
        tube(p, [c + V((0, -0.008, 0)), c + V((0, 0.012, 0)), c + V((0, 0.03, 0))], [0.034, 0.037, 0.03], 8, WOOD,
             squash=0.9)
    if tier == 4:
        tube(p, [c + V((0, -0.012, 0)), c + V((0, 0.03, 0))], [0.032, 0.040], 8, METAL[4], squash=0.9)
    elif tier >= 5:
        tube(p, [c + V((0, 0.0, 0)), c + V((0, 0.03, 0))], [0.032, 0.039], 8, GOLD, squash=0.9)
        gem(p, c + V((0, -0.02, 0)), 0.03, 0.038, 0.03, GOLD)


def langets(p, tier, curve, metal):
    """Metal straps riveted down the handle below the head (both flat sides)."""
    if tier < 2:
        return
    trim = METAL[2] if tier == 2 else TRIM[tier]
    for sx in (1, -1):
        y0, y1 = HEAD_Y - 0.15, HEAD_Y - 0.04
        z0 = handle_z(curve, (y0 + y1) / 2)
        box(p, V((0.0 if sx > 0 else -0.032, y0, z0 - 0.013)), V((0.032 if sx > 0 else 0.0, y1, z0 + 0.013)), trim)
        gem(p, V((sx * 0.033, y0 + 0.03, z0)), 0.005, 0.009, 0.009, GOLD if tier >= 3 else METAL[2])


# --- axe -----------------------------------------------------------------------------------------
def axe(tier):
    rng = random.Random(100 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    curve = 0.03
    handle(p, tier, "axe", curve)
    grip(p, tier, curve, "axe")
    pommel(p, tier, curve)
    langets(p, tier, curve, metal)
    hz = handle_z(curve, HEAD_Y)
    big = 1.12 + 0.035 * (tier - 1)  # higher tiers: a slightly bigger, more flared blade
    # columns from the poll (behind the handle, +Z) to the edge (-Z): (z, [bottom, mid, top], half thickness)
    # columns from the poll (behind the handle, +Z) to the edge (-Z): (z, bottom, top, half thickness, bulge)
    spec = [
        (0.050, -0.046, 0.046, 0.028, 0.0),
        (0.032, -0.056, 0.056, 0.036, 0.0),
        (-0.032, -0.056, 0.056, 0.036, 0.0),
        (-0.062, -0.062, 0.058, 0.021, 0.0),
        (-0.105, -0.092 * big, 0.064 * big, 0.015, 0.004),
        (-0.150, -0.148 * big, 0.076 * big, 0.011, 0.012),
        (-0.192, -0.198 * big, 0.090 * big, 0.008, 0.022),
        (-0.214, -0.216 * big, 0.098 * big, 0.003, 0.030),
    ]
    cols = []
    for z, lo, hi, t, bulge in spec:
        ys = [HEAD_Y + lo + (hi - lo) * r / 4 for r in range(5)]
        dz = [-bulge * math.sin(math.pi * (r + 0.6) / 4.6) for r in range(5)]  # convex edge, the beard sweeps back
        cols.append((hz + z * (big if z < 0 else 1.0), ys, t, dz))
    edge = metal[3]
    shade = [metal[0], metal[1], metal[2]]
    loft(p, cols, lambda i: [edge * 0.7, edge * 0.85, edge * 0.95] if i == len(cols) - 2 else shade)  # thin, catches the sun
    # tip of the handle poking out above the head (T1-T3 icons)
    if tier <= 3:
        tube(p, [V((0, HEAD_Y + 0.05, hz)), V((0, HEAD_Y + 0.075, hz))], [0.025, 0.023], 7, WOOD, squash=0.86)
    face_z = hz - 0.10 * big
    if tier == 4:  # engraved boss on both cheeks
        for sx in (1, -1):
            gem(p, V((sx * 0.016, HEAD_Y - 0.01, face_z)), 0.008, 0.034, 0.026, [metal[0], metal[1], metal[3]])
    if tier == 5:  # gold rim along the top of the blade, sparkles on the cheeks
        tube(p, [V((0, HEAD_Y + 0.054, hz - 0.03)), V((0, HEAD_Y + 0.066 * big, hz - 0.13 * big)),
                 V((0, HEAD_Y + 0.084 * big, hz - 0.19 * big))], [0.012, 0.011, 0.009], 6, GOLD)
        for sx in (1, -1):
            star(p, V((sx * 0.0155, HEAD_Y - 0.015, face_z + 0.01)), 0.032, sx, GEM[5])
            star(p, V((sx * 0.0115, HEAD_Y - 0.10, face_z - 0.06)), 0.018, sx, GEM[5])
    if tier == 6:  # gold diamond with a shining gem, a back spike
        for sx in (1, -1):
            gem(p, V((sx * 0.027, HEAD_Y - 0.01, hz - 0.06)), 0.012, 0.044, 0.03, GOLD)
            gem(p, V((sx * 0.037, HEAD_Y - 0.01, hz - 0.06)), 0.007, 0.022, 0.015, GEM[6], glow=True)
        hull(p, [V((s1 * 0.02, HEAD_Y + s2 * 0.03, hz + 0.05)) for s1 in (1, -1) for s2 in (1, -1)]
             + [V((0, HEAD_Y, hz + 0.11))], metal)
    return bm


# --- pickaxe -------------------------------------------------------------------------------------
def arm(p, hz, side, length, rise, drop, r0, tip, pal):
    """One curved pick arm from the collar: side -1 = working point (-Z), +1 = back point."""
    a = V((0, HEAD_Y, hz + side * 0.03))
    b = V((0, HEAD_Y + rise, hz + side * length * 0.55))
    c = V((0, HEAD_Y - drop, hz + side * length))
    pts = [a.lerp(b, t).lerp(b.lerp(c, t), t) for t in (k / 6 for k in range(7))]
    radii = [r0 + (tip - r0) * (k / 6) ** 0.8 for k in range(7)]
    tube(p, pts, radii, 6, pal, squash=0.72, phase=math.pi / 6, caps=(False, True))


def pickaxe(tier):
    rng = random.Random(200 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    curve = 0.0
    handle(p, tier, "pickaxe", curve)
    grip(p, tier, curve, "pickaxe")
    pommel(p, tier, curve)
    hz = 0.0
    shade = [metal[0], metal[1], metal[2]]
    big = 1.0 + 0.03 * (tier - 1)
    arm(p, hz, -1, 0.30 * big, 0.045, 0.13 * big, 0.042, 0.004, shade)  # long working point
    arm(p, hz, 1, 0.21 * big, 0.036, 0.095 * big, 0.038, 0.007, shade)
    collar = TRIM[tier] if tier in (4, 5, 6) else metal
    cpal = [collar[0], collar[1], collar[2]] if collar is not metal else shade
    box(p, V((-0.038, HEAD_Y - 0.06, hz - 0.044)), V((0.038, HEAD_Y + 0.045, hz + 0.044)), cpal)
    if tier in (1, 2, 3):  # handle tip above the collar
        tube(p, [V((0, HEAD_Y + 0.04, hz)), V((0, HEAD_Y + 0.062, hz))], [0.025, 0.023], 7, WOOD, squash=0.86)
    if tier == 3:  # bronze rivet strap below the collar
        for sx in (1, -1):
            gem(p, V((sx * 0.04, HEAD_Y, hz)), 0.006, 0.01, 0.01, [METAL[3][3] * 0.8, METAL[3][3], METAL[3][3] * 1.1])
    if tier >= 4:  # plates hugging the arms next to the collar
        for side in (1, -1):
            box(p, V((-0.034, HEAD_Y - 0.035, hz + side * 0.05 - 0.012)), V((0.034, HEAD_Y + 0.05, hz + side * 0.05 + 0.012)),
                cpal)
    if tier == 5:
        for sx in (1, -1):
            star(p, V((sx * 0.0385, HEAD_Y, hz)), 0.024, sx, GEM[5])
    if tier == 6:  # spike on top and a gem in the collar
        hull(p, [V((s1 * 0.024, HEAD_Y + 0.045, hz + s2 * 0.024)) for s1 in (1, -1) for s2 in (1, -1)]
             + [V((0, HEAD_Y + 0.12, hz))], shade)
        for sx in (1, -1):
            gem(p, V((sx * 0.04, HEAD_Y, hz)), 0.009, 0.022, 0.018, GEM[6], glow=True)
    return bm


# --- sickle --------------------------------------------------------------------------------------
S_BUTT, S_TOP = -0.095, 0.105  # one-hand grip around the origin
S_CENTRE, S_RADIUS = V((0, 0.235, -0.08)), 0.13  # the crescent


def crescent_point(t, r):
    """Point on the blade arc: t = 0 at the handle, 1 at the tip; the arc runs up, forward (-Z) and down."""
    start = math.atan2(S_TOP - S_CENTRE.y, 0.0 - S_CENTRE.z)  # angle of the handle top seen from the centre
    a = start - t * math.radians(255)
    return V((0, S_CENTRE.y + math.sin(a) * r, S_CENTRE.z + math.cos(a) * r)), a


def blade_arc(p, metal, edge, samples=16):
    """Crescent blade: thick spine outside, sharp edge inside, tapering to a point. Returns (spine point,
    half thickness) per sample."""
    bm = p.bm
    rows, spine = [], []
    for i in range(samples + 1):
        t = i / samples
        width = 0.082 * math.sin(math.pi * (0.15 + 0.8 * t)) + 0.004  # widest over the top
        thick = 0.011 * (1 - t) + 0.004
        c_out, _ = crescent_point(t, S_RADIUS + width * 0.4)
        c_in, _ = crescent_point(t, S_RADIUS - width * 0.6)
        c_mid = c_out.lerp(c_in, 0.62)
        if i == 0:  # the blade grows out of the handle top
            c_out, c_mid, c_in = V((0, S_TOP + 0.01, 0.028)), V((0, S_TOP + 0.03, -0.012)), V((0, S_TOP + 0.05, -0.036))
        rows.append([bm.verts.new(c_out + V((thick, 0, 0))), bm.verts.new(c_mid + V((thick * 0.75, 0, 0))),
                     bm.verts.new(c_in + V((0.0015, 0, 0))), bm.verts.new(c_in - V((0.0015, 0, 0))),
                     bm.verts.new(c_mid - V((thick * 0.75, 0, 0))), bm.verts.new(c_out - V((thick, 0, 0)))])
        spine.append((c_out, thick))
    shade = [metal[0], metal[1], metal[2]]
    band_pal = [edge * 0.7, edge * 0.85, edge * 0.95]
    for i in range(samples):
        a, b = rows[i], rows[i + 1]
        for k in range(6):
            f = bm.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k]))
            p.face(f, band_pal if k in (1, 2, 3) else shade)
    p.face(bm.faces.new(list(reversed(rows[0]))), shade)
    p.face(bm.faces.new(rows[-1]), shade)
    return spine


def sickle(tier):
    rng = random.Random(300 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    bronze = [METAL[3][3] * 0.8, METAL[3][3], METAL[3][3] * 1.1]
    wood = PALE_WOOD if tier == 6 else WOOD
    pts = [V((0, S_BUTT + (S_TOP - S_BUTT) * k / 5, 0)) for k in range(6)]
    radii = [0.031, 0.035, 0.036, 0.035, 0.032, 0.029]  # a fat, slightly barrel-shaped grip
    tube(p, pts, radii, 8, wood, squash=0.9, phase=0.2)
    if tier == 1:
        band(p, 0.0, S_BUTT + 0.015, S_TOP - 0.03, 0.036, lambda i: CORD if i % 2 == 0 else [c * 0.85 for c in CORD],
             steps=6, wobble=lambda i, a: 0.008 * math.cos(a))
    elif tier == 5:
        band(p, 0.0, S_BUTT + 0.02, S_TOP - 0.02, 0.037, lambda i: PURPLE_LEATHER if i % 2 == 0 else
             [c * 1.18 for c in PURPLE_LEATHER], steps=7, wobble=lambda i, a: 0.008 * math.cos(a))
    elif tier == 6:
        for y in (-0.03, 0.01, 0.045):
            band(p, 0.0, y, y + 0.01, 0.0355, GOLD)
    if tier >= 2:  # ferrule where the blade goes in
        band(p, 0.0, S_TOP - 0.022, S_TOP + 0.012, 0.035, bronze if tier == 3 else TRIM[tier])
    if tier == 3:  # bronze knob at the butt
        tube(p, [V((0, S_BUTT - 0.012, 0)), V((0, S_BUTT + 0.01, 0))], [0.031, 0.036], 8, bronze, squash=0.9)
    pommel(p, tier, 0.0, butt=S_BUTT)
    spine = blade_arc(p, metal, metal[3])
    if tier == 3:  # rivet strap across the blade root
        for sx in (1, -1):
            box(p, V((0.0 if sx > 0 else -0.016, S_TOP + 0.04, -0.03)), V((0.016 if sx > 0 else 0.0, S_TOP + 0.058, 0.03)),
                bronze)
    if tier == 4:  # raised silver bosses along the spine
        for t in (0.2, 0.45):
            c, th = spine[int(t * (len(spine) - 1))]
            for sx in (1, -1):
                gem(p, c.lerp(S_CENTRE, 0.12) + V((sx * th, 0, 0)), 0.005, 0.014, 0.014, [metal[0], metal[1], metal[3]])
    if tier == 5:  # sparkles on the blade
        for t, size in ((0.22, 0.022), (0.5, 0.016), (0.72, 0.011)):
            c, th = spine[int(t * (len(spine) - 1))]
            for sx in (1, -1):
                star(p, c.lerp(S_CENTRE, 0.17) + V((sx * (th + 0.0005), 0, 0)), size, sx, GEM[5])
    if tier == 6:  # gold inlay along the spine, a shining gem at the root
        for sx in (1, -1):
            line = [c.lerp(S_CENTRE, 0.1) + V((sx * (th + 0.001), 0, 0)) for c, th in spine[1:12]]
            tube(p, line, [0.006] * len(line), 4, GOLD, squash=0.5)
            gem(p, V((sx * 0.014, S_TOP + 0.05, -0.005)), 0.007, 0.018, 0.016, GEM[6], glow=True)
    return bm


# --- swords --------------------------------------------------------------------------------------
def blade(p, sections, metal, edge, glow=False):
    """Straight double-edged blade along +Y: sections = [(y, half width, half thickness)], the last one is
    the tip. Diamond cross-section with a central ridge; the outer bevels carry the bright edge colour."""
    bm = p.bm
    shade = [metal[0], metal[1], metal[2]]
    band_pal = [edge * 0.7, edge * 0.85, edge * 0.95]
    rings = []
    for y, w, t in sections:
        ring = [(0.0, w), (t * 0.45, w * 0.62), (t, 0.0), (t * 0.45, -w * 0.62), (0.0, -w), (-t * 0.45, -w * 0.62),
                (-t, 0.0), (-t * 0.45, w * 0.62)]
        rings.append([bm.verts.new(V((x, y, z))) for x, z in ring])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(8):
            f = bm.faces.new((a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]))
            p.face(f, band_pal if k in (0, 3, 4, 7) else shade, glow=glow)
    p.face(bm.faces.new(list(reversed(rings[0]))), shade)
    tip = bm.verts.new(V((0, sections[-1][0] + 0.0001, 0)))
    for k in range(8):  # close the last ring to a point
        p.face(bm.faces.new((rings[-1][k], rings[-1][(k + 1) % 8], tip)), shade)


def guard(p, tier, y, half, metal, kind):
    """Cross guard across the blade root (along Z); the ends and the middle grow with the tier."""
    trim = GOLD if tier == 6 else metal
    tpal = [trim[0], trim[1], trim[2]]
    h, th = 0.04, 0.021
    box(p, V((-th, y - h / 2, -half)), V((th, y + h / 2, half)), tpal)
    if tier <= 2:  # squared knobs at the ends
        for sz in (1, -1):
            box(p, V((-th * 1.2, y - h * 0.65, sz * half - 0.02)), V((th * 1.2, y + h * 0.65, sz * half + 0.004)), tpal)
    if tier >= 3:  # ends bent towards the blade
        for sz in (1, -1):
            hull(p, [V((sx * th, y + dy, sz * (half - dz))) for sx in (1, -1) for dy, dz in ((-0.013, 0.0), (0.013, 0.0))]
                 + [V((sx * th * 0.8, y + 0.045, sz * (half + 0.012))) for sx in (1, -1)], tpal)
    if tier == 3:
        gem(p, V((0, y, 0)), 0.024, 0.026, 0.026, [METAL[3][3] * 0.8, METAL[3][3], METAL[3][3] * 1.1])
    if tier == 4:  # flared middle plate
        hull(p, [V((sx * (th + 0.004), y + dy, dz)) for sx in (1, -1) for dy, dz in ((-0.04, 0), (0.06, 0), (0, 0.05), (0, -0.05))],
             [metal[0], metal[1], metal[3]])
    if tier == 5:  # star: four spikes around a gem
        for a in range(4):
            ang = math.pi / 4 + a * math.pi / 2
            d = V((0, math.sin(ang), math.cos(ang)))
            hull(p, [V((sx * th, 0, 0)) + V((0, y, 0)) + d.cross(V((1, 0, 0))) * 0.012 * sy for sx in (1, -1) for sy in (1, -1)]
                 + [V((0, y, 0)) + d * 0.09], tpal)
        for sx in (1, -1):
            gem(p, V((sx * th, y, 0)), 0.01, 0.02, 0.02, GEM[5], glow=True)
    if tier == 6:  # golden wings rising along the blade, a shining gem
        for sz in (1, -1):
            hull(p, [V((sx * th * 0.8, y + dy, sz * dz)) for sx in (1, -1)
                     for dy, dz in ((-0.012, 0.03), (0.01, 0.03), (0.02, half + 0.02), (0.075, half + 0.035), (0.05, half - 0.01))],
                 GOLD)
        for sx in (1, -1):
            gem(p, V((sx * (th + 0.002), y + 0.01, 0)), 0.008, 0.024, 0.018, GEM[6], glow=True)


def hilt(p, tier, kind, g0, g1):
    """Grip from g0 to g1 (Y) and the pommel below it."""
    metal = METAL[tier]
    wood = PALE_WOOD if tier == 6 else WOOD
    r = 0.024 if kind == "sword" else 0.026
    tube(p, [V((0, g0, 0)), V((0, (g0 + g1) / 2, 0)), V((0, g1, 0))], [r * 0.95, r * 1.08, r], 7, wood, squash=0.85)
    if tier == 1 and kind == "dagger":
        band(p, 0.0, g0 + 0.01, g1 - 0.01, r + 0.004, lambda i: CORD if i % 2 == 0 else [c * 0.85 for c in CORD],
             steps=5, wobble=lambda i, a: 0.007 * math.cos(a))
    elif tier >= 2:
        leather = PURPLE_LEATHER if tier == 5 else (PALE_WOOD if tier == 6 else LEATHER)
        band(p, 0.0, g0 + 0.008, g1 - 0.004, r + 0.004, lambda i: leather if i % 2 == 0 else [c * 1.2 for c in leather],
             steps=6, wobble=lambda i, a: 0.008 * math.cos(a))
    cap = metal if tier <= 4 else GOLD
    cpal = [cap[0], cap[1], cap[2]]
    y = g0 - 0.016
    if tier <= 2:
        tube(p, [V((0, y - 0.016, 0)), V((0, y + 0.004, 0)), V((0, y + 0.016, 0))], [0.025, 0.034, 0.027], 8, cpal, squash=0.85)
    else:
        gem(p, V((0, y - 0.006, 0)), 0.03, 0.038, 0.034, cpal)
        if tier >= 5:
            for sx in (1, -1):
                gem(p, V((sx * 0.028, y - 0.006, 0)), 0.006, 0.012, 0.012, GEM[tier], glow=True)


def sword(tier, kind="sword"):
    rng = random.Random(400 + tier + (50 if kind == "dagger" else 0))
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    big = 1.0 + 0.025 * (tier - 1)
    if kind == "sword":
        g0, g1 = -0.082, 0.078
        root = 0.104
        w, t = 0.05 * big, 0.012
        flare = 1.25 if tier == 6 else 1.0  # the mythril blade widens over the guard
        secs = [(root, w * flare, t), (root + 0.08, w * (1 + (flare - 1) * 0.5), t), (root + 0.5, w * 0.93, t * 0.9),
                (root + 0.62, w * 0.78, t * 0.85), (root + 0.70 * big, 0.003, 0.003)]
        guard_half = 0.14 * big
    else:
        g0, g1 = -0.055, 0.055
        root = 0.08
        w, t = 0.044 * big, 0.013
        secs = [(root, w, t), (root + 0.08, w * 1.15, t), (root + 0.19, w * 0.95, t * 0.9), (root + 0.30 * big, 0.003, 0.003)]
        guard_half = 0.09 * big
    hilt(p, tier, kind, g0, g1)
    blade(p, secs, metal, metal[3])
    guard(p, tier, (g1 + root) / 2, guard_half, metal, kind)
    if tier == 5:  # sparkles on the flat
        L = secs[-1][0] - root
        for f, size in ((0.35, 0.02), (0.6, 0.014)):
            y = root + L * f
            for sx in (1, -1):
                star(p, V((sx * t * 0.55, y, 0)), size * (0.8 if kind == "dagger" else 1.0), sx, GEM[5])
    if tier == 6:  # gold inlay up the ridge
        L = secs[-1][0] - root
        for sx in (1, -1):
            tube(p, [V((sx * (t + 0.0015), root + L * f, 0)) for f in (0.08, 0.3, 0.52)], [0.005] * 3, 4, GOLD, squash=0.5)
    return bm


def dagger(tier):
    return sword(tier, "dagger")


# --- skinning knife --------------------------------------------------------------------------------
# Measured from concept-art/icon-sheets/skinning_knife.jpg (T1): stations (t, edge side, spine side) in units
# of the whole length, t = 0 at the butt, 1 at the tip. A wide blade with a humped spine and an upswept belly,
# a small bolster with a finger lug on the edge side, a handle a little shorter than the blade.
K_LEN, K_GRIP, K_OFF = 0.36, 0.22, 0.03  # whole length (m), t of the grip middle, centre line shift
K_HANDLE = [(-0.012, -0.075, 0.018), (0.0, -0.098, 0.036), (0.03, -0.112, 0.048), (0.08, -0.106, 0.047),
            (0.14, -0.089, 0.053), (0.20, -0.089, 0.061), (0.26, -0.090, 0.061), (0.32, -0.083, 0.056),
            (0.38, -0.080, 0.054)]
K_BLADE = [(0.47, -0.095, 0.045), (0.50, -0.122, 0.044), (0.56, -0.129, 0.044), (0.62, -0.135, 0.050),
           (0.68, -0.140, 0.062), (0.71, -0.141, 0.066), (0.75, -0.139, 0.056), (0.80, -0.131, 0.040),
           (0.85, -0.116, 0.026), (0.90, -0.090, 0.016), (0.94, -0.058, 0.010), (0.97, -0.031, 0.006)]
K_TIP = (1.0, -0.004)
K_BOLSTER = (0.37, 0.47)
K_HANDLE_WOOD = {1: ("9a7c56", "bea076", "d6bc94"), 2: ("9a7438", "c89c58", "e0bc78"), 3: ("6e4224", "9a6236", "b88050"),
                 4: ("5a2616", "8a4228", "a65a36"), 5: ("3a2e28", "5a4a40", "72604e"), 6: ("8a8070", "b4aa9c", "cec6b8")}
K_HANDLE_WOOD = {t: [hexc(h) for h in c] for t, c in K_HANDLE_WOOD.items()}
K_EDGE = {1: METAL[1][3], 2: METAL[2][3], 3: hexc("8aa6d8"), 4: METAL[4][3], 5: METAL[5][3], 6: METAL[6][3]}
K_FITTING = {1: METAL[1][:3], 2: [c * 1.35 for c in METAL[2][:3]], 3: GOLD, 4: GOLD, 5: METAL[4][:3], 6: METAL[4][:3]}
K_THONG = {3: (LEATHER, LEATHER), 4: (LEATHER, [c * 1.45 for c in LEATHER]), 5: (LEATHER, [c * 1.45 for c in LEATHER]),
           6: (PALE_WOOD, [c * 0.8 for c in PALE_WOOD])}


def k_y(t):
    return (t - K_GRIP) * K_LEN


def k_z(v):
    return (v + K_OFF) * K_LEN


def k_at(table, t):
    """(edge z, spine z) in metres at t, interpolated between stations."""
    for (t0, e0, s0), (t1, e1, s1) in zip(table, table[1:]):
        if t0 <= t <= t1:
            f = (t - t0) / (t1 - t0)
            return k_z(e0 + (e1 - e0) * f), k_z(s0 + (s1 - s0) * f)
    raise ValueError(t)


def k_handle(p, tier, squash=0.72):
    wood = K_HANDLE_WOOD[tier]
    pts, radii = [], []
    for t, e, s in K_HANDLE:
        pts.append(V((0, k_y(t), k_z((e + s) / 2))))
        radii.append(max(0.004, (s - e) / 2 * K_LEN))
    tube(p, pts, radii, 8, wood, squash=squash, phase=math.pi / 8)


def k_ring(p, t0, t1, grow, pal, squash=0.72):
    """A metal ring hugging the handle from t0 to t1."""
    pts, radii = [], []
    for t in (t0, (t0 + t1) / 2, t1):
        e, s = k_at(K_HANDLE, t)
        pts.append(V((0, k_y(t), (e + s) / 2)))
        radii.append((s - e) / 2 + grow)
    tube(p, pts, radii, 8, pal, squash=squash + grow * 4, phase=math.pi / 8)


def k_side(t, squash=0.72):
    """Distance of the handle's flat side from the middle (X) at t."""
    e, s = k_at(K_HANDLE, t)
    return (s - e) / 2 * squash * math.cos(math.pi / 8)


def k_blade(p, tier):
    """Single-edged blade: flat cheeks from the spine to the grind line, a bevel to the edge (edge colour),
    closed to the tip."""
    bm = p.bm
    metal = METAL[tier]
    shade = [metal[0], metal[1], metal[2]]
    edge = K_EDGE[tier]
    band_pal = [edge * 0.62, edge * 0.78, edge * 0.9]
    rings = []
    n = len(K_BLADE)
    for i, (t, e, s) in enumerate(K_BLADE):
        y, ze, zs = k_y(t), k_z(e), k_z(s)
        ts = 0.0068 - 0.0036 * i / (n - 1)
        zg = ze + (zs - ze) * 0.42
        ring = [(ts, zs), (ts * 0.86, zg), (0.0011, ze), (-0.0011, ze), (-ts * 0.86, zg), (-ts, zs)]
        rings.append([bm.verts.new(V((x, y, z))) for x, z in ring])
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(6):
            f = bm.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k]))
            p.face(f, band_pal if k in (1, 2, 3) else shade)
    p.face(bm.faces.new(list(reversed(rings[0]))), shade)
    tip = bm.verts.new(V((0, k_y(K_TIP[0]), k_z(K_TIP[1]))))
    for k in range(6):
        p.face(bm.faces.new((rings[-1][k], rings[-1][(k + 1) % 6], tip)), band_pal if k in (1, 2, 3) else shade)


def k_cheek(t, f):
    """Point on the blade's +X cheek at t, f of the way from the edge to the spine, and its half thickness."""
    e, s = k_at(K_BLADE, t)
    i = max(j for j, st in enumerate(K_BLADE) if st[0] <= t)
    ts = 0.0068 - 0.0036 * i / (len(K_BLADE) - 1)
    return V((0, k_y(t), e + (s - e) * f)), ts


def k_bolster(p, tier):
    pal = K_FITTING[tier]
    t0, t1 = K_BOLSTER
    y0, y1 = k_y(t0), k_y(t1)
    e, s = k_at(K_HANDLE, K_HANDLE[-1][0])
    half = (s - e) / 2 + 0.004
    mid = (e + s) / 2
    th = half * 0.76
    pts = []
    for y, grow in ((y0, 0.0), (y1, 0.002)):
        for k in range(8):
            a = math.pi / 8 + k * math.tau / 8
            pts.append(V((math.cos(a) * (th + grow), y, mid - math.sin(a) * (half + grow))))
    hull(p, pts, pal)
    lug = k_z(-0.143)
    hull(p, [V((sx * th * w, y, z)) for sx in (1, -1) for y, z, w in
             ((y1 + 0.002, mid - half * 0.4, 0.9), (y1 + 0.003, lug + 0.008, 0.6), (y1 - 0.002, lug, 0.5),
              (y1 - 0.009, lug + 0.006, 0.55), (y0 + 0.002, mid - half * 0.4, 0.9))],
         pal)


def k_rivet(p, t, pal, size=0.0045):
    e, s = k_at(K_HANDLE, t)
    x = k_side(t)
    for sx in (1, -1):
        gem(p, V((sx * x, k_y(t), (e + s) / 2)), size * 0.6, size, size, pal)


def k_hole(p, t, lift=0.0):
    """Lanyard hole near the butt: a dark disc on both flats (lift: on top of a cap)."""
    bm = p.bm
    e, s = k_at(K_HANDLE, t)
    c = V((0, k_y(t), (e + s) / 2 + 0.002))
    x = k_side(t) + 0.0012 + lift
    dark = hexc("24160e")
    for sx in (1, -1):
        ring = [bm.verts.new(V((sx * x, c.y + math.cos(a) * 0.0065, c.z + math.sin(a) * 0.0065)))
                for a in (k * math.tau / 8 for k in range(8))]
        p.face(bm.faces.new(ring if sx > 0 else list(reversed(ring))), dark, jitter=0.0)


def k_thong(p, tier, rng):
    """Leather thong through the butt: a loop hanging off the edge side, a knot and two tails."""
    a, b = K_THONG[tier]
    braided = tier >= 4
    e, s = k_at(K_HANDLE, 0.03)
    c = V((0, k_y(0.03), (e + s) / 2))
    loop = [c + V((0, -0.002, 0)), c + V((0, -0.022, -0.012)), c + V((0, -0.04, -0.03)), c + V((0, -0.044, -0.055))]
    for sx in (1, -1):
        pts = [q + V((sx * 0.0045 * (1 - i / 4), 0, 0)) for i, q in enumerate(loop)]
        tube(p, pts, [0.0034] * len(pts), 5, (lambda i: a if i % 2 == 0 else b) if braided else (lambda i: a),
             wobble=(lambda i, ang: 0.003 * math.cos(ang)) if braided else None)
    knot = loop[-1] + V((0, 0.0, -0.006))
    bead = METAL[4][:3] if tier >= 5 else a
    gem(p, knot, 0.0075, 0.0075, 0.008, bead)
    for k, (dy, dz) in enumerate(((0.008, -0.03), (-0.012, -0.028))):
        tail = [knot, knot + V((0, dy * 0.5, dz * 0.5)), knot + V((0, dy, dz))]
        tube(p, tail, [0.0032, 0.003, 0.0022], 4, a if k == 0 else b)


def skinning_knife(tier):
    rng = random.Random(600 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    fit = K_FITTING[tier]
    k_handle(p, tier)
    k_blade(p, tier)
    k_bolster(p, tier)
    if tier in (2, 4, 5, 6):  # metal cap on the butt
        k_ring(p, -0.012, 0.075, 0.0025, fit)
    if tier in (1, 2):
        k_hole(p, 0.035, 0.0032 if tier == 2 else 0.0)
    if tier >= 3:
        k_thong(p, tier, rng)
    if tier == 4:
        for t in (0.17, 0.29):
            k_rivet(p, t, GOLD)
    if tier == 5:
        k_rivet(p, 0.25, METAL[4][:3])
        for t, f, size in ((0.62, 0.62, 0.012), (0.74, 0.5, 0.009), (0.84, 0.55, 0.011), (0.69, 0.78, 0.006)):
            c, ts = k_cheek(t, f)
            for sx in (1, -1):
                star(p, c + V((sx * (ts * 0.95 + 0.0006), 0, 0)), size, sx, GEM[5])
    if tier == 6:
        k_ring(p, 0.30, 0.34, 0.0018, fit)  # silver band under the bolster
        e, s = k_at(K_HANDLE, 0.05)
        for sx in (1, -1):  # shining gem on the butt cap
            gem(p, V((sx * (k_side(0.05) + 0.004), k_y(0.05), (e + s) / 2)), 0.004, 0.008, 0.007, GEM[6], glow=True)
        for t in (0.56, 0.61, 0.66, 0.71, 0.76, 0.81, 0.86):  # a line of glowing runes along the spine
            c, ts = k_cheek(t, 0.7)
            h = 0.007 if int(t * 100) % 2 else 0.0095
            for sx in (1, -1):
                x0, x1 = (ts, ts + 0.0016) if sx > 0 else (-ts - 0.0016, -ts)
                hull(p, [V((x, c.y + dy, c.z + dz)) for x in (x0, x1) for dy in (-0.0035, 0.0035) for dz in (-h / 2, h / 2)],
                     GEM[6], glow=True)
    return bm


# --- shield --------------------------------------------------------------------------------------
# Built facing +X (front), top up (+Y), width along Z; the grip on the back is at the origin.
SH_W, SH_TOP, SH_SIDE, SH_TIP = 0.23, 0.29, 0.02, -0.33
FIELD = {1: WOOD, 2: METAL[2][:3], 3: METAL[3][:3], 4: METAL[4][:3], 5: METAL[5][:3], 6: METAL[6][:3]}
RIM = {1: METAL[1][:3], 2: [c * 0.8 for c in METAL[2][:3]], 3: [METAL[3][3] * 0.8, METAL[3][3], METAL[3][3] * 1.1],
       4: [METAL[4][1], METAL[4][2], METAL[4][3]], 5: GOLD, 6: GOLD}


def heater_outline(n):
    """Rim of the heater shape, n points round it (n even), starting at the top middle, going right (-Z)."""
    half = []
    m = n // 2
    for i in range(m + 1):
        a = i / m * 3.0  # 0..1 top edge, 1..1.6 straight side, 1.6..3 curve down to the tip
        if a <= 1.0:
            half.append(V((0, SH_TOP + 0.012 * math.cos(a * math.pi / 2), -a * SH_W)))
        elif a <= 1.6:
            half.append(V((0, SH_TOP + (SH_SIDE - SH_TOP) * (a - 1.0) / 0.6, -SH_W)))
        else:
            u = (a - 1.6) / 1.4 * math.pi / 2
            half.append(V((0, SH_SIDE + (SH_TIP - SH_SIDE) * math.sin(u), -SH_W * math.cos(u) ** 1.3)))
    half[-1] = V((0, SH_TIP, 0))
    return half + [V((0, q.y, -q.z)) for q in reversed(half[1:-1])]


def bulge(p):
    """Front surface: the shield bows out (+X) towards the middle."""
    return 0.045 * (1 - (p.z / SH_W) ** 2) * 0.8 + 0.02 * (1 - ((p.y - 0.0) / 0.35) ** 2)


def shield(tier):
    rng = random.Random(500 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    n = 28
    outline = heater_outline(n)
    outline = outline[:1] + outline[:0:-1]  # counter-clockwise seen from the front: faces point out
    scales = [0.0, 0.42, 0.76, 0.88, 1.0]
    field, rim = FIELD[tier], RIM[tier]
    rings = []
    for k, sc in enumerate(scales):
        ring = []
        for q in outline:
            pt = V((0, q.y * sc + 0.0 * (1 - sc), q.z * sc))
            x = bulge(pt) + (0.008 if k >= 3 else 0.0) + 0.012
            ring.append(bm.verts.new(V((x, pt.y, pt.z))))
        rings.append(ring)
    back = [bm.verts.new(V((bulge(q) - 0.012, q.y, q.z))) for q in outline]
    edge = [bm.verts.new(V((bulge(q) + 0.012, q.y, q.z))) for q in outline]

    def plank(i, k):
        if tier != 1:
            return field
        z = (outline[i].z + outline[(i + 1) % n].z) / 2 * scales[k]
        return WOOD if int((z + 1) / 0.075) % 2 == 0 else [c * 0.86 for c in WOOD]

    centre = rings[0][0]
    for i in range(n):  # fan in the middle
        p.face(bm.faces.new((centre, rings[1][i], rings[1][(i + 1) % n])), plank(i, 1))
    for k in range(1, len(rings) - 1):
        for i in range(n):
            f = bm.faces.new((rings[k][i], rings[k + 1][i], rings[k + 1][(i + 1) % n], rings[k][(i + 1) % n]))
            p.face(f, rim if k >= 3 else plank(i, k + 1))
    for i in range(n):  # rim side and back
        j = (i + 1) % n
        p.face(bm.faces.new((rings[-1][i], edge[i], edge[j], rings[-1][j])), rim)
        p.face(bm.faces.new((edge[i], back[i], back[j], edge[j])), rim)
    p.face(bm.faces.new(list(reversed(back))), [c * 0.7 for c in WOOD])
    # grip bar on the back, across the origin
    box(p, V((-0.035, -0.06, -0.016)), V((bulge(V((0, 0, 0))) - 0.01, 0.06, 0.016)), LEATHER)
    fx = lambda y, z: bulge(V((0, y, z))) + 0.02  # on the front surface
    if tier in (1, 2):  # rivets round the rim
        for i in range(0, n, 2):
            q = outline[i] * 0.94
            gem(p, V((fx(q.y, q.z) + 0.006, q.y, q.z)), 0.007, 0.009, 0.009, rim)
    if tier == 1:  # copper boss
        hull(p, [V((fx(0, 0) - 0.005, math.sin(a) * 0.075, math.cos(a) * 0.075)) for a in (k * math.tau / 10 for k in range(10))]
             + [V((fx(0, 0) + 0.035, math.sin(a) * 0.04, math.cos(a) * 0.04)) for a in (k * math.tau / 8 for k in range(8))],
             METAL[1][:3])
    if tier == 2:  # iron cross bands and a small heater boss
        box(p, V((fx(0, 0) - 0.02, SH_TIP + 0.06, -0.028)), V((fx(0, 0) + 0.004, SH_TOP - 0.02, 0.028)), rim)
        box(p, V((fx(0, 0) - 0.03, -0.03, -SH_W + 0.02)), V((fx(0, 0) + 0.0, 0.026, SH_W - 0.02)), rim)
    if tier >= 2:  # emblem: a small heater in the middle
        k = {2: 0.3, 3: 0.4, 4: 0.42, 5: 0.0, 6: 0.0}[tier]
        if k:
            pts = [q * k for q in heater_outline(16)]
            em = METAL[tier][:3] if tier != 3 else rim
            hull(p, [V((fx(q.y, q.z) + 0.004, q.y, q.z)) for q in pts] + [V((fx(q.y, q.z) + 0.02, q.y * 0.7, q.z * 0.7)) for q in pts],
                 [c * 1.08 for c in em] if tier != 3 else em)
            if tier == 3:
                hull(p, [V((fx(q.y, q.z) + 0.022, q.y * 0.7, q.z * 0.7)) for q in pts] + [V((fx(0, 0) + 0.03, 0, 0))], FIELD[3])
    if tier == 4:  # scrolls: two raised curls
        for sz in (1, -1):
            pts = [V((0, 0.2 * math.sin(a), sz * (0.08 + 0.07 * math.cos(a)))) for a in (k * math.pi / 6 for k in range(-3, 4))]
            tube(p, [V((fx(q.y, q.z) + 0.004, q.y, q.z)) for q in pts], [0.008] * len(pts), 4, RIM[4], squash=0.6)
    if tier == 5:  # golden compass star with a gem
        for a in range(8):
            ang = a * math.pi / 4
            d = V((0, math.cos(ang), math.sin(ang)))
            side = V((0, -d.z, d.y))
            length = 0.15 if a % 2 == 0 else 0.07
            hull(p, [V((fx(0, 0) + 0.004, 0, 0)) + side * 0.022 * s2 for s2 in (1, -1)] + [V((fx(0, 0) + 0.018, 0, 0))]
                 + [V((fx(d.y * length, d.z * length) + 0.004, d.y * length, d.z * length))], GOLD)
        gem(p, V((fx(0, 0) + 0.02, 0, 0)), 0.014, 0.03, 0.03, GEM[5], glow=True)
        for y, z in ((0.17, 0.1), (-0.12, -0.12), (0.1, -0.15), (-0.2, 0.06)):
            star(p, V((fx(y, z) + 0.001, y, z)), 0.02, 1, GEM[5])
    if tier == 6:  # golden wings and a shining gem
        for sz in (1, -1):
            for k, (y, z, w) in enumerate(((0.1, 0.07, 0.05), (0.05, 0.12, 0.045), (0.0, 0.16, 0.04))):
                c = V((0, y, sz * z))
                hull(p, [V((fx(c.y, c.z) + 0.004, c.y + dy, c.z + sz * dz)) for dy, dz in ((w, -0.04), (-w * 0.6, -0.05), (w * 0.3, 0.05))]
                     + [V((fx(c.y, c.z) + 0.014, c.y, c.z))], GOLD)
        gem(p, V((fx(0, 0) + 0.018, -0.02, 0)), 0.016, 0.05, 0.03, GEM[6], glow=True)
        for y, z in ((0.18, 0.12), (-0.15, -0.1), (0.2, -0.13)):
            star(p, V((fx(y, z) + 0.001, y, z)), 0.018, 1, GEM[6])
    return bm


# --- torch ---------------------------------------------------------------------------------------
# Unlit: the fire is a particle effect in the game (CharacterModel / TorchFire), rising from FIRE_Y.
TORCH_TOP = 0.19  # where the handle ends and the head starts
FIRE_Y = 0.40  # top of the fuel, metres along the handle (TorchFire.ORIGIN = FIRE_Y / CHARACTER_HEIGHT)
CHAR = [hexc(h) for h in ("1e1612", "34261c", "4a3626")]  # charred wood
BILLETS = (WOOD, [hexc(h) for h in ("4a2c1a", "6a4228", "84583a")], [hexc(h) for h in ("5a2a16", "7a3a1e", "96502c")])
LINEN = [hexc(h) for h in ("7a6a50", "a08c68", "baa680")]  # pitch-soaked rags


def torch_handle(p, tier, wood):
    butt = -0.2
    n = 8
    pts = [V((0, butt + (TORCH_TOP + 0.01 - butt) * k / n, 0)) for k in range(n + 1)]
    if tier == 1:  # crooked branch
        pts = [q + V((0, 0, 0.012 * math.sin(k * 0.9))) for k, q in enumerate(pts)]
    radii = [0.028 + 0.01 * k / n for k in range(n + 1)]
    tube(p, pts, radii, 8, wood, squash=0.92, phase=0.2)
    if tier == 1:  # knot stub
        tube(p, [pts[3], pts[3] + V((0.0, 0.03, -0.035))], [0.012, 0.007], 5, wood)
    ring = {2: METAL[2][:3], 3: METAL[1][:3], 4: GOLD, 5: GOLD, 6: GOLD}.get(tier)
    if ring:
        for y in ((-0.17, 0.02) if tier >= 3 else (-0.17,)):
            band(p, 0.0, y, y + 0.024, 0.034 + 0.01 * (y + 0.2) / 0.39 + 0.004, ring)
    if tier == 5:  # leather wrap and a spike at the butt
        band(p, 0.0, -0.13, 0.0, 0.036, lambda i: PURPLE_LEATHER if i % 2 else [c * 0.8 for c in PURPLE_LEATHER],
             steps=6, wobble=lambda i, a: 0.01 * math.cos(a))
        gem(p, V((0, butt - 0.035, 0)), 0.018, 0.04, 0.018, [c * 0.8 for c in METAL[2][:3]])
    if tier == 6:
        gem(p, V((0, butt - 0.03, 0)), 0.02, 0.035, 0.02, GEM[6])


def fuel(p, rng, y0, y1, r, pal):
    """Charred billets standing in the basket, poking out of the top."""
    for k in range(7):
        a = k * math.tau / 7 + rng.uniform(-0.2, 0.2)
        rr = r * (0.55 if k else 0.0)
        c = V((math.cos(a) * rr, 0, math.sin(a) * rr))
        top = y1 + rng.uniform(-0.01, 0.03)
        pk = pal[k % len(pal)] if isinstance(pal, tuple) else pal
        tube(p, [c + V((0, y0, 0)), c * 1.15 + V((0, top, 0))], [r * 0.42, r * 0.4], 6, pk, phase=a)
        gem(p, c * 1.15 + V((0, top, 0)), r * 0.36, r * 0.12, r * 0.36, CHAR)  # burnt end


def torch(tier):
    rng = random.Random(600 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    wood = PURPLE_LEATHER if tier == 5 else (PALE_WOOD if tier == 6 else WOOD)
    torch_handle(p, tier, wood)
    y0 = TORCH_TOP
    if tier == 1:  # rags wound round the end, tied with twine, one loose strip
        prof = [0.04, 0.066, 0.076, 0.074, 0.064, 0.05]
        pts = [V((0, y0 - 0.03 + (FIRE_Y - 0.02 - y0 + 0.03) * k / 5, 0)) for k in range(6)]
        tube(p, pts, prof, 10, LINEN, wobble=lambda i, a: 0.016 * math.cos(a * 2 + i))
        for y in (y0 + 0.03, y0 + 0.12):
            band(p, 0.0, y, y + 0.014, 0.078, CORD, sides=10, wobble=lambda i, a: 0.02 * math.cos(a))
        hull(p, [V((math.cos(a) * 0.05, FIRE_Y - 0.025, math.sin(a) * 0.05)) for a in (k * math.tau / 8 for k in range(8))]
             + [V((0, FIRE_Y + 0.005, 0))], CHAR)
        box(p, V((-0.005, y0 - 0.12, -0.08)), V((0.005, y0 + 0.0, -0.055)), LINEN)
        return bm
    if tier == 2:  # bundle of sticks bound with two iron hoops
        fuel(p, rng, y0 - 0.03, FIRE_Y - 0.01, 0.075, BILLETS)
        for y in (y0 + 0.01, y0 + 0.11):
            band(p, 0.0, y, y + 0.024, 0.08, METAL[2][:3], sides=10)
        hull(p, [V((math.cos(a) * 0.065, FIRE_Y - 0.03, math.sin(a) * 0.065)) for a in (k * math.tau / 8 for k in range(8))]
             + [V((0, FIRE_Y + 0.01, 0))], CHAR)
        return bm
    # metal basket: a collar, bars bowing out, a rim; charred billets (T6: an ice crystal) inside
    cage = {3: METAL[1][:3], 4: [c * 0.75 for c in METAL[2][:3]], 5: [hexc(h) for h in ("3a2c5a", "5a4888", "7a68aa")], 6: GOLD}[tier]
    band(p, 0.0, y0 - 0.01, y0 + 0.03, 0.044, cage, sides=10)
    bars = 10 if tier >= 5 else 8
    for k in range(bars):
        a = k * math.tau / bars
        d = V((math.cos(a), 0, math.sin(a)))
        path = [d * 0.04 + V((0, y0 + 0.025, 0)), d * 0.088 + V((0, y0 + 0.09, 0)), d * 0.094 + V((0, y0 + 0.16, 0)),
                d * 0.086 + V((0, FIRE_Y, 0))]
        if tier == 5:  # spikes
            path.append(d * 0.11 + V((0, FIRE_Y + 0.05, 0)))
        if tier == 6 and k % 2 == 0:  # curled tips
            path += [d * 0.12 + V((0, FIRE_Y + 0.04, 0)), d * 0.135 + V((0, FIRE_Y + 0.0, 0))]
        tube(p, path, [0.009] * len(path), 4, cage, caps=(False, True))
    band(p, 0.0, FIRE_Y - 0.014, FIRE_Y + 0.006, 0.09, cage, sides=12)
    if tier >= 4:
        band(p, 0.0, y0 + 0.11, y0 + 0.125, 0.097, GOLD if tier == 4 else cage, sides=12)
    if tier == 6:
        gem(p, V((0, y0 + 0.12, 0)), 0.06, 0.14, 0.06, GEM[6])
        for k in range(3):
            a = k * math.tau / 3 + 0.5
            gem(p, V((math.cos(a) * 0.045, y0 + 0.14, math.sin(a) * 0.045)), 0.025, 0.07, 0.025, GEM[6] * 0.9)
    else:
        fuel(p, rng, y0 + 0.03, FIRE_Y + 0.01, 0.075, BILLETS)
        if tier == 5:  # violet crystals among the coals
            for k in range(3):
                a = k * math.tau / 3
                gem(p, V((math.cos(a) * 0.06, y0 + 0.15, math.sin(a) * 0.06)), 0.02, 0.045, 0.02, GEM[5])
    return bm


# --- two-handed weapons --------------------------------------------------------------------------
# Same space as the tools (shaft along +Y, working side -Z, grip of the right hand at 0), longer shafts.
SHAFT_WOOD = {1: WOOD, 2: WOOD, 3: [c * 0.8 for c in WOOD], 4: WOOD, 5: PURPLE_LEATHER, 6: PALE_WOOD}


def striped(pal):
    return lambda i: pal if i % 2 == 0 else [c * 0.82 for c in pal]


def shaft(p, tier, butt, top, r=0.026):
    """Long handle with a wrapped grip, rings and a butt cap by tier."""
    n = 12
    pts = [V((0, butt + (top - butt) * k / n, 0)) for k in range(n + 1)]
    tube(p, pts, [r * (1.12 - 0.12 * k / n) for k in range(n + 1)], 7, SHAFT_WOOD[tier], squash=0.9, phase=0.2)
    ring = lambda y0, y1, rr, pal: tube(p, [V((0, y0, 0)), V((0, y1, 0))], [rr, rr], 8, pal, squash=0.9)
    wrap = {1: CORD, 2: LEATHER, 3: [c * 0.7 for c in LEATHER], 4: LEATHER, 5: [c * 1.3 for c in PURPLE_LEATHER],
            6: PALE_WOOD}[tier]
    g0, g1 = (butt + 0.1, butt + 0.2) if tier == 1 else (butt + 0.05, 0.06)
    wp = [V((0, g0 + (g1 - g0) * k / 8, 0)) for k in range(9)]
    tube(p, wp, [r * 1.18] * 9, 8, striped(wrap), squash=0.9, wobble=lambda i, a: 0.008 * math.cos(a))
    trim = TRIM[tier]
    if trim:
        ring(g1, g1 + 0.022, r * 1.3, trim)
        ring(butt + 0.03, butt + 0.05, r * 1.3, trim)
    c = V((0, butt, 0))
    if tier in (2, 3, 4):  # metal butt cap
        tube(p, [c + V((0, -0.015, 0)), c + V((0, 0.02, 0))], [r * 1.05, r * 1.25], 8,
             GOLD if tier == 3 else METAL[tier][:3], squash=0.9)
    elif tier >= 5:  # cap with a point
        tube(p, [c + V((0, -0.01, 0)), c + V((0, 0.025, 0))], [r * 1.2, r * 1.35], 8, GOLD, squash=0.9)
        gem(p, c + V((0, -0.04, 0)), r * 0.9, 0.04, r * 0.9, GOLD if tier == 6 else METAL[5][:3])
    if tier == 6:  # gold filigree rings up the pale shaft
        for k in range(4):
            y = 0.12 + (top - 0.2 - 0.12) * k / 3
            ring(y, y + 0.012, r * 1.12, GOLD)


def rounded_box(p, centre, half, bevel, pal):
    """Box with bevelled edges (a hammer head)."""
    hx, hy, hz = half
    pts = []
    for sx in (1, -1):
        for sy in (1, -1):
            for sz in (1, -1):
                pts += [centre + V((sx * hx, sy * (hy - bevel), sz * (hz - bevel))),
                        centre + V((sx * (hx - bevel), sy * hy, sz * (hz - bevel))),
                        centre + V((sx * (hx - bevel), sy * (hy - bevel), sz * hz))]
    return hull(p, pts, pal)


BA_BUTT, BA_TOP, BA_HEAD = -0.3, 0.86, 0.74  # battleaxe: shaft ends and the middle of the head (m)


def battleaxe(tier):
    rng = random.Random(800 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    shaft(p, tier, BA_BUTT, BA_TOP, 0.027)
    big = 1.0 + 0.04 * (tier - 1)
    # double bit, columns from the +Z edge over the collar to the -Z edge: (|z|, bottom, top, half thickness)
    half_spec = [(0.035, -0.07, 0.07, 0.034), (0.07, -0.06, 0.06, 0.02), (0.12, -0.1 * big, 0.09 * big, 0.013),
                 (0.17, -0.155 * big, 0.145 * big, 0.009), (0.205, -0.19 * big, 0.18 * big, 0.006),
                 (0.218, -0.2 * big, 0.19 * big, 0.002)]
    spec = [(z, lo, hi, t) for z, lo, hi, t in reversed(half_spec)] + [(-z, lo, hi, t) for z, lo, hi, t in half_spec]
    cols = []
    for z, lo, hi, t in spec:
        zz = z * (big if abs(z) > 0.05 else 1.0)
        ys = [BA_HEAD + lo + (hi - lo) * r / 6 for r in range(7)]
        edge_col = abs(z) > 0.2
        # crescent edge: the middle bows out, the corners sweep back
        dz = [math.copysign(0.03 * math.sin(math.pi * r / 6), zz) if edge_col else 0.0 for r in range(7)]
        cols.append((zz, ys, t, dz))
    edge = metal[3]
    shade = [metal[0], metal[1], metal[2]]
    n = len(cols)
    loft(p, cols, lambda i: [edge * 0.7, edge * 0.85, edge * 0.95] if i in (0, n - 2) else shade)
    trim = TRIM[tier] or METAL[2]
    # collar round the shaft with rivets, a spike on top from T2
    tube(p, [V((0, BA_HEAD - 0.085, 0)), V((0, BA_HEAD + 0.085, 0))], [0.038, 0.038], 8, trim if tier > 1 else shade,
         squash=1.1)
    for sx in (1, -1):
        for y in (BA_HEAD - 0.045, BA_HEAD + 0.045):
            gem(p, V((sx * 0.043, y, 0)), 0.006, 0.009, 0.009, trim)
    if tier >= 2:
        hull(p, [V((math.cos(a) * 0.022, BA_TOP - 0.01, math.sin(a) * 0.022)) for a in (k * math.tau / 6 for k in range(6))]
             + [V((0, BA_TOP + 0.09 + 0.01 * tier, 0))], shade)
    else:
        tube(p, [V((0, BA_HEAD + 0.08, 0)), V((0, BA_TOP + 0.02, 0))], [0.026, 0.024], 7, WOOD)
    if tier == 3:  # gold diamonds on the cheeks
        for sx in (1, -1):
            gem(p, V((sx * 0.04, BA_HEAD, 0)), 0.006, 0.05, 0.035, GOLD)
    if tier == 4:  # engraved scrolls
        for sx in (1, -1):
            for sz in (1, -1):
                tube(p, [V((sx * 0.012, BA_HEAD + 0.06 * k - 0.06, sz * (0.11 + 0.025 * math.cos(k * 1.4)) * big))
                         for k in range(3)], [0.006] * 3, 4, [metal[1], metal[2], metal[3]], squash=0.6)
    if tier == 5:
        for sx in (1, -1):
            for sz in (1, -1):
                star(p, V((sx * 0.0115, BA_HEAD + 0.02, sz * 0.14 * big)), 0.03, sx, GEM[5])
    if tier == 6:  # gold wings over the cheeks and a gem
        for sx in (1, -1):
            for sz in (1, -1):
                hull(p, [V((sx * 0.011, BA_HEAD + 0.03, sz * 0.05)), V((sx * 0.011, BA_HEAD + 0.12, sz * 0.17 * big)),
                         V((sx * 0.011, BA_HEAD + 0.06, sz * 0.15 * big)), V((sx * 0.02, BA_HEAD + 0.05, sz * 0.09))], GOLD)
            gem(p, V((sx * 0.042, BA_HEAD, 0)), 0.01, 0.03, 0.022, GEM[6], glow=True)
    return bm


HM_BUTT, HM_TOP, HM_HEAD = -0.3, 0.72, 0.64


def hammer(tier):
    rng = random.Random(900 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    shaft(p, tier, HM_BUTT, HM_TOP - 0.05, 0.027)
    big = 1.0 + 0.03 * (tier - 1)
    shade = [metal[0], metal[1], metal[2]]
    hx, hy, hz = 0.08 * big, 0.1 * big, 0.145 * big
    rounded_box(p, V((0, HM_HEAD, 0)), (hx, hy, hz), 0.022, shade)
    trim = TRIM[tier] or [c * 0.8 for c in METAL[1]]
    for sz in (1, -1):  # straps near both faces, the striking faces a bit brighter
        rounded_box(p, V((0, HM_HEAD, sz * (hz - 0.035))), (hx + 0.006, hy + 0.006, 0.016), 0.01, trim)
        rounded_box(p, V((0, HM_HEAD, sz * (hz - 0.004))), (hx * 0.9, hy * 0.9, 0.012), 0.012,
                    [metal[1], metal[2], metal[3]])
    if tier == 1:  # rivets
        for sx in (1, -1):
            for y in (-0.04, 0.04):
                gem(p, V((sx * (hx + 0.004), HM_HEAD + y, 0)), 0.006, 0.01, 0.01, METAL[2])
    if tier >= 2:  # spike on top of the back
        hull(p, [V((math.cos(a) * 0.022, HM_HEAD + hy - 0.01, 0.09 * big + math.sin(a) * 0.022))
                 for a in (k * math.tau / 6 for k in range(6))] + [V((0, HM_HEAD + hy + 0.07, 0.12 * big))], shade)
    if tier >= 4:  # side spikes on the cheeks
        for sx in (1, -1):
            hull(p, [V((sx * hx, HM_HEAD + math.cos(a) * 0.02, math.sin(a) * 0.02)) for a in (k * math.tau / 6 for k in range(6))]
                 + [V((sx * (hx + 0.045), HM_HEAD, 0))], trim)
    if tier == 3:  # rune cross on the cheeks
        for sx in (1, -1):
            box(p, V((sx * hx - 0.004, HM_HEAD - 0.05, -0.008)), V((sx * hx + 0.004, HM_HEAD + 0.05, 0.008)), GOLD)
            box(p, V((sx * hx - 0.004, HM_HEAD - 0.008, -0.05)), V((sx * hx + 0.004, HM_HEAD + 0.008, 0.05)), GOLD)
    if tier == 5:
        for sx in (1, -1):
            star(p, V((sx * (hx + 0.001), HM_HEAD, -0.05)), 0.035, sx, GEM[5])
            star(p, V((sx * (hx + 0.001), HM_HEAD + 0.04, 0.05)), 0.018, sx, GEM[5])
    if tier == 6:
        for sx in (1, -1):
            gem(p, V((sx * (hx + 0.006), HM_HEAD, 0)), 0.012, 0.035, 0.03, GOLD)
            gem(p, V((sx * (hx + 0.014), HM_HEAD, 0)), 0.008, 0.02, 0.016, GEM[6], glow=True)
    tube(p, [V((0, HM_HEAD - hy - 0.04, 0)), V((0, HM_HEAD - hy + 0.005, 0))], [0.031, 0.036], 8, trim)  # collar
    return bm


SP_BUTT, SP_TOP = -0.5, 0.9  # spear shaft (m); the head goes on above


def spear(tier):
    rng = random.Random(1000 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    metal = METAL[tier]
    shaft(p, tier, SP_BUTT, SP_TOP, 0.022)
    trim = TRIM[tier] or METAL[1]
    # socket: a cone of metal round the shaft end
    tube(p, [V((0, SP_TOP - 0.08, 0)), V((0, SP_TOP + 0.02, 0)), V((0, SP_TOP + 0.05, 0))], [0.026, 0.022, 0.018], 8,
         [metal[0], metal[1], metal[2]], squash=0.95)
    if tier == 1:  # cord binding
        tube(p, [V((0, SP_TOP - 0.12 + 0.012 * k, 0)) for k in range(6)], [0.026] * 6, 7, striped(CORD),
             wobble=lambda i, a: 0.006 * math.cos(a))
    else:
        tube(p, [V((0, SP_TOP - 0.09, 0)), V((0, SP_TOP - 0.07, 0))], [0.029, 0.029], 8, trim)
    big = 1.0 + 0.04 * (tier - 1)
    y0 = SP_TOP + 0.05
    secs = [(y0, 0.018, 0.014), (y0 + 0.08 * big, 0.064 * big, 0.014), (y0 + 0.2 * big, 0.056 * big, 0.012),
            (y0 + 0.36 * big, 0.003, 0.003)]
    blade(p, secs, metal, metal[3])
    if tier >= 3:  # side lugs / wings at the base of the blade
        lug_pal = GOLD if tier in (3, 5, 6) else [metal[1], metal[2], metal[3]]
        for sz in (1, -1):
            lug = 0.06 + 0.012 * (tier - 3)
            hull(p, [V((s1 * 0.008, y0 + 0.005, sz * 0.015)) for s1 in (1, -1)]
                 + [V((s1 * 0.008, y0 + 0.03, sz * 0.02)) for s1 in (1, -1)]
                 + [V((0, y0 - 0.02 + (0.03 if tier == 6 else 0.0), sz * lug))], lug_pal)
    if tier == 5:
        for sx in (1, -1):
            star(p, V((sx * 0.0125, y0 + 0.13, 0)), 0.035, sx, GEM[5])
    if tier == 6:
        for sx in (1, -1):
            gem(p, V((sx * 0.014, y0 + 0.1, 0)), 0.006, 0.04, 0.024, GEM[6], glow=True)
    return bm


# --- bow and crossbow ----------------------------------------------------------------------------
# Both in the same frame: up +Y, shooting towards -Z, grip of the hand at 0. The bow stands along Y with
# the string on the +Z side (towards the archer); the crossbow lies along Z with the prod across X.
BOW_WOOD = {1: ("a89c84", "cfc4ac", "e4dccb"), 2: ("8a5a1e", "c08a3a", "dcae5c"), 3: ("5a2c14", "84461e", "a2622e"),
            4: ("6a2414", "9a3e22", "b85a34"), 5: ("3e342a", "62564a", "7c7064"), 6: ("a8a49c", "d6d2ca", "ecebe6")}
BOW_WOOD = {t: [hexc(h) for h in c] for t, c in BOW_WOOD.items()}
STRING = [hexc(h) for h in ("8a7c64", "b8a888", "d8ccb0")]
BOW_TIPS = {1: None, 2: None, 3: GOLD, 4: METAL[4][:3], 5: METAL[5][:3], 6: GOLD}
BOW_GRIP = {1: LEATHER, 2: LEATHER, 3: [c * 0.75 for c in LEATHER], 4: LEATHER, 5: [c * 1.3 for c in PURPLE_LEATHER], 6: PALE_WOOD}
BOW_HALF = 0.62  # half the length tip to tip (m)


def bow_limb_point(t, sy):
    """Centre line of one limb, t = 0 at the grip to 1 at the nock; sy = +1 upper, -1 lower limb."""
    if t <= 0.82:
        z = 0.2 * t ** 1.7
        y = t * BOW_HALF
    else:  # recurve: the tip turns away from the archer again
        u = (t - 0.82) / 0.18
        z = 0.2 * 0.82 ** 1.7 - 0.07 * u ** 1.3
        y = (0.82 + 0.16 * u - 0.02 * u * u) * BOW_HALF
    return V((0, sy * y, z))


def bow(tier):
    rng = random.Random(1100 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    wood = BOW_WOOD[tier]
    n = 10
    for sy in (1, -1):
        pts = [bow_limb_point(k / n, sy) for k in range(n + 1)]
        thick = [0.024 - 0.012 * k / n for k in range(n + 1)]  # radius along Z
        if sy < 0:
            pts, thick = list(reversed(pts)), list(reversed(thick))
        tube(p, pts, thick, 6, wood, squash=1.3, phase=math.pi / 6)
        tip = bow_limb_point(1.0, sy)
        trim = BOW_TIPS[tier]
        if trim:  # metal tips
            tube(p, [bow_limb_point(0.9, sy), tip + V((0, sy * 0.012, -0.004))], [0.011, 0.006], 6, trim, squash=1.4)
        if tier == 6:  # gold curl past the tip
            hull(p, [tip + V((sx * 0.008, sy * 0.005, 0)) for sx in (1, -1)] + [tip + V((0, sy * 0.05, -0.03)),
                                                                                tip + V((0, sy * 0.02, -0.015))], GOLD)
    # grip: thicker wrapped middle, rings above and below
    grip_pts = [V((0, -0.08 + 0.16 * k / 6, 0.004)) for k in range(7)]
    tube(p, grip_pts, [0.028] * 7, 7, striped(BOW_GRIP[tier]), squash=1.2, wobble=lambda i, a: 0.006 * math.cos(a))
    if tier >= 3:
        ring_pal = GOLD if tier in (3, 6) else (METAL[4][:3] if tier == 4 else GOLD)
        for y in (0.08, -0.095):
            tube(p, [V((0, y, 0.004)), V((0, y + 0.015, 0.004))], [0.029, 0.029], 7, ring_pal, squash=1.3)
    if tier == 4:  # silver inlays on the limbs
        for sy in (1, -1):
            c = bow_limb_point(0.35, sy)
            gem(p, c + V((0, 0, -0.012)), 0.016, 0.05, 0.006, METAL[4][:3])
    if tier == 5:
        for sy in (1, -1):
            star(p, bow_limb_point(0.45, sy) + V((0.026, 0, 0)), 0.022, 1, GEM[5])
            star(p, bow_limb_point(0.45, sy) + V((-0.026, 0, 0)), 0.022, -1, GEM[5])
    if tier == 6:
        for sy in (1, -1):
            for t in (0.3, 0.55):
                c = bow_limb_point(t, sy)
                tube(p, [c, c + V((0, sy * 0.012, 0))], [0.016, 0.016], 6, GOLD, squash=1.5)
    # string, nock to nock
    # string: from each nock it lies along the belly of the recurve (the side facing the archer, +Z) and only
    # leaves the limb where the recurve starts, then runs straight to the other limb
    path = []
    for sy in (1, -1):
        ts = [1.0 - 0.18 * k / 6 for k in range(7)]  # nock -> start of the recurve
        side = [bow_limb_point(t, sy) + V((0, 0, 0.024 - 0.012 * t + 0.003)) for t in ts]
        path += side if sy > 0 else list(reversed(side))
    tube(p, path, [0.003] * len(path), 4, STRING)
    return bm


def rod(p, pts, radii, pal, sides=6):
    """Faceted rod along any direction (tube() keeps X as a side axis, so it cannot run along X)."""
    bm = p.bm
    rings = []
    for i, c in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = V((0, 1, 0)) if abs(d.y) < 0.9 else V((1, 0, 0))
        e1 = d.cross(ref).normalized()
        e2 = d.cross(e1).normalized()
        rings.append([bm.verts.new(c + (e1 * math.cos(a) + e2 * math.sin(a)) * radii[i])
                      for a in (k * math.tau / sides for k in range(sides))])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            p.face(bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k])), pal)
    p.face(bm.faces.new(list(reversed(rings[0]))), pal)
    p.face(bm.faces.new(rings[-1]), pal)


XB_PROD_Z = -0.3  # crossbow prod (bow) position along the stock


def crossbow(tier):
    rng = random.Random(1200 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    wood = BOW_WOOD[tier]
    metal = METAL[tier]
    trim = TRIM[tier] or METAL[1]
    # stock: tall butt at the back (+Z), slim tiller to the front
    secs = [(0.34, 0.042, -0.08, 0.055), (0.2, 0.036, -0.05, 0.05), (0.06, 0.032, -0.022, 0.05), (-0.1, 0.028, 0.0, 0.047),
            (-0.34, 0.024, 0.01, 0.042)]  # (z, half width, bottom y, top y)
    for a, b in zip(secs, secs[1:]):
        hull(p, [V((sx * s[1], y, s[0])) for s in (a, b) for sx in (1, -1) for y in (s[2], s[3])], wood)
    # trigger lever under the stock, the hand grips here (origin)
    tube(p, [V((0, -0.01, 0.0)), V((0, -0.06, 0.03)), V((0, -0.1, 0.09))], [0.007, 0.006, 0.006], 4, metal[:3])
    # prod across X, tips swept back towards the shooter
    pts = [V((x, 0.035, XB_PROD_Z + 0.13 * abs(x / 0.33) ** 1.6)) for x in (0.33 * (k - 6) / 6 for k in range(13))]
    rod(p, pts, [0.012 + 0.006 * (1 - abs(k - 6) / 6) for k in range(13)], [metal[0], metal[1], metal[2]])
    tips = [pts[0], pts[-1]]
    for q in tips:
        gem(p, q, 0.016, 0.016, 0.016, trim)
    box(p, V((-0.035, 0.0, XB_PROD_Z - 0.025)), V((0.035, 0.065, XB_PROD_Z + 0.025)), trim)  # lashing block
    # stirrup in front
    loop = [V((0.045 * math.cos(a), 0.02, XB_PROD_Z - 0.04 - 0.06 * math.sin(a))) for a in (k * math.pi / 6 for k in range(7))]
    rod(p, loop, [0.006] * 7, trim, sides=4)
    # string drawn back to the nut, and a bolt in the groove
    nut = V((0, 0.06, 0.02))
    for q in tips:
        rod(p, [q + V((0, 0.0, 0.01)), nut], [0.003, 0.003], STRING, sides=4)
    gem(p, nut, 0.02, 0.014, 0.014, trim)
    bolt_pal = {5: [c * 1.2 for c in PURPLE_LEATHER], 6: GEM[6]}.get(tier, WOOD)
    tube(p, [V((0, 0.068, 0.01)), V((0, 0.068, -0.42))], [0.006, 0.006], 5, bolt_pal)
    head_pal = metal[:3] if tier < 5 else GEM[tier]
    hull(p, [V((sx * 0.012, 0.068, -0.42)) for sx in (1, -1)] + [V((0, 0.068 + sy * 0.012, -0.42)) for sy in (1, -1)]
         + [V((0, 0.068, -0.49))], head_pal, glow=tier >= 5)
    for sx in (1, -1):  # fletching
        hull(p, [V((sx * 0.004, 0.068, 0.0)), V((sx * 0.02, 0.07, -0.01)), V((sx * 0.004, 0.068, -0.06))], [c * 1.2 for c in STRING])
    # fittings: metal bands round the stock, butt plate
    for z in (0.12, -0.18):
        s = 0.04 if z > 0 else 0.031
        box(p, V((-s, -0.035 if z > 0 else -0.005, z - 0.012)), V((s, 0.058 if z > 0 else 0.05, z + 0.012)), trim)
    box(p, V((-0.044, -0.085, 0.33)), V((0.044, 0.06, 0.35)), trim if tier > 1 else wood)
    if tier == 6:  # gold scrollwork on the prod
        for sx in (1, -1):
            rod(p, [V((sx * 0.06, 0.055, XB_PROD_Z + 0.005)), V((sx * 0.14, 0.06, XB_PROD_Z + 0.03)),
                    V((sx * 0.2, 0.05, XB_PROD_Z + 0.07))], [0.006] * 3, GOLD, sides=4)
    if tier == 5:
        for sx in (1, -1):
            star(p, V((sx * 0.026, 0.02, 0.15)), 0.022, sx, GEM[5])
    return bm


# --- staffs --------------------------------------------------------------------------------------
# A long shaft held in the right hand (grip at 0) with a head at ST_HEAD: fire, frost, holy or nature.
# T1-T2 are knotty branches, from T3 a dressed shaft with fittings. Crystals glow; the fire staff's flame is
# a particle effect in the game (TorchFire at FIRE_STAFF_Y, like the torches).
ST_BUTT, ST_TOP = -0.55, 0.78
ST_HEAD = 0.9  # middle of the crystal / orb
FIRE_STAFF_Y = 0.99  # top of the fire crystal (m), TorchFire's origin for the fire staff
FIRE_GEM = hexc("ff5a1e")
FROST_GEM = hexc("a8e4ff")
HOLY_GEM = hexc("ffe6a0")
NATURE_GEM = hexc("3ee07a")
LEAF = [hexc(h) for h in ("2e6a24", "4a9636", "6ab84a")]
SILVER = [c for c in METAL[4][:3]]
STAFF_WOOD = {
    "fire": {4: [hexc(h) for h in ("3a1a10", "5a2a18", "74402a")], 5: [hexc(h) for h in ("4a1410", "702418", "8e3420")],
             6: [hexc(h) for h in ("5a1810", "8a2a18", "a83e24")]},
    "frost": {4: [hexc(h) for h in ("2e2420", "4a3a32", "5e4c42")], 5: SILVER, 6: [hexc(h) for h in ("9aa8b8", "c4d0dc", "e0e8f0")]},
    "holy": {4: PALE_WOOD, 5: PALE_WOOD, 6: [hexc(h) for h in ("b09a6a", "d8c494", "eee0b8")]},
    "nature": {6: PALE_WOOD},
}
STAFF_TRIM = {"fire": GOLD, "frost": SILVER, "holy": GOLD, "nature": GOLD}


def leaf(p, base, d, size, pal=LEAF):
    """A flat pointed leaf from `base` along `d`."""
    d = d.normalized()
    side = d.cross(V((1, 0, 0)))
    side = side.normalized() if side.length > 0.1 else d.cross(V((0, 1, 0))).normalized()
    n = d.cross(side).normalized()
    pts = [base, base + d * size, base + d * size * 0.45 + side * size * 0.28, base + d * size * 0.45 - side * size * 0.28,
           base + d * size * 0.45 + n * 0.004]
    hull(p, pts, pal)


def flower(p, c, size, pal):
    for k in range(5):
        a = k * math.tau / 5
        gem(p, c + V((math.cos(a) * size * 0.6, math.sin(a) * size * 0.6, 0.004)), size * 0.25, size * 0.4, size * 0.4, pal)
    gem(p, c + V((0.006, 0, 0)), size * 0.3, size * 0.3, size * 0.3, GOLD)


def staff_shaft(p, tier, kind, rng):
    wood = STAFF_WOOD.get(kind, {}).get(tier, WOOD if tier >= 3 else [c * 0.9 for c in WOOD])
    n = 12
    if tier <= 2:  # knotty branch: wanders a little, thicker at the butt
        bend = lambda y: V((0.008 * math.sin(1.7 * n * (y - ST_BUTT) / (ST_TOP - ST_BUTT)), y,
                            0.014 * math.sin(1.1 * n * (y - ST_BUTT) / (ST_TOP - ST_BUTT) + 0.5)))
        pts = [bend(ST_BUTT + (ST_TOP - ST_BUTT) * k / n) for k in range(n + 1)]
        tube(p, pts, [0.027 - 0.008 * k / n for k in range(n + 1)], 7, wood, squash=0.9, phase=0.2)
        for k in (4, 8):  # knots
            gem(p, pts[k] + V((0, 0, 0.02)), 0.012, 0.016, 0.012, wood)
        # cord wrap at the grip
        tube(p, [bend(-0.08 + 0.02 * k) for k in range(9)], [0.028] * 9, 7, striped(CORD if tier == 1 else LEATHER),
             wobble=lambda i, a: 0.006 * math.cos(a))
        return pts[-1]
    pts = [V((0, ST_BUTT + (ST_TOP - ST_BUTT) * k / n, 0)) for k in range(n + 1)]
    tube(p, pts, [0.025 - 0.005 * k / n for k in range(n + 1)], 8, wood, squash=0.9, phase=0.2)
    trim = STAFF_TRIM[kind] if kind != "nature" or tier >= 5 else [c * 0.8 for c in WOOD]
    tube(p, [V((0, -0.1 + 0.025 * k, 0)) for k in range(9)], [0.028] * 9, 8, striped(LEATHER if kind != "frost" else [c * 0.8 for c in LEATHER]),
         wobble=lambda i, a: 0.007 * math.cos(a))
    for y in (-0.12, 0.11, ST_TOP - 0.05):
        tube(p, [V((0, y, 0)), V((0, y + 0.02, 0))], [0.029, 0.029], 8, trim, squash=0.9)
    c = V((0, ST_BUTT, 0))  # butt cap
    tube(p, [c + V((0, -0.01, 0)), c + V((0, 0.03, 0))], [0.025, 0.029], 8, trim, squash=0.9)
    gem(p, c + V((0, -0.035, 0)), 0.02, 0.035, 0.02, trim)
    if kind == "nature":  # a vine winding up the shaft with a few leaves
        vine = [V((0.03 * math.cos(k * 0.7), ST_BUTT + 0.15 + 0.07 * k, 0.03 * math.sin(k * 0.7))) for k in range(19)]
        tube(p, vine, [0.006] * len(vine), 4, LEAF)
        for k in range(2, 19, 4):
            q = vine[k]
            leaf(p, q, V((q.x, 0.4, q.z)) + V((0, 0, 0)), 0.045)
    if kind == "frost" and tier >= 4:  # silver ribbons twisting up
        for ph in (0.0, math.pi):
            rib = [V((0.032 * math.cos(k * 0.6 + ph), 0.15 + 0.06 * k, 0.032 * math.sin(k * 0.6 + ph))) for k in range(11)]
            tube(p, rib, [0.006] * len(rib), 4, SILVER if tier < 6 else [c * 1.1 for c in SILVER])
    if kind == "fire" and tier >= 5:  # gold spiral
        sp = [V((0.028 * math.cos(k * 0.7), 0.15 + 0.06 * k, 0.028 * math.sin(k * 0.7))) for k in range(11)]
        tube(p, sp, [0.005] * len(sp), 4, GOLD)
    return pts[-1]


def prongs(p, top, count, r_out, height, pal, twist=0.0, curl=0.0):
    """Claws rising from the shaft top round the crystal."""
    for k in range(count):
        a = k * math.tau / count + twist
        d = V((math.cos(a), 0, math.sin(a)))
        path = [top + d * 0.015, top + d * r_out + V((0, height * 0.45, 0)), top + d * r_out * 0.8 + V((0, height, 0))]
        if curl:
            path.append(top + d * (r_out * 0.8 + curl) + V((0, height * 1.12, 0)))
        tube(p, path, [0.008, 0.007, 0.005] + ([0.004] if curl else []), 4, pal)


def crystal(p, c, rx, ry, colour, spikes=1):
    """Glowing crystal: one long octahedron, extra shards around it."""
    gem(p, c, rx, ry, rx, colour, glow=True)
    for k in range(spikes - 1):
        a = k * math.tau / (spikes - 1) + 0.4
        gem(p, c + V((math.cos(a) * rx * 0.9, -ry * 0.25, math.sin(a) * rx * 0.9)), rx * 0.45, ry * 0.55, rx * 0.45,
            colour * 0.85, glow=True)


def fire_staff(tier):
    rng = random.Random(1300 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    top = staff_shaft(p, tier, "fire", rng)
    size = 1.0 + 0.1 * (tier - 1)
    c = V((0, ST_HEAD, 0))
    crystal(p, c, 0.03 * size, 0.075 * size, FIRE_GEM, spikes=1 if tier < 4 else 3)
    if tier <= 2:  # the branch forks round the crystal
        prongs(p, top, 3, 0.045, 0.15, WOOD, twist=0.3)
        if tier == 2:
            tube(p, [V((0, ST_TOP + 0.02 + 0.012 * k, 0)) for k in range(4)], [0.03] * 4, 6, striped(CORD))
    elif tier <= 4:
        prongs(p, top, 4, 0.05 * size, 0.15 * size, GOLD if tier == 3 else SILVER, twist=0.4, curl=0.01)
        tube(p, [top + V((0, -0.01, 0)), top + V((0, 0.03, 0))], [0.03, 0.036], 8, GOLD if tier == 3 else SILVER)
    else:  # gold cup, T6 with phoenix feathers
        ring = [V((math.cos(a) * 0.055, ST_HEAD - 0.06, math.sin(a) * 0.055)) for a in (k * math.tau / 8 for k in range(8))]
        hull(p, ring + [top + V((0, 0.0, 0))], GOLD)
        prongs(p, top + V((0, 0.06, 0)), 6, 0.06 * size, 0.1 * size, GOLD, twist=0.2, curl=0.015)
        if tier == 6:
            for sz in (1, -1):
                for k in range(4):
                    a = 0.3 + k * 0.28
                    base = V((0, ST_HEAD - 0.05, sz * 0.04))
                    leaf(p, base, V((0, math.cos(a), sz * math.sin(a) * 1.4)), 0.12 - 0.015 * k, GOLD)
    return bm


def frost_staff(tier):
    rng = random.Random(1400 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    top = staff_shaft(p, tier, "frost", rng)
    size = 1.0 + 0.1 * (tier - 1)
    c = V((0, ST_HEAD + 0.01, 0))
    if tier == 6:  # snowflake: a crystal star in the staff's plane
        gem(p, c, 0.03, 0.06, 0.06, FROST_GEM, glow=True)
        for k in range(6):
            a = k * math.tau / 6
            d = V((0, math.cos(a), math.sin(a)))
            s2 = V((0, -d.z, d.y))
            hull(p, [c + s2 * 0.012 + V((0.008, 0, 0)), c - s2 * 0.012 - V((0.008, 0, 0)), c + d * 0.15, c + d * 0.07 + s2 * 0.03,
                     c + d * 0.07 - s2 * 0.03], FROST_GEM * 0.9, glow=True)
        prongs(p, top, 3, 0.05, 0.08, SILVER, twist=0.5, curl=0.01)
        return bm
    crystal(p, c, 0.035 * size, 0.08 * size, FROST_GEM, spikes=1 if tier < 3 else 4)
    if tier <= 2:
        prongs(p, top, 3, 0.05, 0.16, WOOD, twist=0.2)
        tube(p, [V((0, ST_TOP + 0.05 + 0.01 * k, 0)) for k in range(4)], [0.045] * 4, 6, striped(CORD))
    else:
        prongs(p, top, 4 if tier < 5 else 6, 0.055 * size, 0.16 * size, SILVER, twist=0.4, curl=0.012)
        tube(p, [top + V((0, -0.01, 0)), top + V((0, 0.03, 0))], [0.03, 0.036], 8, SILVER)
    return bm


def holy_staff(tier):
    rng = random.Random(1500 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    top = staff_shaft(p, tier, "holy", rng)
    size = 1.0 + 0.08 * (tier - 1)
    c = V((0, ST_HEAD + 0.02, 0))
    ring_pal = {1: WOOD, 2: METAL[1][:3]}.get(tier, GOLD)
    r = 0.085 * size
    loop = [c + V((0, math.cos(a) * r, math.sin(a) * r)) for a in (k * math.tau / 16 for k in range(17))]
    tube(p, loop, [0.012] * len(loop), 5, ring_pal, caps=(False, False))
    tube(p, [top, c + V((0, -r, 0))], [0.02, 0.016], 6, ring_pal)  # neck to the ring
    rays = {1: 4, 2: 8, 3: 8, 4: 12, 5: 12, 6: 16}[tier]
    for k in range(rays):
        a = k * math.tau / rays
        d = V((0, math.cos(a), math.sin(a)))
        s2 = V((0, -d.z, d.y))
        long = (0.06 if k % 2 == 0 else 0.035) * size * (1.0 if tier > 1 else 0.6)
        hull(p, [c + d * r + s2 * 0.018 + V((0.008, 0, 0)), c + d * r - s2 * 0.018 + V((0.008, 0, 0)),
                 c + d * r + s2 * 0.018 - V((0.008, 0, 0)), c + d * r - s2 * 0.018 - V((0.008, 0, 0)), c + d * (r + long)],
             ring_pal)
    orb = {1: HOLY_GEM * 0.9, 2: hexc("ffb060")}.get(tier, HOLY_GEM)
    gem(p, c, 0.04 * size, 0.055 * size, 0.055 * size, orb, glow=True)
    if tier == 2:  # copper ball instead of an open ring: a domed boss on both sides
        for sx in (1, -1):
            hull(p, [c + V((0, math.cos(a) * 0.06, math.sin(a) * 0.06)) for a in (k * math.tau / 8 for k in range(8))]
                 + [c + V((sx * 0.05, 0, 0))], METAL[1][:3])
    if tier >= 4:  # inner ring
        inner = [c + V((0, math.cos(a) * r * 0.62, math.sin(a) * r * 0.62)) for a in (k * math.tau / 12 for k in range(13))]
        tube(p, inner, [0.007] * len(inner), 4, GOLD, caps=(False, False))
    if tier >= 5:  # wings at the neck
        for sz in (1, -1):
            for k in range(3):
                a = 0.5 + k * 0.32
                leaf(p, V((0, ST_TOP - 0.02, sz * 0.025)), V((0, math.cos(a), sz * math.sin(a) * 1.6)), 0.11 - 0.02 * k,
                     [c * 1.05 for c in PALE_WOOD] if tier == 5 else GOLD)
    return bm


def nature_staff(tier):
    rng = random.Random(1600 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    top = staff_shaft(p, tier, "nature", rng)
    size = 1.0 + 0.08 * (tier - 1)
    c = V((0, ST_HEAD + 0.02, 0))
    crystal(p, c, 0.03 * size, 0.06 * size, NATURE_GEM, spikes=1 if tier < 4 else 3)
    wood = STAFF_WOOD["nature"].get(tier, WOOD)
    # twisted branches rising round the crystal and closing over it
    n_br = 3 if tier <= 2 else 4
    for k in range(n_br):
        ph = k * math.tau / n_br
        pts = []
        for i in range(8):
            t = i / 7
            rr = 0.06 * size * math.sin(math.pi * min(1.0, t * 1.1)) + 0.012
            a = ph + t * 1.6
            pts.append(top + V((math.cos(a) * rr, (c.y - top.y + 0.09 * size) * t, math.sin(a) * rr)))
        tube(p, pts, [0.012 - 0.006 * i / 7 for i in range(8)], 4, wood)
        if tier <= 2 and k == 0:  # T1-T2: the twig ends out in a sprig
            leaf(p, pts[-1], V((0.0, 1, 0.5)), 0.06)
    # leaves round the head, more with the tier
    for k in range(3 + tier):
        a = k * math.tau / (3 + tier) + 0.3
        base = c + V((math.cos(a) * 0.05, -0.04 + 0.03 * (k % 3), math.sin(a) * 0.05))
        leaf(p, base, V((math.cos(a), 0.6, math.sin(a))), 0.055 + 0.01 * (k % 2))
    if tier >= 3:  # flowers
        cols = {3: hexc("f4f0d8"), 4: hexc("f6d860"), 5: hexc("f0b040"), 6: hexc("c8a0f0")}
        for k in range(tier - 1):
            a = k * math.tau / (tier - 1) + 1.0
            flower(p, c + V((math.cos(a) * 0.07, -0.03 + 0.04 * (k % 2), math.sin(a) * 0.07)), 0.022, cols[tier])
    return bm


# --- book ----------------------------------------------------------------------------------------
COVER = {1: [hexc(h) for h in ("6a3e22", "8c5430", "a86c40")], 2: [hexc(h) for h in ("5c3020", "7a4028", "94543a")],
         3: [hexc(h) for h in ("4a1e1e", "6a2a28", "84403a")], 4: [hexc(h) for h in ("5c3020", "7a4028", "94543a")],
         5: [hexc(h) for h in ("2e2458", "463a82", "5e52a6")], 6: [hexc(h) for h in ("5c80b0", "86a8d4", "a8c6ea")]}
PAGES = [hexc(h) for h in ("b8a682", "d8c8a0", "ece0bc")]


def book(tier):
    """A closed tome standing on its bottom edge: spine towards -Z, covers facing +X / -X, held at the origin
    (the middle of the spine)."""
    rng = random.Random(700 + tier)
    bm = bmesh.new()
    p = Paint(bm, rng)
    H, W, T = 0.15, 0.21, 0.045  # half height, width, half thickness (with covers; bigger than life to read)
    cover = COVER[tier]
    z0 = -0.01  # spine
    box(p, V((-T + 0.006, -H + 0.008, z0 + 0.004)), V((T - 0.006, H - 0.008, z0 + W - 0.006)), PAGES)  # page block
    for sx in (1, -1):  # boards
        box(p, V((sx * T - 0.006 if sx > 0 else -T, -H, z0)), V((T if sx > 0 else -T + 0.006, H, z0 + W)), cover)
    tube(p, [V((0, -H, z0 + 0.008)), V((0, H, z0 + 0.008))], [T * 1.02, T * 1.02], 8, cover, squash=1.0)  # round spine
    trim = {1: None, 2: METAL[1][:3], 3: GOLD, 4: RIM[4], 5: [c * 0.8 for c in METAL[2][:3]], 6: GOLD}[tier]
    if tier == 1:  # cord tied round it
        for y in (-0.03, 0.04):
            box(p, V((-T - 0.004, y - 0.006, z0 + 0.01)), V((T + 0.004, y + 0.006, z0 + W + 0.004)), CORD)
    if trim:
        for sx in (1, -1):
            for sy in (1, -1):  # corner caps
                c = V((sx * (T + 0.001), sy * (H - 0.018), z0 + W - 0.018))
                hull(p, [c + V((sx * 0.004 * k, sy * a, b)) for k in (0, 1) for a, b in ((0.02, 0.02), (0.02, -0.034), (-0.034, 0.02))],
                     trim)
        # clasp across the fore edge
        box(p, V((-T - 0.006, -0.018, z0 + W - 0.01)), V((T + 0.006, 0.018, z0 + W + 0.008)), trim)
    if tier >= 3:  # emblem on the front cover
        c = V((T + 0.003, 0.0, z0 + W * 0.52))
        for a in range(4):
            ang = a * math.pi / 2
            d = V((0, math.cos(ang), math.sin(ang)))
            hull(p, [c + V((0, -d.z, d.y)) * 0.016 * s2 for s2 in (1, -1)] + [c + d * 0.06, c + V((0.008, 0, 0))], trim)
        if tier >= 4:
            gem(p, c + V((0.008, 0, 0)), 0.01, 0.026, 0.026, GEM.get(tier, hexc("7ab8ff")), glow=True)
    if tier >= 5:  # sparkles
        for y, z in ((0.07, 0.04), (-0.08, 0.12), (0.08, 0.13)):
            star(p, V((T + 0.001, y, z0 + z)), 0.012, 1, GEM[tier])
    return bm


TOOLS = [("axe", axe), ("pickaxe", pickaxe), ("sickle", sickle), ("sword", sword), ("dagger", dagger),
         ("skinning_knife", skinning_knife),
         ("shield", shield), ("torch", torch), ("book", book),
         ("battleaxe", battleaxe), ("hammer", hammer), ("spear", spear),
         ("bow", bow), ("crossbow", crossbow),
         ("fire_staff", fire_staff), ("frost_staff", frost_staff), ("holy_staff", holy_staff), ("nature_staff", nature_staff)]


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Tool")
    glow = bpy.data.materials.new("Glow")
    objs = []
    scale = Matrix.Scale(1.0 / CHARACTER_HEIGHT, 4)
    for name, fn in TOOLS:
        for tier in range(1, 7):
            bm = fn(tier)
            bmesh.ops.transform(bm, matrix=scale, verts=bm.verts)
            mesh = bpy.data.meshes.new("%s_t%d" % (name, tier))
            bm.to_mesh(mesh)
            bm.free()
            for poly in mesh.polygons:
                poly.use_smooth = False
            mesh.color_attributes.active_color = mesh.color_attributes["Col"]
            mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
            mesh.materials.append(mat)
            if any(poly.material_index == 1 for poly in mesh.polygons):
                mesh.materials.append(glow)
            obj = bpy.data.objects.new(mesh.name, mesh)
            bpy.context.collection.objects.link(obj)
            tris = sum(len(poly.vertices) - 2 for poly in mesh.polygons)
            dims = obj.dimensions * CHARACTER_HEIGHT
            print("%-10s tris: %4d  size (m): %.2f x %.2f x %.2f" % (obj.name, tris, dims.x, dims.y, dims.z))
            objs.append(obj)
    return objs


def export(objs):
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True,
                              export_colors=True, export_normals=True, export_texcoords=False, export_apply=True)


def render(objs, path):
    """Sheet: one row per kind, tiers left to right, seen from the flat side (+X), head / tip up."""
    kinds = [k for k, _ in TOOLS if not ONLY or k in ONLY]
    for o in objs:
        kind, tier = o.name.split("_t")
        if kind not in kinds:
            o.hide_render = True
            continue
        row = kinds.index(kind)
        # stand the tool up in the picture: socket +Y (handle) -> world +Z, edge (-Z) -> world right, seen from +Y
        o.matrix_world = (Matrix.Translation(V(((3.5 - int(tier)) * 0.36, 0, -row * 0.62)))
                          @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"))
    for mat in bpy.data.materials:
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        attr = nt.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Col"
        gamma = nt.nodes.new("ShaderNodeGamma")  # the colours are sRGB values, like the game reads them
        gamma.inputs["Gamma"].default_value = 2.2
        nt.links.new(attr.outputs["Color"], gamma.inputs["Color"])
        nt.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.6
        if mat.name == "Glow":
            nt.links.new(attr.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.5
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = 1500, int(180 + 470 * len(kinds))
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.18, 0.18, 0.2)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.5
    cam.location = (0, 3, 0.22 - 0.31 * (len(kinds) - 1))
    cam.rotation_euler = (math.pi / 2, 0, math.pi)
    scene.collection.objects.link(cam)
    scene.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.2
    sun.rotation_euler = (math.radians(50), math.radians(-30), math.radians(160))
    scene.collection.objects.link(sun)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    objs = build()
    export(objs)
    if RENDER:
        render(objs, RENDER)


if __name__ == "__main__":
    main()
