"""Building parts for the towns (D-394, D-395): masonry, timber, plaster, slate roofs, floors, steps, ironwork.

Used by gen_buildings.py inside Blender. A Kit holds one mesh being built. Parts add faces that carry
- a role (what the surface is made of: "stone", "timber", "slate" ...), kept so that colours come from one
  palette at the end and the checker can tell materials apart,
- a tone (one face lighter or darker than its neighbours: a stone, a tile, a board),
- a shade per corner (painted depth: the edge of a stone darker than its middle).
Kit.paint() turns these into vertex colours ("Col", sRGB values): palette colour x tone x shade x ambient
occlusion measured by rays (dark where walls meet, under roofs and beams) x a little dirt near the ground.

World: x = the building's right when you stand before its front, -y = the front, z = up, metres.
Flat shading, no textures, one material plus "Glow" for surfaces that shine (fire, embers, lit windows).
"""
import bisect
import contextlib
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

V = Vector
UP = V((0.0, 0.0, 1.0))

# The colours of the reference sheets (sRGB values): what a material's face shows in soft light, measured from
# the drawings by building_check.py --palette. The judge paints with these. A building's file carries other
# numbers: gen_buildings turns every painted colour into the one the game's light shows as this one
# (building_colours.py); so do not tune these by the look in the game, tune them by the sheets.
PALETTE = {
    "stone": (0.54, 0.47, 0.43),
    "stone_dark": (0.40, 0.35, 0.32),
    "plaster": (0.60, 0.53, 0.45),
    "timber": (0.47, 0.33, 0.26),
    "timber_end": (0.58, 0.41, 0.32),
    "wood": (0.46, 0.33, 0.24),
    "slate": (0.30, 0.275, 0.32),
    "floor": (0.57, 0.49, 0.42),
    "iron": (0.30, 0.27, 0.27),
    "steel": (0.56, 0.57, 0.60),
    "ingot": (0.64, 0.46, 0.39),
    "leather": (0.24, 0.20, 0.19),
    "water": (0.42, 0.50, 0.50),
    "coal": (0.12, 0.10, 0.10),
    "soot": (0.17, 0.15, 0.14),
    "fire": (1.00, 0.62, 0.16),
    "fire_core": (1.00, 0.86, 0.42),
    "ember": (1.00, 0.36, 0.08),
    "hearth_lit": (0.66, 0.29, 0.11),
    "brick": (0.52, 0.35, 0.27),
    "sack": (0.60, 0.50, 0.37),
    "dark": (0.06, 0.05, 0.05),
    "bark": (0.48, 0.35, 0.27),
    "ore": (0.30, 0.24, 0.22),
    "cloth": (0.88, 0.81, 0.69),
    "cloth_red": (0.75, 0.37, 0.32),
    "cloth_teal": (0.33, 0.50, 0.50),
    "clay": (0.66, 0.40, 0.26),
    "bread": (0.74, 0.50, 0.29),
    "apple": (0.72, 0.18, 0.13),
    "turnip": (0.62, 0.58, 0.36),
    "grain": (0.80, 0.68, 0.45),
    "straw": (0.66, 0.52, 0.32),
    "brass": (0.62, 0.48, 0.26),
    "tile": (0.62, 0.34, 0.25),
    "glass": (0.16, 0.19, 0.24),
    "hide": (0.68, 0.52, 0.38),
    "tan": (0.30, 0.20, 0.13),
    "dye_blue": (0.24, 0.33, 0.56),
    "dye_red": (0.58, 0.20, 0.18),
    "potion": (0.36, 0.88, 0.46),
    "leaf": (0.30, 0.44, 0.20),
    "leaf_light": (0.46, 0.58, 0.28),
    "flower": (0.72, 0.52, 0.78),
    "soil": (0.30, 0.23, 0.18),
}
GLOW = ("fire", "fire_core", "ember", "hearth_lit", "potion")  # roles drawn with the "Glow" material: no shadows on them, own light
NO_AO = GLOW + ("water",)
# Stones are not all one colour: Kit.vary picks one of these for every stone ("stone~warm" = the palette's
# "stone" times TINTS["warm"], unless the palette names "stone~warm" itself).
VARIANTS = {"stone": (("stone", 0.58), ("stone~warm", 0.24), ("stone~pale", 0.18)),
            "floor": (("floor", 0.64), ("floor~warm", 0.2), ("floor~pale", 0.16))}
TINTS = {"warm": (1.04, 0.97, 0.89), "pale": (1.07, 1.065, 1.045)}


def clamp01(x):
    return max(0.0, min(1.0, x))


class Square:
    """A square-headed opening in a face of masonry (a barred window, a door under a lintel), with the same
    measures as Arch: the courses stop at the stones of its frame (`ring` wide: jambs, sill and lintel) and a
    stone filling the course over the lintel closes the gap above it (Kit.lintel lays the frame)."""
    flat = True

    def __init__(self, mid, width, foot, top, ring=0.18, sill=True):
        self.mid, self.r, self.foot, self.top, self.ring = mid, width / 2.0, foot, top, ring
        self.spring = top - self.r  # spring + r = the opening's head, as for an arch's crown
        self.sill = sill
        if sill:
            self.foot = foot - ring  # the sill stone sits under the opening

    def inside(self, s, z, grow=0.0):
        return abs(s - self.mid) < self.r + grow - 1e-9 and self.foot - 1e-6 <= z < self.top + grow

    def box(self):
        ro = self.r + self.ring
        return self.mid - ro, self.foot, self.mid + ro, self.top + self.ring


class Arch:
    """An arched opening in a face of masonry, in the face's own measures (s along it, z up): `mid`: s of its
    middle, `width`, `foot`: z of its sill, `top`: z of its crown (a half circle on straight jambs), `ring`:
    width of the stones laid round it."""

    def __init__(self, mid, width, foot, top, ring=0.25):
        self.mid, self.r, self.foot, self.top, self.ring = mid, width / 2.0, foot, top, ring
        self.spring = max(foot, top - self.r)

    def inside(self, s, z, grow=0.0):
        """Is the place in the opening (widened by `grow`: grow = ring gives the outer edge of its stones)?"""
        r, d = self.r + grow, abs(s - self.mid)
        if z < self.foot - 1e-6:
            return False
        if z <= self.spring:
            return d < r - 1e-9
        return d * d + (z - self.spring) ** 2 < r * r - 1e-9

    def push(self, s, z):
        """A place under the ring's stones moved out to their outer edge: (s, z, moved)."""
        if not self.inside(s, z, self.ring):
            return s, z, False
        ro = self.r + self.ring
        if z <= self.spring:
            return self.mid + math.copysign(ro, s - self.mid), z, True
        a = math.atan2(z - self.spring, s - self.mid)
        return self.mid + math.cos(a) * ro, self.spring + math.sin(a) * ro, True

    def box(self):
        """(s0, z0, s1, z1) around the ring's outer edge."""
        ro = self.r + self.ring
        return self.mid - ro, self.foot, self.mid + ro, self.spring + ro


