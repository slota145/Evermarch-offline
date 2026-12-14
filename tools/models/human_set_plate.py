"""The hero's plate set (D-382), read from concept-art/referencje/ref_czlowiek_plyty_a.jpg and ref_czlowiek_plyty_b.jpg.

build(smith, fig) lays the set round the bare figure as it stands in the pose it was modelled in (arms lowered and
away from the body). The game's slots:
  Head   an open helmet: bowl, comb, brow band with a nasal, cheek plates;
  Chest  breast and back plate, belly plate, gorget, shoulder straps, pauldrons with a standing flange and two
         lames, belt with a buckle, tabard, three tassets on each hip;
  Hands  elbow cops, vambraces, gauntlets (leather gloves under a cuff, a hand plate and finger lames);
  Feet   knee cops with wings, greaves, leather boots under sabatons.
Heights and widths are the sheet's, in metres; where a plate would cut into the figure it stands a gap off instead.

fig: shoulder, elbow, wrist, knuckles (joints of the left arm in the T-pose), fingers (their length), knee, ankle,
toe_out (degrees), moved {bone: how it moves from the T-pose to the modelled pose}, heat (the dense skin: weights
and normals), spare(name) -> the left "hand" or "foot" of the body as an object of its own, soft(object, fold)
(hangs an object on the bones of the skin nearest to its points; fold {bone: the bone that takes its share};
gives the shares back, points x bones), blend(object, {bone: share per point}), bones (their names).
"""
import math

import numpy as np
from mathutils import Matrix, Vector

import human_mesh as hm
from human_mesh import curve
from human_plates import Grid, aim, both, flat_rays, level_rays, ring_rays

X, Z = Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))
TRUNK = both([0, 20, 42, 66, 90, 114, 138, 160, 180])  # columns of what goes round the waist and the hips
CHEST = both([0, 20, 42, 60, 90, 126, 144, 162, 180])  # and round the chest: 60 and 126 are where the arm's hole ends
RING = [0, 45, 90, 135, 180, -135, -90, -45]           # columns of what goes round a limb
MID = (0.0, 0.012)                                     # the trunk's upright axis


def sin(degrees):
    return math.sin(math.radians(degrees))


def cos(degrees):
    return math.cos(math.radians(degrees))


ARM_SHARE = 0.4  # how far a pauldron's outer side goes with the arm


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# the shapes the set is laid in for its tiers (ref_czlowiek_plyty_tiery.jpg, D-401); each build says what it gives
# the game under which name (gen_human.armour): "<Slot>_plate_t<N>" is worn from tier N up to the slot's next shape
#   1  T1: a quilted coat to the thighs with a standing collar and toggles, a belt, an open bowl helmet, plain
#      pauldrons, leather gloves with flared cuffs, boots with a folded cuff
#   2  T2: a breastplate over the coat, the helmet with its brow plate and comb, pauldrons with lames, vambraces
#      over the coat's sleeves and leather gloves, the greaves and sabatons from here on
#   3  the sheet's set from T3 on; T6 adds a crest on the helmet
STAGES = (1, 2, 3)
# what gives (gen_human.firm): the coat's skirt, T2's padded collar over the breastplate, T6's crest
SOFT = {"Chest_t1": 1.0, "Chest_t2": (1.0, 1.49), "Head_x6": 9.0}
# the tiers' colours (gen_human.tier_colours, as PAL writes colours; T4 is PAL): steel = every plate, trim = their
# rims and the crest, quilt = the coat, glove = the gloves, tabard / tabard_trim, leather / strap = belt and straps,
# buckle, boot / boot_cuff / boot_foot = T1's boots
TIER_LOOKS = {
    1: {"steel": "a1a0a0", "trim": "a1a0a0", "leather": "8e6c57", "strap": "93735e", "quilt": "96735c", "glove": "99715c",
        "buckle": "a1a0a0", "boot": "8a6956", "boot_cuff": "8b6a58", "boot_foot": "8a6956"},
    2: {"steel": "a8a8a9", "trim": "a8a8a9", "leather": "8e6c57", "strap": "93735e", "quilt": "a07c66", "glove": "95705f",
        "buckle": "a8a8a9"},
    3: {"steel": "a59c93", "trim": "857c74", "leather": "8a7466", "strap": "917b6d", "tabard": "8f9496", "tabard_trim": "8f9496",
        "glove": "7a6a5e", "buckle": "a59c93", "cloth": "7e7066"},
    5: {"steel": "aeb3b7", "trim": "c3a66e", "leather": "8e7363", "strap": "96796a", "tabard": "a3504c", "tabard_trim": "c3a66e",
        "glove": "6e5f56", "buckle": "c3a66e"},
    6: {"steel": "6f7174", "trim": "caad72", "leather": "847062", "strap": "8c7669", "tabard": "8c3f3d", "tabard_trim": "caad72",
        "glove": "5e524c", "buckle": "caad72", "cloth": "605a58"},
}


