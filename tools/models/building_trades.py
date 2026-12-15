"""Furnishings of the trade stations (D-411): what stands in the yards of the weaver, tanner, alchemist, stable and
bank. Same rules as building_props: (kit, part, level), "at" and "yaw", drawn at level 2 only (big ones as boxes
in the massing model), the camera looks from above so tops and outlines matter.
"""
import math

from mathutils import Vector

from building_kit import UP
from building_props import _at, _lump, _round, _slab

V = Vector


def loom(kit, p, level):
    """A floor loom, the weaver sitting at -y: size [width (x), depth (y), height]; warp: the threads' role, cloth:
    the woven cloth's role rolled on the front beam."""
    w, d, h = p.get("size", (1.3, 1.5, 1.55))
    if level == 0:
        with _at(kit, p):
            kit.box((-w / 2, -d / 2, 0.0), (w / 2, d / 2, h), "timber", skip="b")
        return
    if level < 2:
        return
    warp, cloth = p.get("warp", "cloth"), p.get("cloth", "cloth_red")
    with _at(kit, p):
        x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
        for x in (x0, x1):
            for y in (y0, y1):
                top = h if y > 0 else h * 0.62
                kit.bar(V((x, y, 0.0)), V((x, y, top)), 0.09, 0.09, "timber", up=V((0, 1, 0)))
            kit.bar(V((x, y0, h * 0.62)), V((x, y1, h * 0.62)), 0.08, 0.1, "timber")  # side rails
            kit.bar(V((x, y1, h)), V((x, y0 + d * 0.4, h)), 0.08, 0.1, "timber")
            kit.bar(V((x, y0, 0.12)), V((x, y1, 0.12)), 0.07, 0.07, "timber")
        kit.bar(V((x0, y1, h)), V((x1, y1, h)), 0.1, 0.1, "timber")  # the castle over the back
        kit.bar(V((x0, y0 + d * 0.4, h)), V((x1, y0 + d * 0.4, h)), 0.08, 0.1, "timber")
        zb, zf = h * 0.66, h * 0.6
        kit.tube([V((x0 + 0.05, y1 - 0.08, zb)), V((x1 - 0.05, y1 - 0.08, zb))], 0.07, "timber", sides=6)  # warp beam
        kit.tube([V((x0 + 0.05, y0 + 0.1, zf - 0.05)), V((x1 - 0.05, y0 + 0.1, zf - 0.05))], 0.11, cloth, sides=8, cap_role="timber")
        # the warp: threads in bands, light, from the back beam to the fell; the woven part to the front
        fell = y0 + d * 0.45
        n = 11
        for i in range(n):
            xa = x0 + 0.1 + (w - 0.2) * i / n
            xb = xa + (w - 0.2) / n * 0.62
            kit.face([V((xa, fell, zf + 0.04)), V((xb, fell, zf + 0.04)), V((xb, y1 - 0.08, zb + 0.07)), V((xa, y1 - 0.08, zb + 0.07))],
                     warp, kit.rng.uniform(1.0, 1.15))
        kit.face([V((x0 + 0.1, y0 + 0.1, zf + 0.06)), V((x1 - 0.1, y0 + 0.1, zf + 0.06)), V((x1 - 0.1, fell, zf + 0.04)),
                  V((x0 + 0.1, fell, zf + 0.04))], cloth, 1.0)
        kit.bar(V((x0 + 0.05, fell + 0.25, zf + 0.06)), V((x1 - 0.05, fell + 0.25, zf + 0.06)), 0.05, 0.12, "wood")  # the beater
        # the bench
        _slab(kit, x0 + 0.1, x1 - 0.1, y0 - 0.45, y0 - 0.2, 0.42, 0.48, "timber", planks=1)
        for x in (x0 + 0.18, x1 - 0.18):
            kit.bar(V((x, y0 - 0.32, 0.0)), V((x, y0 - 0.32, 0.42)), 0.07, 0.07, "timber", up=V((0, 1, 0)))


