"""Furnishings built into a building's mesh (D-394): what stands in the forge and hangs on its walls.

Every builder takes (kit, part, level) like building_parts; they only appear at level 2 (a few big ones stand
in the massing model as boxes). A part gives "at": [x, y, z] (the middle of its foot) and "yaw" in degrees
(0: its length along x); the shapes below are written around that place.
The camera of the game looks from above: tops and outlines matter, undersides are left out.
"""
import math

from mathutils import Vector

from building_kit import UP

V = Vector


def _at(kit, p):
    at = p.get("at", (0.0, 0.0, 0.0))
    return kit.place((at[0], at[1], at[2] if len(at) > 2 else 0.0), math.radians(p.get("yaw", 0.0)), p.get("scale", 1.0))


def _quad(x0, x1, y0, y1, z):
    return [V((x0, y0, z)), V((x1, y0, z)), V((x1, y1, z)), V((x0, y1, z))]


def _round(kit, z0, z1, r0, r1, role, sides=8, top=None, top_role=None, tone=1.0, bottom=False, wobble=0.0, turn=0.0):
    """A round, tapering body standing on z0 (a stump, a bucket, a bowl)."""
    rng = kit.rng
    ring = lambda z, r: [V((math.cos(turn + math.tau * i / sides) * r * (1 + rng.uniform(-wobble, wobble)),
                            math.sin(turn + math.tau * i / sides) * r * (1 + rng.uniform(-wobble, wobble)), z)) for i in range(sides)]
    a, b = ring(z0, r0), ring(z1, r1)
    for i in range(sides):
        j = (i + 1) % sides
        kit.face([a[i], a[j], b[j], b[i]], role, tone * rng.uniform(0.92, 1.08), [0.82, 0.82, 1.0, 1.0])
    if top is not None:
        kit.face([V((q.x * top, q.y * top, z1 if top >= 1.0 else z1 - 0.0)) for q in b], top_role or role, tone * 1.05)
    if bottom:
        kit.face(list(reversed(a)), role, tone * 0.8)
    return b


def anvil(kit, p, level):
    """An anvil on a stump, its horn towards +x. size: the anvil's length, stump: [radius, height]."""
    sr, sh = p.get("stump", (0.36, 0.5))
    ln = p.get("size", 1.1)
    with _at(kit, p):
        if level < 2:
            if level == 0:
                kit.box((-sr, -sr, 0.0), (sr, sr, sh), "timber", skip="b")
                kit.box((-ln * 0.45, -0.14, sh), (ln * 0.5, 0.14, sh + 0.42), "iron", skip="b")
            return
        rng = kit.rng
        # the stump: bark sides flaring at the foot, pale rings on top
        sides = 9
        flare = [1.0 + (0.16 if i % 3 == 0 else 0.04) for i in range(sides)]
        foot = [V((math.cos(math.tau * i / sides) * sr * 1.12 * flare[i], math.sin(math.tau * i / sides) * sr * 1.12 * flare[i], 0.0)) for i in range(sides)]
        mid = [V((math.cos(math.tau * i / sides) * sr * (1.0 + 0.05 * (flare[i] - 1.0)), math.sin(math.tau * i / sides) * sr, sh * 0.35)) for i in range(sides)]
        head = [V((math.cos(math.tau * i / sides) * sr * 0.96, math.sin(math.tau * i / sides) * sr * 0.96, sh)) for i in range(sides)]
        for lo, hi in ((foot, mid), (mid, head)):
            for i in range(sides):
                j = (i + 1) % sides
                kit.face([lo[i], lo[j], hi[j], hi[i]], "bark", rng.uniform(0.85, 1.1), [0.8, 0.8, 1.0, 1.0])
        kit.face(head, "timber_end", 1.0)
        kit.face([V((q.x * 0.55, q.y * 0.55, sh + 0.004)) for q in head], "timber_end", 0.88)
        # the anvil: feet, waist, body with its bright face, the heel and the horn
        z = sh
        k = ln / 1.1
        kit.hexa(_quad(-0.27 * k, 0.27 * k, -0.17, 0.17, z), _quad(-0.2 * k, 0.2 * k, -0.12, 0.12, z + 0.09), "iron", 0.95)
        kit.hexa(_quad(-0.15 * k, 0.15 * k, -0.09, 0.09, z + 0.09), _quad(-0.24 * k, 0.22 * k, -0.12, 0.12, z + 0.26), "iron", 0.9)
        kit.hexa(_quad(-0.36 * k, 0.24 * k, -0.135, 0.135, z + 0.26), _quad(-0.36 * k, 0.24 * k, -0.13, 0.13, z + 0.41), "iron", 1.05, skip_bottom=False)
        kit.face(_quad(-0.35 * k, 0.23 * k, -0.12, 0.12, z + 0.413), "steel", 1.0)
        kit.box((-0.52 * k, -0.11, z + 0.33), (-0.36 * k, 0.11, z + 0.41), "iron", 1.0)
        kit.face(_quad(-0.51 * k, -0.36 * k, -0.1, 0.1, z + 0.413), "steel", 0.92)
        # the horn: a cone lying on its side, flat on top
        n = 6
        root = [V((0.24 * k, math.cos(math.tau * i / n + math.pi / 6) * 0.125, z + 0.33 + math.sin(math.tau * i / n + math.pi / 6) * 0.09)) for i in range(n)]
        tip = V((0.62 * k, 0.0, z + 0.39))
        for i in range(n):
            j = (i + 1) % n
            up_face = (root[i].z + root[j].z) / 2.0 > z + 0.36
            kit.face([root[i], root[j], tip], "steel" if up_face else "iron", 0.95 if up_face else 1.0)


