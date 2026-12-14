"""The hero's mage robe (D-397), read from concept-art/referencje/ref_czlowiek_szata_a.jpg and ref_czlowiek_szata_b.jpg.

build(smith, fig) lays the set round the bare figure as human_set_plate.build does (the same fig). The game's slots:
  Head   a violet mage's hat: a round brim tipped up in front, a crown that bends back and to the left into a
         drooping point, a gold band;
  Chest  an ivory robe with a violet front panel edged in gold, ivory sleeves to the wrist with turned-back
         violet cuffs, a violet sash wound round the waist (knotted on the left hip) under a narrow belt with a
         gold buckle, the robe's skirt to the middle of the shin split in front, at the sides and behind, a violet
         panel hanging in front to a point, a stiff violet shoulder mantle with a standing collar;
  Hands  brown gloves with a flared cuff under the sleeve's cuff, a gold band round the wrist;
  Feet   brown ankle-high boots with a wide folded-down cuff notched in front, a violet wrap round the ankle.
Cloth stands off the figure more than plate does: the skirt is cut wide (it is drawn as a bell from the sheet),
the sleeves keep a centimetre and a half, the mantle a few centimetres over the shoulders and the arms.
"""
import math

import numpy as np
from mathutils import Matrix, Vector

import human_mesh as hm
from human_mesh import curve
from human_plates import Grid, both, flat_rays, level_rays, ring_rays
from human_set_plate import CHEST, MID, RING, cos, sin, smooth


# loose cloth (gen_human.firm): what of a piece lies under this height in the T-pose gives against the ground and a
# hand leaning on it, so neither holds the figure up nor counts as cut: the skirt under the sash, the whole hat
# (gen_human.firm; a key "<slot>_t<N>" is for that shape only, a pair (below, above) also gives what is over a height)
SOFT = {"Chest": 0.95, "Head": 9.0, "Chest_t2": (0.95, 1.52), "Chest_x6": 9.0}  # and T2's hood, T6's tall collar


# the shapes the robe is laid in for its tiers (ref_czlowiek_szata_tiery.jpg); each build says what it gives the
# game under which name (gen_human.armour): "<Slot>_robe_t<N>" is worn from tier N up to the next shape
#   1  T1: a plain wool tunic to the ankle with wide sleeves and a rope belt, a soft cap, low shoes, bare hands
#   2  T2-T3: the coat with a soft hooded cape instead of the stiff mantle, a small hat with a low round crown (T2)
#   4  the sheet's robe: its pointed hat from T3 on, its gloves and boots from T2 on, the mantle from T4; extras
#      shown at one tier only: T5 a round amethyst clasp at the collar, T6 a tall stiff collar and big round clasps
STAGES = (1, 2, 4)
# the tiers' colours (gen_human.tier_colours, as PAL writes colours; T4 is PAL): ivory = the robe, violet = its front
# panel, mantle = the shoulder cape and collar, cuff = the sleeves' cuffs, gold = every border and the hat's band,
# felt = the hat, sash = the sash (T1: the rope), kid = gloves and belt, shoe / shoe_top = boots
TIER_LOOKS = {
    1: {"ivory": "a09484", "violet": "a09484", "mantle": "a09484", "cuff": "a09484", "gold": "8c7f70", "felt": "a89c8c",
        "sash": "bca67c", "kid": "8e6e58", "shoe": "8e6e58", "shoe_top": "8e6e58"},
    2: {"ivory": "d2c9b6", "violet": "c8bfac", "mantle": "d6cdbb", "cuff": "8f6753", "gold": "b8ad9a", "felt": "d6ccb8",
        "sash": "a898bf", "kid": "8a6250", "shoe": "a0785e", "shoe_top": "a0785e"},
    3: {"ivory": "c6b597", "violet": "ae93a6", "mantle": "ae93a6", "cuff": "ae93a6", "gold": "b8986f", "felt": "a68e9e",
        "sash": "93705b", "kid": "926652", "shoe": "a0765b", "shoe_top": "a0765b"},
    5: {"ivory": "666892", "violet": "8468ae", "mantle": "666892", "cuff": "76594e", "gold": "c09a6c", "felt": "7c6aa4",
        "sash": "8462a6", "kid": "6e5650", "shoe": "7a605a", "shoe_top": "7a605a", "gem": "a77cc4"},
    6: {"ivory": "6e5c78", "violet": "60506c", "mantle": "6c5a76", "cuff": "74625c", "gold": "c4c8ce", "felt": "7a6486",
        "sash": "8466a4", "kid": "6a5550", "shoe": "6e5c5a", "shoe_top": "6e5c5a", "clasp": "c4c8ce"},
}


def build(s, fig, stage):
    if stage == 1:
        cap(s)
        hands(s, fig)  # only for the sleeves to fit round: bare hands at T1
        under = robe(s, fig, plain=True)
        under += sleeves(s, fig, plain=True)
        mantle(s, fig, under, yoke=True)
        feet(s, fig, low=True)
        return {"Head": "t1", "Chest": "t1", "Feet": "t1"}
    if stage == 2:
        hat(s, low=True)
        hands(s, fig)
        under = robe(s, fig)
        under += sleeves(s, fig)
        mantle(s, fig, under, soft=True)
        feet(s, fig)
        return {"Head": "t2", "Chest": "t2"}
    hat(s)
    hands(s, fig)
    under = robe(s, fig)
    under += sleeves(s, fig)  # before the mantle, so that it keeps clear of the sleeves' tops
    mantle(s, fig, under)
    extras(s)
    feet(s, fig)
    return {"Head": "t3", "Chest": "t4", "Hands": "t2", "Feet": "t2", "Chest5": "x5", "Chest6": "x6"}


