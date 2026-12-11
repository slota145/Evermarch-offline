"""Reference sheet of an animal as measurements: silhouettes, colours, comparison with the model.

Used by gen_animals.py (inside Blender, numpy only). The sheet (concept-art/referencje/ref_zwierze_*_a.jpg)
shows the animal on a plain background in a row: left side, front, back, top (head to the left), game camera.

- Ref: cuts the views out, makes a silhouette mask of each, lines the views up with the side view
  (same length for the top view, same height for front and back) and maps world points to pixels.
- first_exit: distance from a point inside the silhouette to its edge along a ray (the fitting probe).
- raster: z-buffer of the model's triangles in a view (which face is seen in which pixel).
- palette / labels: the sheet's colours reduced to a few flat ones, thin outlines removed.

World: Blender axes of the generators (x = the animal's left, -y = forward, z = up), metres.
"""
import numpy as np

VIEW_ORDER = ("side", "front", "back", "top", "game")


def load_image(path):
    """sRGB values 0..1, shape (H, W, 3), row 0 at the top."""
    import bpy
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


def tone_gap(a, b):
    """How different two colours are as fur: ratio of brightness (so lit and shaded fur are close, black and
    dark brown are not) and difference of tint."""
    la, lb = max(1e-3, float(a.mean())), max(1e-3, float(b.mean()))
    tint = np.linalg.norm(a / (3 * la) - b / (3 * lb))
    return float(np.hypot(np.log(la / lb), 6.0 * tint))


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
    def __init__(self, path, x0, metres_per_px, order=VIEW_ORDER):
        """x0 and metres_per_px describe the side view on a sheet scaled to 2000 px width (see Sheet)."""
        self.img = load_image(path)
        h, w = self.img.shape[:2]
        f = w / 2000.0
        border = np.concatenate([self.img[:8].reshape(-1, 3), self.img[-8:].reshape(-1, 3)])
        self.bg = np.median(border, axis=0)
        raw = np.abs(self.img - self.bg).sum(axis=2) > 0.085
        raw &= box_sum(raw, 2) > 12  # drop specks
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
            widest.append(self.mask[:, v.x0:v.x1].sum(axis=1).max() * kv)
        # Top view: as long as the side view, centred on the silhouette's own middle line. Generated sheets
        # rarely keep one scale between views: sideways the top view is stretched to be as wide as the
        # animal is in the front and back views, which share the side view's pose.
        kt = top.mpp = (self.y_tail - self.y_nose) / (top.x1 - top.x0)
        ys = np.where(self.mask[:, top.x0:top.x1])[0]
        cy, tx0, y_nose = float(ys.mean()), top.x0, self.y_nose
        kw = top.mpp_side = (sum(widest) / 2.0) / float(self.mask[:, top.x0:top.x1].sum(axis=0).max())
        top.px = lambda p: (tx0 + (p[:, 1] - y_nose) / kt, cy + p[:, 0] / kw, p[:, 2])
        self._labels = None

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
    def labels(self, k=9, merge=0.16):
        """Sheet pixels -> index of one of k flat colours (self.palette); -1 outside the silhouettes.
        Thin dark outlines disappear: every pixel takes the commonest colour around it."""
        if self._labels is not None:
            return self._labels
        inner = self.mask & (box_sum(self.mask, 5) > 120.5)  # 11 x 11 window fully inside: skips the outline
        px = self.img[inner]
        sample = px[:: max(1, len(px) // 60000)]
        centres = [sample[np.argmax(sample.sum(axis=1))]]
        for _ in range(k - 1):  # farthest point start: always the same result
            d = np.min([((sample - c) ** 2).sum(axis=1) for c in centres], axis=0)
            centres.append(sample[np.argmax(d)])
        centres = np.array(centres)
        for _ in range(12):
            near = np.argmin(((sample[:, None, :] - centres[None]) ** 2).sum(axis=2), axis=1)
            for i in range(k):
                if (near == i).any():
                    centres[i] = sample[near == i].mean(axis=0)
        # Shades of one fur colour (the sheet's painted light) become one colour: join the closest centres.
        near = np.argmin(((sample[:, None, :] - centres[None]) ** 2).sum(axis=2), axis=1)
        weight = np.array([(near == i).sum() for i in range(k)], dtype=np.float64)
        centres = [c for c in centres]
        while len(centres) > 2:
            d = np.array([[tone_gap(a, b_) if i < j else 9.0 for j, b_ in enumerate(centres)] for i, a in enumerate(centres)])
            i, j = np.unravel_index(d.argmin(), d.shape)
            if d[i, j] > merge:
                break
            centres[i] = (centres[i] * weight[i] + centres[j] * weight[j]) / max(1.0, weight[i] + weight[j])
            weight[i] += weight[j]
            centres.pop(j)
            weight = np.delete(weight, j)
        centres = np.array(centres)
        k = len(centres)
        lab = np.full(self.mask.shape, -1, dtype=np.int32)
        idx = np.argmin(((self.img[self.mask][:, None, :] - centres[None]) ** 2).sum(axis=2), axis=1)
        lab[self.mask] = idx
        r = max(4, self.img.shape[1] // 400)
        votes = np.stack([box_sum(lab == i, r) for i in range(k)])
        lab = np.where(inner, votes.argmax(axis=0), -1).astype(np.int32)
        self.palette, self._labels = centres, lab
        return lab

    def erase(self, view, centre, radius):
        """Take a detail that becomes its own geometry (an eye) out of the colour map. Pixels, sheet scale."""
        lab = self.labels()
        yy, xx = np.indices(lab.shape)
        lab[np.hypot(xx - centre[0], yy - centre[1]) < radius] = -1

    def dark_blob(self, view, lo, hi, level=0.2):
        """Centre and radius (world) of the largest patch of dark pixels in a box of a view given by two world
        corners: an eye. None when there is none."""
        v = self.views[view]
        (xa, ya), (xb, yb) = self.at(view, lo), self.at(view, hi)
        xa, xb, ya, yb = int(min(xa, xb)), int(max(xa, xb)), int(min(ya, yb)), int(max(ya, yb))
        lum = self.img[ya:yb, xa:xb].mean(axis=2)
        dark = (lum < level) & self.mask[ya:yb, xa:xb]
        r = max(2, int(0.004 / v.mpp))
        solid = box_sum(dark, r) > 0.7 * (2 * r + 1) ** 2
        if solid.sum() < 4:
            return None
        ys, xs = np.where(solid)
        cx, cy = xs.mean(), ys.mean()
        near = dark & (np.hypot(*(np.indices(dark.shape)[::-1] - np.array([cx, cy])[:, None, None])) < 4 * r + 0.02 / v.mpp)
        ys, xs = np.where(near)
        return (float(xa + xs.mean()), float(ya + ys.mean())), float(np.sqrt(near.sum() / np.pi)) * v.mpp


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
