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
                edge=0.42, proud=(0.01, 0.02), inset=0.06, levels=True)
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
    rest: [[x, y], ...] posts that stand on something (z0 given as third number), role: slate | tile."""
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
        kit.face(quad, p.get("role", "slate"))
        kit.face([q - n * 0.1 for q in reversed(quad)], "slate")
        for i in range(4):
            j = (i + 1) % 4
            kit.face([quad[i] - n * 0.1, quad[j] - n * 0.1, quad[j], quad[i]], "slate")
        return
    kit.slates(origin - along * 0.06, along, slope, length + 0.12, depth, p.get("role", "slate"), tile=tuple(p.get("tile", (0.2, 0.3))),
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
    above (2 = round, 6 = a box with soft corners)."""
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
    squareness, ring = p.get("round", 6.0), p.get("ring", 0.25)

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


# -- the market hall: stepped base, gable roof, half-timbered gables, a lantern on the ridge ---------------------
def plinth(kit, p, level):
    """A base of stone steps all round: rings: [[half x, half y, top z, run], ...] from the outermost in; every ring
    is a row of blocks `run` deep whose tops are the tread; inside the last ring a floor of flags at its top.
    cell: size of the flags, block: [min, max] length of the blocks."""
    rings = p["rings"]
    lo, hi = p.get("block", (0.5, 0.8))
    rng = kit.rng
    for hx, hy, top, run in rings:
        if level == 0:
            kit.box((-hx, -hy, 0.0), (hx, hy, top), "stone", skip="b")
            continue
        sides = [  # (start, end, inward): the long sides run the full length, the short ones fit between them
            (V((-hx, -hy, 0)), V((hx, -hy, 0)), V((0, 1, 0))),
            (V((hx, hy, 0)), V((-hx, hy, 0)), V((0, -1, 0))),
            (V((hx, -hy + run, 0)), V((hx, hy - run, 0)), V((-1, 0, 0))),
            (V((-hx, hy - run, 0)), V((-hx, -hy + run, 0)), V((1, 0, 0))),
        ]
        for a, b, inward in sides:
            total = (b - a).length
            axis = (b - a).normalized()
            yaw = math.atan2(axis.y, axis.x)
            u = 0.0
            while u < total - 0.02:
                w = rng.uniform(lo, hi)
                if total - (u + w) < lo * 0.6:
                    w = total - u
                c = a + axis * (u + w / 2.0) + inward * (run / 2.0)
                kit.block(c, (w - 0.02, run - 0.02, top + rng.uniform(-0.008, 0.008)), "stone", yaw=yaw, chamfer=0.03, jitter=0.006)
                u += w
    hx, hy, top, run = rings[-1]
    platform(kit, {"rect": [-hx + run - 0.01, -hy + run - 0.01, hx - run + 0.01, hy - run + 0.01], "z": top,
                   "cell": p.get("cell", 0.5)}, level)


def _roof_z(p, y):
    """z of the roof's top surface at y (no sag) for a gable roof plan."""
    return p["eave"] + (p["y"] - abs(y)) * (p["ridge"] - p["eave"]) / p["y"]