def frame(t):
    """The turn that carries +Z onto the direction t (rings round a bent axis keep their front in front)."""
    return Vector((0.0, 0.0, 1.0)).rotation_difference(Vector(t).normalized()).to_matrix()


def tube(path, cols):
    """A grid of rings round a path [(centre, half-width across, half-depth front to back)], first row first:
    each ring square to the path, column angle 0 in front (-Y), 90 to the figure's left; outward directions."""
    pts, dirs = [], []
    for k, (c, rx, ry) in enumerate(path):
        c = Vector(c)
        a = Vector(path[max(k - 1, 0)][0])
        b = Vector(path[min(k + 1, len(path) - 1)][0])
        turn = frame(a - b)  # the path runs from the tip down: up is from b to a
        row, out = [], []
        for g in cols:
            local = Vector((rx * sin(g), -ry * cos(g), 0.0))
            row.append(c + turn @ local)
            out.append((turn @ Vector((sin(g), -cos(g), 0.0))).normalized())
        pts.append(row)
        dirs.append(out)
    return Grid(pts, dirs)


def clear(s, grid, rows, gap, tree="head"):
    """The grid's points in `rows` moved out level from the middle of their row until they stand `gap` off the
    surface (a hat sits on the head, its brim round it)."""
    pts = [row[:] for row in grid.pts]
    for i in rows:
        mid = sum(pts[i], Vector()) / len(pts[i])
        for j, p in enumerate(pts[i]):
            d = Vector((p.x - mid.x, p.y - mid.y, 0.0))
            if d.length < 1e-6:
                continue
            o = Vector((mid.x, mid.y, p.z))
            need = s.reach(o, d, tree, 0.25) + gap
            if d.length < need:
                pts[i][j] = o + d.normalized() * need
    return Grid(pts, grid.dirs)


def hat(s, low=False):
    """The crown rises from the brim, leans back and to the left and droops into a point; the brim is a round disc
    tipped up in front and down behind; a gold band round the crown's foot. low: T2's small hat, a low round crown
    and a narrower, flatter brim."""
    cols = both([0, 30, 60, 90, 120, 150, 180])
    # (centre x, centre y, z, half-width, half-depth), the point first; measured on the sheet's three views
    path = [((0.122, 0.178, 1.800), 0.002, 0.002), ((0.108, 0.150, 1.830), 0.011, 0.011), ((0.078, 0.110, 1.856), 0.019, 0.019),
            ((0.044, 0.074, 1.866), 0.028, 0.030), ((0.020, 0.046, 1.850), 0.052, 0.058), ((0.012, 0.030, 1.825), 0.063, 0.070),
            ((0.006, 0.015, 1.800), 0.075, 0.082), ((0.002, 0.004, 1.775), 0.086, 0.094), ((0.0, -0.005, 1.750), 0.095, 0.104),
            ((0.0, -0.010, 1.718), 0.101, 0.110)]
    if low:  # ref_czlowiek_szata_tiery.jpg, T2: the crown about as tall as the face is from the brows to the hairline
        path = [((0.0, 0.004, 1.842), 0.002, 0.002), ((0.0, 0.003, 1.840), 0.040, 0.044), ((0.0, 0.0, 1.830), 0.068, 0.075),
                ((0.0, -0.003, 1.812), 0.086, 0.094), ((0.0, -0.006, 1.785), 0.095, 0.104), ((0.0, -0.008, 1.752), 0.099, 0.108),
                ((0.0, -0.010, 1.718), 0.101, 0.110)]
    crown = clear(s, tube(path, cols), range(2 if low else 4, len(path)), 0.010)
    s.plate("Head", "head", crown, look="felt", closed=True, thick=0.008, rims=())
    s.grow("hatted", "head", [o for o, _ in s.made["Head"]])
    foot = crown.pts[-2:]
    band = Grid([[p.lerp(q, 0.15) + d * 0.005 for p, q, d in zip(foot[0], foot[1], crown.dirs[-2])],
                 [q + d * 0.005 for q, d in zip(foot[1], crown.dirs[-1])]], crown.dirs[-2:])
    s.plate("Head", "head", band, look="gold", closed=True, thick=0.006)
    # the brim: from just inside the crown's foot to its edge, tipped (front up, back down), its edge turned up in front
    edge = lambda g: 1.688 + 0.028 * cos(g) - 0.002 * sin(g) ** 2 + 0.010 * max(0.0, cos(g)) ** 2  # tipped, drooping at the sides
    if low:
        edge = lambda g: 1.694 + 0.012 * cos(g) - 0.006 * sin(g) ** 2
    foot_z = lambda g: 1.712 + 0.006 * cos(g)
    ring = lambda r, g, z: Vector((r * sin(g), -0.010 - r * cos(g), z))
    wide = 0.170 if low else 0.198
    rows = [(wide, edge), (wide - 0.005, lambda g: edge(g) + 0.003), (0.5 * (wide + 0.098), lambda g: (edge(g) + foot_z(g)) / 2 + 0.004), (0.096, foot_z)]
    pts = [[ring(r, g, z(g)) for g in cols] for r, z in rows]
    up = [[Vector((0.0, 0.0, 1.0)) for _ in cols] for _ in rows]
    brim = clear(s, Grid(pts, [[Vector((sin(g), -cos(g), 0.0)) for g in cols] for _ in rows]), range(len(rows)), 0.010)
    s.plate("Head", "head", Grid(brim.pts, up), look="felt", closed=True, thick=0.010, back=True, rims=("first",))