def trough(kit, p, level):
    """A stone trough full of water, its length along y. size: [x, y, height], wall: thickness of its sides."""
    sx, sy, h = p.get("size", (0.86, 1.6, 0.55))
    t = p.get("wall", 0.15)
    with _at(kit, p):
        if level == 0:
            kit.box((-sx / 2, -sy / 2, 0.0), (sx / 2, sy / 2, h), "stone", skip="b")
            return
        if level < 2:
            return
        rng = kit.rng
        cap = 0.24
        ring = [(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)]
        for i in range(4):  # the lower course on its four faces
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 4]
            ln = math.hypot(bx - ax, by - ay)
            kit.masonry(lambda u, z, ax=ax, ay=ay, bx=bx, by=by, ln=ln: V((ax + (bx - ax) * u / ln, ay + (by - ay) * u / ln, z)), 0.0, ln, 0.0, h - cap,
                        "stone", (h - cap, h - cap + 0.01), (0.34, 0.5))
        # the rim: big stones laid round the water
        nx, ny = 2, 4
        for side in (-1.0, 1.0):
            for k in range(ny):
                y0, y1 = -sy / 2 + sy * k / ny, -sy / 2 + sy * (k + 1) / ny
                kit.block((side * (sx - t) / 2.0, (y0 + y1) / 2.0, h - cap), (t + 0.03, y1 - y0 - 0.012, cap + rng.uniform(-0.015, 0.015)), "stone", chamfer=0.04)
            for k in range(nx):
                x0, x1 = -sx / 2 + t + (sx - 2 * t) * k / nx, -sx / 2 + t + (sx - 2 * t) * (k + 1) / nx
                kit.block(((x0 + x1) / 2.0, side * (sy - t) / 2.0, h - cap), (x1 - x0 - 0.01, t + 0.03, cap + rng.uniform(-0.015, 0.015)), "stone", chamfer=0.04)
        # the water: a few flat patches, paler where the light lies
        wx, wy, wz = sx / 2 - t, sy / 2 - t, h - 0.09
        cells = [(-wx, -wy, 0.0, -wy * 0.2), (0.0, -wy, wx, -wy * 0.35), (-wx, -wy * 0.2, 0.0, wy * 0.45), (0.0, -wy * 0.35, wx, wy * 0.2),
                 (-wx, wy * 0.45, 0.0, wy), (0.0, wy * 0.2, wx, wy)]
        for (x0, y0, x1, y1), tone in zip(cells, (1.0, 0.97, 0.95, 1.04, 1.0, 0.97)):
            kit.face(_quad(x0, x1, y0, y1, wz), "water", tone)