def gable_roof(kit, p, level):
    """A slate roof with two slopes and gables at x = +-x. x: half its length (the gables' overhang included),
    y: half its width at the eaves, eave / ridge: z of the eaves and of the ridge at the gables, sag: how far the
    ridge dips in the middle, tile: [min, max] width of the slates, ridge_over: how far the ridge beam runs past
    the gables, verge: [width, height] of the boards under the slates' edge along the gables."""
    hx, hy, eave, ridge = p["x"], p["y"], p["eave"], p["ridge"]
    sag = p.get("sag", 0.0)
    role = p.get("role", "slate")  # slate | tile (red clay shingles)
    rise = ridge - eave
    depth = math.hypot(hy, rise)
    if level == 0:
        for sy in (-1.0, 1.0):  # each slope a thin slab
            a, b = V((-hx, sy * hy, eave)), V((hx, sy * hy, eave))
            c, d = V((hx, 0.0, ridge)), V((-hx, 0.0, ridge))
            q = [a, b, c, d] if sy < 0 else [b, a, d, c]
            kit.face(q, role)
            kit.face([v - UP * 0.12 for v in reversed(q)], "timber")
        for sx in (-1.0, 1.0):
            tri = [V((sx * hx, -hy, eave)), V((sx * hx, hy, eave)), V((sx * hx, 0.0, ridge))]
            kit.face(tri if sx > 0 else list(reversed(tri)), role)
        return
    tile = tuple(p.get("tile", (0.26, 0.38)))
    for sy in (-1.0, 1.0):
        origin = V((-hx, sy * hy, eave)) if sy < 0 else V((hx, hy, eave))
        along = V((1, 0, 0)) if sy < 0 else V((-1, 0, 0))
        up_slope = V((0.0, -sy * hy, rise)).normalized()
        kit.slates(origin, along, up_slope, 2 * hx, depth + 0.04, role, tile=tile, rows=p.get("rows"), sag=sag, sag_at="ridge",
                   lift=p.get("lift", 0.04), thick=0.07)

    def ridge_at(x):
        return ridge - sag * math.sin(math.pi * (x + hx) / (2 * hx))

    n = max(4, int(round(2 * hx / p.get("cap", 0.42))))  # the ridge: a row of capping tiles over the joint,
    for k in range(n):                                      # each lapping the next, then the beam's ends
        x0, x1 = -hx + 2 * hx * k / n - 0.03, -hx + 2 * hx * (k + 1) / n + 0.03
        a, b = V((x0, 0.0, ridge_at(x0) + 0.07)), V((x1, 0.0, ridge_at(x1) + 0.05))
        kit.beam([a, b], 0.34, 0.13, role, chamfer=0.4, wobble=0.0, ends=(True, k == n - 1), end_role=role,
                 tone=kit.rng.uniform(0.85, 1.1))
    over = p.get("ridge_over", 0.35)
    for sx in (-1.0, 1.0):
        kit.beam([V((sx * (hx - 0.25), 0.0, ridge - 0.04)), V((sx * (hx + over), 0.0, ridge + 0.05))], 0.2, 0.22, "timber")
    vw, vh = p.get("verge", (0.16, 0.22))
    for sx in (-1.0, 1.0):  # the verge boards under the slates' edge
        xv = sx * (hx - vw / 2.0 - 0.02)
        for sy in (-1.0, 1.0):
            foot = V((xv, sy * (hy + 0.05), eave - 0.12))
            head = V((xv, 0.0, ridge - 0.1))
            kit.beam([foot, head], vw, vh, "timber", ends=(True, False))


def gable_end(kit, p, level):
    """The half-timbered gable over a row of posts at x: a tie beam on the posts (y = +-span), rafters up to the
    ridge under the roof, a king post with a block over the ridge, a collar at `collar`, two curved braces from
    the tie beam to the king post, plaster between them. roof: the gable_roof's {y, eave, ridge}; tie: [top z,
    height], side: +1 seen from +x (east), -1 from -x (west)."""
    x, span = p["x"], p["span"]
    roof = p["roof"]
    tie_top, tie_h = p["tie"]
    side = p.get("side", 1.0 if x > 0 else -1.0)
    t = p.get("timber", 0.24)
    zc = p.get("collar", tie_top + 1.3)
    ridge = roof["ridge"]
    k = (roof["ridge"] - roof["eave"]) / roof["y"]
    foot_y = span + 0.12
    drop = max(roof["eave"] + (roof["y"] - foot_y) * k - tie_top, t * 0.5 + 0.12)  # rafters run this far under the roof's top
    raf = lambda y: roof["eave"] + (roof["y"] - abs(y)) * k - drop  # top of a rafter at y
    if level == 0:
        tri = [V((x, -foot_y, tie_top)), V((x, foot_y, tie_top)), V((x, 0.0, raf(0.0)))]
        kit.face(tri if side > 0 else list(reversed(tri)), "plaster")
        kit.face(list(reversed(tri)) if side > 0 else tri, "plaster")
        kit.box((x - t / 2, -foot_y, tie_top - tie_h), (x + t / 2, foot_y, tie_top), "timber")
        return
    up = V((1, 0, 0))
    kit.beam([V((x, -foot_y - 0.1, tie_top - tie_h / 2)), V((x, foot_y + 0.1, tie_top - tie_h / 2))], t + 0.02, tie_h, "timber")
    for sy in (-1.0, 1.0):  # end blocks of the tie beam over the posts
        c = V((x, sy * (span + 0.02), tie_top - tie_h - 0.01))
        kit.block(c, (t + 0.08, 0.32, tie_h + 0.06), "timber", chamfer=0.03, jitter=0.004, tone=0.92)
    for sy in (-1.0, 1.0):  # rafters
        a = V((x, sy * foot_y, min(tie_top - 0.02, raf(foot_y))))
        b = V((x, 0.0, raf(0.0) - t * 0.3))
        kit.beam([a, a.lerp(b, 0.5), b], t, t, "timber", ends=(False, False))
    top = raf(0.0)
    kit.beam([V((x, 0.0, tie_top)), V((x, 0.0, top + 0.05))], t, t, "timber", up=V((0, 1, 0)), ends=(False, True))
    kit.block(V((x, 0.0, ridge - 0.12)), (t + 0.1, t + 0.12, 0.45), "timber", chamfer=0.03, jitter=0.004, tone=0.95)  # over the ridge
    if p.get("collar_beam", True):
        cy = (top - zc) / k  # the collar ends on the rafters
        kit.beam([V((x, -cy, zc)), V((x, cy, zc))], t * 0.8, t * 0.8, "timber", ends=(False, False))
    for sy in (-1.0, 1.0):  # curved braces bowed outwards, from the tie beam up to the king post under the collar
        low = V((x, sy * span * 0.78, tie_top))
        high = V((x, sy * t * 0.5, zc - 0.25))
        kit.brace(low, high, t * 0.85, t * 0.85, sag=0.34, segs=6, up=V((x, sy * span * 0.78, min(zc - 0.25, raf(span * 0.78) - 0.2))))
    if level < 2:
        return
    # plaster just behind the timbers' faces, outside and inside
    for face, off in ((side, 0.07), (-side, 0.07)):
        px = x + face * (t / 2.0 - off)
        if face > 0:
            point = lambda s, z, px=px: V((px, s, z))
        else:
            point = lambda s, z, px=px: V((px, -s, z))
        kit.patches(point, -foot_y, foot_y, tie_top, top, "plaster", cell=0.55, relief=0.008,
                    top=lambda s: max(tie_top + 0.02, raf(s) - 0.02))