def build(s, fig, stage=3):
    if stage == 1:
        helmet(s, plain=True)
        under = gambeson(s, fig)
        shoulders(s, fig, under, kind="plain", arm="quilted")
        arms(s, fig, kind="gloves", arm="quilted")
        import human_set_leather
        human_set_leather.legs(s, fig, shape="boots")
        return {"Head": "t1", "Chest": "t1", "Hands": "t1", "Feet": "t1"}
    if stage == 2:
        helmet(s)
        worn = sleeves(s, fig, thin=True)
        made = cuirass(s, fig, gorget=False, skirt=lambda tree: quilt_skirt(s, fig, tree))
        made += [collar(s, "torso1")] + worn
        shoulders(s, fig, made, kind="lames", arm="quilted")
        arms(s, fig, kind="vambrace", arm="quilted")
        legs(s, fig)
        return {"Head": "t2", "Chest": "t2", "Hands": "t2", "Feet": "t2"}
    helmet(s)
    crest(s)
    made = cuirass(s, fig)
    shoulders(s, fig, made)
    skirt(s, fig)
    arms(s, fig)
    legs(s, fig)
    return {"Chest": "t3", "Hands": "t3", "Head6": "x6"}


def quilt_skirt(s, fig, tree):
    """The quilted coat's skirt from under the belt to the thighs, split at the sides and in front."""
    from human_set_leather import split_skirt
    return split_skirt(s, fig, tree, 1.060, lambda a: 0.660 + 0.012 * smooth((abs(a) - 60.0) / 60.0), "quilt", front=2, more=0.004)


def collar(s, tree):
    """The coat's standing collar round the neck."""
    cols = both([0, 30, 60, 90, 120, 150, 180])
    rows = [[Vector((r * sin(a), 0.030 - r * cos(a) * (1.18 if abs(a) < 90 else 1.0), z)) for a in cols] for r, z in ((0.074, 1.560), (0.084, 1.500))]
    axis = lambda p: Vector((0.0, 0.030, p.z))
    grid = s.fit([[(axis(p), (p - axis(p)).normalized()) for p in row] for row in rows], gap=0.010, tree=tree, far=0.3, smooth=0, closed=True,
                 design=lambda i, j: (rows[i][j] - axis(rows[i][j])).length, on="chest")
    return s.plate("Chest", "chest", grid, look="quilt", closed=True, thick=0.008, rims=("first",))


def sleeves(s, fig, thin=False):
    """The coat's padded sleeves from the shoulder to the wrist; they bend with the arm (the skin's weights). The
    surface "quilted" is the arm with them, for what lies over them (pauldrons, vambraces, gloves' cuffs). thin: T2's,
    the upper sleeve closer under the breastplate (thicker, it cut into it in a swing) and none on the forearm."""
    up, lo = fig.moved["arm_upper_l"], fig.moved["arm_lower_l"]
    lower = (fig.wrist - fig.elbow).length
    arm = s.fit(ring_rays(fig.shoulder, fig.elbow, [0.06, 0.40, 0.75, 1.10], RING, matrix=up), gap=lambda i, j: ((0.006, 0.008, 0.009, 0.009) if thin else (0.010, 0.014, 0.014, 0.012))[i],
                tree="arm", far=0.2, closed=True, smooth=1)
    top = s.plate("Chest", "arm_upper_l", arm, look="quilt", closed=True, thick=0.006, rims=(), pair=True, weights=fig.soft)
    s.grow("topped", "arm", [top])
    if thin:  # the vambrace covers the forearm: no sleeve under it (the two together lifted the arm off the ground)
        s.grow("quilted", "arm", [top])
        return [top]
    fore = s.fit(ring_rays(fig.elbow, fig.wrist, [-0.12, 0.30, 0.65, (lower - 0.030) / lower], RING, matrix=lo), tree="topped", far=0.2, closed=True,
                 smooth=1, gap=lambda i, j: (0.012, 0.012, 0.010, 0.007)[i])
    sleeve = s.plate("Chest", "arm_lower_l", fore, look="quilt", closed=True, thick=0.006, rims=("last",), pair=True, weights=fig.soft)
    s.grow("quilted", "arm", [top, sleeve])
    return [top, sleeve]


def gambeson(s, fig):
    """T1: the quilted coat: a body closed in front with four toggles, sleeves, a standing collar, a skirt to the
    thighs and the belt over it. Returns what lies over the shoulders (for the pauldrons)."""
    n = len(CHEST)
    hs = [lambda a: 1.480 + 0.020 * smooth((abs(a) - 126.0) / 18.0), 1.405, 1.325, lambda a: 1.245 if abs(a) == 90 else 1.290, 1.200, 1.110, 1.040]
    keep = lambda i, j: i > 2 or not (min(abs(CHEST[j]), abs(CHEST[(j + 1) % n])) >= 60 and max(abs(CHEST[j]), abs(CHEST[(j + 1) % n])) <= 126)
    depth = lambda a: abs(cos(a)) ** 1.5
    shell = s.fit(level_rays(hs, CHEST, MID), tree="chest", closed=True, smooth=1, keep=keep, on=("spine", "chest", 0.5),
                  gap=lambda i, j: (0.010, 0.012, 0.014, 0.014, 0.014, 0.016, 0.018)[i] + 0.003 * depth(CHEST[j]))

    def worn(o):
        z = hm.points(o)[:, 2]
        up = smooth((z - 1.20) / 0.08)
        low = 0.5 * np.clip((1.12 - z) / 0.08, 0.0, 1.0)
        fig.blend(o, {"chest": up, "spine": (1.0 - up) * (1.0 - low), "root": (1.0 - up) * low})
    body = s.plate("Chest", "chest", shell, look="quilt", keep=keep, closed=True, thick=0.008, rims=("first",), weights=worn)
    s.grow("torso1", "core", [body])
    neck = collar(s, "torso1")
    arms_of = sleeves(s, fig)
    for z in (1.430, 1.345, 1.260, 1.175):
        toggle = s.fit(flat_rays([-0.030, 0.0, 0.030], [z + 0.008, z - 0.008]), gap=0.004, tree="torso1", smooth=0, far=0.35)
        s.plate("Chest", "chest", toggle, look="strap", thick=0.006, weights=worn)
    skirt = quilt_skirt(s, fig, "torso1")
    belt(s, [body] + skirt)
    return [body, neck] + arms_of


