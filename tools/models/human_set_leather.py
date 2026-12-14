"""The hero's leather set (D-396), read from concept-art/referencje/ref_czlowiek_skora_a.jpg and ref_czlowiek_skora_b.jpg.

build(smith, fig) lays the set round the bare figure as human_set_plate.build does (the same fig). The game's slots:
  Head   a green hood worn up, its point behind, a leather frame round the face;
  Chest  the hood's cowl over the shoulders (here and not on the head, so a hood over a breastplate does not run into
         the gorget), a cognac chest piece over a dark laced belly piece, layered pauldrons, bands round the
         sleeves, a wide belt with an iron buckle and two pouches, a knee-long split leather skirt with tan rims
         over a green apron in front and behind;
  Hands  bracers that widen towards the elbow with a strap at each end, dark gloves with a cognac patch on the
         back of the hand;
  Feet   tall boots with a wide folded-down cuff and a strap round the ankle, knee guards.
Leather lies closer to the figure than plate: gaps of 5-8 mm where plate keeps 9-15.
"""
import math

import numpy as np
from mathutils import Matrix, Vector

import human_mesh as hm
from human_mesh import curve
from human_plates import Grid, aim, both, flat_rays, level_rays, ring_rays
from human_set_plate import CHEST, MID, RING, TRUNK, X, Z, cos, sin, smooth


def build(s, fig):
    hood(s)
    made = jerkin(s, fig)
    shoulders(s, fig, made)
    waist(s, fig, made)
    arms(s, fig)
    legs(s, fig)


def flare(rays, grid, spread):
    """The grid with every column at least `spread` metres further out per metre it goes down (a skirt or a cuff
    that stands off what it hangs over instead of clinging to it)."""
    pts = [row[:] for row in grid.pts]
    for j in range(grid.cols):
        for i in range(1, grid.rows):
            o, d = Vector(rays[i][j][0]), Vector(rays[i][j][1]).normalized()
            above = (pts[i - 1][j] - Vector(rays[i - 1][j][0])).dot(Vector(rays[i - 1][j][1]).normalized())
            least = above + spread * max(0.0, rays[i - 1][j][0][2] - o.z)
            if (pts[i][j] - o).dot(d) < least:
                pts[i][j] = o + d * least
    return Grid(pts, grid.dirs)


def strip(a, b, width, way=(0.0, -1.0, 0.0), start=0.0):
    """Rays (straight forward from y = start, or along `way`) for a strip from (x, z) a to b, `width` across."""
    a, b = Vector((a[0], start, a[1])), Vector((b[0], start, b[1]))
    along = (b - a).normalized()
    across = along.cross(Vector(way)).normalized() * width / 2
    return [[(p + across * k, Vector(way)) for k in (-1, 0, 1)] for p in (a, b)]


def hood(s):
    """A cloth hood round the head, roomy, its top rising to a point a little behind; open in front from the brow to
    under the chin, the opening framed by the leather cap under it."""
    cols = both([0, 18, 37, 54, 72, 95, 120, 145, 165, 180])
    heights = [1.846, 1.825, 1.800, 1.772, 1.744, 1.690, 1.630, 1.572]
    tip = (0.0, 0.010)                          # where the point is, seen from above
    lean = lambda z: smooth((z - 1.70) / 0.14)  # how far the rows' middle goes toward the point
    # the sheet's half-widths by height as shares of the widest: across round the jaw and narrowing to the point from
    # the brow; front to back it narrows later (seen from the side the hood is deep, over the brow it reaches forward)
    side = curve([(1.572, 1.04), (1.62, 1.06), (1.66, 1.0), (1.70, 0.90), (1.74, 0.82), (1.78, 0.68), (1.80, 0.58), (1.825, 0.36), (1.846, 0.0)])
    ahead = curve([(1.572, 1.0), (1.70, 1.0), (1.74, 1.09), (1.78, 1.02), (1.80, 0.85), (1.825, 0.45), (1.846, 0.0)])
    behind = curve([(1.572, 1.10), (1.62, 1.08), (1.66, 1.02), (1.70, 1.0), (1.74, 1.0), (1.78, 0.95), (1.80, 0.82), (1.825, 0.45), (1.846, 0.0)])

    def wide(a, z):  # seen from above: an oval, longer than wide
        x, y = 0.124 * side(z), (0.134 * ahead(z) if abs(a) < 90 else 0.128 * behind(z))
        return ((abs(sin(a)) / max(x, 1e-4)) ** 2.2 + (abs(cos(a)) / max(y, 1e-4)) ** 2.2) ** (-1 / 2.2)

    rays, far = [], []
    for z in heights:
        c = Vector((tip[0] * lean(z), 0.004 + (tip[1] - 0.004) * lean(z), z))
        rays.append([(c, Vector((sin(a), -cos(a), 0.0))) for a in cols])
        far.append([wide(a, z) for a in cols])
    opening = lambda i, j: i >= 4 and abs(cols[j]) <= 54 and abs(cols[(j + 1) % len(cols)]) <= 54
    grid = s.fit(rays, gap=0.016, design=lambda i, j: far[i][j], cap=lambda i, j: 0.0 if i == 0 else 1.0, tree="head", closed=True,
                 keep=lambda i, j: not opening(i, j), on="head")
    frame = lambda i, j: (i >= 4 and abs(cols[j]) <= 72 and abs(cols[(j + 1) % len(cols)]) <= 72) or (i == 3 and abs(cols[j]) <= 54 and abs(cols[(j + 1) % len(cols)]) <= 54)
    s.plate("Head", "head", grid, look=lambda i, j: "cognac" if frame(i, j) else "hood", keep=lambda i, j: not opening(i, j), closed=True,
            thick=0.008, back=True)