def _boards(kit, a, b, z0, z1, n, role="wood", out=None, gap=0.012):
    """Upright boards across a face from a to b (seen from outside a is left), from z0 to z1."""
    a, b = V(a), V(b)
    out = out or (b - a).cross(UP).normalized() * -1.0
    for i in range(n):
        p0, p1 = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
        d = (p1 - p0).normalized() * gap / 2.0
        t = kit.rng.uniform(0.88, 1.1)
        lo, hi = z0 + kit.rng.uniform(0.0, 0.02), z1 - kit.rng.uniform(0.0, 0.02)
        q = [p0 + d, p1 - d, p1 - d, p0 + d]
        kit.face([V((q[0].x, q[0].y, lo)) + out * 0.01, V((q[1].x, q[1].y, lo)) + out * 0.01, V((q[2].x, q[2].y, hi)) + out * 0.01,
                  V((q[3].x, q[3].y, hi)) + out * 0.01], role, t, [0.85, 0.85, 1.0, 1.0])


def _pyramid(kit, cx, cy, z0, half, tip, role="slate", rows=6, flare=0.18):
    """A square spire of slates: four faces from a base half-width `half` at z0 to a point at `tip`, the lowest
    row flared out by `flare`, every row a ring of tiles lifted over the one below."""
    rng = kit.rng
    c = V((cx, cy, 0.0))
    corners = [V((-1, -1, 0)), V((1, -1, 0)), V((1, 1, 0)), V((-1, 1, 0))]

    def ring(t):  # half width and z at share t of the height (0 = eave, 1 = tip)
        w = half * (1.0 - t) * (1.0 + flare * (1.0 - t) ** 3)
        return w, z0 + (tip - z0) * (t - 0.12 * flare * (1.0 - t) ** 2 * t * 4)

    for r in range(rows):
        t0, t1 = r / rows, min(1.0, (r + 1.15) / rows)
        w0, za = ring(t0)
        w1, zb = ring(t1)
        for i in range(4):
            ca, cb = corners[i], corners[(i + 1) % 4]
            n = max(1, int(round(2 * w0 / 0.24)))
            for j in range(n):
                u0, u1 = j / n, (j + 1) / n
                lo = [c + (ca.lerp(cb, u) * w0) for u in (u0, u1)]
                hi = [c + (ca.lerp(cb, u) * w1) for u in (u0, u1)]
                drop = rng.uniform(-0.02, 0.0)
                out = (ca + cb).normalized() * 0.03
                p = [V((lo[0].x, lo[0].y, za + drop)) + out, V((lo[1].x, lo[1].y, za + drop)) + out, V((hi[1].x, hi[1].y, zb)), V((hi[0].x, hi[0].y, zb))]
                tone = rng.uniform(0.84, 1.14)
                kit.face(p, role, tone, [0.86, 0.86, 1.0, 1.0])
                kit.face([V((p[0].x, p[0].y, p[0].z - 0.04)), V((p[1].x, p[1].y, p[1].z - 0.04)), p[1], p[0]], role, tone * 0.62)
    for i in range(4):  # slate caps along the hips, following the spire's curve
        pts = []
        for k in range(rows + 1):
            w, z = ring(min(1.0, k / rows))
            pts.append(c + corners[i] * w + V((0, 0, z + 0.035)))
        for q0, q1 in zip(pts, pts[1:]):
            kit.bar(q0, q1, 0.06, 0.05, role, tone=0.8)
    w0, za = ring(0.0)  # the underside
    kit.face([c + corners[i] * w0 + V((0, 0, za - 0.04)) for i in (3, 2, 1, 0)], "timber", 0.7)