def cloth_line(kit, p, level):
    """Cloths hung to dry on a rail between two posts; the rail along x: length, height, cloths: [roles], drop: how
    far they hang."""
    ln, h = p.get("length", 2.4), p.get("height", 1.9)
    if level < 2:
        return
    rng = kit.rng
    roles = p.get("cloths", ["cloth_red", "cloth", "cloth_teal"])
    drop = p.get("drop", 1.0)
    with _at(kit, p):
        for sx in (-1.0, 1.0):
            kit.bar(V((sx * ln / 2, 0.0, 0.0)), V((sx * ln / 2, 0.0, h + 0.08)), 0.09, 0.09, "timber", up=V((0, 1, 0)))
        kit.bar(V((-ln / 2 - 0.08, 0.0, h)), V((ln / 2 + 0.08, 0.0, h)), 0.05, 0.05, "timber")
        n = len(roles)
        span = (ln - 0.3) / n
        for i, role in enumerate(roles):
            xa = -ln / 2 + 0.15 + span * i + 0.04
            xb = xa + span - 0.08
            dz = drop * rng.uniform(0.8, 1.05)
            k = 4  # folds: the cloth bows a little towards and away from the camera
            pts_top = [V((xa + (xb - xa) * j / k, 0.0, h)) for j in range(k + 1)]
            pts_bot = [V((xa + (xb - xa) * j / k, 0.05 * (1 if j % 2 else -1), h - dz + rng.uniform(-0.04, 0.04))) for j in range(k + 1)]
            tone = rng.uniform(0.95, 1.08)
            for j in range(k):
                q = [pts_bot[j], pts_bot[j + 1], pts_top[j + 1], pts_top[j]]
                kit.face(q, role, tone * (1.0 if j % 2 else 0.88))
                kit.face(list(reversed(q)), role, tone * 0.8)


def vat(kit, p, level):
    """A round tub of staves with a liquid in it: radius, height, liquid: role, hoops."""
    r, h = p.get("radius", 0.5), p.get("height", 0.75)
    if level == 0:
        with _at(kit, p):
            kit.box((-r, -r, 0.0), (r, r, h), "wood", skip="b")
        return
    if level < 2:
        return
    with _at(kit, p):
        rim = _round(kit, 0.0, h, r * 0.92, r, "wood", sides=10, wobble=0.0)
        inner = [V((q.x * 0.9, q.y * 0.9, h)) for q in rim]
        for i in range(10):  # the staves' tops and the inside down to the liquid
            j = (i + 1) % 10
            kit.face([rim[i], rim[j], inner[j], inner[i]], "timber_end", 0.9)
            kit.face([inner[i], inner[j], inner[j] - UP * 0.12, inner[i] - UP * 0.12], "wood", 0.55)
        kit.face([q - UP * 0.12 for q in inner], p.get("liquid", "water"), 1.0)
        for z in p.get("hoops", (0.15, h - 0.15)):
            k = z / h
            ring = [V((q.x * (0.92 + 0.08 * k) * 1.025, q.y * (0.92 + 0.08 * k) * 1.025, z)) for q in rim]
            for i in range(10):
                j = (i + 1) % 10
                kit.face([ring[i] - UP * 0.04, ring[j] - UP * 0.04, ring[j] + UP * 0.04, ring[i] + UP * 0.04], "iron", 1.0)


def hide_frame(kit, p, level):
    """A hide laced in a frame of poles leaning back (+y): size [width, height], lean (degrees), role (hide)."""
    w, h = p.get("size", (1.4, 1.6))
    if level < 2:
        return
    lean = math.radians(p.get("lean", 18.0))
    rng = kit.rng
    up = V((0.0, math.sin(lean), math.cos(lean)))
    with _at(kit, p):
        c = lambda x, z: V((x, 0.0, 0.0)) + up * z
        for x in (-w / 2, w / 2):
            kit.bar(c(x, 0.0), c(x, h + 0.12), 0.08, 0.08, "timber", up=V((0, 1, 0)))
        for z in (0.25, h):
            kit.bar(c(-w / 2 - 0.1, z), c(w / 2 + 0.1, z), 0.07, 0.07, "timber")
        for sy in (-1.0, 1.0):  # props behind
            kit.bar(c(sy * w / 2, h * 0.9), V((sy * w / 2, math.sin(lean) * h + 0.6, 0.0)), 0.06, 0.06, "timber")
        n = 10  # the hide: an uneven outline inside the frame, a little bulged
        mid = c(0.0, (h + 0.25) / 2.0) - V((0, 0.02, 0))
        pts = []
        for i in range(n):
            a = math.tau * i / n
            rx, rz = (w / 2 - 0.12) * rng.uniform(0.82, 1.0), ((h - 0.25) / 2 - 0.08) * rng.uniform(0.8, 1.0)
            pts.append(mid + V((math.cos(a) * rx, 0.0, 0.0)) + up * (math.sin(a) * rz))
        role = p.get("role", "hide")
        for i in range(n):
            j = (i + 1) % n
            kit.face([mid - V((0, 0.03, 0)), pts[i], pts[j]], role, rng.uniform(0.92, 1.06))
            kit.face([mid + V((0, 0.01, 0)), pts[j], pts[i]], role, 0.75)
        for i in range(0, n, 2):  # lacing to the nearest pole or rail
            a, q = math.tau * i / n, pts[i]
            if abs(math.cos(a)) > 0.5:
                end = c(math.copysign(w / 2, math.cos(a)), (q - c(0.0, 0.0)).dot(up))
            else:
                end = c(q.x, h if math.sin(a) > 0 else 0.25)
            kit.bar(q, end, 0.025, 0.025, "sack")


