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


# -- the market's stalls and goods ------------------------------------------------------------------------------
def _boards_box(kit, x0, x1, y0, y1, z0, z1, role="wood", width=0.16, faces="senw"):
    """A box of upright boards (its sides; top and bottom left out): every board its own tone, darker at its foot."""
    rng = kit.rng
    sides = {"s": (V((x0, y0, 0)), V((x1, y0, 0))), "e": (V((x1, y0, 0)), V((x1, y1, 0))),
             "n": (V((x1, y1, 0)), V((x0, y1, 0))), "w": (V((x0, y1, 0)), V((x0, y0, 0)))}
    for key in faces:
        a, b = sides[key]
        n = max(1, int(round((b - a).length / width)))
        for i in range(n):
            p0, p1 = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
            t = rng.uniform(0.86, 1.1)
            kit.face([V((p0.x, p0.y, z0)), V((p1.x, p1.y, z0)), V((p1.x, p1.y, z1 - rng.uniform(0, 0.01))), V((p0.x, p0.y, z1))],
                     role, t, [0.78, 0.78, 1.0, 1.0])


def _slab(kit, x0, x1, y0, y1, z0, z1, role="timber", planks=3, along_x=True):
    """A thick top of a few planks."""
    rng = kit.rng
    for i in range(planks):
        if along_x:
            a, b = y0 + (y1 - y0) * i / planks, y0 + (y1 - y0) * (i + 1) / planks
            kit.box((x0 + rng.uniform(-0.01, 0.01), a + 0.004, z0), (x1 + rng.uniform(-0.01, 0.01), b - 0.004, z1 + rng.uniform(-0.004, 0.004)),
                    role, rng.uniform(0.9, 1.1), skip="b")
        else:
            a, b = x0 + (x1 - x0) * i / planks, x0 + (x1 - x0) * (i + 1) / planks
            kit.box((a + 0.004, y0, z0), (b - 0.004, y1, z1), role, rng.uniform(0.9, 1.1), skip="b")


def _lump(kit, c, size, role, tone=1.0, sides=5, flat=0.7):
    """A small round thing (an apple, a loaf, a turnip): a ring of `sides` points and a top and bottom point."""
    rng = kit.rng
    sx, sy, sz = size
    turn = rng.uniform(0, math.tau)
    ring = [c + V((math.cos(turn + math.tau * i / sides) * sx, math.sin(turn + math.tau * i / sides) * sy, sz * 0.45)) for i in range(sides)]
    top, bot = c + V((0, 0, sz)), c + V((0, 0, sz * 0.02))
    for i in range(sides):
        j = (i + 1) % sides
        kit.face([ring[i], ring[j], top], role, tone * rng.uniform(0.95, 1.12), [0.9, 0.9, 1.08])
        kit.face([ring[j], ring[i], bot], role, tone * 0.7)


def stone_counter(kit, p, level):
    """A counter of stones under a plank top: size [length (x), depth (y), height], over: how far the top runs past."""
    ln, dp, h = p.get("size", (3.0, 0.5, 0.95))
    over = p.get("over", 0.07)
    top = p.get("top", 0.1)
    with _at(kit, p):
        x0, x1, y0, y1 = -ln / 2, ln / 2, -dp / 2, dp / 2
        if level == 0:
            kit.box((x0, y0, 0.0), (x1, y1, h), "stone", skip="b")
            return
        zt = h - top
        crs, lng = (0.2, 0.26), (0.26, 0.44)
        kit.masonry(lambda s, z: V((s, y0, z)), x0, x1, 0.0, zt, "stone", crs, lng)
        kit.masonry(lambda s, z: V((-s, y1, z)), -x1, -x0, 0.0, zt, "stone", crs, lng)
        kit.masonry(lambda s, z: V((x1, s, z)), y0, y1, 0.0, zt, "stone", crs, (dp * 0.9, dp * 1.1))
        kit.masonry(lambda s, z: V((x0, -s, z)), -y1, -y0, 0.0, zt, "stone", crs, (dp * 0.9, dp * 1.1))
        _slab(kit, x0 - over, x1 + over, y0 - over, y1 + over, zt, h, "timber", planks=2)