def jerkin(s, fig):
    """The dark belly piece, laced in front, from under the chest to the hips; over its top the cognac chest piece
    with holes for the arms; the cowl over both. Returns what lies over the shoulders (for the pauldrons)."""
    depth = lambda a: abs(cos(a)) ** 1.5
    seam = curve([(0, 1.252), (20, 1.247), (42, 1.236), (66, 1.226), (90, 1.222), (114, 1.222), (138, 1.228), (160, 1.235), (180, 1.240)])
    lap = 0.040
    hs = [lambda a: seam(abs(a)) + lap, lambda a: seam(abs(a)), 1.165, 1.100, 1.045]
    belly = s.fit(level_rays(hs, TRUNK, MID), gap=lambda i, j: 0.005 + 0.005 * depth(TRUNK[j]), tree="chest", closed=True, smooth=1,
                  on=("spine", "chest", 0.5))

    def hung(o):
        p = hm.points(o)
        edge = np.array([seam(a) for a in np.degrees(np.arctan2(np.abs(p[:, 0] - MID[0]), MID[1] - p[:, 1]))])
        up = smooth((p[:, 2] - (edge - 0.045)) / 0.035)
        low = 0.5 * np.clip((1.14 - p[:, 2]) / 0.058, 0.0, 1.0)
        fig.blend(o, {"chest": up, "spine": (1.0 - up) * (1.0 - low), "root": (1.0 - up) * low})
    plack = s.plate("Chest", "spine", belly, look="hide", closed=True, rims=("first",), weights=hung)
    s.grow("belly", "chest", [plack])
    # the lacing: two eyelets either side of the middle, the cord crossing between them
    eyes = [(x, z) for z in (1.205, 1.140) for x in (-0.024, 0.024)]
    for (x0, z0), (x1, z1) in (((-0.024, 1.205), (0.024, 1.140)), ((0.024, 1.205), (-0.024, 1.140))):
        cord = s.fit(strip((x0, z0), (x1, z1), 0.010), gap=0.004, tree="belly", smooth=0)
        s.plate("Chest", "spine", cord, look="lace", thick=0.004, weights=hung)
    s.rivets("Chest", "spine", [(Vector((x, -s.reach((x, 0.0, z), (0, -1, 0), "belly", 0.4) - 0.001, z)), Vector((0.0, -1.0, 0.0))) for x, z in eyes],
             size=0.014, high=0.004, look="buckle", weights=hung)
    # the chest piece: rows as the breastplate's, closer to the figure
    hs = [lambda a: 1.462 + 0.030 * smooth((abs(a) - 126.0) / 18.0), 1.405, 1.325, lambda a: 1.245 if abs(a) == 90 else 1.290, lambda a: seam(abs(a))]
    bulge = (0.0, 0.3, 1.0, 1.0, 1.0)
    n = len(CHEST)
    keep = lambda i, j: i > 2 or not (min(abs(CHEST[j]), abs(CHEST[(j + 1) % n])) >= 60 and max(abs(CHEST[j]), abs(CHEST[(j + 1) % n])) <= 126)
    shell = s.fit(level_rays(hs, CHEST, MID), tree="belly", closed=True, smooth=1, keep=keep, on="chest",
                  gap=lambda i, j: 0.007 + bulge[i] * (0.003 * depth(CHEST[j]) + (0.003 if CHEST[j] == 0 else 0.0)))
    breast = s.plate("Chest", "chest", shell, look="cognac", keep=keep, closed=True, thick=0.007, rims=("first", "last", "left", "right"))
    s.grow("torso1", "belly", [breast])
    # the cowl: from round the neck (under the hood's edge) out over the shoulders and down onto the chest in a
    # soft point, lower in front than behind
    s.grow("bust1", "bust", [breast])
    cols = both([0, 30, 55, 90, 125, 152, 180])
    top = curve([(0, 1.548), (90, 1.572), (180, 1.566)])
    mid = curve([(0, 1.490), (90, 1.520), (180, 1.528)])
    low = curve([(0, 1.392), (30, 1.410), (55, 1.440), (90, 1.468), (125, 1.462), (152, 1.452), (180, 1.448)])
    reach = curve([(0, 0.168), (30, 0.164), (55, 0.160), (90, 0.168), (125, 0.158), (152, 0.160), (180, 0.160)])
    ring = lambda a, z, side, ahead, back: Vector((side * sin(a), 0.035 - (ahead if abs(a) < 90 else back) * cos(a), z))
    rows = [[ring(a, top(abs(a)), 0.100, 0.090, 0.105) for a in cols], [ring(a, mid(abs(a)), 0.136, 0.135, 0.140) for a in cols],
            [Vector((reach(abs(a)) * sin(a), 0.045 - reach(abs(a)) * cos(a), low(abs(a)))) for a in cols]]
    rays, design = aim((0.0, 0.045, 1.40), rows)
    grid = s.fit(rays, gap=0.008, design=design, tree="bust1", closed=True, smooth=0, on="chest")
    cowl = s.plate("Chest", "chest", grid, look="hood", closed=True, thick=0.010)
    return [breast, cowl]