def cap(s):
    """T1's soft cloth cap: a round crown snug over the skull whose loose top flops back and to the left, its edge
    turned up into a band round the head."""
    cols = both([0, 30, 60, 90, 120, 150, 180])
    path = [((0.070, 0.112, 1.772), 0.004, 0.004), ((0.058, 0.090, 1.795), 0.020, 0.020), ((0.036, 0.058, 1.818), 0.040, 0.042),
            ((0.014, 0.024, 1.826), 0.064, 0.068), ((0.004, 0.006, 1.812), 0.082, 0.090), ((0.0, -0.004, 1.788), 0.093, 0.102),
            ((0.0, -0.008, 1.758), 0.099, 0.108), ((0.0, -0.010, 1.722), 0.101, 0.110)]
    crown = clear(s, tube(path, cols), range(3, len(path)), 0.007)
    s.plate("Head", "head", crown, look="felt", closed=True, thick=0.007, rims=())
    s.grow("capped", "head", [o for o, _ in s.made["Head"]])
    foot = crown.pts[-2:]
    band = Grid([[p.lerp(q, 0.25) + d * 0.007 for p, q, d in zip(foot[0], foot[1], crown.dirs[-2])],
                 [q + d * 0.007 + Vector((0.0, 0.0, -0.012)) for q, d in zip(foot[1], crown.dirs[-1])]], crown.dirs[-2:])
    s.plate("Head", "head", band, look="felt", closed=True, thick=0.008)


def hung_weights(fig, top=1.0):
    """What hangs from the waist: with the pelvis under the belt, with the skin nearest to it lower down (the shin
    and the foot counted with the thigh)."""
    thigh = {bone + side: "leg_upper" + side for side in ("_l", "_r") for bone in ("leg_lower", "leg_foot")}

    def hung(o):
        z = hm.points(o)[:, 2]
        skin = fig.soft(o, thigh)
        free = smooth((0.95 - z) / 0.12)
        belt_share = 0.5 * smooth((z - 0.96) / 0.05)
        table = {bone: skin[:, k] * free for k, bone in enumerate(fig.bones)}
        table["spine"] = table["spine"] + (1.0 - free) * belt_share
        table["root"] = table["root"] + (1.0 - free) * (1.0 - belt_share)
        fig.blend(o, table)
    return hung


# the skirt as a bell, measured on the sheet: half-width, front and back from an axis 3 cm in front of the hips
SKIRT_Y = 0.0
SKIRT_X = curve([(1.035, 0.180), (0.95, 0.208), (0.85, 0.230), (0.75, 0.252), (0.65, 0.273), (0.55, 0.295), (0.45, 0.315), (0.38, 0.322)])
SKIRT_F = curve([(1.035, 0.130), (0.85, 0.148), (0.60, 0.156), (0.38, 0.162)])
SKIRT_B = curve([(1.035, 0.118), (0.95, 0.150), (0.90, 0.176), (0.74, 0.194), (0.62, 0.213), (0.50, 0.233), (0.42, 0.247), (0.38, 0.253)])
SLIT = 0.63  # the slits at the sides and behind run up to here


def bell(a, z):
    """How far the skirt stands from its axis at angle a (0 = front) and height z."""
    x, y = SKIRT_X(z), (SKIRT_F(z) if abs(a) < 90 else SKIRT_B(z))
    return ((abs(sin(a)) / x) ** 2.4 + (abs(cos(a)) / y) ** 2.4) ** (-1 / 2.4)