def stall(kit, p, level):
    """A boarded counter: size [length (x), depth (y), height], top: thickness of its top (it runs past by `over`)."""
    ln, dp, h = p.get("size", (1.8, 0.6, 0.9))
    over, top = p.get("over", 0.06), p.get("top", 0.07)
    with _at(kit, p):
        x0, x1, y0, y1 = -ln / 2, ln / 2, -dp / 2, dp / 2
        if level == 0:
            kit.box((x0, y0, 0.0), (x1, y1, h), "wood", skip="b")
            return
        _boards_box(kit, x0, x1, y0, y1, 0.0, h - top, "wood")
        _slab(kit, x0 - over, x1 + over, y0 - over, y1 + over, h - top, h, "timber", planks=2)
        kit.bar(V((x0, y0 - 0.02, 0.1)), V((x1, y0 - 0.02, 0.1)), 0.04, 0.09, "timber")  # a rail along its front


def table(kit, p, level):
    """A plank table on four legs: size [length (x), depth (y), height]."""
    ln, dp, h = p.get("size", (1.4, 0.7, 0.8))
    if level < 2:
        return
    with _at(kit, p):
        x0, x1, y0, y1 = -ln / 2, ln / 2, -dp / 2, dp / 2
        _slab(kit, x0, x1, y0, y1, h - 0.06, h, "timber", planks=3)
        for x in (x0 + 0.08, x1 - 0.08):
            for y in (y0 + 0.08, y1 - 0.08):
                kit.bar(V((x, y, 0.0)), V((x, y, h - 0.06)), 0.07, 0.07, "timber", up=V((0, 1, 0)))
        kit.bar(V((x0 + 0.08, y0 + 0.08, 0.2)), V((x1 - 0.08, y0 + 0.08, 0.2)), 0.04, 0.05, "timber")


def crate(kit, p, level):
    """A slatted crate: size [x, y, z], fill: apples | turnips | none (open, heaped) or a lid."""
    sx, sy, sz = p.get("size", (0.55, 0.42, 0.38))
    if level < 2:
        return
    fill = p.get("fill", "none")
    with _at(kit, p):
        x0, x1, y0, y1 = -sx / 2, sx / 2, -sy / 2, sy / 2
        _boards_box(kit, x0, x1, y0, y1, 0.0, sz, "wood", width=sz / 3.0)
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):  # corner battens
            kit.bar(V((x, y, 0.0)), V((x, y, sz + 0.005)), 0.045, 0.045, "timber", up=V((0, 1, 0)))
        for a, b in ((V((x0 + 0.03, y0 - 0.012, 0.03)), V((x1 - 0.03, y0 - 0.012, sz - 0.03))),
                     (V((x1 + 0.012, y0 + 0.03, 0.03)), V((x1 + 0.012, y1 - 0.03, sz - 0.03)))):
            kit.bar(a, b, 0.05, 0.02, "timber")
        if fill == "none":
            _slab(kit, x0 + 0.01, x1 - 0.01, y0 + 0.01, y1 - 0.01, sz - 0.02, sz + 0.02, "wood", planks=3)
            return
        role = {"apples": "apple", "turnips": "turnip", "bread": "bread"}.get(fill, fill)
        kit.face(_quad(x0 + 0.02, x1 - 0.02, y0 + 0.02, y1 - 0.02, sz - 0.04), "dark", 1.0)
        rng = kit.rng
        r = 0.07 if role != "bread" else 0.1
        nx, ny = max(2, int((sx - 0.06) / (2 * r))), max(2, int((sy - 0.06) / (2 * r)))
        for i in range(nx):
            for j in range(ny):
                c = V((x0 + 0.03 + (i + 0.5) * (sx - 0.06) / nx + rng.uniform(-0.01, 0.01),
                       y0 + 0.03 + (j + 0.5) * (sy - 0.06) / ny + rng.uniform(-0.01, 0.01), sz - 0.06 + rng.uniform(0, 0.03)))
                _lump(kit, c, (r, r, r * 1.7), role, sides=5)


