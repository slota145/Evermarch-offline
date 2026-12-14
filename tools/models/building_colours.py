"""Colours of the buildings measured through the game's renderer (D-395 (5)): a colour chart drawn by the game.

building_kit.PALETTE holds the colours of the reference sheets: what the judge (building_check.py) paints next
to a drawing. The game does not show a painted colour as it is: its light, tone curve and grade make it darker
and more contrasted, warm in the sun and cool in the dark. So a building's file does not carry the sheet's
colours but the colours the game turns into them. The rule: a face in full sun shows its painted colour x SUN on
the screen, as it does in the judge's pictures; the game's own shadows and hours do the rest.

What the game does is measured, not guessed: a chart of flat patches with known vertex colours stands in the game
in place of a building and a screenshot shows what the screen makes of every patch.

  GODOT=<godot> tools/models/building_colours.sh        the whole loop below until the screen shows the targets;
                                                        run it again whenever the game's light or grade changes,
                                                        then make the buildings again (gen_buildings.py)
  1. blender -b -P tools/models/building_colours.py -- make
       writes game/assets/models/buildings/zz_chart.glb (a board 0.8 m above the ground: 9 x 9 patches, the
       middle 3 x 3 left empty for the player's feet and shadow, three magenta corners and a cyan one to find it
       by) and build/building_chart/chart.json (which patch carries which colour). The patches: a ramp of greys
       and every material of building_kit.PALETTE, painted with the last answer of step 3.
  2. the game shows the chart on the armory's lot of Dawnhold, one shot at noon from straight above
  3. python3 tools/models/building_colours.py read <shot.png>
       prints every patch (painted -> on the screen, the target, the miss) and writes
       tools/models/building_colours.json: the grey ramp (the game's curve per channel) and for every
       material the colour to paint next: the painted one moved by the miss, measured along the curve.

gen_buildings.py reads building_colours.json and passes every painted corner colour through Table.to_game: the
curve backwards, plus the material's own correction from the chart. Materials that shine (building_kit.GLOW)
are left as they are.

Colours are sRGB values 0..1 everywhere (what a colour picker shows).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CHART = os.path.join(ROOT, "game", "assets", "models", "buildings", "zz_chart.glb")
NOTES = os.path.join(ROOT, "build", "building_chart", "chart.json")
TABLE = os.path.join(HERE, "building_colours.json")
N = 9  # patches per side
CELL = 0.6  # metres
HEIGHT = 0.8
GREYS = (0.04, 0.08, 0.12, 0.16, 0.21, 0.26, 0.32, 0.38, 0.44, 0.5, 0.56, 0.62, 0.68, 0.74, 0.8, 0.86, 0.93, 1.0)
MAGENTA, CYAN = (1.0, 0.0, 1.0), (0.0, 1.0, 1.0)
# The judge's light on a face in full sun (building_ref.paint: ambient 0.66 + sun 0.5 x 0.88 for a face that
# looks up in the main view): the game's sun shall give a painted colour the same lift.
SUN = 1.1
# Tones whose mean lies under DARK[0] keep the cast the game gives its darks (cool), fading out towards DARK[1]:
# a black painted warm enough to look neutral in the sun would glow red in every shadow.
DARK = (0.08, 0.25)
AIM = 0.015  # a miss per channel that is good enough


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def interp(v, xs, ys):
    """ys at v along rising xs, straight on past the last point."""
    if v <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if v <= xs[i]:
            t = (v - xs[i - 1]) / max(xs[i] - xs[i - 1], 1e-9)
            return ys[i - 1] + (ys[i] - ys[i - 1]) * t
    slope = (ys[-1] - ys[-2]) / max(xs[-1] - xs[-2], 1e-9)
    return ys[-1] + (v - xs[-1]) * slope


class Table:
    """What the chart told: the game's answer to greys, and the colour to paint for every material."""

    def __init__(self, data=None):
        if data is None and os.path.exists(TABLE):
            with open(TABLE, encoding="utf-8") as f:
                data = json.load(f)
        self.data = data or {}
        ramp = self.data.get("ramp")
        self.ok = bool(ramp)
        self.roles = self.data.get("roles", {})
        self.sun = float(self.data.get("sun", SUN))
        self._memo = {}
        if not self.ok:
            return
        self.x = [0.0] + [float(g) for g in ramp["grey"]]
        self.y = [[0.0, 0.0, 0.0]] + [[float(c) for c in s] for s in ramp["screen"]]
        for i in range(1, len(self.x)):  # a curve read backwards has to rise
            for ch in range(3):
                self.y[i][ch] = max(self.y[i][ch], self.y[i - 1][ch] + 1e-6)
        self.cols = [[row[ch] for row in self.y] for ch in range(3)]
        self.mean = [sum(row) / 3.0 for row in self.y]
        self.shift = {}
        for name, r in self.roles.items():
            plain = self.back(self.aim([c * self.sun for c in r["sheet"]]))
            self.shift[name] = [p - q for p, q in zip(r["paint"], plain)]

    def back(self, colour):
        """The grey that shows this value, per channel."""
        return [interp(colour[ch], self.cols[ch], self.x) for ch in range(3)]

    def aim(self, colour):
        """What the screen shall show for a colour of a sheet: itself, the darkest tones with the game's own cast."""
        m = sum(colour) / 3.0
        u = clamp((DARK[1] - m) / (DARK[1] - DARK[0]))
        if u <= 0.0:
            return list(colour)
        g = interp(m, self.mean, self.x)
        seen = [interp(g, self.x, self.cols[ch]) for ch in range(3)]
        mid = sum(seen) / 3.0
        return [max(0.0, c + u * (s - mid)) for c, s in zip(colour, seen)]

    def to_game(self, colour, role):
        """A painted colour of a sheet (palette x tone x shade x occlusion) as the colour to store for the game."""
        if not self.ok:
            return colour
        key = (round(colour[0], 3), round(colour[1], 3), round(colour[2], 3), role)
        hit = self._memo.get(key)
        if hit is not None:
            return hit
        out = self.back(self.aim([c * self.sun for c in colour]))
        base = role.partition("~")[0]
        if base in self.shift:  # the material's own correction, fading with the paint's darkening
            sheet = self.roles[base]["sheet"]
            k = clamp(sum(colour) / max(sum(sheet), 1e-6), 0.0, 1.2)
            out = [o + d * k for o, d in zip(out, self.shift[base])]
        out = tuple(clamp(o) for o in out)
        self._memo[key] = out
        return out