def bellows(kit, p, level):
    """A smith's bellows on a trestle, its nozzle towards +x. size: [length, width], height: of its lower board."""
    ln, wd = p.get("size", (1.2, 0.8))
    z = p.get("height", 0.62)
    with _at(kit, p):
        if level < 2:
            if level == 0:
                kit.box((-ln / 2, -wd / 2, 0.0), (ln / 2, wd / 2, z + 0.3), "wood", skip="b")
            return
        back, front = -ln / 2.0, ln / 2.0 - 0.28  # the boards end where the nozzle starts
        hb, hf = wd / 2.0, 0.11
        lift_b, lift_f = 0.34, 0.07  # how far the upper board stands open at the back and at the nozzle
        lower = [V((back, -hb * 0.8, z)), V((back + 0.18, -hb, z)), V((front, -hf, z)), V((front, hf, z)), V((back + 0.18, hb, z)), V((back, hb * 0.8, z))]
        upper = [V((q.x, q.y, z + lift_f + (lift_b - lift_f) * (front - q.x) / (front - back))) for q in lower]
        kit.face(list(reversed(lower)), "wood", 0.75)
        for i in range(6):  # the leather between the boards
            j = (i + 1) % 6
            kit.face([lower[i], lower[j], upper[j], upper[i]], "leather", kit.rng.uniform(0.85, 1.15), [0.75, 0.75, 1.0, 1.0])
        thick = V((0.0, 0.0, 0.04))
        top = [q + thick for q in upper]
        for i in range(6):
            j = (i + 1) % 6
            kit.face([upper[i], upper[j], top[j], top[i]], "wood", 0.85)
        mid_b, mid_f = (top[0] + top[5]) / 2.0, (top[2] + top[3]) / 2.0
        kit.face([top[0], top[1], top[2], mid_f, mid_b], "wood", 1.05)  # two boards with a seam along the middle
        kit.face([mid_b, mid_f, top[3], top[4], top[5]], "wood", 0.93)
        # iron: a band across the upper board, the nozzle
        bx = back + 0.5
        bz = z + lift_f + (lift_b - lift_f) * (front - bx) / (front - back) + 0.045
        kit.bar(V((bx, -hb * 0.82, bz)), V((bx, hb * 0.82, bz)), 0.07, 0.012, "iron", up=UP)
        kit.bar(V((front - 0.02, 0.0, z + 0.06)), V((ln / 2.0, 0.0, z + 0.05)), 0.2, 0.15, "iron", taper=0.55)
        # the trestle: two pairs of legs and a rail under the lower board
        for x in (back + 0.25, front - 0.2):
            for s in (-1.0, 1.0):
                kit.bar(V((x, s * hb * 0.95, 0.0)), V((x, s * hb * 0.45, z - 0.02)), 0.07, 0.07, "timber", up=V((1, 0, 0)))
            kit.bar(V((x, -hb * 0.7, z - 0.05)), V((x, hb * 0.7, z - 0.05)), 0.07, 0.07, "timber")
        kit.bar(V((back + 0.25, 0.0, z * 0.45)), V((front - 0.2, 0.0, z * 0.45)), 0.05, 0.06, "timber")
        # the handle: a pole from the upper board's back
        kit.bar(V((back + 0.1, 0.0, z + lift_b + 0.05)), V((back - 0.25, 0.0, z + lift_b + 0.16)), 0.05, 0.05, "wood")


