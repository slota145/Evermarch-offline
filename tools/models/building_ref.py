"""Reference sheets of a building as measurements (D-395): views cut out of the sheet, their scale, outlines
in metres, materials and colours, and the model laid over them.

A sheet (concept-art/referencje/ref_<building>_a.jpg, _b.jpg) shows one building on a flat magenta background
in a row of views: flat elevations (front, back, the two sides), a top view and views of the game camera.
Left of an elevation stands a grey mannequin 1.8 m tall: it gives the view's metres per pixel and ground line.
Part sheets (walls, openings, roofs, props) are grids: rows of parts, a mannequin at the left of every row.

- Sheet: the magenta key, the parts of the picture (boxes), which of them are mannequins, the scale they give.
- View: one drawing of the building with a projection from world points to its pixels.
- skyline / widths / grid: the silhouette as numbers (heights along a view, widths at a height) and the drawing
  under a metre grid to read places from.
- View.raster / register / compare / overlay: the model's triangles drawn into a view, the view laid on the
  model (where its zero is, a few percent of scale; turn and pitch for the game-camera views), the overlap of
  the two outlines and the distance between them. The game-camera views take no part in fitting: they judge.
- View.paint / palette: the model drawn in its colours pixel on pixel with the drawing, and the drawing's
  colours collected per material of the model (what the reference says a material's colour is).

World: Blender axes of the generators: x = the building's right when you stand before its front, -y = the
front (the entrance), z = up; metres; the building stands on z = 0.
Runs inside Blender and outside it (numpy and PIL only).
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

MANNEQUIN = 1.8
ELEVATIONS = ("front", "back", "west", "east")
FLAT = ELEVATIONS + ("top",)


def load_image(path):
    """sRGB values 0..1, shape (H, W, 3), row 0 at the top."""
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0


def save_image(path, arr):
    Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)).save(path)


def box_sum(a, r):
    """Sum over a (2r+1)^2 window."""
    p = np.pad(a.astype(np.float32), ((r + 1, r), (r + 1, r)))
    c = p.cumsum(0).cumsum(1)
    n = 2 * r + 1
    return c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]


def runs(row, gap=1):
    """[(start, end)] of the True stretches of a 1-D mask; stretches closer than `gap` are joined."""
    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
    out = []
    for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]):
        if out and a - out[-1][1] < gap:
            out[-1] = (out[-1][0], int(b))
        else:
            out.append((int(a), int(b)))
    return out


def fill_inside(m):
    """Everything the background cannot reach from the box's edge belongs to the silhouette."""
    free = ~np.pad(m, 1)
    seen = np.zeros_like(free)
    seen[0], seen[-1], seen[:, 0], seen[:, -1] = True, True, True, True
    for _ in range(64):
        before = int(seen.sum())
        for y in range(1, free.shape[0]):
            seen[y] |= free[y] & seen[y - 1]
        for y in range(free.shape[0] - 2, -1, -1):
            seen[y] |= free[y] & seen[y + 1]
        for x in range(1, free.shape[1]):
            seen[:, x] |= free[:, x] & seen[:, x - 1]
        for x in range(free.shape[1] - 2, -1, -1):
            seen[:, x] |= free[:, x] & seen[:, x + 1]
        if int(seen.sum()) == before:
            break
    return ~seen[1:-1, 1:-1]


def components(mask, least=150):
    """Connected patches of a mask (8 neighbours): [(x0, y0, x1, y1, area)], from runs of rows joined when they
    touch the row above."""
    parent, boxes = [], []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    prev = []
    for y in range(mask.shape[0]):
        cur = []
        for a, b in runs(mask[y]):
            k = len(parent)
            parent.append(k)
            boxes.append([a, y, b, y + 1, b - a])
            for pa, pb, pk in prev:
                if pa <= b and a <= pb:  # touching, diagonals included
                    r1, r2 = find(pk), find(k)
                    if r1 != r2:
                        parent[r2] = r1
            cur.append((a, b, k))
        prev = cur
    out = {}
    for k, (a, y0, b, y1, n) in enumerate(boxes):
        r = find(k)
        if r in out:
            o = out[r]
            o[0], o[1], o[2], o[3], o[4] = min(o[0], a), min(o[1], y0), max(o[2], b), max(o[3], y1), o[4] + n
        else:
            out[r] = [a, y0, b, y1, n]
    return [tuple(o) for o in out.values() if o[4] >= least]


def box_gap(a, b):
    """Empty pixels between two boxes (0 when they overlap)."""
    return max(0, max(a[0], b[0]) - min(a[2], b[2]), max(a[1], b[1]) - min(a[3], b[3]))