def cells():
    """The patches in use, in order: (column, row) from the cyan corner, the middle 3 x 3 and the corners left out."""
    out = []
    lo, hi = N // 2 - 1, N // 2 + 1
    for row in range(N):
        for col in range(N):
            if lo <= row <= hi and lo <= col <= hi:
                continue
            if (col, row) in ((0, 0), (N - 1, 0), (0, N - 1), (N - 1, N - 1)):
                continue
            out.append((col, row))
    return out


def make():
    sys.path.insert(0, HERE)
    import bpy
    from mathutils import Vector as V
    import building_kit as bk
    table = Table()
    patches = [{"name": "grey%03d" % round(g * 100), "paint": [g, g, g]} for g in GREYS]
    for name, sheet in bk.PALETTE.items():
        if name in bk.GLOW:
            continue
        sheet = [float(c) for c in sheet]
        known = table.roles.get(name)
        if known and max(abs(a - b) for a, b in zip(known["sheet"], sheet)) < 1e-3:
            paint = known["paint"]
        else:  # a new material or a changed one: the curve alone for a start
            paint = list(table.to_game(sheet, "?")) if table.ok else sheet
        patches.append({"name": name, "sheet": sheet, "paint": [round(float(c), 4) for c in paint]})
    spots = cells()
    if len(patches) > len(spots):
        raise SystemExit("the chart has %d places for %d colours: raise N" % (len(spots), len(patches)))
    marks = {(0, 0): CYAN, (N - 1, 0): MAGENTA, (0, N - 1): MAGENTA, (N - 1, N - 1): MAGENTA}
    colours = {"_mark%d" % i: c for i, c in enumerate(marks.values())}
    colours.update({"_p%d" % i: tuple(p["paint"]) for i, p in enumerate(patches)})
    colours["_board"] = (0.2, 0.2, 0.2)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit = bk.Kit(seed=1, palette=colours)
    half = N * CELL / 2.0

    def quad(col, row, role, gap=0.04):
        x0, y0 = -half + col * CELL + gap, -half + row * CELL + gap
        x1, y1 = x0 + CELL - 2 * gap, y0 + CELL - 2 * gap
        kit.face([V((x0, y0, HEIGHT)), V((x1, y0, HEIGHT)), V((x1, y1, HEIGHT)), V((x0, y1, HEIGHT))], role)

    kit.face([V((-half, -half, HEIGHT - 0.01)), V((half, -half, HEIGHT - 0.01)), V((half, half, HEIGHT - 0.01)), V((-half, half, HEIGHT - 0.01))], "_board")
    for i, spot in enumerate(marks):
        quad(spot[0], spot[1], "_mark%d" % i, 0.0)
    for i, spot in enumerate(spots[:len(patches)]):
        quad(spot[0], spot[1], "_p%d" % i)
    kit.paint(rays=0, dirt=0.0)
    kit.finish("Chart", bk.materials())
    # `goto <station>` puts the player a metre before the door point: there is the chart's middle; no name over it
    for name, at in (("Anchor_door", (0.0, 1.0, 0.0)), ("Anchor_sign", (0.0, 0.0, -10.0))):
        e = bpy.data.objects.new(name, None)
        e.location = at
        bpy.context.collection.objects.link(e)
    os.makedirs(os.path.dirname(CHART), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=CHART, export_format="GLB", export_yup=True, export_colors=True, export_normals=True,
                              export_texcoords=False, export_apply=True)
    for p, spot in zip(patches, spots):
        p["cell"] = list(spot)
    os.makedirs(os.path.dirname(NOTES), exist_ok=True)
    with open(NOTES, "w", encoding="utf-8") as f:
        json.dump({"patches": patches}, f, indent=1)
    print("chart: %d patches -> %s, %s" % (len(patches), CHART, NOTES))