def ingots(kit, p, level):
    """A stepped pile of ingots, their length along x, the steps climbing towards +y. layers: how many steps,
    rows: ingots side by side along x, size: one ingot [x, y, z]."""
    if level < 2:
        return
    sx, sy, sz = p.get("size", (0.44, 0.22, 0.11))
    layers, rows = p.get("layers", 4), p.get("rows", 2)
    with _at(kit, p):
        rng = kit.rng
        y_end = sy * layers / 2.0
        for r in range(rows):
            xm = (r - (rows - 1) / 2.0) * (sx + 0.012)
            for k in range(layers):
                for i in range(layers - k):
                    if i < layers - k - 2:
                        continue  # buried in the pile: nothing of it shows
                    y1 = y_end - sy * i
                    y0 = y1 - sy
                    x = xm + rng.uniform(-0.012, 0.012)
                    z = sz * k
                    g = 0.01
                    base = _quad(x - sx / 2, x + sx / 2, y0 + g, y1 - g, z)
                    top = _quad(x - sx / 2 + 0.035, x + sx / 2 - 0.035, y0 + g + 0.035, y1 - g - 0.035, z + sz)
                    kit.hexa(base, top, p.get("role", "ingot"), rng.uniform(1.1, 1.28), var=0.05, side_shade=(0.5, 0.82))  # metal: bright tops


def _sword(kit, foot, top, role="steel", up=V((1, 0, 0))):
    """A sword from the point of its blade (foot) to its pommel (top)."""
    axis = (top - foot).normalized()
    ln = (top - foot).length
    guard = foot + axis * (ln * 0.76)
    kit.bar(foot, guard, 0.08, 0.018, role, up=up, taper=0.8, tone=kit.rng.uniform(1.05, 1.2))
    side = axis.cross(up).normalized()
    kit.bar(guard - side * 0.13, guard + side * 0.13, 0.035, 0.035, "iron", up=up)
    kit.bar(guard, top - axis * 0.04, 0.035, 0.035, "leather", up=up)
    kit.bar(top - axis * 0.05, top, 0.06, 0.05, "iron", up=up)


def sword_rack(kit, p, level):
    """A rack of swords standing on their points, hilts up; its length along x, leaning towards -y. count, size: [length, height]."""
    if level < 2:
        return
    ln, h = p.get("size", (1.6, 0.95))
    count = p.get("count", 4)
    with _at(kit, p):
        lean = 0.3
        for s in (-1.0, 1.0):  # two end frames: a leaning post and its prop
            x = s * (ln / 2.0 - 0.05)
            kit.bar(V((x, 0.16, 0.0)), V((x, -lean + 0.16, h)), 0.07, 0.07, "timber", up=V((1, 0, 0)))
            kit.bar(V((x, -0.32, 0.0)), V((x, -lean * 0.45 + 0.12, h * 0.55)), 0.06, 0.06, "timber", up=V((1, 0, 0)))
        for z, w in ((h * 0.3, 0.06), (h * 0.86, 0.07)):
            y = 0.16 - lean * z / h
            kit.bar(V((-ln / 2.0, y, z)), V((ln / 2.0, y, z)), w, w, "timber")
        for i in range(count):
            x = -ln / 2.0 + ln * (i + 0.5) / count + kit.rng.uniform(-0.03, 0.03)
            _sword(kit, V((x, 0.24, 0.02)), V((x + kit.rng.uniform(-0.04, 0.04), 0.24 - lean * 1.22 - 0.06, h * 1.22)))