def sack(kit, p, level):
    """A full sack tied at the neck, or open with grain showing: size [radius, height], open: bool."""
    r, h = p.get("size", (0.22, 0.48))
    if level < 2:
        return
    with _at(kit, p):
        rng = kit.rng
        sides = 7
        prof = [(0.0, 0.82), (h * 0.12, 1.0), (h * 0.5, 1.02), (h * 0.78, 0.7), (h * 0.88, 0.32)]
        if p.get("open"):
            prof = [(0.0, 0.85), (h * 0.15, 1.02), (h * 0.6, 1.0), (h * 0.8, 0.86), (h * 0.9, 0.92)]
        wob = [1.0 + rng.uniform(-0.08, 0.08) for _ in range(sides)]
        rings = [[V((math.cos(math.tau * i / sides) * r * k * wob[i], math.sin(math.tau * i / sides) * r * k * wob[i] * 0.88, z)) for i in range(sides)]
                 for z, k in prof]
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                kit.face([a[i], a[j], b[j], b[i]], "sack", rng.uniform(0.9, 1.08), [0.82, 0.82, 1.0, 1.0])
        last = rings[-1]
        if p.get("open"):
            kit.face([V((q.x * 0.95, q.y * 0.95, q.z - 0.01)) for q in last], "grain", 1.0)
            _lump(kit, V((0, 0, last[0].z - 0.03)), (r * 0.6, r * 0.55, 0.08), "grain", sides=5)
        else:
            tie = [V((q.x * 0.6, q.y * 0.6, h * 0.92)) for q in last]
            for i in range(sides):
                j = (i + 1) % sides
                kit.face([last[i], last[j], tie[j], tie[i]], "sack", 0.85)
            _lump(kit, V((0, 0, h * 0.9)), (r * 0.32, r * 0.3, h * 0.16), "sack", tone=1.05, sides=5)


def barrel(kit, p, level):
    """A barrel standing on end: size [radius, height], hoops of iron, a lid of boards."""
    r, h = p.get("size", (0.26, 0.62))
    if level < 2:
        return
    with _at(kit, p):
        sides = 9
        prof = [(0.0, 0.86), (h * 0.5, 1.0), (h, 0.86)]
        for (za, ka), (zb, kb) in zip(prof, prof[1:]):
            _round(kit, za, zb, r * ka, r * kb, "wood", sides=sides)
        for z in (h * 0.14, h * 0.86):
            k = 0.86 + 0.14 * (1.0 - abs(z - h / 2.0) / (h / 2.0))
            _round(kit, z - 0.025, z + 0.025, r * k + 0.012, r * k + 0.012, "iron", sides=sides)
        _round(kit, h, h + 0.005, r * 0.86, r * 0.84, "wood", top=1.0, top_role="timber_end", sides=sides)


def pot(kit, p, level):
    """A clay jug or pot: size [radius, height], neck: the neck's share of the radius."""
    r, h = p.get("size", (0.12, 0.3))
    neck = p.get("neck", 0.5)
    if level < 2:
        return
    with _at(kit, p):
        rng = kit.rng
        sides = 7
        prof = [(0.0, 0.6), (h * 0.42, 1.0), (h * 0.78, neck), (h * 0.92, neck * 0.92), (h, neck * 1.15)]
        rings = [[V((math.cos(math.tau * i / sides) * r * k, math.sin(math.tau * i / sides) * r * k, z)) for i in range(sides)] for z, k in prof]
        tone = rng.uniform(0.9, 1.08)
        for n, (a, b) in enumerate(zip(rings, rings[1:])):
            for i in range(sides):
                j = (i + 1) % sides
                kit.face([a[i], a[j], b[j], b[i]], "clay", tone * (0.85 if n == 0 else 1.0), [0.86, 0.86, 1.0, 1.0])
        kit.face([V((q.x * 0.8, q.y * 0.8, h - 0.02)) for q in rings[-1]], "dark", 1.0)


def loaves(kit, p, level):
    """Loaves of bread lying on something: count, spread [x, y], size: a loaf's length."""
    if level < 2:
        return
    n = p.get("count", 4)
    wx, wy = p.get("spread", (0.5, 0.3))
    ln = p.get("size", 0.26)
    with _at(kit, p):
        rng = kit.rng
        for i in range(n):
            c = V((rng.uniform(-wx / 2, wx / 2), rng.uniform(-wy / 2, wy / 2), 0.0))
            _lump(kit, c, (ln / 2, ln * 0.3, ln * 0.38), "bread", sides=6)


def scales(kit, p, level):
    """A balance: a post on a foot, a beam across, two pans hanging from it. size: the beam's length."""
    if level < 2:
        return
    w = p.get("size", 0.42)
    with _at(kit, p):
        kit.box((-0.09, -0.07, 0.0), (0.09, 0.07, 0.04), "timber")
        kit.bar(V((0, 0, 0.04)), V((0, 0, 0.46)), 0.025, 0.025, "brass", up=V((0, 1, 0)))
        kit.bar(V((-w / 2, 0, 0.42)), V((w / 2, 0, 0.42)), 0.022, 0.02, "brass")
        for sx in (-1.0, 1.0):
            x = sx * w * 0.46
            for dy in (-0.05, 0.05):
                kit.bar(V((x, 0, 0.41)), V((x, dy, 0.17)), 0.008, 0.008, "brass")
            _round(kit, 0.13, 0.17, 0.05, 0.085, "brass", sides=6, top=1.0)