def crest(s):
    """T6: a tall fin along the helmet's comb, from over the brow to the back of the bowl."""
    path = [(0, 1.770), (0, 1.800), (0, 1.822), (180, 1.800), (180, 1.764), (180, 1.724)]
    high = [0.020, 0.050, 0.062, 0.052, 0.030, 0.010]
    widest, top = 1.690, 1.822
    pts, dirs = [], []
    for (a, z), h in zip(path, high):
        y = (0.120 if a == 0 else 0.108) * (1.0 - min(1.0, max(0.0, (z - widest) / (top - widest))) ** 2.4) ** (1 / 2.4)
        p = Vector((0.0, -y if a == 0 else y, z))
        n = (p - Vector((0.0, 0.0, 1.70))).normalized()
        pts.append([p + X * 0.008 - n * 0.006, p + n * (h + 0.016), p - X * 0.008 - n * 0.006])
        dirs.append([n, n, n])
    s.plate("Head6", "head", Grid(pts, dirs), look="trim", rims=("first", "last"), thick=0.004)


def helmet(s, plain=False):
    """A bowl with a comb, cheek plates that close in toward the chin and a short tail; over the open face a brow
    plate that stands proud of the bowl and runs down into a point over the nose. plain: T1's open bowl alone."""
    widest, top, brow = 1.690, 1.822, 1.704
    cols = both([0, 18, 37, 54, 72, 95, 120, 145, 165, 180])
    rim = curve([(28, 1.555), (54, 1.566), (72, 1.580), (95, 1.592), (120, 1.603), (150, 1.612), (180, 1.612)])
    low = lambda a: rim(max(28.0, abs(a)))

    def wide(a):  # the bowl's outline from above: deeper in front than behind
        return ((abs(sin(a)) / 0.103) ** 2.3 + (abs(cos(a)) / (0.120 if abs(a) < 90 else 0.108)) ** 2.3) ** (-1 / 2.3)

    def dome(z, a):
        t = min(1.0, max(0.0, (z - widest) / (top - widest)))
        tail = 0.018 * smooth((abs(a) - 105.0) / 45.0) * smooth((widest - 0.03 - z) / 0.05)  # it stands off the nape
        return wide(a) * (1.0 - t ** 2.4) ** (1 / 2.4) + tail

    def bowl(z, a):  # the cheek plates close in on their way down
        return dome(z, a) * (1.0 - 0.20 * smooth((brow - z) / 0.15) * smooth((70.0 - abs(a)) / 40.0))

    heights = [top, 1.800, 1.764, 1.730, brow, lambda a: (brow + low(a)) / 2, low]
    edge = {4: 37.0, 5: 32.0, 6: 28.0}  # where the face opening's edge is, by the row: it runs inward on its way down

    def ray(i, j):
        a = cols[j]
        if i in edge and abs(a) == 37:
            a = math.copysign(edge[i], a)
        z = heights[i](a) if callable(heights[i]) else heights[i]
        return (Vector((0.0, 0.0, z)), Vector((sin(a), -cos(a), 0.0))), bowl(z, a)

    made = [[ray(i, j) for j in range(len(cols))] for i in range(len(heights))]
    keep = lambda i, j: not (i >= 4 and abs(cols[j]) <= 37 and abs(cols[(j + 1) % len(cols)]) <= 37)  # the face is open
    grid = s.fit([[m[0] for m in row] for row in made], gap=0.012, design=lambda i, j: made[i][j][1],
                 cap=lambda i, j: 0.0 if i == 0 else 1.0, tree="head", closed=True, keep=keep, on="head")
    shell = s.plate("Head", "head", grid, keep=keep, closed=True)
    s.rivets("Head", "head", [grid.spot(3.7, 4.7), grid.spot(3.7, 13.3)], size=0.020, high=0.008)  # the cheek plates' pivots
    if plain:
        return
    # brow plate: flush with the bowl along its top, then standing proud of it down to the point over the nose
    s.grow("helmet", "head", [shell])
    bcols = [-82, -52, -28, -14, 0, 14, 28, 52, 82]
    b_top = curve([(0, 1.775), (14, 1.762), (28, 1.750), (52, 1.736), (82, 1.722)])
    b_low = curve([(0, 1.662), (14, 1.700), (28, 1.704), (52, 1.708), (82, 1.712)])
    step = lambda a: b_top(abs(a)) - min(0.018, (b_top(abs(a)) - b_low(abs(a))) / 2)
    proud = [curve([(0, 0.004), (82, 0.004)]), curve([(0, 0.012), (14, 0.009), (28, 0.007), (82, 0.006)]),
             curve([(0, 0.015), (14, 0.010), (28, 0.008), (82, 0.006)])]
    hs = [lambda a: b_top(abs(a)), step, lambda a: b_low(abs(a))]
    band = s.fit(level_rays(hs, bcols), gap=lambda i, j: 0.004 if i == 0 else (0.014 if i == 2 and abs(bcols[j]) < 28 else 0.006), tree="helmet", smooth=0, on="head",
                 design=lambda i, j: dome(hs[i](bcols[j]), bcols[j]) + proud[i](abs(bcols[j])))
    s.plate("Head", "head", band, look="trim", thick=0.007)
    # comb: a ridge from over the brow plate across the top down to the tail
    path = [(0, 1.782), (0, 1.800), (0, top), (180, 1.800), (180, 1.764), (180, 1.724), (180, 1.686), (180, 1.650)]
    pts, dirs = [], []
    for k, (a, z) in enumerate(path):
        p = Vector((0.0, dome(z, a) * (-1.0 if a == 0 else 1.0), z))
        n = Z.copy() if z >= top else (p - Vector((0.0, 0.0, 1.70))).normalized()
        high = 0.005 if k in (0, len(path) - 1) else 0.016
        pts.append([p + X * 0.012 - n * 0.004, p + n * high, p - X * 0.012 - n * 0.004])
        dirs.append([n, n, n])
    s.plate("Head", "head", Grid(pts, dirs), rims=("first", "last"), thick=0.004)


