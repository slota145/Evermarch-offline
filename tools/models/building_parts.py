"""The parts a building's plan is made of (D-394, D-395): walls, the timber frame, floors, roofs, the forge's hearth.

Every builder takes (kit, part, level). `part` is the plan's entry with its numbers worked out (see gen_buildings).
level 0 = massing: plain slabs and boxes, the shape that is fitted to the outlines of the reference;
level 1 = structure: stones, beams and openings in their places;
level 2 = everything: ironwork, carvings, the small things.

World: x = the building's right seen from its front, -y = the front, z = up, metres (see building_kit).
"""
import bisect
import math

from mathutils import Vector

from building_kit import UP, Arch

V = Vector


def v3(p, z=None):
    return V((p[0], p[1], p[2] if z is None else z))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class Path:
    """A wall's centreline seen from above: straight runs, the corners rounded by `radius`."""

    def __init__(self, points, radius=0.0):
        pts = [V((p[0], p[1])) for p in points]
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            a, b, c = pts[i - 1], pts[i], pts[i + 1]
            d1, d2 = (a - b).normalized(), (c - b).normalized()
            ang = d1.angle(d2)
            if radius <= 0.0 or ang > math.pi - 1e-3:
                out.append(b)
                continue
            t = min(radius / math.tan(ang / 2.0), (a - b).length * 0.95, (c - b).length * 0.95)
            r = t * math.tan(ang / 2.0)
            centre = b + (d1 + d2).normalized() * (r / math.sin(ang / 2.0))
            p1, p2 = b + d1 * t, b + d2 * t
            a1 = math.atan2(p1.y - centre.y, p1.x - centre.x)
            sweep = math.atan2(p2.y - centre.y, p2.x - centre.x) - a1
            sweep = (sweep + math.pi) % math.tau - math.pi
            n = max(2, int(abs(sweep) / math.radians(9)))
            out += [centre + V((math.cos(a1 + sweep * k / n), math.sin(a1 + sweep * k / n))) * r for k in range(n + 1)]
        out.append(pts[-1])
        self.pts = out
        self.at = [0.0]
        for i in range(1, len(out)):
            self.at.append(self.at[-1] + (out[i] - out[i - 1]).length)
        self.length = self.at[-1]

    def frame(self, s):
        """(place, direction, left) at s metres along the path."""
        s = max(0.0, min(self.length, s))
        i = 1
        while i < len(self.at) - 1 and self.at[i] < s:
            i += 1
        a, b = self.pts[i - 1], self.pts[i]
        seg = self.at[i] - self.at[i - 1]
        d = (b - a) / seg
        # the left turns smoothly through a rounded corner: blend the neighbouring runs' directions
        t = (s - self.at[i - 1]) / seg
        prev_d = (a - self.pts[i - 2]).normalized() if i >= 2 else d
        next_d = (self.pts[i + 1] - b).normalized() if i + 1 < len(self.pts) else d
        nd = ((prev_d + d) * (1.0 - t) + (d + next_d) * t).normalized()
        return a + (b - a) * t, nd, V((-nd.y, nd.x))

    def side(self, s, offset, z):
        """A place `offset` metres to the left of the path (negative: to the right) at height z."""
        p, _d, left = self.frame(s)
        q = p + left * offset
        return V((q.x, q.y, z))

    def marks(self, step=0.25):
        """Places along the path dense enough to follow its corners."""
        out = set(self.at)
        n = max(1, int(self.length / step))
        out.update(self.length * k / n for k in range(n + 1))
        return sorted(out)


def profile(spec, length):
    """A wall's top: a height, or [[s, z], ...] = from s metres along the path the top is z (a negative s counts
    back from the end). Returns (top(s), [places where it steps])."""
    if not isinstance(spec, (list, tuple)):
        return (lambda s: float(spec)), []
    steps = sorted((length + s if s < 0 else s, z) for s, z in spec)

    def top(s):
        z = steps[0][1]
        for at, h in steps:
            if at <= s + 1e-9:
                z = h
        return z

    return top, [at for at, _z in steps[1:]]


def wavy(base, seed, amount=0.11):
    a, b = (seed * 1.7) % 6.0, (seed * 2.9) % 6.0
    return lambda s: base + amount * math.sin(s * 2.1 + a) + amount * 0.6 * math.sin(s * 5.3 + b)