class Kit:
    def __init__(self, seed=1, palette=None, stone_style="round", lean=False):
        self.stone_style = stone_style  # "round": pillowed, irregular stones (the sheets); "dressed": cut blocks
        self.lean = lean  # round stones without the faces the camera from above does not see (stations, houses)
        self.bm = bmesh.new()
        self.rng = random.Random(seed)
        self.roles = []
        self.l_role = self.bm.faces.layers.int.new("role")
        self.l_tone = self.bm.faces.layers.float.new("tone")
        self.l_shade = self.bm.loops.layers.float.new("shade")
        self.palette = dict(PALETTE)
        self.palette.update(palette or {})
        self.m = None  # where the faces being added go (see place)

    @contextlib.contextmanager
    def place(self, at=(0.0, 0.0, 0.0), yaw=0.0, scale=1.0):
        """Everything built inside is moved to `at`, turned by `yaw` around z and scaled."""
        prev = self.m
        m = Matrix.Translation(V(at)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(scale, 4)
        self.m = m if prev is None else prev @ m
        try:
            yield
        finally:
            self.m = prev

    # -- faces ------------------------------------------------------------------------------------------
    def role_id(self, role):
        if role not in self.roles:
            self.roles.append(role)
        return self.roles.index(role)

    def vary(self, role):
        """One of the material's variants by chance (see VARIANTS); the material itself when it has none."""
        x = self.rng.random()
        for name, share in VARIANTS.get(role, ()):
            x -= share
            if x < 0.0:
                return name
        return role

    def colour(self, role):
        """The palette's colour of a material or of its variant."""
        if role in self.palette:
            return V(self.palette[role])
        base, _sep, tint = role.partition("~")
        if base in self.palette and tint in TINTS:
            return V([a * b for a, b in zip(self.palette[base], TINTS[tint])])
        raise ValueError("no colour for the material: %s" % role)

    def face(self, pts, role, tone=1.0, shades=None):
        """A face through points (counter-clockwise seen from outside). shades: one factor per corner."""
        vs = [self.bm.verts.new(V(p) if self.m is None else self.m @ V(p)) for p in pts]
        f = self.bm.faces.new(vs)
        f[self.l_role] = self.role_id(role)
        f[self.l_tone] = tone
        for i, loop in enumerate(f.loops):
            loop[self.l_shade] = shades[i] if shades else 1.0
        return f

    def stones(self, bottom, top, role, tone=1.0, proud=0.025, inset=0.035, edge=0.6):
        """A dressed stone on a wall: its face stands `proud` of the joints round it and its sides slope down
        to them, painted darker (`edge`) where they meet the joint. bottom, top: its lower and upper edges as
        points from left to right seen from outside (two each for a flat stone, more where the wall bends)."""
        if self.stone_style == "round":
            return self.round_stone(bottom, top, role, tone, proud, inset, edge)
        k = len(bottom) - 1
        ups = [top[j] - bottom[j] for j in range(k + 1)]
        flat = [((bottom[j + 1] - bottom[j]) + (top[j + 1] - top[j])).cross(ups[j] + ups[j + 1]) for j in range(k)]
        norms = []
        for j in range(k + 1):  # a column's way out: the mean of the pieces it joins
            n = flat[max(j - 1, 0)] + flat[min(j, k - 1)]
            norms.append(n.normalized() if n.length > 1e-12 else V((0.0, 0.0, 0.0)))
        lo, hi = [], []
        for j in range(k + 1):
            up = ups[j]
            iz = min(inset, 0.3 * up.length)
            d = up.normalized() * iz if up.length > 1e-6 else V((0.0, 0.0, 0.0))
            b, t = bottom[j] + d + norms[j] * proud, top[j] - d + norms[j] * proud
            if j in (0, k):  # the ends draw in along the stone
                o = 1 if j == 0 else k - 1
                eb, et = bottom[o] - bottom[j], top[o] - top[j]
                if eb.length > 1e-6:
                    b = b + eb.normalized() * min(inset, 0.3 * eb.length)
                if et.length > 1e-6:
                    t = t + et.normalized() * min(inset, 0.3 * et.length)
            lo.append(b)
            hi.append(t)
        out = []
        for j in range(k):
            out.append(self.face([lo[j], lo[j + 1], hi[j + 1], hi[j]], role, tone))
            out.append(self.face([bottom[j], bottom[j + 1], lo[j + 1], lo[j]], role, tone, [edge, edge, 1.0, 1.0]))
            out.append(self.face([hi[j], hi[j + 1], top[j + 1], top[j]], role, tone, [1.0, 1.0, edge, edge]))
        out.append(self.face([bottom[0], lo[0], hi[0], top[0]], role, tone, [edge, 1.0, 1.0, edge]))
        out.append(self.face([lo[k], bottom[k], top[k], hi[k]], role, tone, [1.0, edge, edge, 1.0]))
        return out

    def round_stone(self, bottom, top, role, tone=1.0, proud=0.025, inset=0.035, edge=0.6):
        """A rough, rounded stone as on the reference sheets: like stones(), but its face's corners are cut off
        (each by its own amount), its outline wanders a little and its face is lit lighter at the top and darker
        at the bottom, so that it reads pillowed under flat shading. The joint outline (bottom, top) stays where
        it is: courses still meet."""
        rng = self.rng
        k = len(bottom) - 1
        ups = [top[j] - bottom[j] for j in range(k + 1)]
        flat = [((bottom[j + 1] - bottom[j]) + (top[j + 1] - top[j])).cross(ups[j] + ups[j + 1]) for j in range(k)]
        norms = []
        for j in range(k + 1):
            n = flat[max(j - 1, 0)] + flat[min(j, k - 1)]
            norms.append(n.normalized() if n.length > 1e-12 else V((0.0, 0.0, 0.0)))
        length = sum(((bottom[j + 1] - bottom[j]).length + (top[j + 1] - top[j]).length) / 2.0 for j in range(k))
        height = sum(u.length for u in ups) / (k + 1)
        small = min(length, height)
        wob = 0.04 * small  # how far the outline wanders

        def jit(p, j):
            along = (bottom[min(j + 1, k)] - bottom[max(j - 1, 0)])
            along = along.normalized() if along.length > 1e-9 else V((0.0, 0.0, 0.0))
            upd = ups[j].normalized() if ups[j].length > 1e-9 else V((0.0, 0.0, 0.0))
            return p + along * rng.uniform(-wob, wob) + upd * rng.uniform(-wob, wob) \
                + norms[j] * proud * rng.uniform(0.8, 1.2)

        lo, hi = [], []
        for j in range(k + 1):  # the face's lower and upper edges, drawn in from the joints
            up = ups[j]
            iz = min(inset, 0.3 * up.length)
            d = up.normalized() * iz if up.length > 1e-6 else V((0.0, 0.0, 0.0))
            b, tt = bottom[j] + d, top[j] - d
            if j in (0, k):
                o = 1 if j == 0 else k - 1
                eb, et = bottom[o] - bottom[j], top[o] - top[j]
                if eb.length > 1e-6:
                    b = b + eb.normalized() * min(inset, 0.3 * eb.length)
                if et.length > 1e-6:
                    tt = tt + et.normalized() * min(inset, 0.3 * et.length)
            lo.append(b)
            hi.append(tt)

        def cut(c, towards, amount):
            v = towards - c
            return c + v * min(0.45, amount / max(v.length, 1e-6))

        rise = abs(sum(ups, V((0.0, 0.0, 0.0))).normalized().z) if height > 1e-9 else 0.0  # 1 on a wall, 0 on a floor
        cuts = [rng.uniform(0.14, 0.3) * small * (1.0 + 0.35 * (1.0 - rise)) for _ in range(4)]  # flags rounder
        hl, dk = 1.0 + 0.1 * edge * rise, 1.0 - 0.14 * edge * rise  # the face's top lit, its bottom in shade
        # the face's outline, counter-clockwise seen from outside, each corner cut into two points:
        # bottom edge left to right, right end, top edge right to left, left end
        b0, b1 = jit(cut(lo[0], lo[1], cuts[0]), 0), jit(cut(lo[k], lo[k - 1], cuts[1]), k)
        r0, r1 = jit(cut(lo[k], hi[k], cuts[1]), k), jit(cut(hi[k], lo[k], cuts[2]), k)
        t1, t0 = jit(cut(hi[k], hi[k - 1], cuts[2]), k), jit(cut(hi[0], hi[1], cuts[3]), 0)
        l1, l0 = jit(cut(hi[0], lo[0], cuts[3]), 0), jit(cut(lo[0], hi[0], cuts[0]), 0)
        bot = [b0] + [jit(lo[j], j) for j in range(1, k)] + [b1]  # left to right
        tops = [t0] + [jit(hi[j], j) for j in range(1, k)] + [t1]
        ring = bot + [r0, r1] + list(reversed(tops)) + [l1, l0]
        shades = [dk] * len(bot) + [dk * 0.5 + 0.5, hl * 0.5 + 0.5] + [hl] * len(tops) + [hl * 0.5 + 0.5, dk * 0.5 + 0.5]
        out = [self.face(ring, role, tone, shades)]
        e_lo = edge * (1.0 - 0.15 * rise)  # the lower slopes dark, the upper ones catch light on a wall
        e_hi = edge + (min(1.12, 1.0 + 0.3 * (1.0 - edge)) - edge) * rise
        if self.lean:  # seen from above: no lower slope, the ends one face each (12 triangles instead of 18)
            for j in range(k):
                out.append(self.face([tops[j], tops[j + 1], top[j + 1], top[j]], role, tone, [hl, hl, e_hi, e_hi]))
            out.append(self.face([b1, bottom[k], top[k], t1], role, tone, [dk, e_lo, e_hi, hl]))
            out.append(self.face([bottom[0], b0, t0, top[0]], role, tone, [e_lo, dk, hl, e_hi]))
            return out
        for j in range(k):
            out.append(self.face([bottom[j], bottom[j + 1], bot[j + 1], bot[j]], role, tone, [e_lo, e_lo, dk, dk]))
            out.append(self.face([tops[j], tops[j + 1], top[j + 1], top[j]], role, tone, [hl, hl, e_hi, e_hi]))
        out.append(self.face([b1, bottom[k], r0], role, tone, [dk, e_lo, dk]))  # the right end and its corners
        out.append(self.face([r0, bottom[k], top[k], r1], role, tone, [dk, e_lo, e_hi, hl]))
        out.append(self.face([r1, top[k], t1], role, tone, [hl, e_hi, hl]))
        out.append(self.face([bottom[0], b0, l0], role, tone, [e_lo, dk, dk]))  # the left end
        out.append(self.face([bottom[0], l0, l1, top[0]], role, tone, [e_lo, dk, hl, e_hi]))
        out.append(self.face([top[0], l1, t0], role, tone, [e_hi, hl, hl]))
        return out

    def stone(self, a, b, c, d, role, tone=1.0, proud=0.025, inset=0.035, edge=0.6):
        """A dressed stone with four corners (counter-clockwise seen from outside, on the plane of the joints)."""
        return self.stones([a, b], [d, c], role, tone, proud, inset, edge)

    def box(self, lo, hi, role, tone=1.0, skip="", var=0.0):
        """Axis-aligned box; skip: letters of faces to leave out (b bottom, t top, w -x, e +x, s -y, n +y)."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        p = [V((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        sides = {"b": (0, 2, 3, 1), "t": (4, 5, 7, 6), "s": (0, 1, 5, 4), "n": (2, 6, 7, 3), "w": (0, 4, 6, 2), "e": (1, 3, 7, 5)}
        return [self.face([p[i] for i in q], role, tone * (1.0 + self.rng.uniform(-var, var))) for k, q in sides.items() if k not in skip]

    def hexa(self, base, top, role, tone=1.0, skip_bottom=True, var=0.03, chamfer=0.0, side_shade=None):
        """A block between two outlines of as many points (base and top, both counter-clockwise seen from above). chamfer: the top
        edges are worn off by this much. side_shade: (bottom, top) shade of the side faces' corners."""
        faces = []
        rng = self.rng
        t = lambda: tone * (1.0 + rng.uniform(-var, var))
        n = len(top)
        if chamfer > 0.0:
            mid = sum(top, V((0, 0, 0))) / n
            rim = [V((p.x, p.y, p.z - chamfer)) for p in top]
            cap = [p + (V((mid.x, mid.y, p.z)) - p).normalized() * chamfer * 1.3 for p in top]
        else:
            rim, cap = top, top
        sb, st = side_shade or (1.0, 1.0)
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.face([base[i], base[j], rim[j], rim[i]], role, t(), [sb, sb, st, st]))
            if chamfer > 0.0:
                faces.append(self.face([rim[i], rim[j], cap[j], cap[i]], role, t() * 1.08))
        faces.append(self.face(cap, role, t()))
        if not skip_bottom:
            faces.append(self.face(list(reversed(base)), role, t()))
        return faces

    def worn(self, outline, share=(0.08, 0.16)):
        """A closed outline with each corner cut off by its own share of its shorter side (two points for one)."""
        n = len(outline)
        side = min((outline[(i + 1) % n] - outline[i]).length for i in range(n))
        out = []
        for i, q in enumerate(outline):
            c = self.rng.uniform(*share) * side
            for o in (outline[i - 1], outline[(i + 1) % n]):
                v = o - q
                out.append(q + v * min(0.45, c / max(v.length, 1e-6)))
        return out

    def block(self, centre, size, role="stone", yaw=0.0, tone=None, chamfer=0.05, jitter=0.012, skip_bottom=True):
        """A cut stone standing on its bottom face: centre of the bottom, size (x, y, z), turned by yaw."""
        rng = self.rng
        sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2]
        rot = Matrix.Rotation(yaw, 3, "Z")
        j = lambda: rng.uniform(-jitter, jitter)
        outline = [(-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)]
        if self.stone_style == "round":  # its upright corners worn off too, each by its own amount
            outline = [(q.x, q.y) for q in self.worn([V((x, y, 0.0)) for x, y in outline])]
            chamfer *= 1.25
        base = [V(centre) + rot @ V((x + j(), y + j(), 0.0)) for x, y in outline]
        top = [V(centre) + rot @ V((x + j(), y + j(), sz + j())) for x, y in outline]
        tone = rng.uniform(0.88, 1.1) if tone is None else tone
        return self.hexa(base, top, self.vary(role), tone, skip_bottom, chamfer=min(chamfer, sx * 0.5, sy * 0.5, sz * 0.5), side_shade=(0.8, 1.0))

    # -- masonry ----------------------------------------------------------------------------------------
    def masonry(self, point, s0, s1, z0, top, role="stone", course=(0.27, 0.34), length=(0.42, 0.7), base=None,
                breaks=(), tone=(0.86, 1.12), keep=None, edge=0.6, proud=(0.018, 0.034), inset=0.035, marks=(),
                openings=(), backing=True, levels=False, accents=None, tint=None):
        """Dressed stones on a wall face, in courses from z0 up to top(s) (a number or a function of the place
        along the wall). point(s, z) -> the place on the face (the plane of the joints); the face is seen from the
        side where s runs to the right. base: (height, (min length, max length)) of a first course of big blocks.
        breaks: places where a joint must fall (the top steps there). keep(s, z) False leaves a stone out.
        marks: places where the face bends: it is flat between them and stones are folded there, so that the
        courses meet without cracks. openings: [Arch]: the courses stop at the stones of an arch's ring and are
        cut to its curve above it (the ring itself: Kit.arch). backing: a plain dark face behind the joints
        (nothing shows through a crack); levels: the backing follows the courses (a face that is not upright).
        accents: (role, how many) stones of another material; tint(s, z) -> factor on a stone's tone.
        Returns [(s0, s1, z0, z1)] of the stones laid."""
        rng = self.rng
        topf = top if callable(top) else (lambda s: top)
        cuts = sorted(b for b in breaks if s0 + 0.05 < b < s1 - 0.05)
        folds = sorted(set([s0, s1] + [m for m in marks if s0 + 1e-6 < m < s1 - 1e-6]))
        if len(folds) > 2:
            curved = point

            def point(s, z):
                i = min(len(folds) - 1, max(1, bisect.bisect_right(folds, s)))
                a, b = folds[i - 1], folds[i]
                return curved(a, z).lerp(curved(b, z), (s - a) / (b - a))

        def reach(z, h, t):  # a stone's top: its course's, or the wall's top when little would be left above it
            zt = min(z + h, t)
            return t if t - zt < 0.1 else zt

        laid, rows, cut_stones = [], [z0], []
        z = z0
        row = 0
        zmax = max(topf(s0 + (s1 - s0) * i / 40.0) for i in range(41))
        while z < zmax - 0.04:
            if base and row == 0:
                h, lens = base
            else:
                h, lens = rng.uniform(*course), length
            h = min(h, zmax - z)
            if zmax - (z + h) < 0.1:
                h = zmax - z
            holes = sorted((o for o in openings if z + h > o.foot + 1e-6 and z < o.spring + o.r + o.ring - 1e-6), key=lambda o: o.mid)
            runs, a = [], s0
            for o in holes:  # the course stops at the stones of an arch and goes on beyond them
                if o.mid - o.r - o.ring > a + 1e-6:
                    runs.append((a, o.mid - o.r - o.ring))
                a = max(a, o.mid + o.r + o.ring)
                cut_stones.append((o, z, h))
            if a < s1 - 1e-6:
                runs.append((a, s1))
            for ra, rb in runs:
                s = ra
                first = True
                while s < rb - 1e-6:
                    ln = rng.uniform(*lens) * (rng.uniform(0.45, 0.75) if first and row % 2 else 1.0)
                    e = min(rb, s + ln)
                    for c in cuts:
                        if s + 0.04 < c < e + 0.12:
                            e = c
                            break
                    if rb - e < 0.16:
                        e = rb
                    first = False
                    mid = (s + e) / 2.0
                    t = min(topf(s + 0.02), topf(e - 0.02), topf(mid))
                    zt = reach(z, h, t)
                    if t - z >= 0.1 and zt - z > 0.03 and (keep is None or keep(mid, (z + zt) / 2.0)):
                        laid.append((s, e, z, zt))
                    s = e
            z += h
            rows.append(z)
            row += 1
        special = set(rng.sample(range(len(laid)), min(len(laid), accents[1]))) if accents and laid else set()
        for i, (s, e, z, zt) in enumerate(laid):
            cols = [s] + [m for m in folds if s + 0.02 < m < e - 0.02] + [e]
            k = rng.uniform(*tone) * (tint((s + e) / 2.0, (z + zt) / 2.0) if tint else 1.0)
            self.stones([point(c, z) for c in cols], [point(c, zt) for c in cols], accents[0] if i in special else self.vary(role), k,
                        rng.uniform(*proud), inset, edge)
        for o, z, h in cut_stones:  # the stones cut to the arch's curve, one each side in every course above its springing
            ro, crown = o.r + o.ring, o.spring + o.r + o.ring
            t = topf(o.mid)
            if getattr(o, "flat", False):  # one stone over the lintel and one under the sill, filling the course
                for za, zt in ((max(z, crown), reach(z, h, t)), (z, min(z + h, o.foot))):
                    if t - z >= 0.1 and zt - za > 0.03:
                        k = rng.uniform(*tone) * (tint(o.mid, (za + zt) / 2.0) if tint else 1.0)
                        self.stones([point(o.mid - ro, za), point(o.mid + ro, za)], [point(o.mid - ro, zt), point(o.mid + ro, zt)],
                                    self.vary(role), k, rng.uniform(*proud), inset, edge)
                continue
            za, zt = max(z, o.spring), reach(z, h, t)
            if t - z < 0.1 or zt - za < 0.03:
                continue
            half = lambda zz: math.sqrt(max(0.0, ro * ro - (zz - o.spring) ** 2))
            # (distance from the arch's middle, z of the lower edge, z of the upper edge): from the next stone
            # in the course to where the two edges meet on the curve, or to the middle above the crown
            line = [(ro, za, zt), (half(za), za, zt)]
            line.append((half(zt), zt, zt) if zt < crown - 0.02 else (0.0, crown, zt))
            if line[0][0] - line[1][0] < 0.01:
                line.pop(0)
            if line[0][0] - line[-1][0] < 0.012:
                continue
            for side in (-1.0, 1.0):
                cols = []
                for (d0, b0, t0), (d1, b1, t1) in zip(line, line[1:]):
                    inner = sorted((abs(f - o.mid) for f in folds if d1 + 0.02 < (f - o.mid) * side < d0 - 0.02), reverse=True)
                    for d in [d0] + inner:
                        k = (d0 - d) / (d0 - d1)
                        cols.append((o.mid + side * d, b0 + (b1 - b0) * k, t0 + (t1 - t0) * k))
                cols.append((o.mid + side * line[-1][0], line[-1][1], line[-1][2]))
                if side > 0:
                    cols.reverse()
                k = rng.uniform(*tone) * (tint(o.mid + side * ro * 0.8, (za + zt) / 2.0) if tint else 1.0)
                self.stones([point(c, b) for c, b, _t in cols], [point(c, tt) for c, _b, tt in cols], self.vary(role), k, rng.uniform(*proud), inset, edge)
        if backing:
            cols = sorted(set(folds + cuts + [v for o in openings for v in (o.mid - o.r - o.ring, o.mid + o.r + o.ring) if s0 < v < s1]))
            for a, b in zip(cols, cols[1:]):
                t = min(topf(a + 0.02), topf(b - 0.02), topf((a + b) / 2.0))
                lowest = z0
                for o in openings:  # nothing behind an opening, only above its stones
                    if o.mid - o.r - o.ring - 1e-6 <= a and b <= o.mid + o.r + o.ring + 1e-6:
                        lowest = max(lowest, o.spring + o.r + o.ring)
                zs = [lowest] + [r for r in rows[1:] if lowest + 1e-6 < r < t - 1e-6] + [t] if levels else [lowest, t]
                for za, zb in zip(zs, zs[1:]):
                    if zb - za < 1e-4:
                        continue
                    q = [point(a, za), point(b, za), point(b, zb), point(a, zb)]
                    n = (q[1] - q[0]).cross(q[3] - q[0])
                    if n.length > 1e-9:
                        n = n.normalized() * 0.015
                        self.face([v - n for v in q], role, 0.5)
        return laid

    def arch(self, point, arch, role="stone", count=None, proud=0.045, depth=0.25, reveal=None, key=0.02, tone=(0.96, 1.14),
             inset=0.03, edge=0.6, fade=(1.0, 0.55)):
        """The stones round an arched opening of a masonry face (see Arch; point as for masonry): wedges round
        the arc and blocks up the jambs standing proud of the wall, the middle wedge a little more (`key`), and
        the reveal: the opening's inner sides `depth` into the wall (reveal: their material, the stones' by default;
        fade: their shade at the wall's face and at their far edge)."""
        rng = self.rng
        r, ro, mid, spring, foot = arch.r, arch.r + arch.ring, arch.mid, arch.spring, arch.foot
        count = count or (max(5, int(round(math.pi * (r + arch.ring / 2.0) / 0.27))) | 1)
        at = lambda rad, t: point(mid + math.cos(t) * rad, spring + math.sin(t) * rad)
        for k in range(count):
            t0, t1 = math.pi * k / count, math.pi * (k + 1) / count
            mid_one = k == count // 2 and count % 2 == 1
            rad = ro * (1.0 + (0.06 if mid_one else rng.uniform(0.0, 0.035)))
            self.stone(at(rad, t0), at(rad, t1), at(r, t1), at(r, t0), role, rng.uniform(*tone), proud + (key if mid_one else rng.uniform(-0.006, 0.006)), inset, edge)
        n = int(round((spring - foot) / 0.32)) if spring - foot > 0.12 else 0
        for k in range(n):
            za, zb = foot + (spring - foot) * k / n, foot + (spring - foot) * (k + 1) / n
            for side in (1.0, -1.0):
                a, b = (mid + r, mid + ro) if side > 0 else (mid - ro, mid - r)
                self.stone(point(a, za), point(b, za), point(b, zb), point(a, zb), role, rng.uniform(*tone), proud + rng.uniform(-0.006, 0.006), inset, edge)
        # the reveal, from the right jamb's foot round the arc to the left jamb's foot
        line = [(mid + r, foot)] + [(mid + math.cos(math.pi * k / count) * r, spring + math.sin(math.pi * k / count) * r) for k in range(count + 1)] + [(mid - r, foot)]
        if spring - foot <= 1e-6:
            line = line[1:-1]
        for (sa, za), (sb, zb) in zip(line, line[1:]):
            fa, fb = point(sa, za), point(sb, zb)
            sm, zm = (sa + sb) / 2.0, (za + zb) / 2.0
            n = (point(sm + 0.02, zm) - point(sm - 0.02, zm)).cross(point(sm, zm + 0.02) - point(sm, zm - 0.02))
            if n.length < 1e-12:
                continue
            back = n.normalized() * -depth
            self.face([fa, fb, fb + back, fa + back], reveal or role, 0.8 if reveal is None else 1.0, [fade[0], fade[0], fade[1], fade[1]])

    def lintel(self, point, sq, role="stone", proud=0.04, depth=0.25, reveal=None, tone=(0.96, 1.12), inset=0.03, edge=0.6,
               fade=(1.0, 0.55)):
        """The stone frame of a Square opening (point as for masonry): a lintel over it, jambs of blocks up its
        sides, a sill under it (when the opening has one), and the reveal `depth` into the wall."""
        rng = self.rng
        r, ro, mid, foot, top, ring = sq.r, sq.r + sq.ring, sq.mid, sq.foot, sq.top, sq.ring
        low = foot + ring if sq.sill else foot
        self.stone(point(mid - ro - 0.04, top), point(mid + ro + 0.04, top), point(mid + ro + 0.04, top + ring), point(mid - ro - 0.04, top + ring),
                   role, rng.uniform(*tone), proud + 0.01, inset, edge)
        if sq.sill:
            self.stone(point(mid - ro - 0.06, foot), point(mid + ro + 0.06, foot), point(mid + ro + 0.06, low), point(mid - ro - 0.06, low),
                       role, rng.uniform(*tone), proud + 0.025, inset, edge)
        n = max(1, int(round((top - low) / 0.3)))
        for k in range(n):
            za, zb = low + (top - low) * k / n, low + (top - low) * (k + 1) / n
            for a, b in ((mid + r, mid + ro), (mid - ro, mid - r)):
                self.stone(point(a, za), point(b, za), point(b, zb), point(a, zb), role, rng.uniform(*tone), proud + rng.uniform(-0.006, 0.006), inset, edge)
        line = [(mid + r, low), (mid + r, top), (mid - r, top), (mid - r, low)]
        if not sq.sill:
            line = line[:3] + [(mid - r, low)]
        else:
            line.append((mid + r, low))
        for (sa, za), (sb, zb) in zip(line, line[1:]):
            fa, fb = point(sa, za), point(sb, zb)
            sm, zm = (sa + sb) / 2.0, (za + zb) / 2.0
            n = (point(sm + 0.02, zm) - point(sm - 0.02, zm)).cross(point(sm, zm + 0.02) - point(sm, zm - 0.02))
            back = n.normalized() * -depth
            self.face([fa, fb, fb + back, fa + back], reveal or role, 0.8 if reveal is None else 1.0, [fade[0], fade[0], fade[1], fade[1]])

    def coping(self, outer, inner, s0, s1, top, role="stone", length=(0.38, 0.62), height=0.26, breaks=(),
               wobble=0.03, over=0.045, chamfer=0.05):
        """The top course of a wall as real blocks (they make its skyline): outer(s, z), inner(s, z) are the wall's
        right and left faces along its path, top(s) the height of the wall there; a block reaches `height` down
        from it, its top a little uneven."""
        rng = self.rng
        topf = top if callable(top) else (lambda s: top)
        cuts = sorted(b for b in breaks if s0 + 0.05 < b < s1 - 0.05)
        s = s0
        while s < s1 - 1e-6:
            e = min(s1, s + rng.uniform(*length))
            for c in cuts:
                if s + 0.04 < c < e + 0.14:
                    e = c
                    break
            if s1 - e < 0.2 and not any(e < c < s1 for c in cuts):
                e = s1
            t = topf((s + e) / 2.0)
            zb, zt = t - height, t + rng.uniform(-wobble, wobble)
            g = 0.008
            o0, o1, i1, i0 = outer(s + g, zb), outer(e - g, zb), inner(e - g, zb), inner(s + g, zb)
            mid = (o0 + o1 + i1 + i0) / 4.0
            base = [q + (q - mid).normalized() * over for q in (o0, o1, i1, i0)]
            ch = chamfer
            if self.stone_style == "round":  # rounded blocks: upright corners worn off, a softer top
                base, ch = self.worn(base), chamfer * 1.25
            topq = [V((q.x, q.y, zt + rng.uniform(-0.01, 0.01))) for q in base]
            self.hexa(base, topq, self.vary(role), rng.uniform(0.9, 1.12), chamfer=ch, side_shade=(0.78, 1.0))
            s = e

    # -- timber -----------------------------------------------------------------------------------------
    def beam(self, pts, width, height, role="timber", up=UP, chamfer=0.22, wobble=0.03, ends=(True, True),
             end_role="timber_end", tone=None, sides=None, back=True):
        """A beam along a polyline: a rectangle with worn (chamfered) edges, the chamfers painted lighter,
        boards of slightly different tone along it. width across (sideways), height along `up`.
        back=False leaves out its face against -up and the two chamfers beside it (a timber set into a wall)."""
        rng = self.rng
        pts = [V(p) for p in pts]
        n = len(pts)
        rings = []
        for i, p in enumerate(pts):
            fwd = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            side = fwd.cross(up)
            side = side.normalized() if side.length > 1e-6 else V((1, 0, 0))
            upv = side.cross(fwd).normalized()
            w = width * 0.5 * (1.0 + rng.uniform(-wobble, wobble))
            h = height * 0.5 * (1.0 + rng.uniform(-wobble, wobble))
            c = min(w, h) * chamfer
            shape = [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
            rings.append([p + side * x + upv * y for x, y in shape])
        base = rng.uniform(0.9, 1.08) if tone is None else tone
        faces = []
        for i in range(n - 1):
            seg = base * rng.uniform(0.93, 1.07)
            for k in range(8):
                if not back and k in (0, 1, 7):
                    continue
                a, b = rings[i][k], rings[i][(k + 1) % 8]
                c, d = rings[i + 1][(k + 1) % 8], rings[i + 1][k]
                faces.append(self.face([a, d, c, b], role, seg * (1.22 if k % 2 else rng.choice((1.0, 1.0, 0.92, 0.84)))))
        for on, ring, out in ((ends[0], rings[0], pts[0] - pts[1]), (ends[1], list(reversed(rings[-1])), pts[-1] - pts[-2])):
            if on:  # the end grain: a paler face with a darker heart
                faces.append(self.face(ring, end_role, rng.uniform(0.9, 1.05)))
                c = sum(ring, V((0, 0, 0))) / 8.0
                faces.append(self.face([c + (q - c) * 0.5 + out.normalized() * 0.004 for q in ring], end_role, 0.8))
        return faces

    def brace(self, post, beam, depth, thick=0.14, role="timber", sag=0.22, segs=4, up=None):
        """A curved knee brace from a point on a post to a point under a beam, bowed towards the corner."""
        post, beam = V(post), V(beam)
        corner = V((post.x, post.y, beam.z)) if up is None else up
        pts = []
        for i in range(segs + 1):
            t = i / segs
            p = post.lerp(beam, t)
            pts.append(p + (corner - p) * (sag * math.sin(math.pi * t)))
        axis = (beam - post).cross(corner - post)
        axis = axis.normalized() if axis.length > 1e-6 else V((1, 0, 0))
        return self.beam(pts, thick, depth, role, up=axis, ends=(False, False), wobble=0.02)

    # -- surfaces ---------------------------------------------------------------------------------------
    def patches(self, point, s0, s1, z0, z1, role="plaster", cell=0.6, jitter=0.16, tone=(0.9, 1.08), relief=0.012,
                bottom=None, top=None):
        """A plastered face as a few large uneven patches. point(s, z) -> the place on the face (seen from the
        side where s runs to the right). bottom(s), top(s): the lower and upper edges where they are not level
        (the plaster ends on stones there)."""
        rng = self.rng
        nx = max(1, int(round((s1 - s0) / cell)))
        nz = max(1, int(round((z1 - z0) / cell)))
        grid = []
        for iz in range(nz + 1):
            row = []
            for ix in range(nx + 1):
                s = s0 + (s1 - s0) * ix / nx + (rng.uniform(-jitter, jitter) * cell if 0 < ix < nx else 0.0)
                lo, hi = (bottom(s) if bottom else z0), (top(s) if top else z1)
                z = lo + (hi - lo) * iz / nz + (rng.uniform(-jitter, jitter) * cell * min(1.0, (hi - lo) / (z1 - z0)) if 0 < iz < nz else 0.0)
                row.append((s, z))
            grid.append(row)
        probe = point((s0 + s1) / 2.0, (z0 + z1) / 2.0)
        n = (point((s0 + s1) / 2.0 + 0.1, (z0 + z1) / 2.0) - probe).cross(point((s0 + s1) / 2.0, (z0 + z1) / 2.0 + 0.1) - probe).normalized()
        pos = [[point(s, z) + n * (rng.uniform(-relief, relief) if 0 < ix < nx and 0 < iz < nz else 0.0) for ix, (s, z) in enumerate(row)]
               for iz, row in enumerate(grid)]
        for iz in range(nz):
            for ix in range(nx):
                t = rng.uniform(*tone) * (0.93 if rng.random() < 0.18 else 1.0)
                a, b, c, d = pos[iz][ix], pos[iz][ix + 1], pos[iz + 1][ix + 1], pos[iz + 1][ix]
                if rng.random() < 0.5:
                    self.face([a, b, c], role, t)
                    self.face([a, c, d], role, t * rng.uniform(0.96, 1.04))
                else:
                    self.face([a, b, d], role, t)
                    self.face([b, c, d], role, t * rng.uniform(0.96, 1.04))

    def slates(self, origin, along, up_slope, length, depth, role="slate", rows=None, tile=(0.26, 0.4), lift=0.035,
               ragged=0.04, thick=0.035, under="timber", tone=(0.84, 1.14), sag=0.0, edge_roles=True, sag_at="eave",
               sides=True):
        """A roof slope of slate tiles. origin: the lower left corner of the slope (at the eave, seen from
        outside), along: unit vector along the eave, up_slope: unit vector up the slope; length along the
        eave, depth up the slope. Tiles lie in rows, each row's lower edge lifted over the row below, widths
        and lower edges uneven. sag: how far the middle of the slope hangs (m), most at the eave or, with
        sag_at="ridge", at the ridge (a roof whose ridge bows down). sides: close the slope's ends and top edge.
        The underside is one face."""
        rng = self.rng
        along, up_slope = V(along).normalized(), V(up_slope).normalized()
        n = along.cross(up_slope).normalized()
        rows = rows or max(2, int(round(depth / 0.3)))
        step = depth / rows

        def at(u, v, h=0.0):
            share = clamp01(v / depth) if sag_at == "ridge" else 0.4 + 0.6 * (1.0 - v / depth)
            dip = -sag * math.sin(math.pi * clamp01(u / length)) * share
            return V(origin) + along * u + up_slope * v + n * h + UP * dip

        for r in range(rows):
            v0, v1 = r * step, (r + 1) * step + step * (0.3 if self.stone_style == "round" else 0.12)
            u = -rng.uniform(0.0, tile[0] * 0.5) if r % 2 else 0.0
            while u < length - 1e-6:
                w = rng.uniform(*tile)
                a, b = max(0.0, u), min(length, u + w)
                if length - b < 0.1:
                    b = length
                if b - a > 0.05:
                    drop = rng.uniform(-ragged, ragged) if r > 0 else rng.uniform(-ragged, 0.0)
                    lo = v0 + drop
                    t = rng.uniform(*tone)
                    c = min(0.3 * (b - a), 0.3 * (v1 - lo), rng.uniform(0.022, 0.04)) if self.stone_style == "round" else 0.0
                    if c > 0.01:  # worn lower corners: the slate reads thick and rounded like the sheets'
                        hl = lift + (0.004 - lift) * c / (v1 - lo)
                        p = [at(a + c, lo, lift), at(b - c, lo, lift), at(b, lo + c, hl), at(b, v1, 0.004), at(a, v1, 0.004), at(a, lo + c, hl)]
                        self.face(p, role, t, [0.86, 0.86, 0.9, 1.0, 1.0, 0.9])
                        e = [at(a, lo + c, hl - thick), at(a + c, lo, lift - thick), at(b - c, lo, lift - thick), at(b, lo + c, hl - thick)]
                        self.face([e[0], e[1], e[2], e[3], p[2], p[1], p[0], p[5]], role, t * 0.62)  # the thick lower edge
                    else:
                        p = [at(a, lo, lift), at(b, lo, lift), at(b, v1, 0.004), at(a, v1, 0.004)]
                        self.face(p, role, t, [0.86, 0.86, 1.0, 1.0])
                        self.face([at(a, lo, lift - thick), at(b, lo, lift - thick), p[1], p[0]], role, t * 0.62)  # the tile's thick lower edge
                u += w
                if b >= length:
                    break
        # the sides (gable ends) and the underside
        if sides:
            self.face([at(0, 0, -thick), at(0, 0, lift), at(0, depth, lift), at(0, depth, -thick)], role, 0.7)
            self.face([at(length, 0, -thick), at(length, depth, -thick), at(length, depth, lift), at(length, 0, lift)], role, 0.7)
            self.face([at(0, depth, -thick), at(length, depth, -thick), at(length, depth, lift), at(0, depth, lift)], role, 0.7)
        k = max(1, int(round(length / 1.0)))  # the underside follows the sag
        for i in range(k):
            a, b = length * i / k, length * (i + 1) / k
            self.face([at(a, 0, -thick), at(a, depth, -thick), at(b, depth, -thick), at(b, 0, -thick)], under, 0.8)

    def steps(self, x0, x1, y_back, treads, rise, run, role="stone", widen=0.12):
        """Stone steps running down towards -y from y_back: `treads` slabs, the lowest the widest."""
        rng = self.rng
        for i in range(treads):
            top = rise * (treads - i)
            grow = widen * (i + 1)
            ya, yb = y_back - run * (i + 1), y_back - run * i
            xa, xb = x0 - grow, x1 + grow
            n = max(2, int(round((xb - xa) / 0.7)))
            cuts = [xa + (xb - xa) * k / n + (rng.uniform(-0.1, 0.1) if 0 < k < n else 0.0) for k in range(n + 1)]
            for k in range(n):
                self.block(((cuts[k] + cuts[k + 1]) / 2.0, (ya + yb) / 2.0 + 0.0, 0.0), (cuts[k + 1] - cuts[k] - 0.015, run + 0.06, top),
                           role, chamfer=0.035, jitter=0.008)

    # -- ironwork ---------------------------------------------------------------------------------------
    def strap(self, centre, axis, width, height, band=0.09, role="iron", pad=0.012):
        """An iron band around a beam: centre on the beam's axis, the beam is `width` across and `height` tall."""
        axis = V(axis).normalized()
        side = axis.cross(UP).normalized()
        c = V(centre)
        w, h = width / 2.0 + pad, height / 2.0 + pad
        ring = [(-w, -h), (w, -h), (w, h), (-w, h)]
        for i in range(4):
            (xa, ya), (xb, yb) = ring[i], ring[(i + 1) % 4]
            a = c + side * xa + UP * ya
            b = c + side * xb + UP * yb
            self.face([a - axis * band / 2, a + axis * band / 2, b + axis * band / 2, b - axis * band / 2], role, self.rng.uniform(0.9, 1.1))

    def chain(self, top, length, link=0.11, role="iron", hook=True, thick=0.035):
        """A chain hanging from `top`: links as flat diamonds turned by a quarter turn in turn, then a hook."""
        rng = self.rng
        p = V(top)
        n = max(1, int(round(length / (link * 0.78))))
        for i in range(n):
            a = V((1, 0, 0)) if i % 2 else V((0, 1, 0))
            c = p - UP * (link * 0.5)
            w = link * 0.36
            ring = [c + UP * link * 0.5, c + a * w, c - UP * link * 0.5, c - a * w]
            self.face(ring, role, rng.uniform(0.9, 1.15))
            b = a.cross(UP) * thick
            self.face([ring[0] + b, ring[1] + b, ring[2] + b, ring[3] + b], role, rng.uniform(0.8, 1.0))
            p = p - UP * (link * 0.78)
        if hook:
            pts = [p, p - UP * 0.12, p - UP * 0.2 + V((0.07, 0, 0)), p - UP * 0.12 + V((0.13, 0, 0)), p - UP * 0.04 + V((0.12, 0, 0))]
            self.beam(pts, thick * 1.3, thick * 1.3, role, up=V((0, 1, 0)), chamfer=0.3, wobble=0.0, end_role=role)
        return p

    def bar(self, a, b, width, height, role, up=UP, tone=None, caps=(True, True), taper=1.0, var=0.05):
        """A plain four-sided bar from a to b: `width` sideways, `height` along `up`, drawing in to `taper` at b
        (a rail, a blade, a tool's handle)."""
        rng = self.rng
        a, b = V(a), V(b)
        fwd = (b - a).normalized()
        side = fwd.cross(V(up))
        if side.length < 1e-6:
            side = fwd.cross(V((1.0, 0.0, 0.0)) if abs(fwd.x) < 0.9 else V((0.0, 1.0, 0.0)))
        side.normalize()
        upv = side.cross(fwd).normalized()
        w, h = width / 2.0, height / 2.0
        ring = lambda q, k: [q - side * w * k - upv * h * k, q + side * w * k - upv * h * k, q + side * w * k + upv * h * k, q - side * w * k + upv * h * k]
        r0, r1 = ring(a, 1.0), ring(b, taper)
        base = rng.uniform(0.93, 1.07) if tone is None else tone
        for i in range(4):
            j = (i + 1) % 4
            self.face([r0[i], r1[i], r1[j], r0[j]], role, base * (1.0 + rng.uniform(-var, var)) * (1.1 if i == 2 else 1.0))
        if caps[0]:
            self.face(r0, role, base)
        if caps[1]:
            self.face(list(reversed(r1)), role, base)

    def tube(self, pts, radius, role, sides=6, taper=1.0, caps=(True, True), tone=None, cap_role=None, var=0.06):
        """A round bar or log along a polyline."""
        rng = self.rng
        pts = [V(p) for p in pts]
        n = len(pts)
        rings = []
        for i, p in enumerate(pts):
            fwd = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            ref = UP if abs(fwd.z) < 0.9 else V((1, 0, 0))
            side = fwd.cross(ref).normalized()
            upv = side.cross(fwd).normalized()
            r = radius * (1.0 + (taper - 1.0) * i / max(1, n - 1))
            rings.append([p + side * math.cos(a) * r + upv * math.sin(a) * r for a in (math.tau * k / sides for k in range(sides))])
        base = rng.uniform(0.92, 1.08) if tone is None else tone
        for i in range(n - 1):
            for k in range(sides):
                a, b = rings[i][k], rings[i][(k + 1) % sides]
                c, d = rings[i + 1][(k + 1) % sides], rings[i + 1][k]
                self.face([a, d, c, b], role, base * rng.uniform(1 - var, 1 + var))
        if caps[0]:
            self.face(rings[0], cap_role or role, base)
        if caps[1]:
            self.face(list(reversed(rings[-1])), cap_role or role, base)

    # -- finishing --------------------------------------------------------------------------------------
    def fix_normals(self):
        """Faces are built looking outwards; nothing to recalculate (a recalculation would turn open parts
        such as roof sheets inside out)."""
        self.bm.normal_update()

    def triangles(self):
        """(tris (N, 3, 3), role index per triangle, normals (N, 3), colours (N, 3, 3) per corner) for the checker:
        the colours are the painted ones when paint() has run, the plain palette x tone x shade otherwise."""
        import numpy as np
        self.bm.normal_update()
        col = self.bm.loops.layers.float_color.get("Col")
        pal = {i: self.colour(r) for i, r in enumerate(self.roles)}
        tris, roles, normals, colours = [], [], [], []
        for f in self.bm.faces:
            vs = [tuple(v.co) for v in f.verts]
            if col is not None:
                cs = [tuple(l[col][:3]) for l in f.loops]
            else:
                base = pal[f[self.l_role]] * f[self.l_tone]
                cs = [tuple(base * l[self.l_shade]) for l in f.loops]
            for i in range(1, len(vs) - 1):
                tris.append([vs[0], vs[i], vs[i + 1]])
                colours.append([cs[0], cs[i], cs[i + 1]])
                roles.append(f[self.l_role])
                normals.append(tuple(f.normal))
        return (np.array(tris, dtype=np.float64), np.array(roles, dtype=np.int32), np.array(normals, dtype=np.float64),
                np.clip(np.array(colours, dtype=np.float64), 0.0, 1.0))

    def paint(self, ao=0.62, reach=1.6, rays=18, ground=True, dirt=0.1, sky=0.25):
        """Vertex colours from the palette, tones, shades and ambient occlusion.
        ao: how dark a fully hidden corner gets (0 = black); reach: how far a ray looks for a wall;
        ground: the ground the building stands on shades its foot; dirt: darkening of the lowest 30 cm;
        sky: part of the occlusion measured towards the sky only (so things under roofs get darker)."""
        bm = self.bm
        bm.normal_update()
        col = bm.loops.layers.float_color.get("Col") or bm.loops.layers.float_color.new("Col")
        tree = BVHTree.FromBMesh(bm, epsilon=0.0)
        rng = random.Random(7)
        dirs = []
        while len(dirs) < rays:  # cosine-weighted directions around +z
            u, v = rng.random(), rng.random()
            r, a = math.sqrt(u), math.tau * v
            dirs.append(V((r * math.cos(a), r * math.sin(a), math.sqrt(max(0.0, 1.0 - u)))))
        up_dirs = [d for d in dirs if d.z > 0.5]
        no_ao = {self.role_id(r) for r in NO_AO}
        pal = {i: self.colour(r) for i, r in enumerate(self.roles)}
        for f in bm.faces:
            n = f.normal
            if n.length < 1e-9:
                n = UP
            t1 = n.cross(UP if abs(n.z) < 0.9 else V((1, 0, 0))).normalized()
            t2 = n.cross(t1)
            mid = f.calc_center_median()
            base = pal[f[self.l_role]] * f[self.l_tone]
            plain = f[self.l_role] in no_ao
            for loop in f.loops:
                k = 1.0
                p = loop.vert.co.lerp(mid, 0.3) + n * 0.015
                if not plain and dirs:
                    hit = 0.0
                    for d in dirs:
                        w = t1 * d.x + t2 * d.y + n * d.z
                        if ground and w.z < -1e-6 and p.z / -w.z < reach:
                            hit += 1.0 - (p.z / -w.z) / reach
                            continue
                        loc, _n, _i, dist = tree.ray_cast(p, w, reach)
                        if loc is not None:
                            hit += 1.0 - dist / reach
                    occ = hit / len(dirs)
                    if sky > 0.0 and up_dirs:
                        blocked = sum(1.0 for d in up_dirs if tree.ray_cast(p, d, 6.0)[0] is not None) / len(up_dirs)
                        occ = occ * (1.0 - sky) + blocked * sky
                    k = 1.0 - (1.0 - ao) * clamp01(occ * 1.35)
                    k *= 1.0 - dirt * clamp01(1.0 - p.z / 0.3)
                c = base * (k * loop[self.l_shade])
                loop[col] = (clamp01(c.x), clamp01(c.y), clamp01(c.z), 1.0)

    def recolour(self, fn, skip=GLOW):
        """Every painted corner colour through fn((r, g, b), role) -> (r, g, b): the sheets' colours into the
        game's (gen_buildings). Roles in `skip` keep theirs."""
        col = self.bm.loops.layers.float_color["Col"]
        names = list(self.roles)
        keep = {i for i, r in enumerate(names) if r in skip}
        for f in self.bm.faces:
            if f[self.l_role] in keep:
                continue
            role = names[f[self.l_role]]
            for loop in f.loops:
                c = fn(tuple(loop[col])[:3], role)
                loop[col] = (c[0], c[1], c[2], 1.0)

    def finish(self, name, mats):
        """The mesh as an object: flat shaded, "Col" as the colour, faces of glowing roles on the second material."""
        bm = self.bm
        glow = {self.role_id(r) for r in GLOW if r in self.roles}
        for f in bm.faces:
            f.material_index = 1 if f[self.l_role] in glow else 0
            f.smooth = False
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        mesh.color_attributes.active_color = mesh.color_attributes["Col"]
        mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")
        mesh.materials.append(mats[0])
        if glow:
            mesh.materials.append(mats[1])
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj


def materials():
    """(painted material, "Glow"): vertex colours are sRGB values, so the preview un-gammas them."""
    out = []
    for name, emit in (("Painted", 0.0), ("Glow", 2.5)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.95
        attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Col"
        gamma = m.node_tree.nodes.new("ShaderNodeGamma")
        gamma.inputs["Gamma"].default_value = 2.2
        m.node_tree.links.new(attr.outputs["Color"], gamma.inputs["Color"])
        m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Base Color"])
        if emit:
            m.node_tree.links.new(gamma.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emit
        out.append(m)
    return tuple(out)