ARM_SHARE = 0.4


def shoulders(s, fig, under):
    """A pauldron on each shoulder (a dome and a lame under it, as the plate ones but leather and a little smaller),
    a band round the sleeve under it."""
    s.grow("upper", "all", under)
    y0, z0 = 0.064, 1.386  # higher than the plate ones: on the sheet their tops reach 1.54
    xs = [0.152, 0.200, 0.252, 0.300, 0.338, 0.376]
    rad = [0.158, 0.172, 0.173, 0.145, 0.095, 0.030]
    edge = [66, 84, 100, 96, 92, 78]
    us = [-1.0, -0.92, -0.5, 0.0, 0.5, 0.92, 1.0]
    oval = lambda g: (abs(cos(g)) ** 2.8 + abs(sin(g) / 0.92) ** 2.8) ** (-1 / 2.8)
    rays = [[(Vector((x, y0, z0)), Vector((0.0, -sin(u * e), cos(u * e)))) for u in us] for x, e in zip(xs, edge)]
    dome = s.fit(rays, gap=0.010, design=lambda i, j: rad[i] * oval(us[j] * edge[i]), tree="upper", far=0.25, smooth=0, on=("chest", "arm_upper_l", 0.4))

    def worn(o):
        share = ARM_SHARE * smooth((np.abs(hm.points(o)[:, 0]) - 0.20) / 0.12)
        fig.blend(o, {"chest": 1.0 - share, "arm_upper_l": share})
    hang = dict(pair=True, weights=worn)
    s.plate("Chest", "chest", dome, look="cognac", thick=0.009, **hang)
    s.rivets("Chest", "chest", [dome.spot(1.6, j) for j in (1.5, 4.5)], size=0.016, high=0.006, look="buckle", **hang)
    up, length = fig.moved["arm_upper_l"], (fig.elbow - fig.shoulder).length
    lame = s.fit(ring_rays(fig.shoulder, fig.elbow, [0.088 / length, 0.162 / length], [-100, -52, 0, 52, 100], matrix=up),
                 gap=lambda i, j: (0.022, 0.016)[i], tree="arm", far=0.2, smooth=0, on="arm_upper_l")
    s.plate("Chest", "arm_upper_l", lame, look="cognac", rims=("last", "left", "right"), pair=True)
    band = s.fit(ring_rays(fig.shoulder, fig.elbow, [0.196 / length, 0.226 / length], RING, matrix=up), gap=0.005, tree="arm", far=0.2, closed=True, smooth=0,
                 on="arm_upper_l")
    s.plate("Chest", "arm_upper_l", band, look="hide", closed=True, thick=0.005, pair=True)


