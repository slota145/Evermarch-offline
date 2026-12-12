"""Reference sheet of an animal as measurements: silhouettes, colours, comparison with the model.

Used by gen_animals.py (inside Blender, numpy only). The sheet (concept-art/referencje/ref_zwierze_*_a.jpg)
shows the animal on a plain background in a row: left side, front, back, top (head to the left), game camera.

- Ref: cuts the views out, makes a silhouette mask of each, lines the views up with the side view
  (same length for the top view, same height for front and back) and maps world points to pixels.
- first_exit: distance from a point inside the silhouette to its edge along a ray (the fitting probe).
- raster: z-buffer of the model's triangles in a view (which face is seen in which pixel).
- roles: every pixel as a kind of fur (main, light, warm, shade, dark), thin outlines removed.
- eye: an eye as an ellipse (side view), how far out it sits (front view), how wide its pale ring is.
- compare / region / worst: overlap with the model per view, in a box (the head), and where it is worst.
- game_view: the fifth view (game camera) takes no part in fitting, so its overlap is an honest check.

World: Blender axes of the generators (x = the animal's left, -y = forward, z = up), metres.
"""
import numpy as np

VIEW_ORDER = ("side", "front", "back", "top", "game")
ROLES = ("main", "light", "warm", "shade", "dark")


def load_image(path):
    """sRGB values 0..1, shape (H, W, 3), row 0 at the top. Inside Blender or, for animal_propose.py, with PIL."""
    try:
        import bpy
    except ImportError:
        from PIL import Image
        return np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3].copy()


def save_image(path, arr):
    import bpy
    h, w = arr.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = arr[::-1]
    img.pixels.foreach_set(rgba.ravel())
    img.file_format = "PNG"
    img.filepath_raw = path
    scene = bpy.context.scene
    old = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Standard"
    img.save_render(path)
    scene.view_settings.view_transform = old
    bpy.data.images.remove(img)


def box_sum(a, r):
    """Sum over a (2r+1)^2 window."""
    p = np.pad(a.astype(np.float32), ((r + 1, r), (r + 1, r)))
    c = p.cumsum(0).cumsum(1)
    n = 2 * r + 1
    return c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]


def fill_holes(m):
    """Everything the background cannot reach from the picture's edge belongs to the silhouette (fur that has
    the colour of the background); gaps between legs and ears stay open."""
    free = ~m
    seen = np.zeros_like(m)
    seen[0], seen[-1], seen[:, 0], seen[:, -1] = free[0], free[-1], free[:, 0], free[:, -1]
    for _ in range(12):
        before = int(seen.sum())
        for y in range(1, m.shape[0]):
            seen[y] |= free[y] & seen[y - 1]
        for y in range(m.shape[0] - 2, -1, -1):
            seen[y] |= free[y] & seen[y + 1]
        for x in range(1, m.shape[1]):
            seen[:, x] |= free[:, x] & seen[:, x - 1]
        for x in range(m.shape[1] - 2, -1, -1):
            seen[:, x] |= free[:, x] & seen[:, x + 1]
        if int(seen.sum()) == before:
            break
    return ~seen


class View:
    def __init__(self, name, box):
        self.name = name
        self.x0, self.y0, self.x1, self.y1 = box  # silhouette's bounding box in the sheet, pixels
        self.mpp = 1.0  # metres per pixel

    def px(self, pts):
        """(N, 3) world points -> pixel x, pixel y, depth (larger = nearer the camera)."""
        raise NotImplementedError


