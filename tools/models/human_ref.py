"""The hero's reference sheets as measurements (D-382): silhouettes of the upright views in metres, the model
laid over them, and a table of where the two differ.

A sheet shows the figure upright on a plain background: front, left side (looking left), back, then other views
this module leaves alone. All upright views share one scale and stand on one ground line.
World: x = the figure's left, -y = forward, z = up, metres; a side view's own zero is SHIFT in front of the
world's (the sheets were measured from a column through the ankle; the model stands with its hips over y = 0).
"""
import os

import numpy as np

import animal_ref

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "..", "concept-art", "referencje")
SHIFT = 0.03
# name: file, metres per pixel, ground row, {view: (first column, last column, column of x = 0 or of the side's zero)}
SHEETS = {
    "body": ("ref_czlowiek_cialo_a.jpg", 1.8 / 1144.0, 1223, {"front": (63, 757, 410.0), "side": (1024, 1249, 1150.0), "back": (1487, 2184, 1835.5)}),
    "plate": ("ref_czlowiek_plyty_a.jpg", 1.8 / 1144.0, 1230, {"front": (57, 762, 409.5), "side": (845, 1104, 979.0), "back": (1144, 1842, 1493.0)}),
    "leather": ("ref_czlowiek_skora_a.jpg", 1.8 / 1144.0, 1234, {"front": (57, 764, 410.5), "side": (844, 1105, 979.0), "back": (1144, 1844, 1494.0)}),
    "robe": ("ref_czlowiek_szata_a.jpg", 1.8 / 1144.0, 1232, {"front": (60, 758, 409.0), "side": (822, 1121, 979.0), "back": (1148, 1838, 1493.0)}),
}


class Sheet:
    def __init__(self, name):
        file, self.mpp, self.ground, cols = SHEETS[name]
        self.img = animal_ref.load_image(os.path.join(REF, file))
        border = np.concatenate([self.img[:8].reshape(-1, 3), self.img[-8:].reshape(-1, 3)])
        raw = np.abs(self.img - np.median(border, axis=0)).sum(axis=2) > 0.085
        raw &= animal_ref.box_sum(raw, 2) > 12
        self.mask = np.zeros_like(raw)
        self.views = {}
        for view, (x0, x1, zero) in cols.items():
            a, b = x0 - 6, x1 + 6
            part = animal_ref.fill_holes(np.pad(raw[:, a:b], 2))[2:-2, 2:-2]
            self.mask[:, a:b] = part
            rows = np.where(part.any(axis=1))[0]
            v = animal_ref.View(view, (a, int(rows[0]), b, int(rows[-1]) + 1))
            v.mpp, k, g = self.mpp, self.mpp, self.ground
            if view == "side":
                v.px = lambda p, zero=zero: (zero + (p[:, 1] - SHIFT) / k, g - p[:, 2] / k, p[:, 0])
            else:
                sign = 1.0 if view == "front" else -1.0
                v.px = lambda p, zero=zero, sign=sign: (zero + sign * p[:, 0] / k, g - p[:, 2] / k, -sign * p[:, 1])
            v.zero = zero
            self.views[view] = v

    def model(self, view, tris):
        return animal_ref.raster(self.views[view], tris, self.mask.shape) >= 0

    def runs(self, mask, view, z):
        """Filled stretches of a row of a mask at height z: [(from, to)] in metres from the view's zero column
        (front and back: the figure's own left is positive in the front view, negative in the back view)."""
        v = self.views[view]
        y = int(round(self.ground - z / self.mpp))
        if not 1 <= y < mask.shape[0] - 1:
            return []
        row = mask[y - 1:y + 2, v.x0:v.x1].sum(axis=0) >= 2
        xs = np.where(row)[0]
        out = []
        if len(xs):
            start = xs[0]
            for p, q in zip(xs[:-1], xs[1:]):
                if q - p > 3:
                    out.append((start, p))
                    start = q
            out.append((start, xs[-1]))
        return [((v.x0 + a - v.zero) * self.mpp, (v.x0 + b + 1 - v.zero) * self.mpp) for a, b in out if b - a > 2]

    def compare(self, tris, views=("front", "side", "back")):
        """{view: overlap}, a picture (grey both, red only the sheet: the model is too small there, blue only
        the model) and the models' masks."""
        scores, tiles, masks = {}, [], {}
        for name in views:
            v = self.views[name]
            masks[name] = model = self.model(name, tris)
            box = (slice(max(0, v.y0 - 12), v.y1 + 12), slice(max(0, v.x0 - 12), v.x1 + 12))
            m, r = model[box], self.mask[box]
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
        return scores, sheet, masks

    def table(self, masks, view, step=0.04, top=1.86):
        """Lines "z: the sheet's stretches | the model's | by how many millimetres the model's outer edges are
        further out (+) or in (-)" for every `step` of height."""
        lines = []
        z = top
        while z > 0.0:
            ref, mod = self.runs(self.mask, view, z), self.runs(masks[view], view, z)
            text = lambda runs: "  ".join("%+.3f..%+.3f" % r for r in runs) or "-"
            diff = ""
            if len(ref) == len(mod) and ref:
                diff = "  ".join("%+3.0f/%+3.0f" % (1000 * (a[0] - m[0]), 1000 * (m[1] - a[1])) for a, m in zip(ref, mod))
            lines.append("%.2f  %-58s | %-58s | %s" % (z, text(ref), text(mod), diff))
            z -= step
        return lines