def hides(kit, p, level):
    """Hides folded over a rail between two trestles: length, height, roles."""
    ln, h = p.get("length", 1.6), p.get("height", 1.0)
    if level < 2:
        return
    rng = kit.rng
    roles = p.get("roles", ["hide", "leather", "hide"])
    with _at(kit, p):
        for sx in (-1.0, 1.0):
            x = sx * ln / 2
            for sy in (-1.0, 1.0):
                kit.bar(V((x, sy * 0.3, 0.0)), V((x, 0.0, h + 0.05)), 0.07, 0.07, "timber", up=V((1, 0, 0)))
        kit.bar(V((-ln / 2 - 0.1, 0.0, h)), V((ln / 2 + 0.1, 0.0, h)), 0.08, 0.08, "timber")
        n = len(roles)
        for i, role in enumerate(roles):
            xa = -ln / 2 + 0.12 + (ln - 0.24) * i / n
            xb = xa + (ln - 0.24) / n - 0.03
            tone = rng.uniform(0.92, 1.08)
            for sy in (-1.0, 1.0):
                dz = rng.uniform(0.45, 0.65)
                q = [V((xa, sy * 0.05, h + 0.05)), V((xb, sy * 0.05, h + 0.05)), V((xb + 0.06, sy * 0.28, h - dz)), V((xa - 0.06, sy * 0.3, h - dz))]
                kit.face(q if sy < 0 else list(reversed(q)), role, tone)
                kit.face(list(reversed(q)) if sy < 0 else q, role, tone * 0.7)
            kit.face([V((xa, -0.05, h + 0.05)), V((xb, -0.05, h + 0.05)), V((xb, 0.05, h + 0.05)), V((xa, 0.05, h + 0.05))], role, tone * 1.1)


def cauldron(kit, p, level):
    """A round iron pot on three legs over a small fire: radius, liquid (role; potion glows)."""
    r = p.get("radius", 0.42)
    if level < 2:
        return
    with _at(kit, p):
        z0 = 0.32
        sides = 10
        ring = lambda z, rr: [V((math.cos(math.tau * i / sides) * rr, math.sin(math.tau * i / sides) * rr, z)) for i in range(sides)]
        rings = [ring(z0, r * 0.45), ring(z0 + r * 0.35, r * 0.92), ring(z0 + r * 0.8, r), ring(z0 + r * 1.05, r * 0.9)]
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                kit.face([a[i], a[j], b[j], b[i]], "iron", kit.rng.uniform(0.85, 1.1))
        lip = ring(z0 + r * 1.1, r * 0.98)
        for i in range(sides):
            j = (i + 1) % sides
            kit.face([rings[-1][i], rings[-1][j], lip[j], lip[i]], "iron", 1.15)
        kit.face([V((q.x * 0.88, q.y * 0.88, z0 + r * 0.95)) for q in lip], p.get("liquid", "potion"), 1.0)
        kit.face(list(reversed(rings[0])), "iron", 0.7)
        for k in range(3):
            a = math.tau * k / 3 + 0.5
            q = V((math.cos(a) * r * 0.7, math.sin(a) * r * 0.7, 0.0))
            kit.bar(q, q * 0.7 + V((0, 0, z0 + 0.12)), 0.05, 0.05, "iron", up=V((1, 0, 0)))
        for k in range(4):  # the fire under it: logs and embers
            a = math.tau * k / 4 + 0.3
            d = V((math.cos(a), math.sin(a), 0.0))
            kit.tube([d * r * 0.95 + V((0, 0, 0.05)), d * 0.04 + V((0, 0, 0.12))], 0.05, "bark", sides=5, cap_role="timber_end")
        for _k in range(6):
            c = V((kit.rng.uniform(-0.2, 0.2), kit.rng.uniform(-0.2, 0.2), 0.0))
            _lump(kit, c, (0.07, 0.06, 0.08), "ember", kit.rng.uniform(0.9, 1.1), sides=4)
        _lump(kit, V((0.0, 0.0, 0.02)), (0.16, 0.16, 0.2), "fire", 1.0, sides=5)