def cuirass(s, fig, gorget=True, skirt=None):
    """Breast and back in one shell with holes for the arms, its lower edge over the belly plate (the belly plate
    goes up under it), the gorget over its top, the belt over the belly plate's bottom. Returns the plates that
    what lies over them must clear. gorget: T3's on; skirt(tree): lays what hangs under the belt (T2's coat) and
    returns it."""
    n = len(CHEST)
    depth = lambda a: abs(cos(a)) ** 1.5  # 1 in front and behind, 0 at the sides
    # where the shell ends below: a point under the chest in front, lower at the sides and a shallow arch behind
    seam = curve([(0, 1.268), (20, 1.256), (42, 1.236), (66, 1.211), (90, 1.193), (114, 1.190), (138, 1.197), (160, 1.207), (180, 1.212)])
    lap = 0.040  # how far the belly plate goes up under it
    # belly plate first: from under the shell's edge down to the hips, its bottom under the belt. Where it lies
    # under the shell it goes with the chest as the shell does, so the two keep their order when the figure
    # bends; lower down it passes to the spine and on the hips half to the pelvis.
    hs = [lambda a: seam(abs(a)) + lap, lambda a: seam(abs(a)), 1.140, 1.082]
    belly = s.fit(level_rays(hs, TRUNK, MID), gap=lambda i, j: 0.006 + 0.008 * depth(TRUNK[j]), tree="chest", closed=True, smooth=1,
                  on=("spine", "chest", 0.5))

    def waist(o):
        p = hm.points(o)
        edge = np.array([seam(a) for a in np.degrees(np.arctan2(np.abs(p[:, 0] - MID[0]), MID[1] - p[:, 1]))])
        up = smooth((p[:, 2] - (edge - 0.045)) / 0.035)       # 1 from just under the shell's edge up
        low = 0.5 * np.clip((1.14 - p[:, 2]) / 0.058, 0.0, 1.0)
        fig.blend(o, {"chest": up, "spine": (1.0 - up) * (1.0 - low), "root": (1.0 - up) * low})
    plack = s.plate("Chest", "spine", belly, closed=True, rims=("first",), weights=waist)
    s.grow("belly", "chest", [plack])
    # the shell ends where the arm begins: in front at the chest's outer corner, behind at the shoulder blade's, and
    # under the arm lower than either. Its rows lie where the chest turns: over the collarbone, on the upper edge of
    # the chest's muscle, where that is fullest, on its lower edge, then a band of trim along its own lower edge
    # (behind it climbs the shoulders to go under the gorget)
    hs = [lambda a: 1.462 + 0.030 * smooth((abs(a) - 126.0) / 18.0), 1.405, 1.325, lambda a: 1.245 if abs(a) == 90 else 1.290,
          lambda a: seam(abs(a)) + 0.020, lambda a: seam(abs(a))]
    bulge = (0.0, 0.3, 1.0, 1.0, 1.0, 1.0)       # below the gorget the shell stands further off, with a ridge down the front
    keep = lambda i, j: i > 2 or not (min(abs(CHEST[j]), abs(CHEST[(j + 1) % n])) >= 60 and max(abs(CHEST[j]), abs(CHEST[(j + 1) % n])) <= 126)
    shell = s.fit(level_rays(hs, CHEST, MID), tree="belly", closed=True, smooth=1, keep=keep, on="chest",
                  gap=lambda i, j: 0.009 + bulge[i] * (0.003 * depth(CHEST[j]) + (0.004 if CHEST[j] == 0 else 0.0)))
    breast = s.plate("Chest", "chest", shell, look=lambda i, j: "trim" if i == len(hs) - 2 else "steel", keep=keep, closed=True,
                     rims=("first", "last", "left", "right"))
    s.grow("torso1", "belly", [breast])
    # gorget: a padded collar, and under it a plate that lies on the shoulders and ends in a point on the breast
    # and a shallower one on the back, over the shell's upper edge
    s.grow("bust1", "bust", [breast])
    if not gorget:
        hung = skirt("torso1") if skirt else []
        belt(s, [plack] + hung)
        return [breast]
    cols = both([0, 30, 55, 90, 125, 152, 180])
    c_top = curve([(0, 1.540), (90, 1.570), (180, 1.582)])
    c_low = curve([(0, 1.500), (90, 1.522), (180, 1.535)])
    low = curve([(0, 1.405), (30, 1.432), (55, 1.458), (90, 1.515), (125, 1.500), (152, 1.474), (180, 1.452)])
    far = curve([(0, 0.175), (30, 0.162), (55, 0.145), (90, 0.128), (125, 0.140), (152, 0.150), (180, 0.150)])
    collar = lambda a, z: Vector((0.096 * sin(a), 0.035 - (0.102 if abs(a) < 90 else 0.086) * cos(a), z))
    steel = lambda a, z: Vector((0.106 * sin(a), 0.035 - (0.135 if abs(a) < 90 else 0.095) * cos(a), z))  # its rim stands off the neck
    rows = [[collar(a, c_top(abs(a))) for a in cols], [steel(a, c_low(abs(a))) for a in cols], None,
            [Vector((far(abs(a)) * sin(a), 0.045 - far(abs(a)) * cos(a), low(abs(a)))) for a in cols]]
    rows[2] = [e + (b - e).normalized() * 0.018 for e, b in zip(rows[3], rows[1])]
    rays, design = aim((0.0, 0.045, 1.40), rows)
    grid = s.fit(rays, gap=lambda i, j: 0.010 if i < 2 else 0.007, design=design, tree="bust1", closed=True, smooth=0, on="chest")
    gorget = s.plate("Chest", "chest", grid, look=lambda i, j: ("cloth", "steel", "trim")[i], closed=True)  # the padded collar shows over the steel
    s.rivets("Chest", "chest", [grid.spot(1.55, j) for j in (0, 1, 2, 10, 11)], size=0.014, high=0.006)
    belt(s, [plack])
    return [breast, gorget]