def baskets(kit, p, level):
    """Round wicker baskets heaped with bread: count in a row along x, size [radius, height], gap."""
    if level < 2:
        return
    r, h = p.get("size", (0.18, 0.16))
    n = p.get("count", 2)
    with _at(kit, p):
        for i in range(n):
            x = (i - (n - 1) / 2.0) * (2 * r + p.get("gap", 0.06))
            with kit.place((x, 0.0, 0.0)):
                rim = _round(kit, 0.0, h, r * 0.8, r, "straw", sides=8)
                kit.face([V((q.x * 0.95, q.y * 0.95, h - 0.02)) for q in rim], "dark", 1.0)
                for k in range(4):
                    a = math.tau * k / 4.0 + 0.4
                    _lump(kit, V((math.cos(a) * r * 0.4, math.sin(a) * r * 0.4, h - 0.06)), (r * 0.45, r * 0.3, r * 0.5), p.get("fill", "bread"), sides=5)



def furnace(kit, p, level):
    """A smelter's furnace: a stone stack narrowing upwards on a square foot, an arched mouth at the front (-y) with
    embers glowing inside, a glowing throat at the top in an iron rim, iron bands round it.
    base: half width at the foot, top: half width at the top, height, mouth: [width, height]."""
    from building_kit import Arch
    hb, ht, h = p.get("base", 0.8), p.get("top", 0.5), p.get("height", 2.9)
    mw, mh = p.get("mouth", (0.6, 0.72))
    with _at(kit, p):
        if level == 0:
            kit.hexa(_quad(-hb, hb, -hb, hb, 0.0), _quad(-ht, ht, -ht, ht, h), "stone", var=0.0)
            return
        rng = kit.rng
        half = lambda z: hb + (ht - hb) * z / h
        sides = {"s": (V((0, -1, 0)), V((1, 0, 0))), "e": (V((1, 0, 0)), V((0, 1, 0))),
                 "n": (V((0, 1, 0)), V((-1, 0, 0))), "w": (V((-1, 0, 0)), V((0, -1, 0)))}
        L = 2.0 * hb
        for name, (n, a) in sides.items():
            point = lambda s, z, n=n, a=a: n * half(z) + a * ((s / L - 0.5) * 2.0 * half(z)) + UP * z
            holes = [Arch(L / 2.0, mw, 0.2, 0.2 + mh, 0.2)] if name == "s" else []
            kit.masonry(point, 0.0, L, 0.0, h - 0.18, "stone", (0.29, 0.35), (0.42, 0.6), openings=holes, proud=(0.025, 0.045), inset=0.045,
                        edge=0.5, tint=lambda s, z: 1.0 - 0.32 * max(0.0, (z - (h - 1.0)) / 1.0))  # sooty towards the top
            if holes:
                kit.arch(point, holes[0], "stone", depth=hb * 0.8, reveal="soot", fade=(0.8, 0.4))
                # the glowing inside: the back of the mouth, coals on its floor
                d = hb * 0.8
                back = lambda s, z: point(s, z) - n * d
                cols = [L / 2.0 - mw / 2.0 + mw * k / 6.0 for k in range(7)]
                spring = 0.2 + mh - mw / 2.0
                topz = lambda s: spring + math.sqrt(max(0.0, (mw / 2.0) ** 2 - (s - L / 2.0) ** 2))
                kit.face([back(c, 0.2) for c in cols] + [back(c, topz(c)) for c in reversed(cols)], "hearth_lit", 1.0,
                         [1.0] * 7 + [0.55] * 7)
                kit.face([point(cols[0], 0.2) - n * 0.02, point(cols[-1], 0.2) - n * 0.02, back(cols[-1], 0.2), back(cols[0], 0.2)], "ember", 0.9)
                for _k in range(7):
                    s = L / 2.0 + rng.uniform(-mw * 0.38, mw * 0.38)
                    c = point(s, 0.2) - n * rng.uniform(0.08, d * 0.8)
                    _lump(kit, c, (0.08, 0.07, 0.07), "ember" if rng.random() < 0.6 else "coal", rng.uniform(0.85, 1.15))
        for z in (0.95, 1.95):  # iron bands
            w = half(z) + 0.035
            ring = [V((-w, -w, z)), V((w, -w, z)), V((w, w, z)), V((-w, w, z)), V((-w, -w, z))]
            for a, b in zip(ring, ring[1:]):
                kit.bar(a, b, 0.1, 0.035, "iron", up=(b - a).cross(UP).normalized() * -1.0)
        # the top: an iron rim, the throat glowing inside it
        z = h - 0.18
        w, wi = ht + 0.06, ht - 0.12
        outer = _quad(-w, w, -w, w, z)
        inner = _quad(-wi, wi, -wi, wi, z + 0.16)
        rim = [V((q.x * (ht + 0.02) / w, q.y * (ht + 0.02) / w, z + 0.18)) for q in outer]
        for i in range(4):  # an open iron collar: its sides, its top sloping in to the throat
            j = (i + 1) % 4
            kit.face([outer[i], outer[j], rim[j], rim[i]], "iron", 0.85)
            kit.face([rim[i], rim[j], inner[j], inner[i]], "iron", 1.15)
            kit.face([inner[i], inner[j], V((inner[j].x, inner[j].y, z + 0.1)), V((inner[i].x, inner[i].y, z + 0.1))], "soot", 0.8)
        kit.face(_quad(-wi, wi, -wi, wi, z + 0.1), "ember", 1.0)
        for _k in range(5):
            _lump(kit, V((rng.uniform(-wi, wi) * 0.7, rng.uniform(-wi, wi) * 0.7, z + 0.08)), (0.09, 0.08, 0.08), "fire", rng.uniform(0.8, 1.1))