def bucket(kit, p, level):
    """A wooden bucket with long tools standing in it. size: [radius, height], tools: how many."""
    if level < 2:
        return
    r, h = p.get("size", (0.21, 0.38))
    with _at(kit, p):
        rim = _round(kit, 0.0, h, r * 0.86, r, "wood", sides=8)
        kit.face([V((q.x * 0.85, q.y * 0.85, h - 0.05)) for q in rim], p.get("fill", "dark"), 1.0)
        for i in range(8):
            j = (i + 1) % 8
            kit.face([rim[i], rim[j], V((rim[j].x * 0.85, rim[j].y * 0.85, h)), V((rim[i].x * 0.85, rim[i].y * 0.85, h))], "wood", 1.1)
        for z in (h * 0.25, h * 0.8):
            _round(kit, z, z + 0.035, r * (0.86 + 0.14 * z / h) + 0.008, r * (0.86 + 0.14 * (z + 0.035) / h) + 0.008, "iron", sides=8)
        for k in range(p.get("tools", 3)):
            a = math.tau * k / 3.0 + 0.4
            foot = V((math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, 0.05))
            top = V((math.cos(a) * r * 1.0, math.sin(a) * r * 1.0, h + kit.rng.uniform(0.3, 0.45)))
            kit.bar(foot, top, 0.028, 0.028, "wood" if k else "iron")
            if k:
                kit.bar(top - V((0.05, 0, 0)), top + V((0.05, 0, 0.0)), 0.05, 0.07, "iron")
        if p.get("fill"):  # a pail of water or coal has nothing standing in it
            pass


def _tool(kit, foot, top, kind):
    """A long-handled tool from the end of its handle (foot) to its head (top): axe | hammer | pick."""
    axis = (top - foot).normalized()
    kit.bar(foot, top, 0.035, 0.035, "wood", up=V((0, 0, 1)) if abs(axis.z) < 0.9 else V((0, 1, 0)))
    side = axis.cross(V((0, 1, 0)) if abs(axis.y) < 0.9 else V((1, 0, 0))).normalized()
    head = top - axis * 0.06
    if kind == "axe":
        blade = [head - axis * 0.09 + side * 0.02, head + axis * 0.06 + side * 0.02, head + axis * 0.13 + side * 0.22, head - axis * 0.16 + side * 0.22]
        kit.face(blade, "iron", 1.0)
        kit.face([blade[3], blade[2], blade[2] + side * 0.035, blade[3] + side * 0.035], "steel", 1.0)
        kit.bar(head - side * 0.04, head + side * 0.04, 0.06, 0.12, "iron", up=axis)
    elif kind == "hammer":
        kit.bar(head - side * 0.13, head + side * 0.13, 0.085, 0.085, "iron", up=axis)
    else:
        kit.bar(head - side * 0.2, head + side * 0.2, 0.04, 0.05, "iron", up=axis, taper=0.5)


def tool_rack(kit, p, level):
    """A low rack of two rails between posts with long tools hung on it heads up; its length along x. size: [length, height], tools: [kinds]."""
    if level < 2:
        return
    ln, h = p.get("size", (1.25, 0.85))
    with _at(kit, p):
        for s in (-1.0, 1.0):
            kit.bar(V((s * ln / 2.0, 0.0, 0.0)), V((s * ln / 2.0, 0.0, h)), 0.08, 0.08, "timber", up=V((0, 1, 0)))
            kit.bar(V((s * ln / 2.0, -0.2, 0.0)), V((s * ln / 2.0, 0.2, 0.0)) + UP * 0.07, 0.08, 0.07, "timber")
        for z in (h * 0.42, h * 0.88):
            kit.bar(V((-ln / 2.0, 0.0, z)), V((ln / 2.0, 0.0, z)), 0.05, 0.07, "timber")
        kinds = p.get("tools", ["axe", "hammer", "pick", "axe"])
        for i, kind in enumerate(kinds):
            x = -ln / 2.0 + ln * (i + 0.5) / len(kinds)
            _tool(kit, V((x, -0.16, 0.03)), V((x + kit.rng.uniform(-0.03, 0.03), 0.06, h * 1.12)), kind)