# -- walls -----------------------------------------------------------------------------------------------------
def wall(kit, p, level):
    """A stone wall along a path.
    path: [[x, y], ...] its centreline, round: radius of its corners, thick, z0: its foot (0),
    top: a height or [[s, z], ...] (see profile), cap: height of the top course laid as real blocks (0: none),
    plaster: {"left": z, "right": z}: above z that face is plastered where the wall is tall enough,
    band: stones left showing between the plaster and the top, ends: which ends are faced (both | start | end | none),
    foot: {"left": z, "right": z}: where a face starts when its lower part is hidden (behind a raised floor),
    stones: {"course": [lo, hi], "length": [lo, hi]} sizes of its stones, role: its material."""
    path = Path(p["path"], p.get("round", 0.0))
    length, thick, z0 = path.length, p["thick"], p.get("z0", 0.0)
    top, breaks = profile(p["top"], length)
    role = p.get("role", "stone")
    ends = p.get("ends", "both")
    if level == 0:
        marks = sorted(set(path.marks() + breaks))
        for a, b in zip(marks, marks[1:]):
            if b - a < 1e-6:
                continue
            z = top((a + b) / 2.0)
            r0, r1, l1, l0 = path.side(a, -thick / 2, z0), path.side(b, -thick / 2, z0), path.side(b, thick / 2, z0), path.side(a, thick / 2, z0)
            kit.hexa([r0, r1, l1, l0], [V((q.x, q.y, z)) for q in (r0, r1, l1, l0)], role, var=0.0)
        return
    cap = p.get("cap", 0.26)
    stones = p.get("stones", {})
    course, lens = tuple(stones.get("course", (0.27, 0.34))), tuple(stones.get("length", (0.42, 0.7)))
    body = lambda s: top(s) - cap
    plaster, foot = p.get("plaster", {}), p.get("foot", {})
    band = p.get("band", 0.28 if cap > 0.0 else 0.0)
    faces = {"right": (-1.0, lambda u: u), "left": (1.0, lambda u: length - u)}
    for name, (sign, to_s) in faces.items():
        point = lambda u, z, sign=sign, to_s=to_s: path.side(to_s(u), sign * thick / 2.0, z)
        skin = lambda u, z, sign=sign, to_s=to_s: path.side(to_s(u), sign * (thick / 2.0 + 0.008), z)  # plaster lies on the joints
        tf = lambda u, to_s=to_s: body(to_s(u))
        brk = sorted(to_s(b) if name == "right" else length - b for b in breaks)
        bends = sorted(to_s(a) if name == "right" else length - a for a in path.at[1:-1])
        zf = foot.get(name, z0)
        zp = plaster.get(name)
        if zp is None:
            kit.masonry(point, 0.0, length, zf, tf, role, course, lens, breaks=brk, marks=bends)
            continue
        wav = wavy(zp, kit.rng.uniform(0.0, 9.0))
        bounds = [0.0] + brk + [length]
        runs = []  # stretches between steps where the face is tall enough to plaster
        for a, b in zip(bounds, bounds[1:]):
            hi = tf((a + b) / 2.0) - band
            if b - a > 0.05 and hi - (zp + 0.15) > 0.3:
                runs.append((a, b, hi))

        def stone_top(u, runs=runs, tf=tf, wav=wav):
            for a, b, _hi in runs:
                if a - 1e-6 <= u <= b + 1e-6:
                    return min(tf(u), wav(u))
            return tf(u)

        kit.masonry(point, 0.0, length, zf, stone_top, role, course, lens, breaks=brk, marks=bends)
        for a, b, hi in runs:
            kit.patches(skin, a, b, zp - 0.3, hi, "plaster", cell=0.55, bottom=lambda u, wav=wav: wav(u) - 0.16)
            if band > 0.0:
                kit.masonry(point, a, b, hi, tf, role, (band, band + 0.01), lens, marks=bends)
    # ends and the risers where the top steps by more than the cap covers
    across_back = lambda s: (lambda u, z: path.side(s, thick / 2.0 - u, z))  # seen from before the path's start
    across_fore = lambda s: (lambda u, z: path.side(s, -thick / 2.0 + u, z))  # seen from beyond its end
    if ends in ("both", "start"):
        kit.masonry(across_back(0.0), 0.0, thick, z0, body(0.0), role, course, (thick, thick), backing=False)
    if ends in ("both", "end"):
        kit.masonry(across_fore(length), 0.0, thick, z0, body(length), role, course, (thick, thick), backing=False)
    for b in breaks:
        za, zb = body(b - 0.01), body(b + 0.01)
        if abs(za - zb) > 0.03:
            kit.masonry((across_fore if za > zb else across_back)(b), 0.0, thick, min(za, zb), max(za, zb), role, course, (thick, thick), backing=False)
    if cap > 0.0:
        cl = tuple(stones.get("cap", (0.4, 0.66)))
        kit.coping(lambda s, z: path.side(s, -thick / 2.0, z), lambda s, z: path.side(s, thick / 2.0, z), 0.0, length, top,
                   role, cl, cap, breaks=breaks, chamfer=min(0.07, cap * 0.22))
    else:
        kit.face([path.side(0.0, -thick / 2, body(0.0)), path.side(length, -thick / 2, body(length)),
                  path.side(length, thick / 2, body(length)), path.side(0.0, thick / 2, body(0.0))], role, 0.9)


def pillar(kit, p, level):
    """A pier of big stones. at: [x, y], size: [x, y], top, blocks: how many stones, z0."""
    x, y = p["at"]
    sx, sy = p["size"]
    z0, top = p.get("z0", 0.0), p["top"]
    if level == 0:
        kit.box((x - sx / 2, y - sy / 2, z0), (x + sx / 2, y + sy / 2, top), "stone")
        return
    n = p.get("blocks", 3)
    rng = kit.rng
    cuts = [z0 + (top - z0) * k / n + (rng.uniform(-0.05, 0.05) if 0 < k < n else 0.0) for k in range(n + 1)]
    for k in range(n):
        grow = 1.0 + 0.06 * (k == n - 1) - 0.03 * (k % 2)
        kit.block((x + rng.uniform(-0.015, 0.015), y + rng.uniform(-0.015, 0.015), cuts[k]), (sx * grow, sy * grow, cuts[k + 1] - cuts[k]),
                  "stone", rng.uniform(-0.04, 0.04), chamfer=0.08 if k == n - 1 else 0.05, jitter=0.022)