def heap(kit, p, level):
    """A heap of lumps (ore, charcoal): radius, height, role, lump: [min, max] size, count."""
    if level < 2:
        return
    r, h = p.get("radius", 0.6), p.get("height", 0.45)
    role = p.get("role", "ore")
    lo, hi = p.get("lump", (0.07, 0.13))
    with _at(kit, p):
        rng = kit.rng
        sides = 8
        base = [V((math.cos(math.tau * i / sides) * r, math.sin(math.tau * i / sides) * r * 0.85, 0.0)) for i in range(sides)]
        tip = V((0.0, 0.0, h * 0.82))
        for i in range(sides):
            kit.face([base[i], base[(i + 1) % sides], tip], role, rng.uniform(0.55, 0.75))
        for _k in range(p.get("count", 26)):
            a, d = rng.uniform(0, math.tau), r * math.sqrt(rng.random()) * 0.95
            c = V((math.cos(a) * d, math.sin(a) * d * 0.85, 0.0))
            c.z = max(0.0, h * 0.82 * (1.0 - d / r)) - 0.03
            s = rng.uniform(lo, hi)
            _lump(kit, c, (s, s * rng.uniform(0.8, 1.1), s * rng.uniform(0.7, 1.0)), role, rng.uniform(0.85, 1.2), sides=5)


# -- the yard workshops: sawmill, carpenter, stonemason ------------------------------------------------------
def _log(kit, a, b, r, tone=None):
    """A log from a to b: bark round, a cut end at each side."""
    kit.tube([a, a.lerp(b, 0.5) + V((0, 0, kit.rng.uniform(-0.01, 0.01))), b], r, "bark", sides=8,
             taper=kit.rng.uniform(0.85, 0.97), tone=tone, cap_role="timber_end")


def logs(kit, p, level):
    """A pile of logs along x: length, radius, rows: logs in each layer from the bottom ([4, 3, 2]); stakes at both
    ends hold it."""
    ln, r = p.get("length", 2.6), p.get("radius", 0.17)
    rows = p.get("rows", [4, 3, 2])
    if level == 0:
        with _at(kit, p):
            kit.box((-ln / 2, -rows[0] * r, 0.0), (ln / 2, rows[0] * r, len(rows) * r * 1.7), "bark", skip="b")
        return
    if level < 2:
        return
    rng = kit.rng
    with _at(kit, p):
        for k, n in enumerate(rows):
            z = r + k * r * 1.72
            for i in range(n):
                y = (i - (n - 1) / 2.0) * r * 2.0
                dx = rng.uniform(-0.12, 0.12)
                rr = r * rng.uniform(0.86, 1.06)
                _log(kit, V((-ln / 2 + dx, y, z)), V((ln / 2 + dx + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.03, 0.03), z)), rr)
        w = rows[0] * r
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                foot = V((sx * (ln / 2 - 0.3), sy * (w + 0.05), 0.0))
                kit.bar(foot, foot + V((0, sy * 0.06, len(rows) * r * 1.6 + 0.1)), 0.07, 0.07, "timber", up=V((1, 0, 0)))