def draw(px, py, shape, values=None):
    """Triangles given by their pixel corners (N, 3) drawn into a picture of `shape` (rows, columns): a mask, or
    with `values` (one per triangle, drawn in the order given) a picture of those values (0 where empty)."""
    img = Image.new("1" if values is None else "I", (shape[1], shape[0]), 0)
    d = ImageDraw.Draw(img)
    xy = np.stack([px, py], axis=2).reshape(-1, 6)
    if values is None:
        for t in xy.tolist():
            d.polygon(t, fill=1, outline=1)
        return np.asarray(img, dtype=bool)
    for t, v in zip(xy.tolist(), values):
        d.polygon(t, fill=int(v), outline=int(v))
    return np.asarray(img, dtype=np.int32)


def render(px, py, depth, colours, shape, samples=2, background=(1.0, 0.0, 1.0)):
    """Triangles drawn with a depth buffer, their colours running between their corners (what the game's
    renderer does with vertex colours). px, py, depth: (N, 3) pixel corners and depths (larger = nearer);
    colours: (N, 3, C) per corner or (N, C) per triangle; shape: (rows, columns); samples: per pixel side.
    Returns (rows, columns, C)."""
    px = np.asarray(px, dtype=np.float64) * samples
    py = np.asarray(py, dtype=np.float64) * samples
    depth = np.asarray(depth, dtype=np.float64)
    col = np.asarray(colours, dtype=np.float32)
    if col.ndim == 2:
        col = np.repeat(col[:, None, :], 3, axis=1)
    h, w = shape[0] * samples, shape[1] * samples
    img = np.empty((h, w, col.shape[2]), dtype=np.float32)
    img[:] = np.asarray(background, dtype=np.float32)
    zbuf = np.full((h, w), -np.inf)
    xa, xb = np.clip(np.floor(px.min(axis=1)).astype(int), 0, w), np.clip(np.ceil(px.max(axis=1)).astype(int) + 1, 0, w)
    ya, yb = np.clip(np.floor(py.min(axis=1)).astype(int), 0, h), np.clip(np.ceil(py.max(axis=1)).astype(int) + 1, 0, h)
    area = (px[:, 1] - px[:, 0]) * (py[:, 2] - py[:, 0]) - (px[:, 2] - px[:, 0]) * (py[:, 1] - py[:, 0])
    for i in np.nonzero((xb > xa) & (yb > ya) & (np.abs(area) > 1e-9))[0]:
        x = np.arange(xa[i], xb[i]) + 0.5
        y = (np.arange(ya[i], yb[i]) + 0.5)[:, None]
        (ax, bx, cx), (ay, by, cy) = px[i], py[i]
        w0 = ((bx - x) * (cy - y) - (cx - x) * (by - y)) / area[i]
        w1 = ((cx - x) * (ay - y) - (ax - x) * (cy - y)) / area[i]
        w2 = 1.0 - w0 - w1
        m = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not m.any():
            continue
        z = w0 * depth[i, 0] + w1 * depth[i, 1] + w2 * depth[i, 2]
        zs = zbuf[ya[i]:yb[i], xa[i]:xb[i]]
        m &= z > zs
        zs[m] = z[m]
        c = w0[..., None] * col[i, 0] + w1[..., None] * col[i, 1] + w2[..., None] * col[i, 2]
        img[ya[i]:yb[i], xa[i]:xb[i]][m] = c[m]
    if samples > 1:
        img = img.reshape(shape[0], samples, shape[1], samples, -1).mean(axis=(1, 3))
    return img