def bottles(kit, p, level):
    """Bottles and flasks in coloured glass standing on a surface at z of "at": count, roles, spread [x, y]."""
    if level < 2:
        return
    rng = kit.rng
    roles = p.get("roles", ["potion", "dye_blue", "dye_red", "glass"])
    sx, sy = p.get("spread", (0.8, 0.3))
    with _at(kit, p):
        for i in range(p.get("count", 7)):
            x = -sx / 2 + sx * (i + 0.5) / p.get("count", 7) + rng.uniform(-0.03, 0.03)
            y = rng.uniform(-sy / 2, sy / 2)
            r = rng.uniform(0.045, 0.08)
            hh = rng.uniform(0.12, 0.24)
            role = roles[i % len(roles)]
            with kit.place((x, y, 0.0)):
                _round(kit, 0.0, hh * 0.7, r, r * 0.95, role, sides=6, tone=rng.uniform(0.9, 1.1))
                _round(kit, hh * 0.7, hh, r * 0.95, r * 0.35, role, sides=6, top=1.0, top_role="wood")


def herb_bed(kit, p, level):
    """A bed edged with boards and rows of herbs: size [x, y], rows, roles of the leaves (the first one most)."""
    lx, ly = p.get("size", (2.0, 1.0))
    if level < 2:
        return
    rng = kit.rng
    roles = p.get("roles", ["leaf", "leaf", "leaf_light", "flower"])
    with _at(kit, p):
        for x0, x1, y0, y1 in ((-lx / 2, lx / 2, -ly / 2, -ly / 2 + 0.06), (-lx / 2, lx / 2, ly / 2 - 0.06, ly / 2),
                               (-lx / 2, -lx / 2 + 0.06, -ly / 2, ly / 2), (lx / 2 - 0.06, lx / 2, -ly / 2, ly / 2)):
            kit.box((x0, y0, 0.0), (x1, y1, 0.2), "wood", rng.uniform(0.9, 1.05), skip="b")
        kit.face([V((-lx / 2, -ly / 2, 0.16)), V((lx / 2, -ly / 2, 0.16)), V((lx / 2, ly / 2, 0.16)), V((-lx / 2, ly / 2, 0.16))], "soil", 1.0)
        rows = p.get("rows", 3)
        per = max(2, int(lx / 0.3))
        for k in range(rows):
            y = -ly / 2 + ly * (k + 0.5) / rows
            role = roles[k % len(roles)]
            for i in range(per):
                x = -lx / 2 + lx * (i + 0.5) / per + rng.uniform(-0.04, 0.04)
                s = rng.uniform(0.1, 0.15)
                _lump(kit, V((x, y, 0.15)), (s, s, s * 1.3), role, rng.uniform(0.85, 1.15), sides=5)


def hay(kit, p, level):
    """Bales of straw: size of one [x, y, z], rows: [[columns, rows], ...] from the bottom."""
    bx, by, bz = p.get("size", (0.8, 0.45, 0.4))
    rows = p.get("rows", [[2, 2], [1, 1]])
    if level < 2:
        return
    rng = kit.rng
    with _at(kit, p):
        for k, (nx, ny) in enumerate(rows):
            for i in range(nx):
                for j in range(ny):
                    c = V(((i - (nx - 1) / 2.0) * bx, (j - (ny - 1) / 2.0) * by, k * bz))
                    yaw = rng.uniform(-0.08, 0.08)
                    kit.block(c, (bx - 0.03, by - 0.03, bz - 0.01), "straw", yaw=yaw, tone=rng.uniform(0.9, 1.12), chamfer=0.04, jitter=0.015)
                    for t in (-0.25, 0.25):  # the twine round it
                        a = c + V((t * bx, -by / 2 - 0.005, bz - 0.005))
                        kit.face([a, a + V((0.04, 0, 0)), a + V((0.04, by + 0.01, 0)), a + V((0, by + 0.01, 0))], "sack", 0.8)