def plank_stack(kit, p, level):
    """Sawn planks stacked in layers along x with sticks between the layers: size [length, width, layers]."""
    ln, w, layers = p.get("size", (2.4, 1.0, 5))
    layers = int(layers)
    if level == 0:
        with _at(kit, p):
            kit.box((-ln / 2, -w / 2, 0.0), (ln / 2, w / 2, 0.1 + layers * 0.09), "wood", skip="b")
        return
    if level < 2:
        return
    rng = kit.rng
    with _at(kit, p):
        z = 0.0
        for k in range(layers + 1):  # sticks under every layer
            for x in (-ln / 2 + 0.25, 0.0, ln / 2 - 0.25):
                kit.box((x - 0.04, -w / 2 - 0.03, z), (x + 0.04, w / 2 + 0.03, z + 0.05), "timber", 0.8, skip="b")
            z += 0.05
            if k == layers:
                break
            n = max(2, int(round(w / 0.22)))
            for i in range(n):
                y0 = -w / 2 + w * i / n + 0.006
                y1 = -w / 2 + w * (i + 1) / n - 0.006
                dx = rng.uniform(-0.06, 0.06) * (k + 1) / layers
                kit.box((-ln / 2 + dx, y0, z), (ln / 2 + dx - rng.uniform(0, 0.12), y1, z + 0.045), "wood",
                        rng.uniform(0.95, 1.22), skip="b")
            z += 0.045


def trestle(kit, p, level):
    """A sawhorse: two X-legged ends joined by a rail; length along x. size: [length, height], log: [length,
    radius] a log lying on it, saw: true a two-man saw stuck half way into the log, plank: [length, width] a plank."""
    ln, h = p.get("size", (1.6, 0.75))
    if level < 2:
        return
    with _at(kit, p):
        for sx in (-1.0, 1.0):
            x = sx * (ln / 2 - 0.15)
            for sy in (-1.0, 1.0):
                kit.bar(V((x, sy * 0.36, 0.0)), V((x, -sy * 0.08, h + 0.1)), 0.08, 0.08, "timber", up=V((1, 0, 0)))
        kit.bar(V((-ln / 2, 0.0, h - 0.04)), V((ln / 2, 0.0, h - 0.04)), 0.12, 0.1, "timber")
        top = h + 0.03
        if "log" in p:
            lg, r = p["log"]
            _log(kit, V((-lg / 2, 0.0, top + r)), V((lg / 2, 0.02, top + r)), r)
            if p.get("saw"):  # a long blade upright across the log, its teeth in a cut, a handle at each end
                x, d = p.get("saw_at", 0.25), r * 0.55
                blade = [V((x - 0.04, -0.85, top + r * 2 - d)), V((x + 0.04, 0.85, top + r * 2 - d)),
                         V((x + 0.04, 0.85, top + r * 2 + 0.13)), V((x - 0.04, -0.85, top + r * 2 + 0.2))]
                kit.face(blade, "steel", 0.9)
                kit.face([q + V((0.012, 0, 0)) for q in reversed(blade)], "steel", 0.8)
                for sy in (-1.0, 1.0):
                    c = V((x, sy * 0.92, top + r * 2 - d + 0.1))
                    kit.bar(c - V((0, 0, 0.22)), c + V((0, 0, 0.22)), 0.06, 0.06, "wood", up=V((1, 0, 0)))
                kit.box((x - 0.035, -0.03, top + r * 2 - d - 0.02), (x + 0.035, 0.03, top + r * 2 + 0.01), "dark", skip="b")
        if "plank" in p:
            pl, pw = p["plank"]
            kit.box((-pl / 2, -pw / 2, top), (pl / 2, pw / 2, top + 0.05), "wood", 1.15, skip="b")