def waist(s, fig, under):
    """The belt, the green apron in front and behind, the split leather skirt over the apron's sides, the pouches."""
    hang, on = dict(other="spine", share=0.5), ("root", "spine", 0.5)
    s.grow("core1", "core", [o for o, _ in s.made["Chest"]])
    band = s.fit(level_rays([1.092, 1.018], TRUNK), gap=0.005, tree="core1", closed=True, smooth=0, upright=True, on=on)
    belt = s.plate("Chest", "root", band, look="hide", closed=True, thick=0.010, **hang)
    s.grow("belted", "core1", [belt])
    frame = s.fit(flat_rays([-0.040, -0.024, 0.024, 0.040], [1.086, 1.070, 1.040, 1.024]), gap=0.008, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", frame, look="buckle", keep=lambda i, j: (i, j) != (1, 1), **hang)
    tongue = s.fit(flat_rays([-0.024, 0.010], [1.060, 1.050]), gap=0.012, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", tongue, look="buckle", thick=0.005, **hang)
    end = s.fit(flat_rays([0.040, 0.100, 0.124], [lambda x: 1.080 - (0.013 if x > 0.11 else 0.0), lambda x: 1.032 + (0.013 if x > 0.11 else 0.0)]),
                gap=0.005, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", end, look="cognac", thick=0.005, **hang)

    thigh = {bone + side: "leg_upper" + side for side in ("_l", "_r") for bone in ("leg_lower", "leg_foot")}

    def hung(o):  # as the plate set's tabard: with the pelvis under the belt, with the skin nearest to it lower down
        z = hm.points(o)[:, 2]
        skin = fig.soft(o, thigh)
        free = smooth((0.95 - z) / 0.12)
        belt_share = 0.5 * smooth((z - 0.96) / 0.05)
        table = {bone: skin[:, k] * free for k, bone in enumerate(fig.bones)}
        table["spine"] = table["spine"] + (1.0 - free) * belt_share
        table["root"] = table["root"] + (1.0 - free) * (1.0 - belt_share)
        fig.blend(o, table)

    aprons = []
    xs = [-0.074, -0.040, 0.0, 0.040, 0.074]
    for way, plane, point, rise in ((-1.0, 0.150, 0.602, 0.65), (1.0, 0.168, 0.640, 0.40)):
        low = lambda x: point + rise * abs(x)
        cloth = s.fit(flat_rays(xs, [1.020, 0.880, 0.750, low], way), gap=0.006, tree="belted", smooth=1,
                      design=lambda i, j: plane if way < 0 or i > 0 else 0.0)
        aprons.append(s.plate("Chest", "root", cloth, look="hood", thick=0.006, back=way < 0, rims=("last", "left", "right"), weights=hung))
    s.grow("aproned", "belted", aprons)
    # the skirt: a front and a back panel on each side, split over the aprons, a tan rim along the hem and the
    # split; it widens on its way down so it stands off the thighs instead of wrapping them
    rows = [1.026, 0.935, 0.840, 0.750, lambda a: hem(a) + 0.024, lambda a: hem(a)]
    hem = lambda a: 0.664 + 0.016 * smooth((abs(a) - 30.0) / 50.0) - 0.006 * smooth((abs(a) - 110.0) / 50.0)
    panels = []
    for cols, rim, spread in (([25, 31, 48, 66, 84, 93], 0, 0.05), ([87, 104, 122, 140, 156, 168, 174], 5, 0.10)):  # rim: the column of cells along the split
        rays = level_rays(rows, cols, MID)
        tree = "aproned" if not panels else "skirt1"
        grid = s.fit(rays, gap=lambda i, j, more=0.004 * bool(panels): 0.006 + 0.004 * i + more, tree=tree, smooth=1)  # behind: room for the apron in a stride
        grid = flare(rays, grid, spread)
        look = lambda i, j, rim=rim: "hide_rim" if i == 4 or j == rim else "hide"
        panels.append(s.plate("Chest", "root", grid, look=look, thick=0.007, rims=("last", "left", "right"), pair=True, weights=hung))
        if len(panels) == 1:
            s.grow("skirt1", "aproned", panels)
    # pouches on the belt, over the skirt's top: a box hanging from the belt and a flap over its top
    s.grow("pouched", "belted", panels)
    for i, (gap, z0, z1, look, thick) in enumerate(((0.032, 1.070, 0.955, "hide", 0.028), (0.038, 1.080, 1.022, "cognac", 0.006))):
        box = s.fit(level_rays([z0, z1], [40, 50, 60], MID), gap=gap, tree="pouched", smooth=0, upright=True, on=on)
        s.plate("Chest", "root", box, look=look, thick=thick, pair=True, **hang)
        if i == 1:
            s.rivets("Chest", "root", [box.spot(0.75, 1.0)], size=0.012, high=0.004, look="buckle", pair=True, **hang)


def arms(s, fig):
    """Dark leather gloves with a cognac patch on the back of the hand; on the forearm a bracer wider at the elbow
    with its top in a point on the outer side, a strap round each end."""
    hand = fig.moved["hand_l"]
    lo = fig.moved["arm_lower_l"]
    length = (fig.wrist - fig.elbow).length
    glove = fig.spare("hand")
    hm.swell(glove, 0.006, fig.heat)
    s.loose("Hands", glove, "mitt", pair=True)
    s.grow("gloved", "arm", [glove])
    outer = lambda g: cos(g)
    top = lambda g: (0.040 + 0.030 * (1.0 - outer(g)) / 2.0) / length    # pointed toward the elbow on the outer side
    rows = [top, lambda g: top(g) + 0.020 / length, 0.130 / length, (length - 0.050) / length, (length - 0.012) / length]
    bracer = s.fit(ring_rays(fig.elbow, fig.wrist, rows, RING, matrix=lo), tree="gloved", far=0.2, closed=True, smooth=0, on="arm_lower_l",
                   gap=lambda i, j: (0.016, 0.013, 0.008, 0.006, 0.006)[i] + 0.002 * outer(RING[j]))
    shell = s.plate("Hands", "arm_lower_l", bracer, look="cognac", closed=True, thick=0.006, pair=True)
    s.rivets("Hands", "arm_lower_l", [bracer.spot(1.6, 0.0), bracer.spot(3.0, 0.0)], size=0.012, high=0.004, look="buckle", pair=True)
    s.grow("braced", "gloved", [shell])
    for a, b in ((0.150, 0.172), (length - 0.040, length - 0.016)):
        band = s.fit(ring_rays(fig.elbow, fig.wrist, [a / length, b / length], RING, matrix=lo), gap=0.004, tree="braced", far=0.2, closed=True, smooth=0,
                     on="arm_lower_l")
        s.plate("Hands", "arm_lower_l", band, look="hide", closed=True, thick=0.005, pair=True)
    patch = s.fit(ring_rays(fig.wrist, fig.knuckles, [0.10, 0.52, 0.92], [-80, -40, 0, 34], matrix=hand), gap=0.004, tree="gloved", far=0.12, smooth=0,
                  on="hand_l")
    s.plate("Hands", "hand_l", patch, look="cognac", thick=0.005, pair=True)
    s.rivets("Hands", "hand_l", [patch.spot(0.5, 0.6), patch.spot(0.5, 2.4)], size=0.010, high=0.004, look="buckle", pair=True)


def legs(s, fig):
    """Tall boots: the foot with a heel and a thick sole, a shaft close round the calf, a wide cuff folded down
    from under the knee with a notch in front, a strap with a buckle round the ankle; knee guards above."""
    ankle, knee = fig.ankle, fig.knee
    base = Vector((ankle.x, ankle.y, 0.0))
    turn = Matrix.Rotation(math.radians(fig.toe_out), 3, "Z")
    ahead = turn @ Vector((0.0, -1.0, 0.0))
    boot = fig.spare("foot")
    behind = lambda p: -((p - np.array(base)) @ np.array(ahead))
    hm.swell(boot, lambda p: 0.004 + 0.006 * smooth((p[:, 2] - 0.004) / 0.03) + 0.016 * smooth((behind(p) - 0.01) / 0.04) * smooth((0.09 - p[:, 2]) / 0.04),
             fig.heat)
    s.loose("Feet", boot, lambda f: "sole" if f.calc_center_median().z < 0.014 and f.normal.z < -0.5 else "boot_foot", pair=True)
    s.grow("booted", "leg", [boot])
    share = lambda z: (z - ankle.z) / (knee.z - ankle.z)
    axis = (ankle + Vector((0.0, 0.012, 0.0)), knee + Vector((0.0, 0.040, 0.0)))
    cols = [0, 30, 65, 105, 145, 180, -145, -105, -65, -30]
    shaft = s.fit(ring_rays(*axis, [share(0.355), share(0.250), share(0.160), share(0.100)], cols, up=(0, -1, 0)), gap=0.006, tree="booted", far=0.2,
                  closed=True, smooth=1, on="leg_lower_l")
    leg = s.plate("Feet", "leg_lower_l", shaft, look="boot", closed=True, thick=0.006, rims=(), pair=True, weights=fig.soft)  # soft leather: it bends over the instep in a kneel
    s.grow("shafted", "booted", [leg])
    # the cuff: its top lower behind (the back of the knee bends there), its lower edge with a notch in front
    up = lambda g: share(0.436 - 0.026 * smooth((abs(g) - 100.0) / 60.0))
    down = lambda g: share(0.300 + 0.036 * max(0.0, 1.0 - abs(g) / 28.0))
    rays = ring_rays(*axis, [up, lambda g: (up(g) + down(g)) / 2, down], cols, up=(0, -1, 0))
    cuff = s.fit(rays, gap=lambda i, j: (0.016, 0.014, 0.014)[i], tree="shafted", far=0.2, closed=True, smooth=0, on="leg_lower_l")
    s.plate("Feet", "leg_lower_l", cuff, look="boot_cuff", closed=True, thick=0.010, pair=True)
    # the ankle strap and its buckle on the outer side
    strap = s.fit(ring_rays(Vector((ankle.x, ankle.y + 0.010, 0.0)), knee, [0.090 / knee.z, 0.066 / knee.z], cols, up=(0, -1, 0)), gap=0.004, tree="booted",
                  far=0.2, closed=True, smooth=0, on="leg_foot_l")
    s.plate("Feet", "leg_foot_l", strap, look="hide", closed=True, thick=0.005, pair=True, weights=fig.soft)  # bends with the boot (a kneel stretches the instep)
    s.grow("strapped", "booted", [o for o, _ in s.made["Feet"]])
    c = Vector((ankle.x, ankle.y + 0.005, 0.078))
    rays = [[(c + Vector((0.0, w, h)), Vector((1.0, 0.0, 0.0))) for w in (-0.016, -0.006, 0.006, 0.016)] for h in (0.016, 0.006, -0.006, -0.016)]
    frame = s.fit(rays, gap=0.004, tree="strapped", far=0.25, smooth=0, on="leg_foot_l")
    s.plate("Feet", "leg_foot_l", frame, look="buckle", keep=lambda i, j: (i, j) != (1, 1), thick=0.006, pair=True, weights=fig.soft)
    # knee guard: a six-sided pad on the knee, a strap behind
    a, b = Vector((0.150, 0.016, 0.436)), Vector((0.134, 0.008, 0.598))
    cols = [-70, -35, 0, 35, 70]
    rows = [lambda g: 1.0 - 0.22 * (abs(g) / 70.0), 0.66, 0.34, lambda g: 0.22 * (abs(g) / 70.0)]
    pad = s.fit(ring_rays(a, b, rows, cols, up=(0, -1, 0)), gap=0.008, design=lambda i, j: 0.078 + 0.012 * cos(cols[j]) ** 2 - (0.008, 0.0, 0.0, 0.010)[i],
                tree="strapped", far=0.2, smooth=0)
    s.plate("Feet", "leg_lower_l", pad, look="cognac", thick=0.008, pair=True, weights=fig.soft)
    band = s.fit(ring_rays(ankle, knee, [share(0.520), share(0.494)], [100, 140, 180, -140, -100], up=(0, -1, 0)), gap=0.006, tree="leg", far=0.2, smooth=0)
    s.plate("Feet", "leg_lower_l", band, look="hide", thick=0.005, pair=True, weights=fig.soft)