def tongs_board(kit, p, level):
    """A board on a wall with tongs hanging from it; the wall is behind it (+y), its length along x. size: [length], count."""
    if level < 2:
        return
    ln = p.get("size", 1.0)
    count = p.get("count", 3)
    with _at(kit, p):
        kit.bar(V((-ln / 2.0, -0.03, 0.0)), V((ln / 2.0, -0.03, 0.0)), 0.05, 0.11, "wood")
        for i in range(count):
            x = -ln / 2.0 + ln * (i + 0.5) / count
            drop = kit.rng.uniform(0.46, 0.56)
            for s in (-1.0, 1.0):  # two legs crossing below the jaws
                kit.bar(V((x + s * 0.045, -0.075, -0.02)), V((x - s * 0.025, -0.075, -0.15)), 0.034, 0.03, "iron", up=V((0, 1, 0)))
                kit.bar(V((x - s * 0.025, -0.075, -0.15)), V((x - s * 0.1, -0.075, -drop)), 0.03, 0.028, "iron", up=V((0, 1, 0)))
            kit.bar(V((x, -0.06, 0.0)), V((x, -0.1, 0.0)), 0.03, 0.03, "iron", up=UP)


def hook_rod(kit, p, level):
    """An iron rod on a wall with hooks and a hammer hanging from it; the wall behind it (+y), its length along x."""
    if level < 2:
        return
    ln = p.get("size", 1.3)
    with _at(kit, p):
        kit.bar(V((-ln / 2.0, -0.1, 0.0)), V((ln / 2.0, -0.1, 0.0)), 0.035, 0.035, "iron")
        for x in (-ln / 2.0 + 0.04, ln / 2.0 - 0.04):
            kit.bar(V((x, 0.0, 0.0)), V((x, -0.11, 0.0)), 0.035, 0.035, "iron", up=UP)
        x = -ln * 0.2
        kit.bar(V((x, -0.1, 0.0)), V((x, -0.1, -0.75)), 0.024, 0.024, "iron", up=V((0, 1, 0)))  # a long hook down to the bellows' handle
        x = ln * 0.3
        kit.bar(V((x, -0.1, -0.02)), V((x, -0.1, -0.2)), 0.02, 0.02, "iron", up=V((0, 1, 0)))
        kit.bar(V((x - 0.09, -0.1, -0.25)), V((x + 0.09, -0.1, -0.25)), 0.1, 0.1, "iron")


def leaning_tools(kit, p, level):
    """Long tools leaning against a wall that stands behind them (+y); spread along x. tools: [kinds], size: their length."""
    if level < 2:
        return
    kinds = p.get("tools", ["hammer", "axe", "pick"])
    ln = p.get("size", 1.15)
    with _at(kit, p):
        for i, kind in enumerate(kinds):
            x = (i - (len(kinds) - 1) / 2.0) * 0.24
            lean = kit.rng.uniform(0.28, 0.4)
            # heads down on the ground, handles against the wall
            _tool(kit, V((x + kit.rng.uniform(-0.05, 0.05), 0.0, math.sqrt(ln * ln - lean * lean))), V((x, -lean, 0.06)), kind)