def platform(kit, p, level):
    """The raised floor. rect: [x0, y0, x1, y1], z: its height, edge: {"s": [from, to], ...} the stretches of
    its sides whose face shows, cell: size of the flagstones (rows of flags of uneven lengths, the rows a little
    wavy)."""
    x0, y0, x1, y1 = p["rect"]
    z = p["z"]
    if level == 0:
        kit.box((x0, y0, 0.0), (x1, y1, z), "floor", skip="b")
        return
    cell = p.get("cell", 0.5)
    a, b = kit.rng.uniform(0.0, 6.0), kit.rng.uniform(0.0, 6.0)
    wave = lambda t, k: 0.035 * math.sin(t * 1.7 + k) + 0.02 * math.sin(t * 4.3 + k * 2.0)
    edge = lambda t, lo, hi: min(1.0, (t - lo) / 0.3, (hi - t) / 0.3)  # the floor's outline stays straight
    at = lambda u, v: V((x0 + u + wave(v, a) * edge(u, 0.0, x1 - x0), y0 + v + wave(u, b) * edge(v, 0.0, y1 - y0), z))
    kit.masonry(at, 0.0, x1 - x0, 0.0, y1 - y0, "floor", (cell * 0.85, cell * 1.15), (cell * 0.85, cell * 1.35), tone=(0.86, 1.12),
                edge=0.5, proud=(0.008, 0.016), inset=0.05, levels=True)
    for side, (a, b) in p.get("edge", {}).items():  # {"s": [from, to]}: the stretch of a side whose face shows
        if side == "s":
            kit.masonry(lambda u, h: V((a + u, y0, h)), 0.0, b - a, 0.0, z, "stone", (0.2, 0.26))
        elif side == "n":
            kit.masonry(lambda u, h: V((b - u, y1, h)), 0.0, b - a, 0.0, z, "stone", (0.2, 0.26))
        elif side == "w":
            kit.masonry(lambda u, h: V((x0, b - u, h)), 0.0, b - a, 0.0, z, "stone", (0.2, 0.26))
        elif side == "e":
            kit.masonry(lambda u, h: V((x1, a + u, h)), 0.0, b - a, 0.0, z, "stone", (0.2, 0.26))


def steps(kit, p, level):
    """Stone steps down towards the front. x: [x0, x1] of the top tread, back: y they start from, treads, rise, run, widen."""
    x0, x1 = p["x"]
    if level == 0:
        for i in range(p["treads"]):
            g = p.get("widen", 0.12) * (i + 1)
            kit.box((x0 - g, p["back"] - p["run"] * (i + 1), 0.0), (x1 + g, p["back"] - p["run"] * i, p["rise"] * (p["treads"] - i)), "stone", skip="b")
        return
    kit.steps(x0, x1, p["back"], p["treads"], p["rise"], p["run"], "stone", p.get("widen", 0.12))