def fence(kit, p, level):
    """A rail fence along a line of posts: points [[x, y], ...], height, rails."""
    pts = [V((q[0], q[1], 0.0)) for q in p["points"]]
    h = p.get("height", 1.0)
    if level < 2:
        return
    rng = kit.rng
    for q in pts:
        kit.bar(q, q + V((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), h + 0.08)), 0.11, 0.11, "timber", up=V((1, 0, 0)))
    for a, b in zip(pts, pts[1:]):
        for z in p.get("rails", (h * 0.45, h * 0.9)):
            kit.bar(a + V((0, 0, z)), b + V((0, 0, z + rng.uniform(-0.03, 0.03))), 0.07, 0.09, "wood")


def chest(kit, p, level):
    """A strongbox: size [x, y, z] with iron bands and a lock; lid: role of a rounded lid (none: flat)."""
    sx, sy, sz = p.get("size", (0.8, 0.5, 0.5))
    if level < 2:
        return
    with _at(kit, p):
        kit.box((-sx / 2, -sy / 2, 0.0), (sx / 2, sy / 2, sz), "wood", kit.rng.uniform(0.95, 1.08), skip="b")
        lid = sz + 0.04
        kit.box((-sx / 2 - 0.015, -sy / 2 - 0.015, sz), (sx / 2 + 0.015, sy / 2 + 0.015, lid), "wood", 1.1, skip="b")
        for x in (-sx * 0.32, sx * 0.32):
            kit.box((x - 0.035, -sy / 2 - 0.02, 0.02), (x + 0.035, sy / 2 + 0.02, lid + 0.01), "iron", 1.0, skip="b")
        kit.box((-0.06, -sy / 2 - 0.03, sz - 0.14), (0.06, -sy / 2, sz - 0.01), "brass", 1.0, skip="b")


def hoist(kit, p, level):
    """A hoist beam sticking out of a gable towards -y at height z: length, a pulley at its end, a rope down to a
    crate hanging at `hang` (z of its foot)."""
    if level < 2:
        return
    ln, z = p.get("length", 1.2), p["z"]
    with _at(kit, p):
        kit.beam([V((0.0, 0.4, z)), V((0.0, -ln, z))], 0.18, 0.2, "timber", ends=(False, True))
        kit.brace(V((0.0, 0.05, z - 0.9)), V((0.0, -ln * 0.55, z - 0.1)), 0.12, 0.12, sag=0.2, segs=4, up=V((0.0, 0.05, z)))
        end = V((0.0, -ln + 0.12, z - 0.18))
        kit.tube([end - V((0.06, 0, 0)), end + V((0.06, 0, 0))], 0.11, "wood", sides=8)
        hang = p.get("hang", z - 1.6)
        kit.bar(end - V((0, 0, 0.1)), V((0.0, end.y, hang + 0.6)), 0.03, 0.03, "sack", up=V((0, 1, 0)))
        kit.bar(end + V((0, 0.1, 0)), V((0.0, -0.05, 0.0)) + V((0, 0, 0.0)), 0.03, 0.03, "sack", up=V((1, 0, 0)))
        with kit.place((0.0, end.y, hang)):
            for sx in (-1.0, 1.0):
                kit.bar(V((0.0, 0.0, 0.6)), V((sx * 0.26, 0.0, 0.42)), 0.03, 0.03, "sack", up=V((0, 1, 0)))
            kit.box((-0.3, -0.24, 0.0), (0.3, 0.24, 0.42), "wood", 1.05, skip="")


PARTS = {"hoist": hoist, "loom": loom, "cloth_line": cloth_line, "vat": vat, "hide_frame": hide_frame, "hides": hides, "cauldron": cauldron,
         "bottles": bottles, "herb_bed": herb_bed, "hay": hay, "fence": fence, "chest": chest}