def best_shift(a, b, lock_rows=False):
    """(dx, dy, overlap): how far mask b has to move to cover mask a best (intersection over union), by
    correlating the two. Both masks share one frame; lock_rows keeps dy = 0 (elevations stand on one ground)."""
    na, nb = float(a.sum()), float(b.sum())
    if na == 0 or nb == 0:
        return 0, 0, 0.0
    if lock_rows:
        w = a.shape[1] + b.shape[1]
        c = np.fft.irfft(np.fft.rfft(a, w, axis=1) * np.conj(np.fft.rfft(b, w, axis=1)), w, axis=1).sum(axis=0)
        k = int(np.argmax(c))
        inter = float(c[k])
        return (k - w if k > w // 2 else k), 0, inter / (na + nb - inter)
    h, w = a.shape[0] + b.shape[0], a.shape[1] + b.shape[1]
    c = np.fft.irfft2(np.fft.rfft2(a, (h, w)) * np.conj(np.fft.rfft2(b, (h, w))), (h, w))
    ky, kx = np.unravel_index(int(np.argmax(c)), c.shape)
    inter = float(c[ky, kx])
    kx, ky = int(kx), int(ky)
    return (kx - w if kx > w // 2 else kx), (ky - h if ky > h // 2 else ky), inter / (na + nb - inter)


def grow(m, steps=1):
    """The mask widened by `steps` pixels (shrunk: ~grow(~m))."""
    for i in range(steps):
        n = m.copy()
        n[1:] |= m[:-1]
        n[:-1] |= m[1:]
        n[:, 1:] |= m[:, :-1]
        n[:, :-1] |= m[:, 1:]
        if i % 2:  # every other step takes the diagonals too: an octagon, close to a circle
            n[1:, 1:] |= m[:-1, :-1]
            n[:-1, :-1] |= m[1:, 1:]
            n[1:, :-1] |= m[:-1, 1:]
            n[:-1, 1:] |= m[1:, :-1]
        m = n
    return m


def edge(m):
    """The outline pixels of a mask."""
    return m & ~(~grow(~m))


def distance(m, limit=60):
    """Distance in pixels from every pixel to the nearest True one, up to `limit`."""
    d = np.full(m.shape, float(limit), dtype=np.float32)
    d[m] = 0.0
    cur = m
    for i in range(1, limit):
        nxt = _grow_step(cur, i)
        d[nxt & ~cur] = i
        cur = nxt
    return d


def _grow_step(m, i):
    n = m.copy()
    n[1:] |= m[:-1]
    n[:-1] |= m[1:]
    n[:, 1:] |= m[:, :-1]
    n[:, :-1] |= m[:, 1:]
    if i % 2 == 0:
        n[1:, 1:] |= m[:-1, :-1]
        n[:-1, :-1] |= m[1:, 1:]
        n[1:, :-1] |= m[:-1, 1:]
        n[:-1, 1:] |= m[1:, :-1]
    return n


class Sheet:
    """A reference picture: `mask` (not background), `parts` [(x0, y0, x1, y1)] in reading order with the
    mannequins taken out, `people` (the mannequins) and for every part the scale of the mannequin of its row."""

    KEY = 0.45  # min(red, blue) - green above this is the magenta background

    def __init__(self, path, join=None):
        self.path = path
        self.img = load_image(path)
        h, w = self.img.shape[:2]
        key = np.minimum(self.img[:, :, 0], self.img[:, :, 2]) - self.img[:, :, 1]
        raw = key < self.KEY
        self.mask = raw & (box_sum(raw, 2) > 12)  # drop specks
        self.join = max(6, w // 125) if join is None else join  # patches closer than this are one drawing
        comps = [c[:4] for c in components(self.mask)]
        self.people = sorted((c for c in comps if self._is_mannequin(c)), key=lambda c: (c[1] // (h // 4), c[0]))
        rest = [c for c in comps if c not in self.people]
        merged = True
        while merged:  # patches that touch or nearly touch are one drawing (a hanging sign, a leaning tool)
            merged = False
            for i in range(len(rest)):
                for j in range(i + 1, len(rest)):
                    if box_gap(rest[i], rest[j]) < self.join:
                        a, b = rest[i], rest.pop(j)
                        rest[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                        merged = True
                        break
                if merged:
                    break
        # Rows: drawings whose vertical spans overlap a mannequin's (or each other's) are one row.
        self.rows = []
        for b in sorted(rest + self.people, key=lambda c: c[1]):
            for row in self.rows:
                if min(b[3], row["y1"]) - max(b[1], row["y0"]) > 0.3 * min(b[3] - b[1], row["y1"] - row["y0"]):
                    row["all"].append(b)
                    row["y0"], row["y1"] = min(row["y0"], b[1]), max(row["y1"], b[3])
                    break
            else:
                self.rows.append({"all": [b], "y0": b[1], "y1": b[3]})
        self.rows.sort(key=lambda r: r["y0"])
        self.parts = []
        for row in self.rows:
            row["people"] = sorted((b for b in row["all"] if b in self.people), key=lambda b: b[0])
            row["parts"] = sorted((b for b in row["all"] if b not in self.people), key=lambda b: b[0])
            self.parts += row["parts"]

    def _is_mannequin(self, box):
        x0, y0, x1, y1 = box
        px = self.img[y0:y1, x0:x1][self.mask[y0:y1, x0:x1]]
        if len(px) < 200 or not 1.7 < (y1 - y0) / max(1.0, x1 - x0) < 3.6:
            return False
        lum = px.mean(axis=1)
        sat = px.max(axis=1) - px.min(axis=1)
        return float(np.median(sat)) < 0.06 and float(np.median(lum)) > 0.55

    def scale(self, part):
        """(metres per pixel, ground row) from the mannequin left of a part in its row (the nearest one), or
        the row's only mannequin; None when the row has none."""
        for row in self.rows:
            if part in row["parts"] and row["people"]:
                left = [p for p in row["people"] if p[2] <= part[0] + 4]
                p = max(left, key=lambda b: b[2]) if left else min(row["people"], key=lambda b: abs(b[0] - part[0]))
                return MANNEQUIN / float(p[3] - p[1]), p[3]
        return None

    def cut(self, box, pad=0):
        x0, y0, x1, y1 = box
        return (slice(max(0, y0 - pad), y1 + pad), slice(max(0, x0 - pad), x1 + pad))


class View:
    """One drawing of the building. kind: front | back | west | east | top | game.
    box: the drawing's bounding box in the sheet; mpp: metres per pixel; ground: pixel row of z = 0 (flat views).
    zero: pixel column of the world's x = 0 (front, back, top) or y = 0 (west, east); for the top view also
    zero_y: the pixel row of y = 0. turn, pitch (game): where the camera stands, degrees (turn 0: before the
    front, -45: before the front's right corner); persp: its perspective."""

    def __init__(self, sheet, kind, box, mpp, ground=None):
        self.sheet, self.kind, self.box, self.mpp = sheet, kind, box, mpp
        self.x0, self.y0, self.x1, self.y1 = box
        self.ground = float(self.y1 if ground is None else ground)
        self.zero = (self.x0 + self.x1) / 2.0
        self.zero_y = (self.y0 + self.y1) / 2.0
        self.turn, self.pitch = 0.0, 50.0
        self.persp = 0.0  # game views: how much nearer things grow (1 / the camera's distance in metres)
        self.scale = 1.0  # the drawing's size against its mannequin's (views disagree by a few percent)
        self.ignore = []  # [(lo, hi)] world boxes left out of the comparison (where this view contradicts others)
        self.raw = sheet.mask[self.y0:self.y1, self.x0:self.x1]  # what is drawn (you see through the gaps)
        self.mask = fill_inside(self.raw)  # the outline filled

    def px(self, pts):
        """(N, 3) world points -> pixel x, pixel y, depth (larger = nearer the camera)."""
        p = np.asarray(pts, dtype=np.float64).reshape(-1, 3)
        k = self.scale / self.mpp
        if self.kind == "front":
            return self.zero + p[:, 0] * k, self.ground - p[:, 2] * k, -p[:, 1]
        if self.kind == "back":
            return self.zero - p[:, 0] * k, self.ground - p[:, 2] * k, p[:, 1]
        if self.kind == "west":  # seen from -x: the front (-y) is on the right
            return self.zero - p[:, 1] * k, self.ground - p[:, 2] * k, -p[:, 0]
        if self.kind == "east":  # seen from +x: the back (+y) is on the right
            return self.zero + p[:, 1] * k, self.ground - p[:, 2] * k, p[:, 0]
        if self.kind == "top":  # the front towards the bottom of the picture
            return self.zero + p[:, 0] * k, self.zero_y - p[:, 1] * k, p[:, 2]
        t, q = math.radians(self.turn), math.radians(self.pitch)
        x = p[:, 0] * math.cos(t) - p[:, 1] * math.sin(t)
        y = p[:, 0] * math.sin(t) + p[:, 1] * math.cos(t)
        up = p[:, 2] * math.cos(q) + y * math.sin(q)
        depth = p[:, 2] * math.sin(q) - y * math.cos(q)
        f = k / np.maximum(0.2, 1.0 - depth * self.persp)
        return self.zero + x * f, self.zero_y - up * f, depth

    # -- the drawing as numbers ---------------------------------------------------------------------------
    def skyline(self, step=0.05):
        """[(place, height)] in metres along an elevation: the top of the silhouette above the ground, every
        `step` metres from the drawing's left edge (place 0)."""
        out = []
        n = max(1, int(round(step / self.mpp)))
        for x in range(0, self.mask.shape[1], n):
            ys = np.where(self.mask[:, x:x + n].any(axis=1))[0]
            out.append((x * self.mpp, (self.ground - self.y0 - ys[0]) * self.mpp if len(ys) else 0.0))
        return out

    def widths(self, height):
        """[(left, right)] in metres from the drawing's left edge: the filled stretches at a height (elevations)
        or at a distance from the drawing's top edge (top view)."""
        y = int(round(self.ground - self.y0 - height / self.mpp)) if self.kind != "top" else int(round(height / self.mpp))
        if not 0 <= y < self.mask.shape[0]:
            return []
        return [(a * self.mpp, b * self.mpp) for a, b in runs(self.mask[y], 3)]

    def size(self):
        """(width, height) of the drawing in metres (height above the ground line for elevations)."""
        top = (self.ground - self.y0) if self.kind in ELEVATIONS else (self.y1 - self.y0)
        return (self.x1 - self.x0) * self.mpp, top * self.mpp

    def crop(self, pad=0):
        return self.sheet.img[self.sheet.cut(self.box, pad)]

    # -- the model in the drawing -------------------------------------------------------------------------
    def frame(self, pad=0.6):
        """(x, y, columns, rows) of the picture the model is drawn into: the drawing's box with `pad` metres
        of margin around it, in the sheet's pixels."""
        p = int(round(pad / self.mpp))
        return self.x0 - p, self.y0 - p, (self.x1 - self.x0) + 2 * p, (self.y1 - self.y0) + 2 * p

    def reference(self, filled=True, pad=0.6):
        """The drawing's mask in that frame (filled outline, or only what is drawn)."""
        return np.pad(self.mask if filled else self.raw, int(round(pad / self.mpp)))

    def raster(self, tris, filled=True, pad=0.6, down=1, masked=False):
        """The model's triangles (N, 3, 3) as a mask in the frame (`down`: a picture that many times smaller;
        masked: without the places left out of the comparison)."""
        fx, fy, w, h = self.frame(pad)
        px, py, _d = self.px(np.asarray(tris).reshape(-1, 3))
        m = draw(((px - fx) / down).reshape(-1, 3), ((py - fy) / down).reshape(-1, 3), (-(-h // down), -(-w // down)))
        m = fill_inside(m) if filled else m
        if masked and self.ignore:
            m &= ~self._left_out(pad)[::down, ::down]
        return m

    def _left_out(self, pad=0.6):
        """Mask of the places left out of the comparison (the view's `ignore` boxes, as their outline in the view)."""
        fx, fy, w, h = self.frame(pad)
        out = np.zeros((h, w), dtype=bool)
        for lo, hi in self.ignore:
            c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            px, py, _d = self.px(c)
            a, b = max(0, int(px.min() - fx)), max(0, int(py.min() - fy))
            out[b:max(b, int(py.max() - fy) + 1), a:max(a, int(px.max() - fx) + 1)] = True
        return out

    def register(self, tris, scales=(0.94, 1.06, 0.01), turns=None, pitches=(22.0, 62.0), down=3, pad=2.0, fine=True):
        """Lay the view on the model: where its zero is and its scale within `scales` (from, to, step), so that
        the two outlines overlap most. Elevations keep the mannequin's ground line. A game view also looks for
        the camera's turn (within `turns`, degrees) and pitch and for its scale freely. fine: finish at full
        size (off for quick trials). Returns the overlap."""
        tris = np.asarray(tris)
        iou = 0.0
        for _pass in range(2 if self.ignore else 1):  # places left out move with the model: settle, then mask
            ref = self.reference(pad=pad)
            if _pass:
                ref = ref & ~self._left_out(pad)
            iou = self._register(tris, ref, scales, turns, pitches, down, pad, fine)
        return iou

    def _register(self, tris, ref, scales, turns, pitches, down, pad, fine):
        small = ref[::down, ::down]

        def trial():
            m = self.raster(tris, pad=pad, down=down, masked=True)
            return best_shift(small, m[:small.shape[0], :small.shape[1]], lock_rows=self.kind in ELEVATIONS)

        def settle(dx, dy):
            self.zero += dx * down
            self.zero_y += dy * down

        if self.kind == "game":
            turns = turns or (self.turn - 30.0, self.turn + 30.0)
            best = (-1.0,)
            for turn in np.arange(turns[0], turns[1] + 0.1, 5.0):
                for pitch in np.arange(pitches[0], pitches[1] + 0.1, 4.0):
                    self.turn, self.pitch, self.scale = float(turn), float(pitch), 1.0
                    area = float(self.raster(tris, pad=pad, down=down).sum())
                    self.scale = math.sqrt(float(small.sum()) / max(1.0, area))  # same area first
                    dx, dy, iou = trial()
                    if iou > best[0]:
                        best = (iou, self.turn, self.pitch, self.scale)
            _iou, self.turn, self.pitch, self.scale = best
            for step_t, step_p, step_s, step_f in ((2.0, 2.0, 0.03, 0.012), (1.0, 1.0, 0.015, 0.006), (0.5, 0.5, 0.007, 0.003)):
                for _round in range(4):
                    moved = False
                    for name, step in (("turn", step_t), ("pitch", step_p), ("scale", step_s), ("persp", step_f)):
                        base = getattr(self, name)
                        tries = (base * (1 - step), base, base * (1 + step)) if name == "scale" else (base - step, base, base + step)
                        scores = {}
                        for v in tries:
                            if name == "persp" and v < 0.0:
                                continue
                            setattr(self, name, v)
                            scores[v] = trial()[2]
                        pick = max(scores, key=scores.get)
                        setattr(self, name, pick)
                        moved = moved or pick != base
                    if not moved:
                        break
        else:
            best = (-1.0, self.scale)
            for sc in np.arange(scales[0], scales[1] + 1e-9, scales[2]):
                self.scale = float(sc)
                iou = trial()[2]
                if iou > best[0]:
                    best = (iou, self.scale)
            self.scale = best[1]
        dx, dy, iou = trial()
        settle(dx, dy)
        if not fine:
            return iou
        # the last few pixels at full size
        dx, dy, iou = best_shift(ref, self.raster(tris, pad=pad, masked=True), lock_rows=self.kind in ELEVATIONS)
        self.zero += dx
        self.zero_y += dy
        return iou

    def compare(self, tris, pad=0.6):
        """The model against the drawing in this view (register first): a dict with
        iou (overlap of the filled outlines), miss / extra (the drawing's area the model lacks / has too much,
        as shares of the drawing), edge_cm / edge95_cm (mean and 95th percentile of the distance between the two
        outlines), open_iou (overlap of what is drawn, see-through gaps kept: posts, beams, openings)."""
        ref, model = self.reference(pad=pad), self.raster(tris, pad=pad)
        keep = ~self._left_out(pad)
        ref, model = ref & keep, model & keep
        inter, union = float((ref & model).sum()), float((ref | model).sum())
        area = max(1.0, float(ref.sum()))
        out = {"iou": inter / max(1.0, union), "miss": float((ref & ~model).sum()) / area, "extra": float((model & ~ref).sum()) / area}
        er, em = edge(ref) & keep, edge(model) & keep
        cm = 100.0 * self.mpp / self.scale
        if er.any() and em.any():
            both = np.concatenate([distance(er)[em], distance(em)[er]])
            out["edge_cm"], out["edge95_cm"] = float(both.mean()) * cm, float(np.percentile(both, 95)) * cm
        raw_ref, raw_model = self.reference(False, pad) & keep, self.raster(tris, False, pad) & keep
        out["open_iou"] = float((raw_ref & raw_model).sum()) / max(1.0, float((raw_ref | raw_model).sum()))
        return out

    def overlay(self, tris, pad=0.6, filled=True):
        """The drawing with the differences painted over it: red where the model is missing, blue where it has
        too much, the model's outline in yellow; places left out of the comparison are greyed."""
        fx, fy, w, h = self.frame(pad)
        img = np.full((h, w, 3), 0.5, dtype=np.float32)
        sy, sx = slice(max(0, fy), min(self.sheet.img.shape[0], fy + h)), slice(max(0, fx), min(self.sheet.img.shape[1], fx + w))
        img[sy.start - fy:sy.stop - fy, sx.start - fx:sx.stop - fx] = self.sheet.img[sy, sx]
        ref, model = self.reference(filled, pad), self.raster(tris, filled, pad)
        left = self._left_out(pad)
        img = img * 0.55 + 0.25
        img[ref & ~model & ~left] = img[ref & ~model & ~left] * 0.35 + np.array([0.65, 0.0, 0.0])
        img[model & ~ref & ~left] = img[model & ~ref & ~left] * 0.35 + np.array([0.0, 0.15, 0.65])
        img[left] = img[left] * 0.5 + 0.2
        img[edge(model)] = (1.0, 0.9, 0.1)
        return img

    def _basis(self):
        """(right, up, towards the camera) of the view in world axes."""
        if self.kind == "front":
            return (1, 0, 0), (0, 0, 1), (0, -1, 0)
        if self.kind == "back":
            return (-1, 0, 0), (0, 0, 1), (0, 1, 0)
        if self.kind == "west":
            return (0, -1, 0), (0, 0, 1), (-1, 0, 0)
        if self.kind == "east":
            return (0, 1, 0), (0, 0, 1), (1, 0, 0)
        if self.kind == "top":
            return (1, 0, 0), (0, 1, 0), (0, 0, 1)
        t, q = math.radians(self.turn), math.radians(self.pitch)
        return ((math.cos(t), -math.sin(t), 0), (math.sin(t) * math.sin(q), math.cos(t) * math.sin(q), math.cos(q)),
                (-math.sin(t) * math.cos(q), -math.cos(t) * math.cos(q), math.sin(q)))

    def _seen(self, tris, normals, thin=None):
        """(indices of the triangles that face the camera, their pixel corners x, y and depths) in the frame;
        thin: triangles seen from both sides (flames, cloth)."""
        fx, fy, _w, _h = self.frame()
        px, py, depth = self.px(np.asarray(tris).reshape(-1, 3))
        near = np.array(self._basis()[2], dtype=np.float64)
        facing = np.asarray(normals) @ near > 0.0
        keep = np.nonzero(facing if thin is None else facing | thin)[0]
        return keep, (px - fx).reshape(-1, 3)[keep], (py - fy).reshape(-1, 3)[keep], depth.reshape(-1, 3)[keep]

    def paint(self, tris, colours, normals, glow=None, light=(-0.45, 0.65, 0.6), ambient=0.66, sun=0.5, samples=2, thin=None):
        """The model in its colours, pixel on pixel with the drawing: (rows, columns, 3) sRGB, magenta where
        empty. colours: (N, 3, 3) sRGB per corner (or (N, 3) per triangle), normals (N, 3); lit from the upper
        left like the sheets (`light`: right, up, towards the camera), no cast shadows; glow: triangles that
        shine keep their colour; thin: triangles seen from both sides. Faces turned away are not drawn, so a
        face built inside out shows as a hole (the game draws both sides)."""
        _fx, _fy, w, h = self.frame()
        right, up, near = (np.array(v, dtype=np.float64) for v in self._basis())
        ray = light[0] * right + light[1] * up + light[2] * near
        ray /= np.linalg.norm(ray)
        normals = np.asarray(normals)
        k = ambient + sun * np.clip(normals @ ray, 0.0, 1.0)
        if glow is not None:
            k = np.where(glow, 1.0, k)
        col = np.asarray(colours, dtype=np.float64)
        if col.ndim == 2:
            col = np.repeat(col[:, None, :], 3, axis=1)
        col = np.clip(col * k[:, None, None], 0.0, 1.0)
        keep, px, py, depth = self._seen(tris, normals, thin)
        return render(px, py, depth, col[keep], (h, w), samples)

    def role_map(self, tris, roles, normals):
        """Which material of the model covers every pixel of the frame: role index + 1, 0 where empty."""
        _fx, _fy, w, h = self.frame()
        keep, px, py, depth = self._seen(tris, normals)
        values = (np.asarray(roles)[keep] + 1).astype(np.float32)[:, None]
        return np.rint(render(px, py, depth, values, (h, w), 1, (0.0,))[:, :, 0]).astype(np.int32)

    def palette(self, tris, roles, normals, names, shrink=3, picture=None):
        """The drawing's colours collected under every material of the model: {role: {"n": pixels,
        "mid": median colour, "lit": mean of the brighter half, "shade": mean of the darker half}} (sRGB).
        picture: another picture of the frame to collect from instead (the model as painted: View.paint)."""
        rm = self.role_map(tris, roles, normals)
        fx, fy, w, h = self.frame()
        img = np.zeros((h, w, 3), dtype=np.float32)
        sy, sx = slice(max(0, fy), min(self.sheet.img.shape[0], fy + h)), slice(max(0, fx), min(self.sheet.img.shape[1], fx + w))
        img[sy.start - fy:sy.stop - fy, sx.start - fx:sx.stop - fx] = self.sheet.img[sy, sx]
        if picture is not None:
            img = np.asarray(picture, dtype=np.float32)
        ref = self.reference(False)
        out = {}
        for i, name in enumerate(names):
            m = rm == i + 1
            m = ~grow(~m, shrink) & ref  # away from the material's borders: the two pictures never match to a pixel
            if int(m.sum()) < 40:
                continue
            px = img[m]
            lum = px @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
            mid = float(np.median(lum))
            out[name] = {"n": int(m.sum()), "mid": tuple(np.median(px, axis=0).tolist()),
                         "lit": tuple(px[lum >= mid].mean(axis=0).tolist()), "shade": tuple(px[lum < mid].mean(axis=0).tolist())}
        return out


def look(tris, colours, normals, glow=None, turn=-45.0, pitch=50.0, centre=(0.0, 0.0, 1.5), span=10.0, size=1200,
         light=(-0.45, 0.65, 0.6), ambient=0.66, sun=0.5, samples=2, background=(0.42, 0.45, 0.4), thin=None):
    """The model seen from anywhere, without a drawing: turn (0 = from before the front, -45 = from before its
    right corner, 180 = from behind) and pitch in degrees, `span` metres across a square picture of `size`
    pixels around `centre`. Same painting as View.paint."""
    t, q = math.radians(turn), math.radians(pitch)
    right = np.array((math.cos(t), -math.sin(t), 0.0))
    up = np.array((math.sin(t) * math.sin(q), math.cos(t) * math.sin(q), math.cos(q)))
    near = np.array((-math.sin(t) * math.cos(q), -math.cos(t) * math.cos(q), math.sin(q)))
    p = np.asarray(tris, dtype=np.float64) - np.asarray(centre, dtype=np.float64)
    k = size / span
    px, py, depth = size / 2.0 + (p @ right) * k, size / 2.0 - (p @ up) * k, p @ near
    ray = light[0] * right + light[1] * up + light[2] * near
    ray /= np.linalg.norm(ray)
    normals = np.asarray(normals)
    shade = ambient + sun * np.clip(normals @ ray, 0.0, 1.0)
    if glow is not None:
        shade = np.where(glow, 1.0, shade)
    col = np.asarray(colours, dtype=np.float64)
    if col.ndim == 2:
        col = np.repeat(col[:, None, :], 3, axis=1)
    col = np.clip(col * shade[:, None, None], 0.0, 1.0)
    keep = normals @ near > 0.0
    if thin is not None:
        keep = keep | thin
    return render(px[keep], py[keep], depth[keep], col[keep], (size, size), samples, background)


def simplify(points, tol):
    """Douglas-Peucker on [(x, y)]: the fewest points that stay within `tol` of the line."""
    pts = [tuple(p) for p in points]
    if len(pts) < 3:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    n = math.hypot(x1 - x0, y1 - y0) or 1e-9
    far, k = 0.0, 0
    for i in range(1, len(pts) - 1):
        d = abs((x1 - x0) * (y0 - pts[i][1]) - (x0 - pts[i][0]) * (y1 - y0)) / n
        if d > far:
            far, k = d, i
    if far <= tol:
        return [pts[0], pts[-1]]
    return simplify(pts[:k + 1], tol)[:-1] + simplify(pts[k:], tol)


def grid(view, path, step=0.5, scale=None, origin=None):
    """The drawing under a metre grid, to read places from: lines every `step` m, thick every metre, counted
    from the ground line (elevations) and from the drawing's left edge, or from `origin` (x, y pixels of the
    sheet) when given. Returns the factor the picture was enlarged by."""
    pad = int(0.4 / view.mpp)
    cut = view.sheet.cut(view.box, pad)
    img = view.sheet.img[cut]
    f = scale or max(1, int(round(1500.0 / img.shape[1])))
    big = Image.fromarray((img * 255).astype(np.uint8)).resize((img.shape[1] * f, img.shape[0] * f), Image.LANCZOS)
    d = ImageDraw.Draw(big, "RGBA")
    ox = (view.x0 if origin is None else origin[0]) - cut[1].start
    oy = (view.ground if view.kind in ELEVATIONS else view.y0) if origin is None else origin[1]
    oy -= cut[0].start
    k = step / view.mpp
    for i in range(-40, 80):
        x = (ox + i * k) * f
        if 0 <= x < big.size[0]:
            major = (i * step) % 1.0 < 1e-6
            d.line([(x, 0), (x, big.size[1])], fill=(255, 255, 255, 150 if major else 60), width=2 if major else 1)
            if major:
                d.text((x + 3, 3), "%g" % (i * step), fill=(255, 255, 0, 255))
        y = (oy - i * k) * f if view.kind in ELEVATIONS else (oy + i * k) * f
        if 0 <= y < big.size[1]:
            major = (i * step) % 1.0 < 1e-6
            d.line([(0, y), (big.size[0], y)], fill=(255, 255, 255, 150 if major else 60), width=2 if major else 1)
            if major:
                d.text((3, y + 2), "%g" % (i * step), fill=(255, 255, 0, 255))
    big.save(path)
    return f