def robe(s, fig, plain=False):
    """The robe's body with the violet panel and the arm holes, the split skirt, the hanging front panel, the sash
    and the belt. Returns what lies over the shoulders and the chest (for the mantle). plain: T1's tunic, all of one
    cloth, closed in front and down to the ankles, a rope instead of the sash, no panel and no belt."""
    depth = lambda a: abs(cos(a)) ** 1.5
    # the body: from the neck to under the sash, the front panel down its middle
    cols = both([0, 13, 19, 30, 45, 60, 90, 126, 144, 162, 180])
    n = len(cols)
    hs = [lambda a: 1.500 - 0.012 * smooth((abs(a) - 20.0) / 60.0), 1.405, 1.325, lambda a: 1.245 if abs(a) == 90 else 1.290, 1.20, 1.12, 1.040]
    keep = lambda i, j: i > 2 or not (min(abs(cols[j]), abs(cols[(j + 1) % n])) >= 60 and max(abs(cols[j]), abs(cols[(j + 1) % n])) <= 126)
    look = lambda i, j: "violet" if max(abs(cols[j]), abs(cols[(j + 1) % n])) <= 13 else ("gold" if max(abs(cols[j]), abs(cols[(j + 1) % n])) <= 19 else "ivory")
    if plain:
        look = "ivory"
    shell = s.fit(level_rays(hs, cols, MID), tree="chest", closed=True, smooth=1, keep=keep, on=("spine", "chest", 0.5),
                  gap=lambda i, j: (0.006, 0.006, 0.008, 0.010, 0.014, 0.018, 0.018)[i] + 0.002 * depth(cols[j]))

    def worn(o):
        z = hm.points(o)[:, 2]
        up = smooth((z - 1.20) / 0.08)
        low = 0.5 * np.clip((1.12 - z) / 0.08, 0.0, 1.0)
        fig.blend(o, {"chest": up, "spine": (1.0 - up) * (1.0 - low), "root": (1.0 - up) * low})
    body = s.plate("Chest", "chest", shell, look=look, keep=keep, closed=True, thick=0.006, rims=("first",), weights=worn)
    s.grow("robed", "core", [body])

    # the skirt: a panel in front on either side from the opening to the side, one behind from side to side split up
    # the middle; gold along the hem, the front opening and the slits
    hung = hung_weights(fig)
    zs = [1.035, 0.95, 0.85, 0.75, SLIT, 0.55]
    hem = lambda a: 0.415 - 0.014 * smooth((abs(a) - 40.0) / 40.0) - 0.016 * smooth((abs(a) - 110.0) / 50.0)
    inner = lambda z: 0.100 + 0.022 * smooth((1.0 - z) / 0.5)  # the front opening's edge, x
    if plain:  # to the ankle, the two halves meeting in front (a slit from the hem up the shin)
        zs = [1.035, 0.95, 0.85, 0.75, SLIT, 0.52, 0.42]
        hem = lambda a: 0.250 - 0.010 * smooth((abs(a) - 40.0) / 40.0)
        inner = lambda z: 0.006
    rows = len(zs) + 2
    height = lambda i, a: zs[i] if i < len(zs) else (hem(a) + 0.032 if i == len(zs) else hem(a))

    def opening(z):  # the angle of the opening's edge at height z
        a = 20.0
        for _ in range(6):
            a = math.degrees(math.asin(min(0.99, inner(z) / bell(a, z))))
        return a
    front = []
    for i in range(rows):
        z0 = height(i, 30.0)
        a0 = opening(z0)
        front.append([a0, a0 + 4.0, 34.0, 50.0, 66.0, 80.0, 88.0, 92.0])
    back_cols = [92, 96, 110, 126, 142, 158, 170, 175, 180, -175, -170, -158, -142, -126, -110, -96, -92]

    def rays_of(colset):
        out = []
        for i in range(rows):
            angles = colset[i] if isinstance(colset[0], list) else colset
            out.append([(Vector((0.0, SKIRT_Y, height(i, a))), Vector((sin(a), -cos(a), 0.0))) for a in angles])
        return out

    def design_of(colset):
        def far(i, j):
            a = (colset[i] if isinstance(colset[0], list) else colset)[j]
            return bell(a, height(i, a))
        return far
    slit_row = zs.index(SLIT)
    f_rays = rays_of(front)
    f_grid = s.fit(f_rays, gap=0.010, design=design_of(front), tree="robed", smooth=1)
    f_look = lambda i, j: "gold" if j == 0 or i == rows - 2 or (j == 6 and i >= slit_row) else "ivory"
    if plain:
        f_look = "ivory"
    flap = s.plate("Chest", "root", f_grid, look=f_look, thick=0.006, rims=("last", "left", "right"), pair=True, weights=hung)
    b_rays = rays_of(back_cols)
    m = len(back_cols)
    split = lambda i, j: i >= slit_row and abs(back_cols[j]) >= 175 and abs(back_cols[(j + 1) % m]) >= 175
    b_grid = s.fit(b_rays, gap=0.010, design=design_of(back_cols), tree="robed", smooth=1, keep=lambda i, j: not split(i, j))
    def b_look(i, j):
        a, b = back_cols[j], back_cols[j + 1]
        edge = j in (0, m - 2) or (a * b > 0 and 170 <= abs(a) <= 175 and 170 <= abs(b) <= 175)
        return "gold" if i == rows - 2 or (i >= slit_row and edge) else "ivory"
    tail = s.plate("Chest", "root", b_grid, look="ivory" if plain else b_look,
                   keep=lambda i, j: not split(i, j), thick=0.006, rims=("last", "left", "right"), weights=hung)
    s.grow("skirted", "robed", [flap, tail])
    if plain:
        rope(s, fig, hung)
        return [body]

    # the violet panel hanging in front, to a point; a gold border all round
    xs = [-0.066, -0.054, -0.024, 0.0, 0.024, 0.054, 0.066]
    point = lambda x: 0.434 + 1.15 * abs(x)
    panel = s.fit(flat_rays(xs, [1.040, 0.95, 0.80, 0.65, lambda x: point(x) + 0.016, point], -1.0, start=SKIRT_Y),
                  gap=0.008, design=lambda i, j: 0.140 + 0.008 * min(i, 2), tree="skirted", smooth=1)
    p_look = lambda i, j: "gold" if j in (0, len(xs) - 2) or i == 4 else "violet"
    apron = s.plate("Chest", "root", panel, look=p_look, thick=0.006, back=True, rims=("last", "left", "right"), weights=hung)
    s.grow("panelled", "skirted", [apron])

    # the sash wound twice round, the belt over it, the knot and its two ends on the left hip
    hang, on = dict(other="spine", share=0.5), ("root", "spine", 0.5)
    trunk = both([0, 20, 42, 66, 90, 114, 138, 160, 180])
    band = s.fit(level_rays([1.078, 1.036, 0.996], trunk), gap=0.007, tree="panelled", closed=True, smooth=0, upright=True, on=on)
    sash = s.plate("Chest", "root", band, look="sash", closed=True, thick=0.010, **hang)
    s.grow("sashed", "panelled", [sash])
    belt = s.fit(level_rays([1.062, 1.034], trunk), gap=0.004, tree="sashed", closed=True, smooth=0, upright=True, on=on)
    strap = s.plate("Chest", "root", belt, look="kid", closed=True, thick=0.006, **hang)
    s.grow("belted", "sashed", [strap])
    buckle = s.fit(flat_rays([-0.024, -0.012, 0.012, 0.024], [1.068, 1.058, 1.038, 1.028]), gap=0.006, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", buckle, look="gold", keep=lambda i, j: (i, j) != (1, 1), thick=0.006, **hang)
    knot = s.fit(level_rays([1.060, 1.040, 1.016], [44, 52, 60, 68]), gap=lambda i, j: (0.018, 0.026, 0.016)[i], tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", knot, look="sash", thick=0.012, **hang)
    s.grow("knotted", "belted", [o for o, _ in s.made["Chest"][-1:]])
    for (x0, z0), (x1, z1), w in (((0.150, 1.020), (0.128, 0.858), 0.036), ((0.176, 1.018), (0.196, 0.880), 0.032)):
        a = math.degrees(math.atan2(x0, 0.14))
        way = (sin(a), -cos(a), 0.0)
        p0, p1 = Vector((x0, 0.0, z0)), Vector((x1, 0.0, z1))
        along = (p1 - p0).normalized()
        across = along.cross(Vector(way)).normalized() * w / 2
        rays = [[(p + across * k, Vector(way)) for k in (-1, 0, 1)] for p in (p0, p0.lerp(p1, 0.5), p1)]
        end = s.fit(rays, gap=0.006, tree="knotted", smooth=0, far=0.35)
        s.plate("Chest", "root", end, look="sash", thick=0.006, back=True, weights=hung)
    return [body]


def rope(s, fig, hung):
    """T1's rope belt: a thick cord twice round the waist, knotted on the left front, its two ends hanging to the
    thigh."""
    hang, on = dict(other="spine", share=0.5), ("root", "spine", 0.5)
    trunk = both([0, 20, 42, 66, 90, 114, 138, 160, 180])
    band = s.fit(level_rays([1.060, 1.044, 1.028], trunk), gap=lambda i, j: (0.006, 0.010, 0.006)[i], tree="skirted", closed=True, smooth=0,
                 upright=True, on=on)
    cord = s.plate("Chest", "root", band, look="sash", closed=True, thick=0.008, **hang)
    s.grow("roped", "skirted", [cord])
    knot = s.fit(level_rays([1.062, 1.046, 1.028], [22, 28, 34, 40]), gap=lambda i, j: (0.014, 0.020, 0.012)[i], tree="roped", smooth=0, on=on)
    s.plate("Chest", "root", knot, look="sash", thick=0.010, **hang)
    s.grow("knotted", "roped", [o for o, _ in s.made["Chest"][-1:]])
    for (x0, z0), (x1, z1) in (((0.070, 1.030), (0.062, 0.760)), ((0.088, 1.030), (0.098, 0.790))):
        a = math.degrees(math.atan2(x0, 0.14))
        way = (sin(a), -cos(a), 0.0)
        p0, p1 = Vector((x0, 0.0, z0)), Vector((x1, 0.0, z1))
        along = (p1 - p0).normalized()
        across = along.cross(Vector(way)).normalized() * 0.008
        rays = [[(p + across * k, Vector(way)) for k in (-1, 0, 1)] for p in (p0, p0.lerp(p1, 0.35), p0.lerp(p1, 0.7), p1)]
        end = s.fit(rays, gap=0.006, tree="knotted", smooth=0, far=0.35)
        s.plate("Chest", "root", end, look="sash", thick=0.012, weights=hung)


def cape_share(p):
    """How much of the upper arm the mantle (and what lies under it) goes with, by how far out a point lies."""
    return 0.45 * smooth((np.abs(p[:, 0]) - 0.22) / 0.12)


def under_cape(fig, o):
    """The skin's weights, but under the mantle the mantle's own: what it covers goes with it, so a raised arm does
    not push the sleeve's top out through it."""
    p = hm.points(o)
    skin = fig.soft(o)
    cape = np.zeros_like(skin)
    share = cape_share(p)
    cape[:, fig.bones.index("chest")] = 1.0 - share
    cape[:, fig.bones.index("arm_upper_l")] = share
    t = smooth((p[:, 2] - 1.29) / 0.06)[:, None]
    hm.set_weights(o, fig.bones, skin * (1.0 - t) + cape * t)


def mantle(s, fig, under, soft=False, yoke=False):
    """A stiff short cape over both shoulders and the top of the arms, open in front, with a standing collar that
    flares; gold along its hem, its front edges and the collar's top. Half of it, mirrored. soft: T2-T3's cape,
    closed at the throat and parting below, rounder and lower over the arms, a hood lying round the neck instead of
    the collar. yoke: T1's tunic over the shoulders, the mantle's cut lying close, of the tunic's cloth, closed in
    front, a darker seam along its edge."""
    s.grow("upper", "all", under)
    cols = [16, 20, 32, 48, 66, 84, 100, 116, 134, 156, 180]
    trunk = lambda z: Vector((0.0, 0.03, z))
    s0, e0 = Vector((0.232, 0.03, 1.400)), Vector((0.365, 0.04, 1.135))  # the left arm in the modelled pose

    def origin(p):  # the nearest point inside: on the trunk's axis or on the upper arm's
        t = trunk(min(max(p.z, 1.0), 1.6))
        u = max(0.0, min(1.0, (p - s0).dot(e0 - s0) / (e0 - s0).length_squared))
        a = s0.lerp(e0, u)
        return a if (p - a).length < (p - t).length else t
    hem_z = curve([(16, 1.180), (32, 1.200), (48, 1.228), (66, 1.282), (84, 1.318), (100, 1.312), (116, 1.296), (134, 1.276), (156, 1.262), (180, 1.258)])
    hem_r = curve([(16, 0.190), (32, 0.215), (48, 0.270), (66, 0.340), (84, 0.384), (100, 0.360), (116, 0.300), (134, 0.240), (156, 0.200), (180, 0.180)])
    mid_z = curve([(16, 1.380), (48, 1.408), (84, 1.432), (116, 1.418), (180, 1.395)])
    mid_r = curve([(16, 0.170), (48, 0.236), (84, 0.330), (116, 0.262), (180, 0.186)])
    top_z = curve([(16, 1.472), (48, 1.486), (84, 1.500), (134, 1.492), (180, 1.488)])
    top_r = curve([(16, 0.135), (48, 0.172), (84, 0.240), (134, 0.180), (180, 0.160)])
    neck_z = curve([(16, 1.505), (60, 1.540), (180, 1.548)])
    neck_r = curve([(16, 0.104), (90, 0.108), (180, 0.112)])
    at = lambda a, r, z: Vector((r * sin(a), 0.03 - r * cos(a), z))
    front = [cols[0]] * 6  # the front edge's angle per row, the neck first
    if soft:  # closed at the throat, parting into a V; the hem hangs lower over the arms and rounder at the back
        front = [3.0, 7.0, 15.0, 16.0, 16.0, 18.0]
        hem_z = curve([(3, 1.205), (18, 1.200), (32, 1.200), (48, 1.228), (66, 1.282), (84, 1.318), (100, 1.312), (116, 1.296), (134, 1.262),
                       (156, 1.240), (180, 1.232)])  # over the arm as the mantle's (the clips are checked with it)
        hem_r = curve([(3, 0.180), (16, 0.190), (32, 0.215), (48, 0.270), (66, 0.340), (84, 0.384), (100, 0.360), (116, 0.300), (134, 0.240),
                       (156, 0.204), (180, 0.186)])
    if yoke:
        front = [3.0] * 6
    row_cols = [[f] + [a for a in cols if a > f + 2.0] for f in front]
    row_cols = [rc[:1] + rc[-(len(cols) - 1):] for rc in row_cols]  # as many columns on every row
    rows = [[at(a, neck_r(a), neck_z(a)) for a in row_cols[0]], [at(a, top_r(a), top_z(a)) for a in row_cols[1]],
            [at(a, mid_r(a), mid_z(a)) for a in row_cols[2]],
            [at(a, 0.5 * (mid_r(a) + hem_r(a)) + 0.012, 0.5 * (mid_z(a) + hem_z(a) + 0.030)) for a in row_cols[3]],  # over the chest's swell
            [at(a, hem_r(a) - 0.004, hem_z(a) + 0.030) for a in row_cols[4]], [at(a, hem_r(a), hem_z(a)) for a in row_cols[5]]]
    rays, far = [], []
    for row in rows:
        rays.append([(origin(p), (p - origin(p)).normalized()) for p in row])
        far.append([(p - origin(p)).length for p in row])
    lift = 0.4 if yoke else 1.0  # the yoke lies closer
    grid = s.fit(rays, gap=lambda i, j: lift * (0.008 + 0.014 * smooth((cols[j] - 34.0) / 40.0)), design=lambda i, j: far[i][j] - (0.012 if yoke and i > 1 else 0.0),
                 tree="upper", far=0.45, smooth=1, on="chest")

    def worn(o):
        share = cape_share(hm.points(o))
        fig.blend(o, {"chest": 1.0 - share, "arm_upper_l": share})
    look = lambda i, j: "gold" if i == 4 or j == 0 else "mantle"
    if yoke:
        look = lambda i, j: "gold" if i == 4 else "ivory"
    cape = s.plate("Chest", "chest", grid, look=look, thick=0.008, back=True, rims=("first", "last", "left"), pair=True, weights=worn)
    if soft:
        hood(s, at, neck_r, neck_z, cape)
        return cape
    if yoke:
        return cape
    # the standing collar: up from the mantle's neck, flaring, open in front
    c_cols = [18, 24, 40, 64, 90, 120, 150, 180]
    low = lambda a: neck_z(a) - 0.010
    top = lambda a: 1.550 + 0.042 * smooth((a - 18.0) / 40.0)
    wide = lambda a, t: neck_r(a) * (1.0 - t) + (0.142 + 0.008 * smooth((a - 60.0) / 60.0)) * t
    pts = [[at(a, wide(a, 1.0), top(a)) for a in c_cols], [at(a, wide(a, 0.82), top(a) - 0.014) for a in c_cols], [at(a, wide(a, 0.0), low(a)) for a in c_cols]]
    dirs = [[Vector((sin(a), -cos(a), 0.0)) for a in c_cols] for _ in pts]
    axis = lambda p: Vector((0.0, 0.03, p.z))
    collar = s.fit([[(axis(p), d) for p, d in zip(row, way)] for row, way in zip(pts, dirs)], gap=0.006, tree="upper", far=0.3, smooth=0,
                   design=lambda i, j: (pts[i][j] - axis(pts[i][j])).length)  # off the neck and the trapezius behind
    stand = s.plate("Chest", "chest", collar, look=lambda i, j: "gold" if i == 0 or j == 0 else "mantle", thick=0.008, back=True,
                    rims=("first", "left"), pair=True)
    s.grow("mantled", "upper", [cape, stand])
    return cape


def hood(s, at, neck_r, neck_z, cape):
    """T2-T3's hood, down: a soft roll of cloth round the back and the sides of the neck over the cape, rising
    behind the head and coming low to the throat in front."""
    s.grow("caped", "upper", [cape])
    cols = [6, 20, 40, 64, 90, 120, 150, 180]
    rim = lambda a: 1.548 + 0.050 * smooth((a - 10.0) / 120.0)  # the hood's open edge
    rows = [(lambda a: neck_r(a) + 0.012, rim), (lambda a: neck_r(a) + 0.040 + 0.012 * smooth((a - 60.0) / 90.0), lambda a: rim(a) - 0.006),
            (lambda a: neck_r(a) + 0.062 + 0.020 * smooth((a - 60.0) / 90.0), lambda a: rim(a) - 0.050),
            (lambda a: neck_r(a) + 0.060 + 0.030 * smooth((a - 60.0) / 90.0), lambda a: neck_z(a) - 0.050 - 0.040 * smooth((a - 60.0) / 90.0))]
    pts = [[at(a, r(a), z(a)) for a in cols] for r, z in rows]
    axis = lambda p: Vector((0.0, 0.03, p.z))
    rays = [[(axis(p), (p - axis(p)).normalized()) for p in row] for row in pts]
    grid = s.fit(rays, gap=0.008, tree="caped", far=0.35, smooth=1, design=lambda i, j: (pts[i][j] - axis(pts[i][j])).length)
    s.plate("Chest", "chest", grid, look="mantle", thick=0.010, back=True, rims=("first", "left"), pair=True)


def extras(s):
    """What one tier adds to the T4 robe (ref_czlowiek_szata_tiery.jpg): T5 a round amethyst clasp at the mantle's
    throat; T6 a tall stiff collar standing behind the head over the mantle's own and big round silver clasps on
    the mantle's front and on the sash."""
    def boss(slot, x, z, r, tree, gem, on, bone, pair=False):
        """A round clasp standing out of what lies under it: a domed middle (the gem) in a ring."""
        ring = [k * 45.0 for k in range(8)]
        rows = [(0.002, 0.010), (0.55 * r, 0.008), (r, 0.004)]
        rays = [[(Vector((x + q * sin(g), 0.0, z + q * cos(g))), Vector((0.0, -1.0, 0.0))) for g in ring] for q, _ in rows]
        grid = s.fit(rays, gap=lambda i, j: rows[i][1], tree=tree, smooth=0, on=on, far=0.4, closed=True)
        mid = "gem" if gem else "clasp"
        s.plate(slot, bone, grid, look=lambda i, j: mid if i == 0 else "clasp", closed=True, thick=0.006, pair=pair)
    boss("Chest5", 0.0, 1.466, 0.026, "mantled", True, "chest", "chest")
    boss("Chest6", 0.084, 1.420, 0.026, "mantled", False, "chest", "chest", pair=True)  # the mantle's other half is its mirror
    for x in (-0.052, 0.052):
        boss("Chest6", x, 1.050, 0.030, "knotted", False, ("root", "spine", 0.5), "root")
    # the tall collar: from inside the mantle's collar up behind the head, flaring
    c_cols = [58, 76, 96, 120, 150, 180]
    at = lambda a, r, z: Vector((r * sin(a), 0.03 - r * cos(a), z))
    rows = [(lambda a: 0.190 + 0.020 * smooth((a - 60.0) / 60.0), lambda a: 1.612 + 0.034 * smooth((a - 58.0) / 60.0)),
            (lambda a: 0.168 + 0.010 * smooth((a - 60.0) / 60.0), lambda a: 1.598 + 0.020 * smooth((a - 58.0) / 60.0)),
            (lambda a: 0.140, lambda a: 1.560)]
    pts = [[at(a, r(a), z(a)) for a in c_cols] for r, z in rows]
    axis = lambda p: Vector((0.0, 0.03, p.z))
    grid = s.fit([[(axis(p), (p - axis(p)).normalized()) for p in row] for row in pts], gap=0.006, tree="mantled", far=0.3, smooth=0,
                 design=lambda i, j: (pts[i][j] - axis(pts[i][j])).length)
    s.plate("Chest6", "chest", grid, look=lambda i, j: "gold" if i == 0 or j == 0 else "mantle", thick=0.008, back=True,
            rims=("first", "left"), pair=True)


def hands(s, fig):
    """Brown gloves, a cuff flaring up the forearm, a gold band round the wrist."""
    lo = fig.moved["arm_lower_l"]
    length = (fig.wrist - fig.elbow).length
    glove = fig.spare("hand")
    hm.swell(glove, 0.005, fig.heat)
    s.loose("Hands", glove, "kid", pair=True)
    s.grow("gloved", "arm", [glove])
    rows = [(length - 0.080) / length, (length - 0.050) / length, (length - 0.020) / length, (length + 0.004) / length]
    cuff = s.fit(ring_rays(fig.elbow, fig.wrist, rows, RING, matrix=lo), tree="gloved", far=0.2, closed=True, smooth=0, on="arm_lower_l",
                 gap=lambda i, j: (0.018, 0.013, 0.009, 0.006)[i])
    flare = s.plate("Hands", "arm_lower_l", cuff, look="kid", closed=True, thick=0.006, pair=True)
    s.grow("cuffed", "gloved", [flare])
    band = s.fit(ring_rays(fig.elbow, fig.wrist, [(length - 0.024) / length, (length - 0.010) / length], RING, matrix=lo), gap=0.004, tree="cuffed",
                 far=0.2, closed=True, smooth=0, on="arm_lower_l")
    s.plate("Hands", "arm_lower_l", band, look="gold", closed=True, thick=0.005, pair=True)


def sleeves(s, fig, plain=False):
    """Ivory sleeves from under the mantle to over the glove's cuff, a little wider at the wrist; a turned-back violet
    cuff with gold edges and a notch on the outer side. They bend with the arm (the skin's weights). plain: T1's wide
    sleeves, flaring to the wrist, no cuff."""
    up, lo = fig.moved["arm_upper_l"], fig.moved["arm_lower_l"]
    upper, lower = (fig.elbow - fig.shoulder).length, (fig.wrist - fig.elbow).length
    arm = s.fit(ring_rays(fig.shoulder, fig.elbow, [0.15, 0.45, 0.70, 0.92, 1.17], RING, matrix=up), gap=0.012, tree="arm",
                far=0.2, closed=True, smooth=1)
    top_sleeve = s.plate("Chest", "arm_upper_l", arm, look="ivory", closed=True, thick=0.005, rims=(), pair=True,
                         weights=lambda o: under_cape(fig, o))
    s.grow("topped", "cuffed", [top_sleeve])  # the forearm's sleeve laps over the upper one at the elbow: no gap when it bends
    wide = (0.005, 0.016, 0.024, 0.030) if plain else (0.005, 0.013, 0.015, 0.016)
    fore = s.fit(ring_rays(fig.elbow, fig.wrist, [-0.13, 0.25, 0.55, (lower - 0.050) / lower], RING, matrix=lo), tree="topped", far=0.2, closed=True, smooth=1,
                 gap=lambda i, j: wide[i])
    sleeve = s.plate("Chest", "arm_lower_l", fore, look="ivory", closed=True, thick=0.005, rims=("last",), pair=True, weights=fig.soft)
    s.grow("sleeved", "cuffed", [sleeve])
    if plain:
        return [top_sleeve]
    top = lambda g: (lower - 0.118 + 0.040 * max(0.0, 1.0 - abs(g) / 40.0)) / lower
    rows = [top, lambda g: top(g) + 0.012 / lower, (lower - 0.058) / lower, (lower - 0.046) / lower]
    cuff = s.fit(ring_rays(fig.elbow, fig.wrist, rows, both([0, 20, 45, 90, 135, 180]), matrix=lo), tree="sleeved", far=0.2, closed=True, smooth=0,
                 gap=lambda i, j: (0.010, 0.010, 0.010, 0.010)[i])
    s.plate("Chest", "arm_lower_l", cuff, look=lambda i, j: "gold" if i in (0, 2) else "cuff", closed=True, thick=0.007, pair=True, weights=fig.soft)
    return [top_sleeve]


def feet(s, fig, low=False):
    """Ankle boots: the foot with a thin sole, a shaft to the middle of the calf under a wide folded-down cuff notched
    in front, a violet wrap round the ankle. low: T1's plain shoes, the foot only."""
    ankle, knee = fig.ankle, fig.knee
    boot = fig.spare("foot")
    hm.swell(boot, lambda p: 0.004 + 0.004 * smooth((p[:, 2] - 0.004) / 0.03), fig.heat)
    s.loose("Feet", boot, lambda f: "sole" if f.calc_center_median().z < 0.012 and f.normal.z < -0.5 else "shoe", pair=True)
    s.grow("booted", "leg", [boot])
    if low:
        return
    share = lambda z: (z - ankle.z) / (knee.z - ankle.z)
    axis = (ankle + Vector((0.0, 0.012, 0.0)), knee + Vector((0.0, 0.040, 0.0)))
    cols = [0, 30, 65, 105, 145, 180, -145, -105, -65, -30]
    shaft = s.fit(ring_rays(*axis, [share(0.300), share(0.230), share(0.160), share(0.100)], cols, up=(0, -1, 0)), gap=0.008, tree="booted", far=0.2,
                  closed=True, smooth=1, on="leg_lower_l")
    leg = s.plate("Feet", "leg_lower_l", shaft, look="shoe_top", closed=True, thick=0.006, rims=(), pair=True, weights=fig.soft)
    s.grow("shafted", "booted", [leg])
    up = lambda g: share(0.385 - 0.040 * max(0.0, 1.0 - abs(g) / 26.0))
    down = lambda g: share(0.262)
    rays = ring_rays(*axis, [up, lambda g: (up(g) + down(g)) / 2, down], cols, up=(0, -1, 0))
    cuff = s.fit(rays, gap=lambda i, j: (0.030, 0.027, 0.024)[i], tree="shafted", far=0.2, closed=True, smooth=0, on="leg_lower_l")
    s.plate("Feet", "leg_lower_l", cuff, look="shoe_top", closed=True, thick=0.010, pair=True, weights=fig.soft)
    wrap = s.fit(ring_rays(*axis, [share(0.186), share(0.152), share(0.118)], cols, up=(0, -1, 0)), gap=0.005, tree="shafted", far=0.2, closed=True,
                 smooth=0, on="leg_lower_l")
    s.plate("Feet", "leg_lower_l", wrap, look="sash", closed=True, thick=0.006, pair=True, weights=fig.soft)