def belt(s, under):
    """The belt with its buckle, the tongue and the strap's end, over `under`."""
    hang, on = dict(other="spine", share=0.5), ("root", "spine", 0.5)
    s.grow("core1", "core", under)
    band = s.fit(level_rays([1.100, 0.985], TRUNK), gap=0.007, tree="core1", closed=True, smooth=0, upright=True, on=on)
    belt = s.plate("Chest", "root", band, look="leather", closed=True, thick=0.010, **hang)
    s.grow("belted", "core1", [belt])
    frame = s.fit(flat_rays([-0.056, -0.034, 0.034, 0.056], [1.092, 1.070, 1.012, 0.990]), gap=0.008, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", frame, look="buckle", keep=lambda i, j: (i, j) != (1, 1), **hang)
    tongue = s.fit(flat_rays([-0.034, 0.012], [1.049, 1.033]), gap=0.014, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", tongue, look="buckle", thick=0.005, **hang)
    end = s.fit(flat_rays([0.056, 0.120, 0.152], [lambda x: 1.062 - (0.017 if x > 0.14 else 0.0), lambda x: 1.020 + (0.017 if x > 0.14 else 0.0)]),
                gap=0.005, tree="belted", smooth=0, on=on)
    s.plate("Chest", "root", end, look="strap", thick=0.005, **hang)


def shoulders(s, fig, under, kind="full", arm="arm"):
    """Leather straps over the shoulders; on each a domed pauldron with a standing flange by the neck and two
    lames below, and a strap round the sleeve. kind "lames": T2's, without the flange and the sleeve's strap;
    "plain": T1's, the dome and one lame. arm: the surface of the arm the lames clear (the coat's sleeves)."""
    if kind != "plain":
        s.grow("torso2", "torso1", under[1:])  # the straps lie over the gorget's sides; behind they end on the shell's upper edge
        rays = ring_rays((0.117, 0.045, 1.40), (0.152, 0.045, 1.40), [0.0, 1.0], [88, 55, 26, 0, -26, -55, -72])
        strap = s.fit(rays, gap=0.005, tree="torso2", far=0.25, smooth=0, on="chest")
        s.plate("Chest", "chest", strap, look="strap", thick=0.006, pair=True)
        s.rivets("Chest", "chest", [strap.spot(0.5, 0.6)], size=0.016, high=0.006, pair=True)
    # pauldron: round a level line through the shoulder; by the station along it, its radius and how far down
    # in front and behind its edge lies (the edge is a V seen from the front)
    s.grow("upper", "all", under)
    y0, z0 = 0.064, 1.370
    xs = [0.150, 0.200, 0.255, 0.305, 0.345, 0.388]
    rad = [0.160, 0.174, 0.175, 0.146, 0.094, 0.030]
    edge = [68, 86, 103, 99, 94, 80]
    us = [-1.0, -0.92, -0.5, 0.0, 0.5, 0.92, 1.0]
    oval = lambda g: (abs(cos(g)) ** 2.8 + abs(sin(g) / 0.92) ** 2.8) ** (-1 / 2.8)  # a little taller than deep, and square in the shoulders
    rays = [[(Vector((x, y0, z0)), Vector((0.0, -sin(u * e), cos(u * e)))) for u in us] for x, e in zip(xs, edge)]
    dome = s.fit(rays, gap=0.010, design=lambda i, j: rad[i] * oval(us[j] * edge[i]), tree="upper", far=0.25, smooth=0, on=("chest", "arm_upper_l", 0.4))

    def worn(o):
        """It follows the arm part of the way, but only on the outside: by the neck it stays with the chest and the
        gorget under it (going 40% with the arm there, it dipped under the gorget when the arm was raised)."""
        share = ARM_SHARE * smooth((np.abs(hm.points(o)[:, 0]) - 0.20) / 0.12)
        fig.blend(o, {"chest": 1.0 - share, "arm_upper_l": share})
    hang = dict(pair=True, weights=worn)
    plate = s.plate("Chest", "chest", dome, look=lambda i, j: "trim" if j in (0, 5) else "steel", thick=0.009, **hang)
    s.rivets("Chest", "chest", [dome.spot(i, j) for i in (1.1, 2.1) for j in (1.3, 4.7)], size=0.016, high=0.007, **hang)
    if kind == "full":
        flange(s, fig, plate, hang)
    up, length = fig.moved["arm_upper_l"], (fig.elbow - fig.shoulder).length
    for k, (a, b, ga, gb) in enumerate(((0.085, 0.155, 0.024, 0.018), (0.145, 0.198, 0.014, 0.012))[:1 if kind == "plain" else 2]):
        lame = s.fit(ring_rays(fig.shoulder, fig.elbow, [a / length, b / length], [-100, -52, 0, 52, 100], matrix=up),
                     gap=lambda i, j: (ga, gb)[i], tree=arm, far=0.2, smooth=0, on="arm_upper_l")
        s.plate("Chest", "arm_upper_l", lame, rims=("last", "left", "right"), pair=True)
        if k == 0:
            s.rivets("Chest", "arm_upper_l", [lame.spot(0.55, 0.35), lame.spot(0.55, 3.65)], pair=True)
    if kind != "full":
        return
    band = s.fit(ring_rays(fig.shoulder, fig.elbow, [0.212 / length, 0.240 / length], RING, matrix=up), gap=0.005, tree="arm", far=0.2, closed=True, smooth=0,
                 on="arm_upper_l")
    s.plate("Chest", "arm_upper_l", band, look="strap", closed=True, thick=0.005, pair=True)


def flange(s, fig, plate, hang):
    """The pauldron's flange stands on the dome by the neck: seen from above it bends round the neck; its top edge
    is shorter than its foot."""
    s.grow("dome", "upper", [plate])
    line = [Vector(p) for p in ((0.152, -0.045, 0.0), (0.188, -0.004, 0.0), (0.206, 0.058, 0.0), (0.190, 0.124, 0.0), (0.154, 0.172, 0.0))]
    tops = (1.552, 1.588, 1.600, 1.586, 1.548)  # an arch: highest beside the neck
    pts, dirs = [[], []], [[], []]
    for k, p in enumerate(line):
        along = line[min(k + 1, len(line) - 1)] - line[max(k - 1, 0)]
        out = Vector((along.y, -along.x, 0.0)).normalized()
        end = k in (0, len(line) - 1)
        foot = Vector((p.x, p.y, 1.30))
        foot.z += s.reach(foot, Z, "dome", 0.4) - 0.008
        head = p.lerp(line[2], 0.16 if end else 0.04)
        pts[0].append(Vector((head.x, head.y, tops[k])))
        pts[1].append(foot)
        dirs[0].append(out)
        dirs[1].append(out)
    s.plate("Chest", "chest", Grid(pts, dirs), back=True, thick=0.013, rims=("first", "left", "right"), **hang)


def skirt(s, fig):
    """A tabard in front and behind, and three lames on each hip. None of it is rigid: on the hips it goes with
    the pelvis (right under the belt with the belt), and lower down every point goes with the skin nearest to it,
    so a thigh that swings forward takes along what hangs before it (a share of the swing fixed by the height let
    the thigh through in a run). What hangs near the knee does not bend with the shin."""
    thigh = {bone + side: "leg_upper" + side for side in ("_l", "_r") for bone in ("leg_lower", "leg_foot")}

    def hung(o):
        z = hm.points(o)[:, 2]
        skin = fig.soft(o, thigh)
        free = smooth((0.93 - z) / 0.10)        # 0 on the hips .. 1 on the thighs
        belt = 0.5 * smooth((z - 0.94) / 0.05)  # the belt's own share of the spine
        table = {bone: skin[:, k] * free for k, bone in enumerate(fig.bones)}
        table["spine"] = table["spine"] + (1.0 - free) * belt
        table["root"] = table["root"] + (1.0 - free) * (1.0 - belt)
        fig.blend(o, table)

    # the columns next to the middle go with their own thigh: between them the cloth twists when one leg leads
    xs = [-0.100, -0.080, -0.040, 0.0, 0.040, 0.080, 0.100]
    for way, plane, point, rise in ((-1.0, 0.160, 0.540, 0.70), (1.0, 0.176, 0.635, 0.20)):
        low = lambda x: point + rise * abs(x)
        hs = [1.005, 0.875, 0.745, lambda x: low(x) + 0.024, low]
        cloth = s.fit(flat_rays(xs, hs, way), gap=0.012, tree="core", smooth=1,
                      design=lambda i, j: plane if way < 0 or i > 0 else 0.0)  # it hangs straight down from the belly or the seat
        s.plate("Chest", "root", cloth, look=lambda i, j: "tabard_trim" if i == 3 or j in (0, len(xs) - 2) else "tabard", thick=0.006,
                back=way < 0, rims=("last", "left", "right"), weights=hung)
    hip = [35, 56, 78, 100, 124, 150]
    for za, zb, ga, gb in ((0.992, 0.900, 0.004, 0.044), (0.915, 0.830, 0.034, 0.050), (0.845, 0.745, 0.040, 0.056)):  # the first hangs from under the belt
        lame = s.fit(level_rays([za, zb], hip), gap=lambda i, j: (ga, gb)[i], tree="core", smooth=0)
        s.plate("Chest", "root", lame, rims=("last", "left", "right"), pair=True, weights=hung)
        s.rivets("Chest", "root", [lame.spot(0.5, 0.45), lame.spot(0.5, 4.55)], pair=True, weights=hung)


def arms(s, fig, kind="full", arm="arm"):
    """Leather gloves; on the forearm a vambrace that flares at the elbow, the gauntlet's cuff over its other end
    and a cop on the elbow's point; a plate on the back of the hand, one on the thumb and two lames on the fingers.
    kind "vambrace": T2's vambrace over the glove; "gloves": T1's gloves with a cuff flaring over the sleeve.
    arm: the surface of the arm they clear (the coat's sleeves)."""
    lo, hand, fingers = (fig.moved[n] for n in ("arm_lower_l", "hand_l", "fingers_l"))
    length = (fig.wrist - fig.elbow).length
    glove = fig.spare("hand")
    hm.swell(glove, 0.008, fig.heat)
    s.loose("Hands", glove, "glove", pair=True)
    s.grow("gloved", arm, [glove])  # the plates of the hand clear the glove, not only the skin under it
    if kind == "gloves":
        rows = [(length - x) / length for x in (0.085, 0.055, 0.025, -0.004)]
        cuff = s.fit(ring_rays(fig.elbow, fig.wrist, rows, RING, matrix=lo), tree="gloved", far=0.2, closed=True, smooth=0, on="arm_lower_l",
                     gap=lambda i, j: (0.016, 0.012, 0.009, 0.006)[i])
        s.plate("Hands", "arm_lower_l", cuff, look="glove", closed=True, thick=0.006, pair=True)
        return
    outer = lambda j: cos(RING[j])                # 1 on the arm's outer side, -1 toward the body
    back = lambda j: max(0.0, cos(RING[j] + 35))  # 1 on the elbow's outer side and its back
    along = [0.030, 0.050, 0.135, 0.208]
    plate = s.fit(ring_rays(fig.elbow, fig.wrist, [x / length for x in along], RING, matrix=lo), tree="gloved" if arm != "arm" else "arm", far=0.2, closed=True, smooth=0, on="arm_lower_l",
                  gap=lambda i, j: (0.012 + 0.012 * back(j), 0.010 + 0.006 * back(j), 0.007, 0.006)[i] + 0.003 * outer(j))
    s.plate("Hands", "arm_lower_l", plate, look=lambda i, j: "trim" if i == 0 else "steel", closed=True, rims=("first",), pair=True)
    if kind == "vambrace":
        return
    cuff = s.fit(ring_rays(fig.elbow, fig.wrist, [(length - 0.066) / length, (length - 0.004) / length], RING, matrix=lo),
                 gap=lambda i, j: (0.011, 0.007)[i] + 0.004 * outer(j), tree="arm", far=0.2, closed=True, smooth=0, on="arm_lower_l")
    s.plate("Hands", "arm_lower_l", cuff, closed=True, pair=True)
    # elbow cop: a cap round the joint; it looks outward and back (the T-pose's up is the lowered arm's outer side)
    pole = Vector((-0.05, 0.42, 0.91)).normalized()
    p = pole.orthogonal().normalized()
    q = pole.cross(p)
    rays = [[(lo @ fig.elbow, lo.to_3x3() @ (pole * cos(tilt) + (p * cos(g) + q * sin(g)) * sin(tilt))) for g in (0, 60, 120, 180, 240, 300)]
            for tilt in (0, 35, 62)]
    cop = s.fit(rays, gap=0.012, design=lambda i, j: (0.088, 0.083, 0.076)[i], cap=lambda i, j: (0.088, 0.100, 0.100)[i], tree="arm", far=0.2,
                closed=True, smooth=0, on="arm_lower_l")  # the rim's rays meet the bent arm further off: it does not follow them
    s.plate("Hands", "arm_lower_l", cop, closed=True, rims=("last",), pair=True)
    plate = s.fit(ring_rays(fig.wrist, fig.knuckles, [0.03, 0.52, 1.04], [-100, -55, 0, 42], matrix=hand), gap=0.007, tree="gloved", far=0.12, smooth=0, on="hand_l")
    s.plate("Hands", "hand_l", plate, thick=0.006, pair=True)
    plate = s.fit(ring_rays(*fig.thumb, [0.26, 0.60, 0.95], [-35, 20, 75, 125], matrix=fig.moved["thumb_l"]), gap=0.005, tree="gloved", far=0.06, smooth=0,
                  on="thumb_l")
    s.plate("Hands", "thumb_l", plate, thick=0.004, pair=True)
    # The finger lames bend with the glove under them (each point goes with the skin nearest to it): rigid on the
    # fingers, a fist turned the first lame up off the knuckles and its hollow showed. Nine columns: with five, the
    # flat faces between them stood a centimetre or two off the fingers to clear the glove's swollen edges.
    tip = fig.knuckles + X * fig.fingers
    for a, b, gap in ((0.06, 0.48, 0.007), (0.40, 0.86, 0.004)):
        lame = s.fit(ring_rays(fig.knuckles, tip, [a, b], [-90, -68, -45, -22, 0, 22, 45, 68, 90], matrix=fingers), gap=gap, tree="gloved", far=0.10, smooth=0)
        s.plate("Hands", "fingers_l", lame, thick=0.005, pair=True, weights=lambda o: fig.soft(o))


def legs(s, fig):
    """Leather boots under a toe cap and two lames on the instep; greaves that flare over the boot; knee cops
    with a wing on the outer side and a strap behind the knee."""
    ankle, knee = fig.ankle, fig.knee
    turn = Matrix.Rotation(math.radians(fig.toe_out), 3, "Z")
    ahead, out = turn @ Vector((0.0, -1.0, 0.0)), turn @ X
    base = Vector((ankle.x, ankle.y, 0.0))
    boot = fig.spare("foot")
    behind = lambda p: -((p - np.array(base)) @ np.array(ahead))  # how far behind the ankle
    hm.swell(boot, lambda p: 0.003 + 0.004 * smooth((p[:, 2] - 0.004) / 0.03) + 0.016 * smooth((behind(p) - 0.01) / 0.04) * smooth((0.09 - p[:, 2]) / 0.04),
             fig.heat)  # a boot has a heel
    s.loose("Feet", boot, lambda f: "sole" if f.calc_center_median().z < 0.012 and f.normal.z < -0.5 else "glove", pair=True)
    s.grow("booted", "leg", [boot])
    middle = base + ahead * 0.165 + Z * 0.022
    way = lambda rise, g: (ahead * cos(g) + out * sin(g)) * cos(rise) + Z * sin(rise)
    cap = s.fit([[(middle, way(rise, g)) for g in (-115, -65, -22, 22, 65, 115)] for rise in (90, 42, 10, -5)], gap=0.004, tree="booted", far=0.15, smooth=0, on="leg_foot_l",
                design=lambda i, j: (0.055, 0.064, 0.062 if j in (2, 3) else 0.0, 0.062 if j in (2, 3) else 0.0)[i])  # a blunt, tall toe
    s.plate("Feet", "leg_foot_l", cap, thick=0.007, pair=True)
    a, b = base + ahead * 0.030 + Z * 0.060, base + ahead * 0.160 + Z * 0.020  # a line under the instep
    for t0, t1, gap in ((0.04, 0.58, 0.018), (0.46, 0.96, 0.013)):
        lame = s.fit(ring_rays(a, b, [t0, t1], [-105, -55, 0, 55, 105]), gap=gap, tree="booted", far=0.15, smooth=0, on="leg_foot_l")
        s.plate("Feet", "leg_foot_l", lame, thick=0.007, rims=("last", "left", "right"), pair=True)
    # greave: round the shin from under the knee to a flared edge with a point over the instep. Its rays leave a
    # line through the middle of the calf (the bones run along the leg's front)
    share = lambda z: (z - ankle.z) / (knee.z - ankle.z)
    low = lambda g: 0.112 + 0.034 * smooth(abs(g) / 90.0)
    rows = [share(0.432), share(0.372), share(0.280), lambda g: share(low(g) + 0.050), lambda g: share(low(g))]
    cols = [0, 30, 65, 105, 145, 180, -145, -105, -65, -30]
    front = lambda j: cos(cols[j])  # 1 on the shin, -1 on the calf
    shin = s.fit(ring_rays(ankle + Vector((0.0, 0.012, 0.0)), knee + Vector((0.0, 0.046, 0.0)), rows, cols, up=(0, -1, 0)), tree="leg", far=0.2,
                 closed=True, smooth=0, on="leg_lower_l",
                 gap=lambda i, j: (0.030 - 0.018 * front(j)) if i == 4 else 0.007 - 0.002 * front(j) + (0.003 if cols[j] == 0 else 0.0))
    greave = s.plate("Feet", "leg_lower_l", shin, closed=True, pair=True)
    s.grow("leg1", "leg", [greave])
    # knee cop: a shield with a ridge, pointed below; it goes with the knee's skin (half with the thigh, half with the shin)
    a, b = Vector((0.150, 0.020, 0.385)), Vector((0.132, 0.010, 0.605))
    cols = [-82, -42, 0, 42, 82]
    rows = [lambda g: 1.0 - 0.20 * (abs(g) / 82.0) ** 1.5, 0.62, 0.33, lambda g: 0.27 * (abs(g) / 82.0) ** 1.2]
    wide = lambda j: 0.074 + 0.022 * cos(cols[j]) ** 2 + (0.006 if cols[j] == 0 else 0.0)
    cop = s.fit(ring_rays(a, b, rows, cols, up=(0, -1, 0)), gap=0.010, design=lambda i, j: wide(j) - (0.010, 0.0, 0.006, 0.045)[i], tree="leg1", far=0.2, smooth=0)
    s.plate("Feet", "leg_lower_l", cop, thick=0.009, pair=True, weights=fig.soft)
    c, u = Vector((0.230, 0.055, 0.512)), Vector((0.28, 0.96, 0.0)).normalized()
    shape = [[(-0.025, 0.052), (0.009, 0.068), (0.041, 0.052)], [(-0.046, 0.0), (0.004, 0.0), (0.053, 0.0)], [(-0.025, -0.052), (0.009, -0.068), (0.041, -0.052)]]
    wing = Grid([[c + u * x + Z * z for x, z in row] for row in shape], [[u.cross(Z)] * 3 for _ in shape])
    s.plate("Feet", "leg_lower_l", wing, thick=0.008, pair=True, weights=fig.soft)
    band = s.fit(ring_rays(ankle, knee, [share(0.500), share(0.466)], [100, 140, 180, -140, -100], up=(0, -1, 0)), gap=0.006, tree="leg", far=0.2, smooth=0)
    s.plate("Feet", "leg_lower_l", band, look="strap", thick=0.005, pair=True, weights=fig.soft)