def homography(src, dst):
    """The 3 x 3 matrix that takes four points src to dst."""
    import numpy as np
    rows = []
    for (x, y), (u, v) in zip(src, dst):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _u, _s, vt = np.linalg.svd(np.array(rows, dtype=np.float64))
    return vt[-1].reshape(3, 3)


def blobs(mask, least=60):
    """Middles of the connected patches of a mask, the largest first: [(x, y, pixels)]."""
    import numpy as np
    seen = np.zeros_like(mask)
    out = []
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack, pts = [(y, x)], []
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop()
            pts.append((cx, cy))
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(pts) >= least:
            p = np.array(pts, dtype=np.float64)
            out.append((float(p[:, 0].mean()), float(p[:, 1].mean()), len(pts)))
    return sorted(out, key=lambda b: -b[2])


def measure(shot, notes):
    """The screen's colour of every patch of the chart in a screenshot: {name: [r, g, b]}."""
    import numpy as np
    from PIL import Image
    img = np.asarray(Image.open(shot).convert("RGB")).astype(np.float64) / 255.0
    r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    magenta = blobs((np.minimum(r, b) - g > 0.3) & (np.abs(r - b) < 0.3))[:3]
    cyan = blobs((np.minimum(g, b) - r > 0.3) & (np.abs(g - b) < 0.3))[:1]
    if len(magenta) < 3 or not cyan:
        raise SystemExit("the chart's corners were not found in %s (magenta %d of 3, cyan %d of 1)" % (shot, len(magenta), len(cyan)))
    pts = [cyan[0][:2]] + [m[:2] for m in magenta]
    mid = np.mean(pts, axis=0)
    # from the cyan corner round the chart: seen from above its corners (0, 0), (N-1, 0), (N-1, N-1), (0, N-1) run
    # counter-clockwise, which on a picture (y down) is a falling angle
    ang = [float(np.arctan2(p[1] - mid[1], p[0] - mid[0])) for p in pts]
    order = sorted(range(1, 4), key=lambda i: (ang[0] - ang[i]) % (2 * np.pi))
    corners = [pts[0]] + [pts[i] for i in order]
    h = homography([(0.5, 0.5), (N - 0.5, 0.5), (N - 0.5, N - 0.5), (0.5, N - 0.5)], corners)
    seen = {}
    for p in notes:
        col, row = p["cell"]
        px = []
        for u in np.linspace(0.3, 0.7, 7):
            for v in np.linspace(0.3, 0.7, 7):
                q = h @ np.array([col + u, row + v, 1.0])
                x, y = int(round(q[0] / q[2])), int(round(q[1] / q[2]))
                if 0 <= x < img.shape[1] and 0 <= y < img.shape[0]:
                    px.append(img[y, x])
        seen[p["name"]] = [float(c) for c in np.median(np.array(px), axis=0)]
    return seen