class Ref:
    def __init__(self, path, x0, metres_per_px, order=VIEW_ORDER, columns=None, blank=()):
        """x0 and metres_per_px describe the side view on a sheet scaled to 2000 px width (see Sheet).
        columns: [(x0, x1)] per view of `order` when the views cannot be told apart by empty columns (a
        T-pose: outstretched hands of one view reach over the next); blank: [(x0, y0, x1, y1)] boxes to
        ignore (a neighbour's hand inside a view's columns). Both in pixels of the 2000 px wide sheet."""
        self.img = load_image(path)
        h, w = self.img.shape[:2]
        f = w / 2000.0
        border = np.concatenate([self.img[:8].reshape(-1, 3), self.img[-8:].reshape(-1, 3)])
        self.bg = np.median(border, axis=0)
        raw = np.abs(self.img - self.bg).sum(axis=2) > 0.085
        raw &= box_sum(raw, 2) > 12  # drop specks
        for bx0, by0, bx1, by1 in blank:
            raw[int(by0 * f):int(by1 * f), int(bx0 * f):int(bx1 * f)] = False
        cols = raw.any(axis=0)
        runs, start = [], None
        for x in range(w):
            if cols[x] and start is None:
                start = x
            if start is not None and (not cols[x] or x == w - 1):
                if runs and start - runs[-1][1] < w * 0.008:
                    runs[-1][1] = x
                elif x - start > w * 0.02:
                    runs.append([start, x])
                start = None
        if columns:
            runs = []
            for ca, cb in columns:
                xs = np.where(cols[int(ca * f):int(cb * f)])[0]
                runs.append([int(ca * f) + int(xs[0]), int(ca * f) + int(xs[-1]) + 1])
        while len(runs) < len(order):  # two views touch (antlers, a tail): cut the widest run at its thinnest column
            a, b = max(runs, key=lambda r: r[1] - r[0])
            lo, hi = a + (b - a) // 5, b - (b - a) // 5
            cut = lo + int(np.argmin(raw[:, lo:hi].sum(axis=0)))
            runs[runs.index([a, b]):runs.index([a, b]) + 1] = [[a, cut], [cut + 1, b]]
            raw[:, cut] = False
        if len(runs) != len(order):
            raise RuntimeError("%s: found %d views, expected %d" % (path, len(runs), len(order)))
        self.mask = np.zeros_like(raw)
        self.views = {}
        for name, (a, b) in zip(order, runs):
            part = fill_holes(np.pad(raw[:, a:b], 2))[2:-2, 2:-2]
            rows = np.where(part.any(axis=1))[0]
            self.mask[:, a:b] = part
            self.views[name] = View(name, (a, int(rows[0]), b, int(rows[-1]) + 1))
        side, top, front, back = (self.views[n] for n in ("side", "top", "front", "back"))
        # Side view: the scale is given, the ground is the lowest pixel.
        side.mpp = metres_per_px / f
        sx0, ground, k = x0 * f, side.y1, side.mpp
        side.px = lambda p: (sx0 + p[:, 1] / k, ground - p[:, 2] / k, p[:, 0])
        self.views["side_far"] = far = View("side_far", (side.x0, side.y0, side.x1, side.y1))
        far.mpp = k
        far.px = lambda p: (sx0 + p[:, 1] / k, ground - p[:, 2] / k, -p[:, 0])
        self.y_nose, self.y_tail = (side.x0 - sx0) * k, (side.x1 - sx0) * k
        self.height = (side.y1 - side.y0) * k
        # Front and back: as tall as the side view, feet on the ground, centred.
        widest = []
        for v, sign in ((front, 1.0), (back, -1.0)):
            kv = v.mpp = self.height / (v.y1 - v.y0)
            xs = np.where(self.mask[:, v.x0:v.x1])[1]
            cx, gy = v.x0 + float(xs.mean()), v.y1
            v.px = (lambda p, kv=kv, cx=cx, gy=gy, sign=sign: (cx + sign * p[:, 0] / kv, gy - p[:, 2] / kv, -sign * p[:, 1]))
            body = slice(v.y0 + int(0.4 * (v.y1 - v.y0)), v.y1)  # the body, not ears or antlers above it
            widest.append(self.mask[body, v.x0:v.x1].sum(axis=1).max() * kv)
        # Top view: as long as the side view, centred on the silhouette's own middle line. Generated sheets
        # rarely keep one scale between views: sideways the top view is stretched to be as wide as the
        # animal is in the front and back views, which share the side view's pose.
        widest = sum(widest) / 2.0
        y_nose = self.y_nose
        top.upright = (top.y1 - top.y0) > (top.x1 - top.x0)  # some sheets draw the top view with the head up
        if top.upright:
            kt = top.mpp = (self.y_tail - self.y_nose) / (top.y1 - top.y0)
            xs = np.where(self.mask[top.y0:top.y1, top.x0:top.x1])[1]
            cx, ty0 = top.x0 + float(xs.mean()), top.y0
            rear = slice(top.y0 + int(0.5 * (top.y1 - top.y0)), top.y1)
            kw = top.mpp_side = widest / float(self.mask[rear, top.x0:top.x1].sum(axis=1).max())
            top.px = lambda p: (cx - p[:, 0] / kw, ty0 + (p[:, 1] - y_nose) / kt, p[:, 2])
        else:
            kt = top.mpp = (self.y_tail - self.y_nose) / (top.x1 - top.x0)
            ys = np.where(self.mask[:, top.x0:top.x1])[0]
            cy, tx0 = float(ys.mean()), top.x0
            rear = slice(top.x0 + int(0.5 * (top.x1 - top.x0)), top.x1)  # the body: head and antlers are to the left
            kw = top.mpp_side = widest / float(self.mask[:, rear].sum(axis=0).max())
            top.px = lambda p: (tx0 + (p[:, 1] - y_nose) / kt, cy + p[:, 0] / kw, p[:, 2])
        self._roles = None
        # What counts as which kind of fur, against the commonest colour (brightness ratio, warmth difference).
        self.rules = {"light_lum": 1.2, "light_warm": 0.07, "warm": 0.11, "shade": 0.86, "dark": 0.45}

    def colour(self, box):
        """A part's own colour: the median of the silhouette's pixels inside a box (x0, y0, x1, y1; pixels of
        the 2000 px wide sheet) without the darkest third (outlines, painted shadow). None when empty."""
        f = self.img.shape[1] / 2000.0
        x0, y0, x1, y1 = (int(v * f) for v in box)
        pix = self.img[y0:y1, x0:x1][self.mask[y0:y1, x0:x1]]
        if len(pix) < 8:
            return None
        lum = pix.mean(axis=1)
        return tuple(float(v) for v in np.median(pix[lum >= np.percentile(lum, 35)], axis=0))

    def at(self, view, point):
        x, y, _ = self.views[view].px(np.array([point], dtype=np.float64))
        return float(x[0]), float(y[0])

    def inside(self, x, y):
        xi, yi = int(round(x)), int(round(y))
        return 0 <= yi < self.mask.shape[0] and 0 <= xi < self.mask.shape[1] and bool(self.mask[yi, xi])

    def first_exit(self, view, point, direction, limit=1.0):
        """Metres from a world point to the silhouette's edge along a world direction; None if the point is
        outside the silhouette or the edge is further than `limit`."""
        v = self.views[view]
        x, y = self.at(view, point)
        x2, y2 = self.at(view, [point[i] + direction[i] for i in range(3)])
        d = np.array([x2 - x, y2 - y])
        n = float(np.hypot(*d))
        if n < 1e-9 or not self.inside(x, y):
            return None
        d /= n
        size = float(np.linalg.norm(direction))
        t = 0.0
        while t / n * size < limit:  # n pixels per `size` metres along this ray
            t += 0.5
            if not self.inside(x + d[0] * t, y + d[1] * t):
                return t / n * size
        return None

    def half_width(self, view, z):
        """Half of the silhouette's full width (metres) at a height in the front or back view."""
        v = self.views[view]
        y = int(round(self.at(view, (0.0, 0.0, z))[1]))
        if not v.y0 <= y < v.y1:
            return None
        xs = np.where(self.mask[y, v.x0:v.x1])[0]
        return (xs[-1] - xs[0]) / 2.0 * v.mpp if len(xs) else None

    def half_gap(self, view, z):
        """Distance (metres) from the middle line to the silhouette at a height in the front or back view:
        half of the gap between the legs. 0 when the middle is filled."""
        v = self.views[view]
        x, y = self.at(view, (0.0, 0.0, z))
        t = 0.0
        while t * v.mpp < 0.5:
            if self.inside(x + t, y) or self.inside(x - t, y):
                return t * v.mpp
            t += 0.5
        return None

    # -- colours -------------------------------------------------------------------------------------------
    def roles(self):
        """Sheet pixels -> index into ROLES (-1 outside the silhouettes): what kind of fur is painted there,
        judged against the animal's commonest colour by brightness and by warmth ((red - blue) / brightness).
        Only where the zones are comes from the sheet; their colours are the generator's clean palette.
        Thin dark outlines disappear: every pixel takes the commonest role around it."""
        if self._roles is not None:
            return self._roles
        r = max(2, self.img.shape[1] // 1000)
        soft = np.stack([box_sum(self.img[:, :, i], r) for i in range(3)], axis=2) / float((2 * r + 1) ** 2)
        inner = self.mask & (box_sum(self.mask, 5) > 120.5)  # 11 x 11 window fully inside: skips the outline
        lum = soft.mean(axis=2)
        warm = (soft[:, :, 0] - soft[:, :, 2]) / np.maximum(lum, 0.05)
        ml, mw = float(np.median(lum[inner])), float(np.median(warm[inner]))
        lab = np.zeros(self.mask.shape, dtype=np.int32)  # main
        q = self.rules
        lab[lum < q["shade"] * ml] = ROLES.index("shade")
        lab[warm > mw + q["warm"]] = ROLES.index("warm")
        lab[(warm < mw - q["light_warm"]) | (lum > q["light_lum"] * ml)] = ROLES.index("light")
        lab[lum < q["dark"] * ml] = ROLES.index("dark")
        # A light zone is big (belly, bib, muzzle); a small light patch is a painted highlight.
        big = max(12, self.img.shape[1] // 85)
        light = lab == ROLES.index("light")
        core = box_sum(light & self.mask, big) > 0.45 * (2 * big + 1) ** 2
        lab[light & ~(box_sum(core, big) > 0)] = 0
        r = max(4, self.img.shape[1] // 300)
        votes = np.stack([box_sum((lab == i) & self.mask, r) for i in range(len(ROLES))])
        self._roles = np.where(inner, votes.argmax(axis=0), -1).astype(np.int32)
        self.main = (ml, mw)
        return self._roles

    def erase(self, view, centre, radius):
        """Take a detail that becomes its own geometry (an eye) out of the colour map. Pixels, sheet scale."""
        lab = self.roles()
        yy, xx = np.indices(lab.shape)
        lab[np.hypot(xx - centre[0], yy - centre[1]) < radius] = -1

    def eye(self, lo, hi, level=0.2):
        """An eye in the side view inside a box given by two world corners: the largest patch of dark pixels
        as an ellipse. Returns None or {"px": centre in sheet pixels, "a", "b": half axes in metres,
        "tilt": angle of the long axis (radians, 0 = along the body, positive = its rear end lower),
        "ring": outer radius of the pale fur around it (metres), "lat": how far from the middle line the
        eye's outer edge is in the front view (metres) or None}."""
        v = self.views["side"]
        (xa, ya), (xb, yb) = self.at("side", lo), self.at("side", hi)
        xa, xb, ya, yb = int(min(xa, xb)), int(max(xa, xb)), int(min(ya, yb)), int(max(ya, yb))
        lum = self.img[ya:yb, xa:xb].mean(axis=2)
        dark = (lum < level) & self.mask[ya:yb, xa:xb]
        r = max(2, int(0.004 / v.mpp))
        solid = box_sum(dark, r) > 0.7 * (2 * r + 1) ** 2
        if solid.sum() < 4:
            return None
        ys, xs = np.where(solid)
        cx, cy = xs.mean(), ys.mean()
        yy, xx = np.indices(dark.shape)
        near = dark & (np.hypot(xx - cx, yy - cy) < 4 * r + 0.02 / v.mpp)
        ys, xs = np.where(near)
        cx, cy = float(xs.mean()), float(ys.mean())
        cov = np.cov(np.stack([xs - cx, ys - cy]))
        val, vec = np.linalg.eigh(cov)
        a, b = 2.0 * np.sqrt(val[1]) * v.mpp, 2.0 * np.sqrt(max(val[0], 1e-9)) * v.mpp  # uniform ellipse: var = axis^2 / 4
        tilt = float(np.arctan2(vec[1, 1], vec[0, 1]))
        tilt = (tilt + np.pi / 2) % np.pi - np.pi / 2
        # Pale ring: pixels clearly lighter than the fur further out, counted as a disc around the eye.
        dist = np.hypot(xx - cx, yy - cy) * v.mpp
        fur = np.median(lum[(dist > 3.5 * a) & (dist < 6 * a) & self.mask[ya:yb, xa:xb]]) if ((dist > 3.5 * a) & (dist < 6 * a)).any() else 0.5
        pale = (lum > fur * 1.12) & (dist < 3 * a) & ~near
        ring = float(np.sqrt((pale.sum() + near.sum()) / np.pi)) * v.mpp
        ring = min(max(ring, 1.2 * a), 1.5 * a)  # pale cheeks next to the eye are not its ring
        # Front view: the dark pixels furthest from the middle at the eye's height.
        z = (v.y1 - (ya + cy)) * v.mpp
        f = self.views["front"]
        x0, y0 = self.at("front", (0.0, 0.0, z))
        band = slice(int(y0 - a / f.mpp), int(y0 + a / f.mpp) + 1)
        fl = (self.img[band, f.x0:f.x1].mean(axis=2) < level * 1.4) & self.mask[band, f.x0:f.x1]
        off = np.abs(np.where(fl)[1] + f.x0 - x0) * f.mpp
        off = off[off > 0.02]  # not the nose
        lat = float(np.percentile(off, 90)) if len(off) > 6 else None
        return {"px": (xa + cx, ya + cy), "a": float(a), "b": float(b), "tilt": tilt, "ring": ring, "lat": lat}


def blobs(img, box, target, tol, least=6):
    """Patches of one colour (an eye, a tusk, a nose) inside a box (x0, y0, x1, y1; pixels of a 2000 px wide
    sheet): pixels within `tol` of `target` on every channel, grouped when they touch. Largest first, each
    {"x", "y": centre, "x0", "y0", "x1", "y1", "area", "rows": [(y, left, right)]} in pixels of the 2000 px wide
    sheet."""
    f = img.shape[1] / 2000.0
    bx0, by0, bx1, by1 = (int(v * f) for v in box)
    hit = np.abs(img[by0:by1, bx0:bx1, :3] - np.array(target)).max(axis=2) < tol
    left = {(int(y), int(x)) for y, x in zip(*np.where(hit))}
    out = []
    while left:
        stack, group = [left.pop()], []
        while stack:
            y, x = stack.pop()
            group.append((y, x))
            for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1), (y + 1, x + 1), (y - 1, x - 1), (y + 1, x - 1), (y - 1, x + 1)):
                if q in left:
                    left.remove(q)
                    stack.append(q)
        if len(group) >= least:
            ys, xs = np.array(group).T
            out.append({"x": (bx0 + xs.mean()) / f, "y": (by0 + ys.mean()) / f, "x0": (bx0 + xs.min()) / f, "x1": (bx0 + xs.max() + 1) / f,
                        "y0": (by0 + ys.min()) / f, "y1": (by0 + ys.max() + 1) / f, "area": len(group) / f / f,
                        "rows": [((by0 + y) / f, (bx0 + xs[ys == y].min()) / f, (bx0 + xs[ys == y].max() + 1) / f) for y in np.unique(ys)]})
    return sorted(out, key=lambda g: -g["area"])


def top_point(ref, view, lo, hi):
    """The highest silhouette pixel inside a box of a view given by two world corners (an ear's tip), as a
    world point in that view's plane (side: x = 0, front: y = 0); None when the box is empty."""
    v = ref.views[view]
    (xa, ya), (xb, yb) = ref.at(view, lo), ref.at(view, hi)
    xa, xb, ya, yb = int(min(xa, xb)), int(max(xa, xb)), int(min(ya, yb)), int(max(ya, yb))
    ys, xs = np.where(ref.mask[ya:yb, xa:xb])
    if not len(ys):
        return None
    x, y = xa + float(xs[ys == ys.min()].mean()), ya + float(ys.min())
    x0, y0 = ref.at(view, (0.0, 0.0, 0.0))
    if view == "side":
        return (0.0, (x - x0) * v.mpp, (y0 - y) * v.mpp)
    return (abs(x - x0) * v.mpp, 0.0, (y0 - y) * v.mpp)


def region(ref, tris, lo, hi, view="side"):
    """Overlap (IoU) of model and reference inside a box of a view given by two world corners."""
    v = ref.views[view]
    (xa, ya), (xb, yb) = ref.at(view, lo), ref.at(view, hi)
    box = (slice(int(min(ya, yb)), int(max(ya, yb))), slice(int(min(xa, xb)), int(max(xa, xb))))
    m, r = (raster(v, tris, ref.mask.shape) >= 0)[box], ref.mask[box]
    return float((m & r).sum()) / max(1.0, float((m | r).sum()))


def worst(ref, tris, count=5, views=("side", "front", "back", "top")):
    """The places where model and reference differ most: [(view, "too small" | "too big", pixels, (px, py) on
    the sheet scaled to 2000 px width)], largest first. Feed these back as new or corrected control rows."""
    out = []
    f = ref.img.shape[1] / 2000.0
    r = max(6, int(ref.img.shape[1] / 250))
    for name in views:
        v = ref.views[name]
        model = raster(v, tris, ref.mask.shape) >= 0
        for kind, diff in (("too small", ref.mask & ~model), ("too big", model & ~ref.mask)):
            diff = diff.copy()
            diff[:, :max(0, v.x0 - 12)] = False
            diff[:, v.x1 + 12:] = False
            for _ in range(3):
                dens = box_sum(diff, r)
                y, x = np.unravel_index(dens.argmax(), dens.shape)
                if dens[y, x] < 0.25 * (2 * r + 1) ** 2:
                    break
                out.append((name, kind, int(dens[y, x]), (int(x / f), int(y / f))))
                diff[max(0, y - 2 * r):y + 2 * r, max(0, x - 2 * r):x + 2 * r] = False
    return sorted(out, key=lambda o: -o[2])[:count]


def game_view(ref, tris):
    """Overlap with the sheet's game-camera view, which the fitting never looks at. The camera of that
    drawing is unknown: turn and pitch are searched, the size is set by the silhouette's box.
    Returns (IoU, turn in degrees, pitch in degrees)."""
    v = ref.views["game"]
    pad = 10
    box = (slice(max(0, v.y0 - pad), v.y1 + pad), slice(max(0, v.x0 - pad), v.x1 + pad))
    target = ref.mask[box]
    pts = tris.reshape(-1, 3)

    def score(turn, pitch):
        t, p = np.radians(turn), np.radians(pitch)
        x = pts[:, 0] * np.cos(t) - pts[:, 1] * np.sin(t)
        y = pts[:, 0] * np.sin(t) + pts[:, 1] * np.cos(t)
        up = pts[:, 2] * np.cos(p) + y * np.sin(p)
        depth = pts[:, 2] * np.sin(p) - y * np.cos(p)
        k = (v.y1 - v.y0) / (up.max() - up.min())
        k = min(k, (v.x1 - v.x0) / (x.max() - x.min())) if (x.max() - x.min()) * k > 1.15 * (v.x1 - v.x0) else k
        cam = View("game", (v.x0, v.y0, v.x1, v.y1))
        cx, cy = (v.x0 + v.x1) / 2.0, (v.y0 + v.y1) / 2.0
        mx, mu = (x.max() + x.min()) / 2.0, (up.max() + up.min()) / 2.0
        sx, sy = cx + (x - mx) * k, cy - (up - mu) * k
        cam.px = lambda _p: (sx, sy, depth)
        m = (raster(cam, tris, ref.mask.shape) >= 0)[box]
        return float((m & target).sum()) / max(1.0, float((m | target).sum()))

    best = max(((score(t, p), t, p) for t in range(0, 360, 20) for p in (40, 55, 70)))
    best = max([best] + [(score(t, p), t, p) for t in range(best[1] - 12, best[1] + 13, 6) for p in range(best[2] - 10, best[2] + 11, 5)])
    return best


def raster(view, tris, shape, pad=6):
    """Z-buffer: tris (N, 3, 3) world -> array of the sheet's size with the index of the nearest triangle in
    every pixel, -1 where there is none. Only the view's box (+pad) is filled."""
    n = len(tris)
    x, y, d = view.px(tris.reshape(-1, 3))
    x, y, d = x.reshape(n, 3), y.reshape(n, 3), d.reshape(n, 3)
    ids = np.full(shape, -1, dtype=np.int32)
    zbuf = np.full(shape, -1e9, dtype=np.float32)
    h, w = shape
    for i in range(n):
        xa, xb = max(0, int(np.floor(x[i].min()))), min(w - 1, int(np.ceil(x[i].max())))
        ya, yb = max(0, int(np.floor(y[i].min()))), min(h - 1, int(np.ceil(y[i].max())))
        if xa > xb or ya > yb:
            continue
        gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.0, np.arange(ya, yb + 1) + 0.0)
        x1, x2, x3 = x[i]
        y1, y2, y3 = y[i]
        den = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        if abs(den) < 1e-9:
            continue
        a = ((y2 - y3) * (gx - x3) + (x3 - x2) * (gy - y3)) / den
        b = ((y3 - y1) * (gx - x3) + (x1 - x3) * (gy - y3)) / den
        c = 1.0 - a - b
        z = a * d[i, 0] + b * d[i, 1] + c * d[i, 2]
        sub = zbuf[ya:yb + 1, xa:xb + 1]
        hit = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4) & (z > sub)
        sub[hit] = z[hit]
        ids[ya:yb + 1, xa:xb + 1][hit] = i
    return ids