def chopping_block(kit, p, level):
    """A stump to split wood on: radius, height; an axe stuck in it, chips round it."""
    r, h = p.get("radius", 0.3), p.get("height", 0.5)
    if level < 2:
        return
    with _at(kit, p):
        _round(kit, 0.0, h, r * 1.08, r, "bark", sides=8, top=1.0, top_role="timber_end", wobble=0.05)
        _tool(kit, V((0.45, -0.1, h + 0.45)), V((0.05, 0.0, h - 0.02)), "axe")
        rng = kit.rng
        for _k in range(8):
            a, d = rng.uniform(0, math.tau), rng.uniform(r * 1.3, r * 2.2)
            c = V((math.cos(a) * d, math.sin(a) * d, 0.0))
            kit.box(c + V((-0.06, -0.025, 0.0)), c + V((0.06, 0.025, 0.025)), "timber_end", rng.uniform(0.9, 1.1), skip="b")


def wheel(kit, p, level):
    """A cart wheel leaning on a wall behind it (+y): radius, a rim of `segments`, spokes, a hub."""
    r = p.get("radius", 0.55)
    if level < 2:
        return
    lean = math.radians(p.get("lean", 14.0))
    n = p.get("segments", 12)
    with _at(kit, p):
        c = V((0.0, math.sin(lean) * r, math.cos(lean) * r + 0.02))
        ax = V((0.0, math.cos(lean), -math.sin(lean)))  # the wheel's axle
        u, w = V((1, 0, 0)), ax.cross(V((1, 0, 0))).normalized()
        rim = [c + (u * math.cos(math.tau * k / n) + w * math.sin(math.tau * k / n)) * (r - 0.04) for k in range(n + 1)]
        for k in range(n):
            kit.bar(rim[k], rim[k + 1], 0.09, 0.07, "wood", up=ax, caps=(False, False))
        for k in range(0, n, 2):
            kit.bar(c, c + (rim[k] - c) * 0.95, 0.04, 0.04, "wood", up=ax, caps=(False, False))
        kit.tube([c - ax * 0.1, c + ax * 0.12], 0.1, "timber", sides=6)


def stone_blocks(kit, p, level):
    """Cut blocks stacked in layers: size: [x, y, z] of one block, rows: [[columns, rows], ...] from the bottom;
    role (stone)."""
    bx, by, bz = p.get("size", (0.5, 0.36, 0.3))
    rows = p.get("rows", [[3, 2], [2, 2], [1, 1]])
    role = p.get("role", "stone")
    if level == 0:
        with _at(kit, p):
            nx, ny = rows[0]
            kit.box((-nx * bx / 2, -ny * by / 2, 0.0), (nx * bx / 2, ny * by / 2, bz * len(rows)), role, skip="b")
        return
    if level < 2:
        return
    rng = kit.rng
    with _at(kit, p):
        for k, (nx, ny) in enumerate(rows):
            for i in range(nx):
                for j in range(ny):
                    c = V(((i - (nx - 1) / 2.0) * bx + rng.uniform(-0.03, 0.03), (j - (ny - 1) / 2.0) * by + rng.uniform(-0.02, 0.02), k * bz))
                    kit.block(c, (bx - 0.03, by - 0.03, bz - 0.005), role, yaw=rng.uniform(-0.06, 0.06), tone=rng.uniform(0.95, 1.15),
                              chamfer=0.02, jitter=0.006)


def stone_bench(kit, p, level):
    """The mason's banker: a heavy plank bench (size [length, depth, height]) with a block half dressed on it (the
    lower part rough and wide, the top cut back to a smaller square) and a mallet and chisel beside it."""
    ln, dp, h = p.get("size", (1.3, 0.7, 0.7))
    if level < 2:
        return
    with _at(kit, p):
        _slab(kit, -ln / 2, ln / 2, -dp / 2, dp / 2, h - 0.1, h, "timber", planks=3)
        for x in (-ln / 2 + 0.1, ln / 2 - 0.1):
            kit.box((x - 0.08, -dp / 2 + 0.05, 0.0), (x + 0.08, dp / 2 - 0.05, h - 0.1), "timber", 0.85, skip="b")
        kit.block(V((-0.1, 0.0, h)), (0.58, 0.48, 0.3), "stone", tone=1.05, chamfer=0.03, jitter=0.02)
        kit.block(V((-0.1, 0.0, h + 0.3)), (0.4, 0.34, 0.2), "stone", tone=1.25, chamfer=0.02, jitter=0.003)
        top = V((0.42, 0.12, h))
        kit.bar(top + V((0, 0, 0.06)), top + V((0.22, -0.06, 0.06)), 0.04, 0.04, "wood")  # mallet
        kit.box(top + V((-0.08, -0.07, 0.0)), top + V((0.02, 0.07, 0.11)), "wood", 1.1, skip="b")
        kit.bar(V((0.4, -0.18, h + 0.02)), V((0.62, -0.24, h + 0.02)), 0.025, 0.025, "steel")  # chisel
        rng = kit.rng
        for _k in range(10):  # chips under the bench
            c = V((rng.uniform(-ln / 2, ln / 2), rng.uniform(-dp, dp * 0.3), 0.0))
            s = rng.uniform(0.04, 0.08)
            _lump(kit, c, (s, s * 0.8, s * 0.5), "stone", rng.uniform(1.1, 1.3), sides=4)


