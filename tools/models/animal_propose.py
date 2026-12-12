"""First guess for a new animal from its reference sheet: pixel grids to read points from and a measured table.

python3 tools/models/animal_propose.py <sheet.jpg> <metres per pixel> <out dir>

Runs outside Blender (needs PIL). Coordinates are those of gen_animals.py: pixels of the sheet scaled to 2000 px
width. Writes side.png (side view under a 50 px grid, measured points drawn in) and front.png (front and back
views under a grid of heights in side-view pixels and sideways offsets from the middle line), and prints:
the ground line, nose and rump, the back and belly lines of the body, every leg's axis and thickness in the
side view, the legs' sideways position and width in the front and back views. Head, neck, ears and tail are
read from the grid by hand; fit_trunk corrects all of it against the outline afterwards.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animal_ref  # noqa: E402


def runs(row):
    """[(start, end)] of the True stretches of a 1-D mask."""
    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def trace_leg(mask, x0, x1, y_ground, step, limit=2.3):
    """Follow a leg upwards from its run on a low row: [(y, centre x, half thickness)] until it widens into the body."""
    out, width0, cx = [], x1 - x0, (x0 + x1) / 2.0
    y = y_ground
    while y > 0:
        near = [r for r in runs(mask[y]) if r[0] <= cx <= r[1]]
        if not near or near[0][1] - near[0][0] > limit * width0:
            break
        a, b = near[0]
        cx = (a + b) / 2.0
        out.append((y, cx, (b - a) / 2.0))
        y -= step
    return out


def grid(img, box, scale, label_x, label_y, every=50):
    """Crop `box` enlarged by `scale` with lines every `every` label units; label_x / label_y: pixel -> label."""
    x0, y0, x1, y1 = box
    crop = img.crop(box).resize(((x1 - x0) * scale, (y1 - y0) * scale))
    d = ImageDraw.Draw(crop)
    for axis, lab, lo, hi in ((0, label_x, x0, x1), (1, label_y, y0, y1)):
        vals = sorted({int(round(lab(p) / every)) * every for p in range(lo, hi)})
        for v in vals:
            pos = min(range(lo, hi), key=lambda p: abs(lab(p) - v))
            c = (255, 255, 0) if v % 100 == 0 else (130, 130, 0)
            if axis == 0:
                X = (pos - x0) * scale
                d.line((X, 0, X, crop.height), fill=c)
                d.text((X + 2, 2), str(v), fill=(255, 255, 255))
            else:
                Y = (pos - y0) * scale
                d.line((0, Y, crop.width, Y), fill=c)
                d.text((2, Y + 2), str(v), fill=(255, 255, 255))
    return crop, d


def main():
    path, k, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    os.makedirs(out, exist_ok=True)
    ref = animal_ref.Ref(path, 1000, k)
    f = ref.img.shape[1] / 2000.0  # sheet pixels per coordinate unit
    img = Image.fromarray((ref.img * 255).astype(np.uint8))
    side = ref.views["side"]
    ground = side.y1 / f
    print("side view: x %.0f..%.0f (nose..rump/tail), top %.0f, ground %.0f; suggested Sheet(x0=%d, ground=%d, %s)" % (
        side.x0 / f, side.x1 / f, side.y0 / f, ground, round((side.x0 + side.x1) / 2 / f / 10) * 10, round(ground), k))
    for name, v in ref.views.items():
        if name != "side_far":
            print("  view %-5s box %s%s" % (name, tuple(int(c / f) for c in (v.x0, v.y0, v.x1, v.y1)),
                                           "  (drawn head up)" if getattr(v, "upright", False) else ""))
    # Legs in the side view.
    low = side.y1 - int(0.05 * (side.y1 - side.y0))
    step = max(4, int(12 * f))
    legs = [trace_leg(ref.mask, a + side.x0, b + side.x0, low, step) for a, b in runs(ref.mask[low, side.x0:side.x1]) if b - a > 3 * f]
    crop, d = grid(img, (max(0, side.x0 - 30), max(0, side.y0 - 30), side.x1 + 30, min(img.height, side.y1 + 30)), 2 if f < 2 else 1,
                   lambda p: p / f, lambda p: p / f)
    sc = 2 if f < 2 else 1
    ox, oy = max(0, side.x0 - 30), max(0, side.y0 - 30)
    for i, leg in enumerate(legs):
        print("side leg %d (rows: px, py, half thickness): %s" % (i + 1, " ".join("[%.0f, %.0f, %.0f]" % (c / f, y / f, h / f) for y, c, h in leg[::3])))
        for y, c, h in leg:
            d.ellipse(((c - ox) * sc - 3, (y - oy) * sc - 3, (c - ox) * sc + 3, (y - oy) * sc + 3), fill=(0, 255, 255))
    # Body: back and belly lines between the legs' tops.
    if legs:
        xa, xb = min(l[0][1] for l in legs), max(l[0][1] for l in legs)
        table = []
        for x in np.linspace(xa - 0.1 * (xb - xa), xb + 0.12 * (xb - xa), 9):
            col = runs(ref.mask[:, int(x)])
            col = [r for r in col if r[1] - r[0] > 0.15 * (side.y1 - side.y0)]
            if not col:
                continue
            t, b = col[0][0], col[0][1]
            under = b >= low  # a leg hangs below: the belly is hidden here
            world = ((0.0, (x / f - 1000) * k, (ground - (t + b) / 2 / f) * k))
            got = [ref.first_exit("top", world, (s, 0, 0)) for s in (1, -1)]
            got = [g for g in got if g]
            hw = sum(got) / len(got) / k if got else 0
            table.append("[%.0f, %.0f, %.0f, %.0f, %s]%s" % (x / f, (t + b) / 2 / f if not under else t / f + 0.5 * (low - t) / f * 0.8,
                                                              hw, (b - t) / 2 / f if not under else (low - t) / f * 0.4,
                                                              "leg below" if under else "free", ""))
            for yy in (t, b):
                d.ellipse(((x - ox) * sc - 4, (yy - oy) * sc - 4, (x - ox) * sc + 4, (yy - oy) * sc + 4), fill=(255, 0, 255))
        print("body (px, middle py, half width from the top view, half height, belly): " + "  ".join(table))
    crop.save(os.path.join(out, "side.png"))
    # Front and back views: heights in side-view pixels, sideways offsets from the middle.
    tiles = []
    for name in ("front", "back"):
        v = ref.views[name]
        cx, _ = ref.at(name, (0.0, 0.0, 0.0))
        to_py = lambda p, v=v: ground - (v.y1 - p) * v.mpp / k
        to_lat = lambda p, v=v, cx=cx: (p - cx) * v.mpp / k
        tile, dd = grid(img, (max(0, v.x0 - 20), max(0, v.y0 - 20), v.x1 + 20, min(img.height, v.y1 + 20)), sc, to_lat, to_py)
        tiles.append(tile)
        lowr = v.y1 - int(0.05 * (v.y1 - v.y0))
        for a, b in runs(ref.mask[lowr, v.x0:v.x1]):
            if b - a > 3 * f:
                leg = trace_leg(ref.mask, a + v.x0, b + v.x0, lowr, step)
                print("%s leg (py, sideways offset, half width): %s" % (name, " ".join(
                    "[%.0f, %.0f, %.0f]" % (to_py(y), abs(to_lat(c)), h * v.mpp / k) for y, c, h in leg[::3])))
        print("%s half width by height (py: half width): %s" % (name, " ".join(
            "%d: %.0f" % (py, (ref.half_width(name, (ground - py) * k) or 0) / k) for py in range(int(to_py(v.y0)) // 50 * 50 + 50, int(ground), 50))))
    w = sum(t.width for t in tiles)
    sheet = Image.new("RGB", (w, max(t.height for t in tiles)))
    x = 0
    for t in tiles:
        sheet.paste(t, (x, 0))
        x += t.width
    sheet.save(os.path.join(out, "front.png"))


if __name__ == "__main__":
    main()