# -- timber ----------------------------------------------------------------------------------------------------
def post(kit, p, level):
    """A timber post, on a foundation stone when `found` is given. at: [x, y], size: its thickness, top: z of its
    top, z0: z of its foot when there is no stone, found: [width, height] of the stone, carve: an X cut in its top."""
    x, y = p["at"]
    size, top = p.get("size", 0.4), p["top"]
    fw, fh = p.get("found", (0.0, 0.0))
    z0 = p.get("z0", 0.0)
    h = size / 2.0
    if level == 0:
        kit.box((x - h, y - h, z0), (x + h, y + h, top), "timber", skip="b")
        if fh > 0.0:
            kit.box((x - fw / 2, y - fw / 2, 0.0), (x + fw / 2, y + fw / 2, fh), "stone", skip="b")
        return
    rng = kit.rng
    if fh > 0.0:
        a, b = fw / 2.0, fw / 2.0 * 0.9
        j = lambda: rng.uniform(-0.012, 0.012)
        base = [V((x + sx * a + j(), y + sy * a + j(), 0.0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        crown = [V((x + sx * b + j(), y + sy * b + j(), fh + j())) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        kit.hexa(base, crown, "stone", rng.uniform(0.95, 1.08), chamfer=0.08, side_shade=(0.78, 1.0))
        z0 = fh - 0.03
    lean = V((rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), 0.0)) if p.get("lean", True) else V((0, 0, 0))
    pts = [V((x, y, z0)), V((x, y, (z0 + top) / 2.0)) + lean, V((x, y, top))]
    kit.beam(pts, size, size, "timber", up=V((0, 1, 0)), ends=(z0 > 0.0 and fh <= 0.0, True), wobble=0.02)
    if level >= 2 and p.get("carve", False):
        c, w, zt = size * 0.33, 0.022, top + 0.004
        for sx in (1.0, -1.0):
            d, n = V((c, c * sx, 0.0)), V((-sx, 1.0, 0.0)).normalized() * w
            m = V((x, y, zt))
            kit.face([m - d - n, m + d - n, m + d + n, m - d + n], "timber", 0.55)


def beam(kit, p, level):
    """A timber beam between two places. a, b: [x, y, z] (z: its top), section: [width, height], over: how far it
    runs past a and past b, straps: [metres from a, ...] iron bands, chains: [[metres from a, length], ...]
    hanging from it, sag: how far its middle hangs, ends: False where an end is hidden."""
    a, b = v3(p["a"]), v3(p["b"])
    w, h = p.get("section", (0.34, 0.34))
    over = p.get("over", (0.0, 0.0))
    over = (over, over) if not isinstance(over, (list, tuple)) else over
    axis = (b - a).normalized()
    a2, b2 = a - axis * over[0], b + axis * over[1]
    drop = V((0.0, 0.0, h / 2.0))
    if level == 0:
        side = axis.cross(UP).normalized() * (w / 2.0)
        base = [a2 - side - drop * 2, b2 - side - drop * 2, b2 + side - drop * 2, a2 + side - drop * 2]
        if (base[1] - base[0]).cross(base[3] - base[0]).z < 0.0:
            base.reverse()
        kit.hexa(base, [q + drop * 2 for q in base], "timber", var=0.0, skip_bottom=False)
        return
    n = max(2, int((b2 - a2).length / 1.6) + 1)
    sag = p.get("sag", 0.0)
    pts = [a2.lerp(b2, k / n) - drop - UP * (sag * math.sin(math.pi * k / n)) for k in range(n + 1)]
    kit.beam(pts, w, h, "timber", ends=tuple(p.get("ends", (True, True))))
    if level >= 2:
        for s in p.get("straps", []):
            kit.strap(a + axis * s - drop, axis, w, h, band=0.1)
        for s, ln in p.get("chains", []):
            c = a + axis * s - drop * 2
            kit.strap(a + axis * s - drop, axis, w, h, band=0.1)
            kit.chain(c - UP * 0.01, ln)


def brace(kit, p, level):
    """A curved knee brace. post: [x, y, z] where it leaves the post, beam: [x, y, z] where it meets the beam."""
    if level == 0:
        return
    kit.brace(v3(p["post"]), v3(p["beam"]), p.get("depth", 0.2), p.get("thick", 0.13), sag=p.get("bow", 0.24), segs=5)


# -- roofs -----------------------------------------------------------------------------------------------------
def shed(kit, p, level):
    """A small slate roof on posts. rect: [x0, y0, x1, y1] its outline from above, eave / ridge: z of its low
    and high edges, high: the side that is high (n | s | e | w), posts: [[x, y], ...], post: their thickness,
    rest: [[x, y], ...] posts that stand on something (z0 given as third number)."""
    x0, y0, x1, y1 = p["rect"]
    eave, ridge, high = p["eave"], p["ridge"], p.get("high", "n")
    if high == "n":
        origin, along, run, length, rise_dir = V((x0, y0, eave)), V((1, 0, 0)), y1 - y0, x1 - x0, V((0, 1, 0))
    elif high == "s":
        origin, along, run, length, rise_dir = V((x1, y1, eave)), V((-1, 0, 0)), y1 - y0, x1 - x0, V((0, -1, 0))
    elif high == "e":
        origin, along, run, length, rise_dir = V((x0, y1, eave)), V((0, -1, 0)), x1 - x0, y1 - y0, V((1, 0, 0))
    else:
        origin, along, run, length, rise_dir = V((x1, y0, eave)), V((0, 1, 0)), x1 - x0, y1 - y0, V((-1, 0, 0))
    slope = rise_dir * run + UP * (ridge - eave)
    depth = slope.length
    slope.normalize()
    size = p.get("post", 0.13)

    def under(x, y):  # z of the roof's underside above a place
        d = (V((x, y, 0.0)) - V((origin.x, origin.y, 0.0))).dot(rise_dir)
        return eave + (ridge - eave) * max(0.0, min(1.0, d / run)) - 0.06

    for q in p.get("posts", []):
        z0 = q[2] if len(q) > 2 else 0.0
        if level == 0:
            kit.box((q[0] - size / 2, q[1] - size / 2, z0), (q[0] + size / 2, q[1] + size / 2, under(q[0], q[1])), "timber", skip="b")
        else:
            kit.beam([V((q[0], q[1], z0)), V((q[0], q[1], under(q[0], q[1])))], size, size, "timber", up=V((0, 1, 0)), wobble=0.02)
    if level == 0:
        n = along.cross(slope)
        a, b = origin, origin + along * length
        quad = [a, b, b + slope * depth, a + slope * depth]
        kit.face(quad, "slate")
        kit.face([q - n * 0.1 for q in reversed(quad)], "slate")
        for i in range(4):
            j = (i + 1) % 4
            kit.face([quad[i] - n * 0.1, quad[j] - n * 0.1, quad[j], quad[i]], "slate")
        return
    kit.slates(origin - along * 0.06, along, slope, length + 0.12, depth, "slate", tile=tuple(p.get("tile", (0.2, 0.3))),
               rows=p.get("rows"), sag=p.get("sag", 0.03))
    # the ridge beam along the high edge and a plate under the eave, rafters at both ends
    top_a, top_b = origin + slope * depth, origin + along * length + slope * depth
    bow = p.get("bow", 0.06)
    pts = [top_a.lerp(top_b, k / 4.0) - along * 0.12 * (1 - k / 2.0) + UP * (0.03 - bow * math.sin(math.pi * k / 4.0)) for k in range(5)]
    kit.beam(pts, 0.13, 0.15, "timber")
    low_a, low_b = origin + slope * 0.1 - UP * 0.1, origin + along * length + slope * 0.1 - UP * 0.1
    kit.beam([low_a, low_b], 0.09, 0.1, "timber")
    for q in (origin, origin + along * length):
        kit.beam([q + slope * 0.05 - UP * 0.07, q + slope * (depth - 0.05) - UP * 0.07], 0.07, 0.1, "timber", up=along)
    if level >= 2:
        for q in p.get("braces", []):  # [x, y, towards x, towards y]: a small brace from a post under the roof
            z = under(q[0], q[1])
            d = V((q[2] - q[0], q[3] - q[1], 0.0)).normalized()
            kit.brace(V((q[0], q[1], z - 0.42)) + d * size * 0.4, V((q[0], q[1], under(q[0] + d.x * 0.4, q[1] + d.y * 0.4) - 0.02)) + d * 0.4, 0.09, 0.07,
                      sag=0.15, segs=3)


# -- the forge's hearth ----------------------------------------------------------------------------------------
def _outline(cx, wall, a, b, n):
    """The hood seen from above at one height: half a rounded box against the wall (the larger n, the squarer).
    f(angle 0..pi) -> (x, y): from its east side round the front to its west side."""
    e = 2.0 / n

    def f(t):
        c, s = math.cos(t), math.sin(t)
        return cx + a * math.copysign(abs(c) ** e, c), wall - b * abs(s) ** e

    return f


def hearth(kit, p, level):
    """The forge's hearth with its chimney, built against the inside of the back wall and seen from the front.
    x: its middle, wall: y of the wall's inner face, outer: y of the wall's outer face, floor: z of the floor,
    table: [half width, depth, height] of the stone table the fire lies on (depth from the wall, height above
    the floor), body: [half width, depth, top z] of the hood over it (upright up to top z, then it draws in to
    the shaft), arch: [width, top z] of the fire opening, ring: width of the stones round it, niche: [width,
    height] of the ember arch under the table, shaft: [half width at its foot, half width at its top, foot z,
    top z, back y, front y], cap: [half width, height], buttress: [half width, depth, top z] of the stonework
    behind the wall, plinth: [half width, depth, height] of its foot, round: how square the hood is seen from
    above (2 = round, 6 = a box with soft corners), sweep: how sharply the hood draws in above its body."""
    cx, wall_y, outer, floor = p["x"], p["wall"], p["outer"], p["floor"]
    ta, td, th = p["table"]
    ba, bd, btop = p["body"]
    aw, atop = p["arch"]
    sa0, sa1, sz0, sz1, sback, sfront = p["shaft"]
    ca, ch = p["cap"]
    ua, ud, utop = p["buttress"]
    pa, pd, ph = p["plinth"]
    tz = floor + th  # the table's top
    smid, sdep = (sback + sfront) / 2.0, (sback - sfront) / 2.0
    if level == 0:
        kit.box((cx - ta, wall_y - td, floor), (cx + ta, wall_y, tz), "stone", skip="b")
        kit.box((cx - ba, wall_y - bd, tz), (cx + ba, wall_y, btop), "stone", skip="b")
        lo = [V((cx - ba, wall_y - bd, btop)), V((cx + ba, wall_y - bd, btop)), V((cx + ba, wall_y, btop)), V((cx - ba, wall_y, btop))]
        hi = [V((cx - sa0, sfront, sz0)), V((cx + sa0, sfront, sz0)), V((cx + sa0, sback, sz0)), V((cx - sa0, sback, sz0))]
        kit.hexa(lo, hi, "stone", var=0.0)
        top = [V((cx - sa1, smid - sa1, sz1)), V((cx + sa1, smid - sa1, sz1)), V((cx + sa1, smid + sa1, sz1)), V((cx - sa1, smid + sa1, sz1))]
        kit.hexa(hi, top, "stone", var=0.0)
        kit.box((cx - ca, smid - ca, sz1), (cx + ca, smid + ca, sz1 + ch), "stone")
        kit.box((cx - ua, outer, 0.0), (cx + ua, outer + ud, utop), "stone", skip="b")
        kit.box((cx - pa, outer, 0.0), (cx + pa, outer + pd, ph), "stone", skip="b")
        lo = [V((cx - ua, outer, utop)), V((cx + ua, outer, utop)), V((cx + ua, outer + ud, utop)), V((cx - ua, outer + ud, utop))]
        hi = [V((cx - sa0, sback, sz0 + 0.45)), V((cx + sa0, sback, sz0 + 0.45)), V((cx + sa0, outer + ud, sz0 + 0.3)), V((cx - sa0, outer + ud, sz0 + 0.3))]
        kit.hexa(lo, hi, "stone", var=0.0)
        return
    rng = kit.rng
    r = aw / 2.0
    squareness, sweep, ring = p.get("round", 6.0), p.get("sweep", 2.2), p.get("ring", 0.25)

    # -- the table: a block of masonry with the ember niche in its front, big slabs along its edge
    nw, nh = p["niche"]
    slab = 0.2
    yf = wall_y - td
    niche = Arch(ta, nw, floor, floor + nh, 0.12)
    front = lambda u, z: V((cx - ta + u, yf, z))
    kit.masonry(front, 0.0, 2 * ta, floor, tz - slab, "stone", (0.24, 0.3), (0.34, 0.56), openings=[niche])
    kit.arch(front, niche, "stone", count=5, proud=0.03, depth=0.42, reveal="hearth_lit", key=0.0, inset=0.02, fade=(0.6, 1.0))
    kit.masonry(lambda u, z: V((cx - ta, wall_y - u, z)), 0.0, td, floor, tz - slab, "stone", (0.24, 0.3), (0.34, 0.56))
    kit.masonry(lambda u, z: V((cx + ta, yf + u, z)), 0.0, td, floor, tz - slab, "stone", (0.24, 0.3), (0.34, 0.56))
    n = 5
    cuts = [cx - ta - 0.03 + (2 * ta + 0.06) * k / n + (rng.uniform(-0.06, 0.06) if 0 < k < n else 0.0) for k in range(n + 1)]
    lip = td - bd  # the part of the table in front of the hood: a rim of slabs round the bed of coals
    rim = min(0.28, lip * 0.6)
    for k in range(n):
        kit.block(((cuts[k] + cuts[k + 1]) / 2.0, yf + rim / 2.0 - 0.03, tz - slab), (cuts[k + 1] - cuts[k] - 0.012, rim + 0.06, slab), "stone", chamfer=0.045)
    edge = max(0.16, ta - r - 0.12)
    for sx in (-1.0, 1.0):  # the table's edge along the bed and the hood's sides
        y0, y1 = yf + rim + 0.03, wall_y
        cut = y0 + (y1 - y0) * rng.uniform(0.4, 0.55)
        for a, b in ((y0, cut), (cut, y1)):
            kit.block((cx + sx * (ta + 0.03 - edge / 2.0), (a + b) / 2.0, tz - slab), (edge, b - a - 0.012, slab), "stone", chamfer=0.04)
    depth_n = 0.42  # the niche's back and the embers on its floor
    arc = [(cx - nw / 2.0, floor)] + [(cx - math.cos(math.pi * k / 6) * nw / 2.0, niche.spring + math.sin(math.pi * k / 6) * nw / 2.0) for k in range(7)] + [(cx + nw / 2.0, floor)]
    glow = [max(0.1, 0.85 - 1.1 * (z - floor) / nh) for _x, z in arc]  # the embers light its foot, soot above
    kit.face([V((x, yf + depth_n, z)) for x, z in arc], "hearth_lit", 1.0, glow)
    kit.face([V((cx - nw / 2.0, yf - 0.03, floor + 0.016)), V((cx + nw / 2.0, yf - 0.03, floor + 0.016)), V((cx + nw / 2.0, yf + depth_n, floor + 0.016)),
              V((cx - nw / 2.0, yf + depth_n, floor + 0.016))], "hearth_lit", 1.0, [0.3, 0.3, 1.0, 1.0])
    for _k in range(6):  # glowing lumps on its floor
        c = V((cx + rng.uniform(-nw * 0.36, nw * 0.36), yf + rng.uniform(0.06, depth_n - 0.08), floor + 0.016))
        g = rng.uniform(0.045, 0.075)
        base = [c + V((g * math.cos(t), g * math.sin(t), 0.0)) for t in (rng.uniform(0, 1.0) + math.tau * i / 4 for i in range(4))]
        tip = c + V((0.0, 0.0, g * rng.uniform(0.8, 1.2)))
        for i in range(4):
            kit.face([base[i], base[(i + 1) % 4], tip], "ember" if i % 2 == 0 else "coal", rng.uniform(0.85, 1.15))

    # -- the hood: a body with soft corners that draws in to the shaft, the fire's arch in its front
    crown = atop + ring  # the front stays upright as far as the arch's stones reach

    def shape(z):
        t = smooth((z - btop) / (sz0 - btop))
        tf = smooth((z - crown) / (sz0 - crown))
        back = wall_y + (sback - wall_y) * t  # the shaft stands a little off the wall
        front = (wall_y - bd) + (sfront - (wall_y - bd)) * tf
        return _outline(cx, back, ba + (sa0 - ba) * t, back - front, squareness + 24.0 * t * t)

    steps = 72  # the way round the hood measured along its foot, from the west side round the front to the east
    foot = shape(tz)
    turn = [math.pi * (1.0 - i / steps) for i in range(steps + 1)]
    ring_pts = [V(foot(a)) for a in turn]
    run = [0.0]
    for i in range(steps):
        run.append(run[-1] + (ring_pts[i + 1] - ring_pts[i]).length)
    girth = run[-1]

    def angle(s):
        i = min(steps, max(1, bisect.bisect_right(run, s)))
        k = (s - run[i - 1]) / max(1e-9, run[i] - run[i - 1])
        return turn[i - 1] + (turn[i] - turn[i - 1]) * max(0.0, min(1.0, k))

    def hood(s, z):
        x, y = shape(z)(angle(s))
        return V((x, y, z))

    bends, last = [], ring_pts[1] - ring_pts[0]
    for i in range(1, steps):  # folds where the outline has turned by a few degrees
        d = ring_pts[i + 1] - ring_pts[i]
        if d.length > 1e-9 and last.angle(d) > math.radians(13.0):
            bends.append(run[i])
            last = d
    arch = Arch(girth / 2.0, aw, tz, atop, ring)
    soot = lambda s, z: 1.0 - 0.3 * max(0.0, 1.0 - abs(s - girth / 2.0) / (r + 0.45)) * max(0.0, 1.0 - max(0.0, z - arch.spring) / 1.1)
    kit.masonry(hood, 0.0, girth, tz, sz0, "stone", (0.26, 0.32), (0.36, 0.56), marks=bends, openings=[arch], levels=True, tint=soot)
    kit.arch(hood, arch, "stone", proud=0.05, depth=0.22, key=0.025, tone=(1.0, 1.16), reveal="hearth_lit", fade=(0.62, 0.95))
    zs = [btop + (sz0 - btop) * k / 6.0 for k in range(7)]  # its back, seen from behind over the wall
    west, east = [hood(0.0, z) for z in zs], [hood(girth, z) for z in zs]
    kit.face(east + west[::-1], "stone", 0.7)

    # -- the fire's chamber behind the arch: glowing walls, brightest low at the back
    cw, y0, y1, zc = r + 0.1, wall_y - bd + 0.2, wall_y - 0.12, atop + 0.1
    lit, bed = "hearth_lit", tz - 0.07
    half_bed = ta + 0.03 - edge
    kit.face([V((cx - half_bed, yf + rim, bed)), V((cx + half_bed, yf + rim, bed)), V((cx + half_bed, y1, bed)), V((cx - half_bed, y1, bed))],
             "stone_dark", 0.8, [1.0, 1.0, 0.55, 0.55])  # the bed: sooty stone, black under the hood
    zm = bed + (zc - bed) * 0.45  # two bands: the glow is gone half way up, soot above
    for za, zb, ga, gb in ((bed, zm, 1.0, 0.34), (zm, zc, 0.34, 0.1)):
        kit.face([V((cx - cw, y1, za)), V((cx + cw, y1, za)), V((cx + cw, y1, zb)), V((cx - cw, y1, zb))], lit, 1.0, [ga, ga, gb, gb])
        kit.face([V((cx - cw, y0, za)), V((cx - cw, y1, za)), V((cx - cw, y1, zb)), V((cx - cw, y0, zb))], lit, 1.0, [ga * 0.6, ga * 0.9, gb * 0.9, gb * 0.6])
        kit.face([V((cx + cw, y1, za)), V((cx + cw, y0, za)), V((cx + cw, y0, zb)), V((cx + cw, y1, zb))], lit, 1.0, [ga * 0.9, ga * 0.6, gb * 0.6, gb * 0.9])
    kit.face([V((cx - cw, y0, zc)), V((cx - cw, y1, zc)), V((cx + cw, y1, zc)), V((cx + cw, y0, zc))], lit, 1.0, [0.08, 0.1, 0.1, 0.08])

    # -- the shaft: four faces of masonry drawing in a little, a brick or two for an accent
    def shaft_face(side):
        def f(u, z):
            t = (z - sz0) / (sz1 - sz0)
            a = sa0 + (sa1 - sa0) * t
            d = sdep + (sa1 - sdep) * t
            if side == "s":
                return V((cx - a + u * a / sa0, smid - d, z))
            if side == "n":
                return V((cx + a - u * a / sa0, smid + d, z))
            if side == "w":
                return V((cx - a, smid + d - u * d / sdep, z))
            return V((cx + a, smid - d + u * d / sdep, z))
        return f

    for side, span in (("s", 2 * sa0), ("n", 2 * sa0), ("w", 2 * sdep), ("e", 2 * sdep)):
        kit.masonry(shaft_face(side), 0.0, span, sz0, sz1, "stone", (0.27, 0.33), (0.3, 0.46),
                    accents=("brick", 2) if side == "s" and level >= 2 else None)
    # the cap: a course stepping out, then four big stones round a dark flue
    flue = sa1 * 0.62
    neck_h = 0.16
    lip = (sa1 + ca) / 2.0
    kit.hexa([V((cx - sa1, smid - sa1, sz1 - 0.01)), V((cx + sa1, smid - sa1, sz1 - 0.01)), V((cx + sa1, smid + sa1, sz1 - 0.01)), V((cx - sa1, smid + sa1, sz1 - 0.01))],
             [V((cx - lip, smid - lip, sz1 + neck_h)), V((cx + lip, smid - lip, sz1 + neck_h)), V((cx + lip, smid + lip, sz1 + neck_h)), V((cx - lip, smid + lip, sz1 + neck_h))],
             "stone", 0.92, side_shade=(0.8, 1.0))
    zc0 = sz1 + neck_h - 0.02
    for sx, sy, lx, ly in ((0, -1, 2 * ca, ca - flue), (0, 1, 2 * ca, ca - flue), (-1, 0, ca - flue, 2 * flue), (1, 0, ca - flue, 2 * flue)):
        kit.block((cx + sx * (ca + flue) / 2.0, smid + sy * (ca + flue) / 2.0, zc0), (lx, ly, ch - neck_h + 0.02), "stone", chamfer=0.05, skip_bottom=False)
    zf = sz1 + ch * 0.55
    kit.face([V((cx - flue, smid - flue, zf)), V((cx + flue, smid - flue, zf)), V((cx + flue, smid + flue, zf)), V((cx - flue, smid + flue, zf))], "dark", 1.0)

    # -- behind the wall: the buttress with its foot and shoulders drawing in to the shaft
    yb = outer + ud
    neck = sz0 + 0.5  # where the shoulders have drawn in to the shaft's width
    half = lambda z: ua if z <= utop else ua + (sa0 + 0.02 - ua) * smooth((z - utop) / (neck - utop)) ** 0.8
    kit.masonry(lambda u, z: V((cx + half(z) * (1.0 - u / ua), yb, z)), 0.0, 2 * ua, ph, neck, "stone", (0.27, 0.33), (0.4, 0.62), levels=True)
    for sx in (-1.0, 1.0):  # its narrow sides, plain
        zs = [ph, utop] + [utop + (neck - utop) * k / 3.0 for k in (1, 2, 3)]
        for za, zb in zip(zs, zs[1:]):
            q = [V((cx + sx * half(za), outer, za)), V((cx + sx * half(za), yb, za)), V((cx + sx * half(zb), yb, zb)), V((cx + sx * half(zb), outer, zb))]
            kit.face(q if sx > 0 else list(reversed(q)), "stone", 0.86)
    n = 5
    cuts = [cx - pa + 2 * pa * k / n + (rng.uniform(-0.07, 0.07) if 0 < k < n else 0.0) for k in range(n + 1)]
    for k in range(n):
        kit.block(((cuts[k] + cuts[k + 1]) / 2.0, outer + pd / 2.0, 0.0), (cuts[k + 1] - cuts[k] - 0.012, pd, ph), "stone", chamfer=0.05)
    hn = half(neck)  # its top slopes forward into the shaft
    kit.face([V((cx + hn, yb, neck)), V((cx - hn, yb, neck)), V((cx - sa0, sback, neck + 0.35)), V((cx + sa0, sback, neck + 0.35))], "stone", 1.05)
    for sx in (-1.0, 1.0):
        tri = [V((cx + sx * hn, yb, neck)), V((cx + sx * sa0, sback, neck + 0.35)), V((cx + sx * sa0, sback, neck))]
        kit.face(tri if sx > 0 else list(reversed(tri)), "stone", 0.95)
    if level >= 2:
        fire(kit, {"at": [cx, wall_y - bd + 0.24, bed], "size": r * 0.8, "spread": [1.0, 0.6], "coals": 12, "logs": 4}, level)
        for _k in range(4):  # charred billets in the niche's mouth, their ends still glowing
            a = V((cx + rng.uniform(-nw * 0.4, nw * 0.4), yf + rng.uniform(-0.12, 0.1), floor + 0.05))
            d = V((rng.uniform(-1, 1), rng.uniform(-0.7, 0.7), 0.0)).normalized() * rng.uniform(0.11, 0.17)
            kit.tube([a - d, a + d], 0.036, "coal", sides=5, tone=rng.uniform(1.5, 2.2), cap_role="ember")


def fire(kit, p, level):
    """Coals with flames. at: [x, y, z], size: radius of the bed of coals, spread: [x, y] how far it lies each
    way (1 = size), coals, flames, logs: how many (the logs lie towards the front)."""
    if level < 2:
        return
    x, y, z = p["at"]
    size = p.get("size", 0.4)
    wx, wy = p.get("spread", (1.0, 0.7))
    rng = kit.rng
    for _k in range(p.get("coals", 11)):
        a, rad = rng.uniform(0.0, math.tau), size * math.sqrt(rng.random())
        c = V((x + math.cos(a) * rad * wx, y + math.sin(a) * rad * wy, z))
        s = rng.uniform(0.09, 0.15) * (size / 0.4) ** 0.5
        lit = rng.random() < 0.6
        base = [c + V((s * math.cos(t), s * math.sin(t), 0.0)) for t in (rng.uniform(0, 0.6) + math.tau * i / 4 for i in range(4))]
        tip = c + V((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), s * rng.uniform(0.8, 1.3)))
        for i in range(4):
            kit.face([base[i], base[(i + 1) % 4], tip], "ember" if lit and i % 2 == 0 else "coal", rng.uniform(0.8, 1.2))
    for k in range(p.get("logs", 0)):  # split logs laid across the coals, charred, their ends glowing
        a = rng.uniform(-0.5, 0.5) + (math.pi / 2.0 if k % 2 else 0.0)
        c = V((x + rng.uniform(-0.3, 0.3) * size * wx, y - rng.uniform(0.25, 0.75) * size * wy, z + 0.05 + 0.035 * (k % 2)))
        d = V((math.cos(a), math.sin(a) * 0.6, rng.uniform(-0.08, 0.12))).normalized() * size * rng.uniform(0.45, 0.62)
        kit.tube([c - d, c + d], 0.05 * (size / 0.4) ** 0.5, "coal", sides=5, tone=rng.uniform(1.6, 2.4), cap_role="ember")
    count = p.get("flames", 5)
    for k in range(count):  # every flame: two leaves crossed, a paler heart in each
        a = math.tau * k / count + rng.uniform(-0.3, 0.3)
        c = V((x + math.cos(a) * size * 0.4 * wx, y + math.sin(a) * size * 0.3 * wy, z + 0.05))
        h = size * rng.uniform(1.0, 1.7) * (1.3 if k == 0 else 1.0)
        w = size * rng.uniform(0.3, 0.42)
        yaw = rng.uniform(0.0, math.pi)
        lean = V((rng.uniform(-0.06, 0.06), rng.uniform(-0.04, 0.04), 0.0))
        for turn in (0.0, math.pi / 2.0):
            side = V((math.cos(yaw + turn), math.sin(yaw + turn), 0.0)) * w
            mid, tip = c + UP * h * 0.42 + lean, c + UP * h + lean * 2.5
            kit.face([c - side, c + side, mid + side * 0.8, tip, mid - side * 0.8], "fire", rng.uniform(0.9, 1.1))
            kit.face([c - side * 0.45 + UP * 0.02, c + side * 0.45 + UP * 0.02, mid + side * 0.3, c + UP * h * 0.62 + lean, mid - side * 0.3], "fire_core", 1.0)


PARTS = {"wall": wall, "pillar": pillar, "platform": platform, "steps": steps, "post": post, "beam": beam, "brace": brace,
         "shed": shed, "hearth": hearth, "fire": fire}