def crane(kit, p, level):
    """A lifting tripod: three poles from feet `spread` out to an apex at `height`, a pulley, a rope down to a block
    hanging at `hang` (z of its foot) and its hauling end to the ground."""
    h, sp = p.get("height", 3.2), p.get("spread", 1.1)
    if level < 2:
        return
    with _at(kit, p):
        apex = V((0.0, 0.0, h))
        for k in range(3):
            a = math.radians(90 + 120 * k)
            foot = V((math.cos(a) * sp, math.sin(a) * sp, 0.0))
            kit.tube([foot, apex + (apex - foot).normalized() * 0.25], 0.07, "timber", sides=6, taper=0.8, cap_role="timber_end")
        kit.tube([apex - V((0.08, 0, 0.12)), apex + V((0.08, 0, -0.12))], 0.12, "wood", sides=8)
        zb = p.get("hang", 0.9)
        size = p.get("block", (0.55, 0.42, 0.4))
        kit.bar(apex - V((0, 0.0, 0.2)), V((0.0, 0.0, zb + size[2] + 0.22)), 0.03, 0.03, "sack", up=V((0, 1, 0)))
        for sx in (-1.0, 1.0):  # the sling
            kit.bar(V((0.0, 0.0, zb + size[2] + 0.22)), V((sx * size[0] * 0.45, 0.0, zb + size[2])), 0.03, 0.03, "sack", up=V((0, 1, 0)))
        kit.block(V((0.0, 0.0, zb)), size, "stone", tone=1.1, chamfer=0.03, jitter=0.008, skip_bottom=False)
        kit.bar(apex - V((0, 0.0, 0.2)), V((0.25, -sp * 0.75, 0.0)), 0.03, 0.03, "sack", up=V((0, 0, 1)))
        kit.box((0.15, -sp * 0.75 - 0.15, 0.0), (0.4, -sp * 0.75 + 0.1, 0.07), "sack", 0.9, skip="b")  # its coil


def leaning_boards(kit, p, level):
    """Boards leaning on a wall behind them (+y), side by side along x: count, length, width, lean (m at the foot)."""
    if level < 2:
        return
    n, ln, w = p.get("count", 5), p.get("length", 2.0), p.get("width", 0.22)
    rng = kit.rng
    with _at(kit, p):
        for i in range(n):
            x = (i - (n - 1) / 2.0) * (w + 0.03) + rng.uniform(-0.03, 0.03)
            lean = p.get("lean", 0.45) * rng.uniform(0.8, 1.15)
            l = ln * rng.uniform(0.85, 1.0)
            h = math.sqrt(l * l - lean * lean)
            foot, top = V((x, -lean, 0.0)), V((x + rng.uniform(-0.08, 0.08), -0.03 * i, h))
            kit.bar(foot + V((0, 0, 0.02)), top, w, 0.05, "wood", up=V((0, 1, 0)), tone=rng.uniform(0.95, 1.25))


PARTS = {"leaning_boards": leaning_boards, "logs": logs, "plank_stack": plank_stack, "trestle": trestle, "chopping_block": chopping_block, "wheel": wheel,
         "stone_blocks": stone_blocks, "stone_bench": stone_bench, "crane": crane,
         "furnace": furnace, "heap": heap, "anvil": anvil, "trough": trough, "bellows": bellows, "ingots": ingots, "sword_rack": sword_rack, "bucket": bucket,
         "tool_rack": tool_rack, "tongs_board": tongs_board, "hook_rod": hook_rod, "leaning_tools": leaning_tools,
         "brazier": brazier, "basket": basket, "ring": ring, "stone_counter": stone_counter, "stall": stall, "table": table,
         "crate": crate, "sack": sack, "barrel": barrel, "pot": pot, "loaves": loaves, "scales": scales, "baskets": baskets}