def dump(data):
    """The table as text: a line per grey and per material."""
    one = lambda v: json.dumps(v, ensure_ascii=False)
    ramp, roles = data["ramp"], data["roles"]
    lines = ["{", ' "_doc": %s,' % one(data["_doc"]),
             ' "hour": %s, "sun": %s, "worst_miss": %s,' % (one(data["hour"]), one(data["sun"]), one(data["worst_miss"])),
             ' "ramp": {', '  "grey": %s,' % one(ramp["grey"]), '  "screen": [']
    lines += ["   %s%s" % (one(s), "," if i + 1 < len(ramp["screen"]) else "") for i, s in enumerate(ramp["screen"])]
    lines += ["  ]", " },", ' "roles": {']
    names = list(roles)
    lines += ['  %s: %s%s' % (one(k), one(roles[k]), "," if i + 1 < len(names) else "") for i, k in enumerate(names)]
    lines += [" }", "}", ""]
    return "\n".join(lines)


def read(shot, hour=12, damp=1.0):
    """Reads a shot of the chart, writes the table for the next round; the worst miss of this one."""
    with open(NOTES, encoding="utf-8") as f:
        notes = json.load(f)["patches"]
    seen = measure(shot, notes)
    greys = sorted((p["paint"][0], seen[p["name"]]) for p in notes if "sheet" not in p)
    table = Table({"ramp": {"grey": [g for g, _s in greys], "screen": [s for _g, s in greys]}})
    fmt = lambda c: "(%.3f, %.3f, %.3f)" % tuple(c)
    print("painted -> on the screen")
    for g, s in greys:
        print("  grey %.2f    -> %s" % (g, fmt(s)))
    roles, worst = {}, 0.0
    for p in notes:
        if "sheet" not in p:
            continue
        name, paint, s = p["name"], p["paint"], seen[p["name"]]
        target = table.aim([c * SUN for c in p["sheet"]])
        miss = max(abs(a - b) for a, b in zip(s, target))
        worst = max(worst, miss)
        step = [a - b for a, b in zip(table.back(target), table.back(s))]
        nxt = [round(clamp(c + d * damp), 4) for c, d in zip(paint, step)]
        roles[name] = {"sheet": p["sheet"], "paint": nxt, "screen": [round(c, 4) for c in s], "miss": round(miss, 4)}
        print("  %-11s %s -> %s   target %s  miss %.3f  -> paint %s" % (name, fmt(paint), fmt(s), fmt(target), miss, fmt(nxt)))
    data = {
        "_doc": "Written by tools/models/building_colours.py read (see there): what the game's screen makes of painted "
                "colours at noon and the colour to store for every material of building_kit.PALETTE so that a face in "
                "full sun shows the sheet's colour x sun. ramp: painted grey -> screen colour. roles: sheet = the "
                "palette's colour, paint = the vertex colour for the game, screen / miss = what the last measured "
                "paint showed. Do not edit by hand: run tools/models/building_colours.sh.",
        "hour": hour, "sun": SUN, "worst_miss": round(worst, 4),
        "ramp": {"grey": [g for g, _s in greys], "screen": [[round(c, 4) for c in s] for _g, s in greys]},
        "roles": roles,
    }
    with open(TABLE, "w", encoding="utf-8") as f:
        f.write(dump(data))
    print("worst miss %.3f (good enough: %.3f) -> %s" % (worst, AIM, TABLE))
    return worst


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if args and args[0] == "make":
        make()
    elif args and args[0] == "read":
        sys.exit(0 if read(args[1], int(args[2]) if len(args) > 2 else 12) <= AIM else 3)
    else:
        print(__doc__)