def compare(ref, tris, views=("side", "front", "back", "top")):
    """Overlap of the model's silhouette with the reference per view: {view: IoU}, and a picture
    (grey = both, red = only the reference: model too small, blue = only the model: too big)."""
    scores, tiles = {}, []
    for name in views:
        v = ref.views[name]
        model = raster(v, tris, ref.mask.shape) >= 0
        pad = 12
        box = (slice(max(0, v.y0 - pad), v.y1 + pad), slice(max(0, v.x0 - pad), v.x1 + pad))
        m, r = model[box], ref.mask[box]
        scores[name] = float((m & r).sum()) / max(1.0, float((m | r).sum()))
        tile = np.full(m.shape + (3,), 0.93, dtype=np.float32)
        tile[m & r] = (0.62, 0.62, 0.62)
        tile[r & ~m] = (0.9, 0.2, 0.15)
        tile[m & ~r] = (0.15, 0.35, 0.95)
        tiles.append(tile)
    hh = max(t.shape[0] for t in tiles)
    sheet = np.full((hh, sum(t.shape[1] for t in tiles), 3), 0.93, dtype=np.float32)
    x = 0
    for t in tiles:
        sheet[hh - t.shape[0]:, x:x + t.shape[1]] = t
        x += t.shape[1]
    return scores, sheet