def cupola(kit, p, level):
    """A lantern on the ridge: a boarded box (half width `half`, from z0 up to `body`), four posts up to `top`
    with arches between them, a slate spire (eave half width `spire`, point at `tip`) and a knob on it."""
    cx, cy = p.get("at", (0.0, 0.0))
    a, z0, body, top, tip = p["half"], p["z0"], p["body"], p["top"], p["tip"]
    sp = p["spire"]
    if level == 0:
        kit.box((cx - a, cy - a, z0), (cx + a, cy + a, top), "wood")
        _pyramid(kit, cx, cy, top, sp, tip, rows=1, flare=0.0)
        return
    c = [V((cx + sx * a, cy + sy * a, 0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):  # boarded sides
        _boards(kit, c[i], c[(i + 1) % 4], z0, body, 5)
    kit.face([V((q.x, q.y, body)) for q in c], "wood", 0.7)  # the floor of the open part
    post = p.get("post", 0.12)
    for q in c:  # corner posts
        inward = (V((cx, cy, 0)) - q).normalized() * (post * 0.5)
        kit.beam([V((q.x, q.y, z0)) + inward, V((q.x, q.y, top)) + inward], post, post, "timber", up=V((0, 1, 0)), ends=(False, True))
    for z, h in ((body, 0.12), (top, 0.1)):  # rails round the box's top and under the spire
        for i in range(4):
            q0, q1 = c[i], c[(i + 1) % 4]
            out = (q1 - q0).cross(UP).normalized() * -0.03
            d = (q1 - q0).normalized() * 0.04
            kit.beam([V((q0.x, q0.y, z)) + out - d, V((q1.x, q1.y, z)) + out + d], 0.1, h, "timber")
    if level >= 2:
        for i in range(4):  # an arch on every side: two braces meeting under the rail
            q0, q1 = c[i], c[(i + 1) % 4]
            mid = q0.lerp(q1, 0.5)
            d = (q1 - q0).normalized()
            for q, s in ((q0, 1.0), (q1, -1.0)):
                low = V((q.x, q.y, top - 0.36)) + d * s * post * 0.6
                kit.brace(low, V((mid.x, mid.y, top - 0.08)), 0.06, 0.07, sag=0.3, segs=4)
    _pyramid(kit, cx, cy, top + 0.04, sp, tip, rows=p.get("rows", 5), flare=p.get("flare", 0.2))
    if level >= 2:
        kit.tube([V((cx, cy, tip - 0.08)), V((cx, cy, tip + 0.12))], 0.035, "iron", sides=5)


def awning(kit, p, level):
    """A striped cloth awning over a stall: a, b: [x, y, z] the ends of its top edge on the building (seen from
    outside a is left), out: how far it reaches, fall: how far its outer edge is lower, valance: the hanging
    border with scallops, stripes: how many, colours: [role, role] in turn, struts: iron arms from the building
    to its outer edge, starting `strut` below the top."""
    a, b = v3(p["a"]), v3(p["b"])
    reach, fall = p.get("out", 0.85), p.get("fall", 0.4)
    val = p.get("valance", 0.26)
    n = p.get("stripes", 9)
    roles = p.get("colours", ["cloth_red", "cloth"])
    along = (b - a).normalized()
    out = UP.cross(along).normalized() * -1.0  # away from the building, to the viewer
    if out.dot(V((0.0, 0.0, 0.0)) - (a + b) / 2.0) > 0.0:
        out = -out
    if level == 0:
        q = [a, b, b + out * reach - UP * fall, a + out * reach - UP * fall]
        kit.face(q, roles[0])
        kit.face(list(reversed(q)), roles[0])
        return
    rng = kit.rng
    bulge = 0.05
    for i in range(n):  # stripes; each a strip from the top edge out and down, then its scalloped border
        role = roles[i % len(roles)]
        u0, u1 = i / n, (i + 1) / n
        t0, t1 = a.lerp(b, u0), a.lerp(b, u1)
        mid = lambda t: t + out * reach * 0.5 - UP * (fall * 0.5 - bulge)
        e0, e1 = t0 + out * reach - UP * fall, t1 + out * reach - UP * fall
        tone = rng.uniform(0.96, 1.04)
        strip = [[t0, t1, mid(t1), mid(t0)], [mid(t0), mid(t1), e1, e0]]
        for q, sh in zip(strip, ([1.0, 1.0, 1.04, 1.04], [1.04, 1.04, 0.96, 0.96])):
            kit.face(q, role, tone, sh)
            kit.face(list(reversed(q)), role, tone * 0.72)
        d0, d1 = e0 - UP * val * 0.62, e1 - UP * val * 0.62
        arc = [d0.lerp(d1, k / 4.0) - UP * val * 0.38 * math.sin(math.pi * k / 4.0) for k in range(5)]
        border = [e0, e1] + arc[::-1]  # the border with its scallop, an outline seen from outside
        if (border[1] - border[0]).cross(border[2] - border[0]).dot(out) < 0:
            border.reverse()
        kit.face(border, role, tone * 0.95)
        kit.face(list(reversed(border)), role, tone * 0.7)
    kit.tube([a - along * 0.06 + out * reach - UP * fall, b + along * 0.06 + out * reach - UP * fall], 0.025, "timber", sides=5)
    kit.tube([a - along * 0.06, b + along * 0.06], 0.03, "timber", sides=5)
    st = p.get("strut")
    if st:
        for t in (a, b):  # iron arms under its ends
            kit.bar(t - UP * st + out * 0.03, t + out * reach - UP * fall, 0.03, 0.03, "iron")


def hanging_sign(kit, p, level):
    """A board on an iron arm: at: [x, y, z] where the arm leaves the wall, dir: the arm's direction [x, y],
    reach: its length, board: [width, height], hang: how far below the arm the board's top is."""
    at = v3(p["at"])
    d = V((p["dir"][0], p["dir"][1], 0.0)).normalized()
    reach = p.get("reach", 0.9)
    bw, bh = p.get("board", (0.7, 0.45))
    hang = p.get("hang", 0.18)
    if level == 0:
        return
    side = d.cross(UP).normalized()
    tip = at + d * reach
    kit.bar(at, tip, 0.035, 0.035, "iron")
    kit.bar(at - UP * 0.32, at + d * reach * 0.45, 0.028, 0.028, "iron")  # the stay
    kit.tube([tip, tip + d * 0.08 + UP * 0.06, tip + UP * 0.12, tip - d * 0.02 + UP * 0.1], 0.016, "iron", sides=4)  # scroll
    mid = at + d * (reach * 0.55)
    top, bottom = mid - UP * hang, mid - UP * (hang + bh)
    half = d * (bw / 2.0)
    for s in (-1.0, 1.0):  # rings holding it
        kit.bar(mid + half * 0.7 * s, top + half * 0.7 * s, 0.014, 0.014, "iron")
    for face in (1.0, -1.0):  # the board: three planks, its bottom edge curved, painted both sides
        n = side * (0.03 * face)
        for k in range(3):
            z1 = top.z - bh * k / 3.0
            z0 = top.z - bh * (k + 1) / 3.0
            pts = []
            for j in range(5):
                u = -1.0 + 2.0 * j / 4.0
                dip = 0.0 if k < 2 else 0.08 * (1.0 - u * u)
                pts.append((mid + half * u + n).copy())
                pts[-1].z = z0 - dip
            upper = []
            for j in range(5):
                u = -1.0 + 2.0 * j / 4.0
                q = (mid + half * u + n).copy()
                q.z = z1
                upper.append(q)
            tone = kit.rng.uniform(0.9, 1.08)
            for j in range(4):
                q = [pts[j], pts[j + 1], upper[j + 1], upper[j]]
                if (q[1] - q[0]).cross(q[3] - q[0]).dot(n) < 0:
                    q.reverse()
                kit.face(q, "wood", tone)
    for k in (0.0,):
        rim = [mid + half * u - UP * hang for u in (-1.0, 1.0)]
        kit.face([rim[0] - side * 0.03, rim[1] - side * 0.03, rim[1] + side * 0.03, rim[0] + side * 0.03], "wood", 0.8)


PARTS = {"wall": wall, "pillar": pillar, "platform": platform, "steps": steps, "post": post, "beam": beam, "brace": brace,
         "shed": shed, "hearth": hearth, "fire": fire, "plinth": plinth, "gable_roof": gable_roof, "gable_end": gable_end,
         "cupola": cupola, "awning": awning, "hanging_sign": hanging_sign}