def brazier(kit, p, level):
    """An iron bowl of embers hanging on chains from a place above it. at: the bowl's middle, hang: z of the hook, size: radius."""
    if level < 2:
        return
    r = p.get("size", 0.3)
    hang = p.get("hang", 1.0)
    with _at(kit, p):
        rim = _round(kit, -0.24, 0.0, r * 0.5, r, "iron", sides=8, bottom=True, turn=math.pi / 8)
        for i in range(8):  # the bowl's thick lip
            j = (i + 1) % 8
            kit.face([rim[i], rim[j], V((rim[j].x * 0.86, rim[j].y * 0.86, 0.0)), V((rim[i].x * 0.86, rim[i].y * 0.86, 0.0))], "iron", 1.25)
        kit.face([V((q.x * 0.86, q.y * 0.86, -0.04)) for q in rim], "hearth_lit", 1.0)
        for k in range(6):
            a = math.tau * k / 6.0 + 0.5
            c = V((math.cos(a) * r * 0.42, math.sin(a) * r * 0.42, -0.04))
            s = r * 0.27
            lit = k % 3 == 0
            kit.face([c + V((-s, -s * 0.6, 0)), c + V((s, -s * 0.5, 0)), c + V((0.0, 0.0, s * 1.1))], "ember" if lit else "coal", 1.0)
            kit.face([c + V((s, -s * 0.5, 0)), c + V((0, s, 0)), c + V((0.0, 0.0, s * 1.1))], "coal", 1.6)
            kit.face([c + V((0, s, 0)), c + V((-s, -s * 0.6, 0)), c + V((0.0, 0.0, s * 1.1))], "coal", 1.2)
        top = V((0.0, 0.0, hang))
        for k in range(3):
            a = math.tau * k / 3.0 + 0.3
            kit.bar(V((math.cos(a) * r * 0.95, math.sin(a) * r * 0.95, 0.0)), top - UP * 0.25, 0.024, 0.024, "iron")
        kit.chain(top, 0.25, hook=False)


def basket(kit, p, level):
    """A tub heaped with ore or coal. size: [radius, height], fill: what it holds."""
    if level < 2:
        return
    r, h = p.get("size", (0.25, 0.4))
    with _at(kit, p):
        rim = _round(kit, 0.0, h, r * 0.82, r, "wood", sides=8)
        for z in (h * 0.2, h * 0.75):
            _round(kit, z, z + 0.04, r * (0.82 + 0.18 * z / h) + 0.008, r * (0.82 + 0.18 * (z + 0.04) / h) + 0.008, "iron", sides=8)
        role = p.get("fill", "ore")
        kit.face([V((q.x * 0.95, q.y * 0.95, h - 0.02)) for q in rim], role, 0.8)
        for k in range(6):
            a = math.tau * k / 6.0
            c = V((math.cos(a) * r * 0.5 * (k % 2 + 0.4), math.sin(a) * r * 0.5 * (k % 2 + 0.4), h - 0.03))
            s = r * kit.rng.uniform(0.3, 0.42)
            pts = [c + V((math.cos(a + math.tau * i / 3.0) * s, math.sin(a + math.tau * i / 3.0) * s, 0.0)) for i in range(3)]
            tip = c + V((0.0, 0.0, s * 0.9))
            for i in range(3):
                kit.face([pts[i], pts[(i + 1) % 3], tip], role, kit.rng.uniform(0.85, 1.2))


def ring(kit, p, level):
    """An iron ring hanging from a hook on a post: flat against a face that looks towards -y. size: radius."""
    if level < 2:
        return
    r = p.get("size", 0.16)
    with _at(kit, p):
        n = 8
        pts = [V((math.cos(math.tau * i / n) * r, -0.04, -r * 1.15 + math.sin(math.tau * i / n) * r * 1.25)) for i in range(n)]
        for i in range(n):
            kit.bar(pts[i], pts[(i + 1) % n], 0.03, 0.03, "iron", up=V((0, 1, 0)), caps=(False, False))
        kit.bar(V((0.0, 0.0, 0.1)), V((0.0, -0.06, 0.1)), 0.05, 0.05, "iron", up=UP)
        kit.bar(V((0.0, -0.04, 0.1)), V((0.0, -0.04, 0.0)), 0.03, 0.03, "iron", up=V((0, 1, 0)))


PARTS = {"anvil": anvil, "trough": trough, "bellows": bellows, "ingots": ingots, "sword_rack": sword_rack, "bucket": bucket,
         "tool_rack": tool_rack, "tongs_board": tongs_board, "hook_rod": hook_rod, "leaning_tools": leaning_tools,
         "brazier": brazier, "basket": basket, "ring": ring}
