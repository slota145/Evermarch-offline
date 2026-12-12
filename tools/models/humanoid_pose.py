"""A dressed figure against a sheet drawn in another pose (arms lowered, legs a little apart).

The generator builds every figure in a T-pose, but sheets of armour often come out in an A-pose, so the
silhouettes cannot be laid over each other directly. Here the rigged figure is posed like the drawing (the
angles are found by trying), its outline is laid over the drawing's front, side and back views, and the
difference is reported in centimetres for every part of the body: where the gear is too thin or too wide.

The sheet needs no measurements: its upright figures are found by themselves (left to right: front, side,
back; a top view is lower and a fourth upright figure is the three-quarter view, both left alone).
"""
import math
import os
import sys
from collections import deque

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animal_ref  # noqa: E402
import animal_rig  # noqa: E402

VIEWS = ("front", "side", "back")
# Parts of the body as shares of the figure's height (from the ground up).
BANDS = (("feet", 0.0, 0.07), ("shins", 0.07, 0.24), ("knees", 0.24, 0.31), ("thighs", 0.31, 0.45), ("hips", 0.45, 0.54),
         ("waist", 0.54, 0.63), ("chest", 0.63, 0.77), ("shoulders", 0.77, 0.86), ("head", 0.86, 1.0))


def blobs(path):
    """Everything drawn on a sheet, piece by piece: [(box (x0, y0, x1, y1) in pixels, mask cut to the box)],
    and the sheet's size. Specks are left out."""
    img = animal_ref.load_image(path)[:, :, :3]
    h, w = img.shape[:2]
    bg = np.median(np.concatenate([img[:8].reshape(-1, 3), img[-8:].reshape(-1, 3)]), axis=0)
    raw = np.abs(img - bg).sum(axis=2) > 0.11
    raw &= animal_ref.box_sum(raw, 2) > 12
    f = 4
    low = raw[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).mean(axis=(1, 3)) > 0.3
    label = np.zeros(low.shape, dtype=np.int32)
    found = []
    for y0, x0 in zip(*np.where(low)):
        if label[y0, x0]:
            continue
        n = len(found) + 1
        label[y0, x0] = n
        todo, box, count = deque([(y0, x0)]), [x0, y0, x0, y0], 0
        while todo:
            y, x = todo.popleft()
            count += 1
            box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < low.shape[0] and 0 <= xx < low.shape[1] and low[yy, xx] and not label[yy, xx]:
                    label[yy, xx] = n
                    todo.append((yy, xx))
        found.append((n, box, count))
    out = []
    for n, (x0, y0, x1, y1), count in found:
        if count < 0.002 * low.size:
            continue
        own = np.kron(label[y0:y1 + 1, x0:x1 + 1] == n, np.ones((f, f), dtype=bool))
        part = raw[y0 * f:(y1 + 1) * f, x0 * f:(x1 + 1) * f] & own
        part = animal_ref.fill_holes(np.pad(part, 2))[2:-2, 2:-2]
        rows, cols = np.where(part.any(axis=1))[0], np.where(part.any(axis=0))[0]
        out.append(((x0 * f + int(cols[0]), y0 * f + int(rows[0]), x0 * f + int(cols[-1]) + 1, y0 * f + int(rows[-1]) + 1),
                    part[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]))
    return out, (w, h)


def figures(path):
    """The sheet's upright figures: {view: mask (bool array cut to the figure's box)}."""
    found, _ = blobs(path)
    tallest = max(m.shape[0] for _, m in found)
    upright = sorted((b for b in found if b[1].shape[0] > 0.75 * tallest), key=lambda b: b[0][0])
    if len(upright) < 3:
        raise RuntimeError("%s: %d upright figures found, front, side and back are needed" % (path, len(upright)))
    return {view: mask for view, (_, mask) in zip(VIEWS, upright)}


def pose(arm, angles):
    """angles: {bone or pair: (pitch, yaw, roll) degrees}, as the clips give them (a pair is mirrored)."""
    animal_rig.reset(arm)
    rest = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
    for key, v in angles.items():
        for bone, mirror in ((key, False),) if key in rest else ((key + "_l", False), (key + "_r", True)):
            pb = arm.pose.bones[bone]
            pb.rotation_mode = "QUATERNION"
            r = rest[bone]
            pb.rotation_quaternion = (r.inverted() @ animal_rig._delta(*((v[0], -v[1], -v[2]) if mirror else v)) @ r).to_quaternion()
    bpy.context.view_layer.update()


def posed_tris(objects):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objects:
        e = o.evaluated_get(dg)
        mesh = e.to_mesh()
        m = e.matrix_world
        co = [m @ v.co for v in mesh.vertices]
        out += [[tuple(co[i]) for i in p.vertices] for p in mesh.polygons]
        e.to_mesh_clear()
    return np.array(out)


class Flat:
    """An upright view of the model at a drawing's scale: the feet on the lowest row."""
    def __init__(self, view, mpp, shape, centre):
        gy = shape[0] - 1
        self.x0, self.y0, self.x1, self.y1 = 0, 0, shape[1], shape[0]
        if view == "side":
            self.px = lambda p: (centre + p[:, 1] / mpp, gy - p[:, 2] / mpp, p[:, 0])
        else:
            sign = 1.0 if view == "front" else -1.0
            self.px = lambda p: (centre + sign * p[:, 0] / mpp, gy - p[:, 2] / mpp, -sign * p[:, 1])


def outline(tris, view, drawn, pad=40):
    """The model's silhouette at the drawing's scale (both figures equally tall), laid on the drawing so
    that they overlap best sideways. Returns (model mask, drawing's mask in the same frame, metres per px)."""
    pts = tris.reshape(-1, 3)
    ground = pts[:, 2].min()
    tris = tris - np.array([0.0, 0.0, ground])
    mpp = (pts[:, 2].max() - ground) / drawn.shape[0]
    shape = (drawn.shape[0], drawn.shape[1] + 2 * pad)
    ref = np.zeros(shape, dtype=bool)
    ref[:, pad:pad + drawn.shape[1]] = drawn
    centre = float(np.where(ref)[1].mean())
    model = animal_ref.raster(Flat(view, mpp, shape, centre), tris, shape) >= 0
    best = (-1.0, 0)
    for shift in range(-pad + 2, pad - 1, 2):
        moved = np.roll(model, shift, axis=1)
        score = float((moved & ref).sum()) / max(1.0, float((moved | ref).sum()))
        if score > best[0]:
            best = (score, shift)
    return np.roll(model, best[1], axis=1), ref, mpp


def overlap(tris, view, drawn):
    model, ref, _ = outline(tris, view, drawn)
    return float((model & ref).sum()) / max(1.0, float((model | ref).sum()))


def fit(arm, objects, drawn, start, search):
    """Finds the pose of the drawing: each angle of `search` [(bone, index in (pitch, yaw, roll), values)] in
    turn takes the value whose front outline overlaps the drawing best. Returns (angles, overlap)."""
    angles = {k: list(v) for k, v in start.items()}
    best = -1.0
    for bone, index, values in search:
        scores = []
        for value in values:
            angles.setdefault(bone, [0.0, 0.0, 0.0])[index] = value
            pose(arm, angles)
            scores.append((overlap(posed_tris(objects), "front", drawn["front"]), value))
        best, angles[bone][index] = max(scores)
    return {k: tuple(v) for k, v in angles.items()}, best


def figure_colors(path):
    """The sheet's upright figures with their pixels: {view: (mask, rgb 0..1 cut to the figure's box)}."""
    found, _ = blobs(path)
    img = animal_ref.load_image(path)[:, :, :3]
    tallest = max(m.shape[0] for _, m in found)
    upright = sorted((b for b in found if b[1].shape[0] > 0.75 * tallest), key=lambda b: b[0][0])
    return {view: (mask, img[y0:y1, x0:x1]) for view, ((x0, y0, x1, y1), mask) in zip(VIEWS, upright)}


def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0.0) ** (1 / 2.4) - 0.055)


def paint(group, names, path, gain=0.8, far=0.45, least=8, pad=40, smooth=3):
    """Colours from the sheet of the dressed figure: the group (posed like the sheet) is laid over its front,
    side and back drawings, and every triangle of the objects in `names` takes the colour drawn where it is
    seen (the view that shows most of it; `gain` of the way from its own colour). The ink outline goes as the
    darkest quarter of a triangle's pixels; a colour further than `far` from the triangle's own is somebody
    else's (the drawing and the model never overlap exactly) and is left out. Returns (painted, all)."""
    shown = figure_colors(path)
    dg = bpy.context.evaluated_depsgraph_get()
    tris, first = [], {}
    for o in group:
        e = o.evaluated_get(dg)
        mesh = e.to_mesh()
        co = [e.matrix_world @ v.co for v in mesh.vertices]
        first[o.name] = len(tris)
        tris += [[tuple(co[i]) for i in p.vertices] for p in mesh.polygons]
        e.to_mesh_clear()
    tris = np.array(tris)
    pts = tris.reshape(-1, 3)
    ground = pts[:, 2].min()
    tris = tris - np.array([0.0, 0.0, ground])
    best = {}
    for view in VIEWS:
        drawn, rgb = shown[view]
        mpp = (pts[:, 2].max() - ground) / drawn.shape[0]
        shape = (drawn.shape[0], drawn.shape[1] + 2 * pad)
        ref = np.zeros(shape, dtype=bool)
        ref[:, pad:pad + drawn.shape[1]] = drawn
        pic = np.zeros(shape + (3,))
        pic[:, pad:pad + drawn.shape[1]] = rgb
        ids = animal_ref.raster(Flat(view, mpp, shape, float(np.where(ref)[1].mean())), tris, shape)
        top = (-1.0, 0)
        for shift in range(-pad + 2, pad - 1, 2):
            moved = np.roll(ids >= 0, shift, axis=1)
            top = max(top, (float((moved & ref).sum()) / max(1.0, float((moved | ref).sum())), shift))
        ids = np.roll(ids, top[1], axis=1)
        seen = (ids >= 0) & ref
        order = np.argsort(ids[seen], kind="stable")
        which, px = ids[seen][order], pic[seen][order]
        cuts = np.flatnonzero(np.diff(which)) + 1
        for t, part in zip(which[np.concatenate([[0], cuts])] if len(which) else [], np.split(px, cuts)):
            if len(part) >= least and len(part) > best.get(int(t), (0, None))[0]:
                light = part.sum(axis=1)
                best[int(t)] = (len(part), part[light >= np.quantile(light, 0.25)].mean(axis=0))
    done = total = 0
    for o in group:
        if o.name not in names:
            continue
        col = o.data.color_attributes["Col"].data
        polys = o.data.polygons
        own = [_srgb(np.array(col[p.loop_start].color[:3])) for p in polys]
        delta = {}
        for p in polys:
            got = best.get(first[o.name] + p.index)
            if got is not None and np.abs(got[1] - own[p.index]).sum() <= far:
                delta[p.index] = got[1] - own[p.index]
        where = {}
        for p in polys:  # neighbours over an edge (the pieces are flat shaded: corners are matched by place)
            c = [tuple(round(x, 5) for x in o.data.vertices[i].co) for i in p.vertices]
            for e in range(len(c)):
                where.setdefault(tuple(sorted((c[e], c[(e + 1) % len(c)]))), []).append(p.index)
        near = {p.index: set() for p in polys}
        for pair in where.values():
            for i in pair:
                near[i].update(j for j in pair if j != i and np.abs(own[j] - own[i]).sum() < 0.1)
        for _ in range(smooth):  # single triangles do not stand out, and what no view shows follows its neighbours
            new = {}
            for i in near:
                around = [delta[j] for j in near[i] if j in delta]
                if i in delta:
                    new[i] = (delta[i] + sum(around)) / (1 + len(around))
                elif around:
                    new[i] = sum(around) / len(around)
            delta = new
        total += len(polys)
        for p in polys:
            if p.index not in delta:
                continue
            new = _lin(np.clip(own[p.index] + delta[p.index] * gain, 0.0, 1.0))
            for i in p.loop_indices:
                col[i].color = (new[0], new[1], new[2], 1.0)
            done += 1
    return done, total


def edges(mask):
    """Per row: first and last filled column and the number of filled ones (nan where the row is empty)."""
    any_ = mask.any(axis=1)
    first = np.where(any_, mask.argmax(axis=1), np.nan).astype(float)
    last = np.where(any_, mask.shape[1] - 1 - mask[:, ::-1].argmax(axis=1), np.nan).astype(float)
    return first, last, mask.sum(axis=1).astype(float)


def report(tris, drawn):
    """Lays the posed model over the three views. Returns ({view: overlap}, lines, picture). A line per part of
    the body: how much wider (+) or narrower (-) than the drawing the model is there, in centimetres."""
    scores, tiles, table = {}, [], {}
    for view in VIEWS:
        model, ref, mpp = outline(tris, view, drawn[view])
        scores[view] = float((model & ref).sum()) / max(1.0, float((model | ref).sum()))
        tile = np.full(model.shape + (3,), 0.93, dtype=np.float32)
        tile[model & ref] = (0.62, 0.62, 0.62)
        tile[ref & ~model] = (0.9, 0.2, 0.15)
        tile[model & ~ref] = (0.15, 0.35, 0.95)
        tiles.append(tile)
        h = model.shape[0]
        (mf, ml, mn), (rf, rl, rn) = edges(model), edges(ref)
        for name, lo, hi in BANDS:
            rows = slice(h - int(hi * h), h - int(lo * h))
            with np.errstate(all="ignore"):
                cm = lambda a: 100 * mpp * float(np.nanmean(a[rows])) if np.isfinite(a[rows]).any() else 0.0
                if view == "side":  # the figure looks left: the first column is its front
                    table.setdefault(name, {})["side"] = (cm(rf - mf), cm(ml - rl))
                else:  # filled width (arms and legs counted apart from the gaps) and the outer reach
                    table.setdefault(name, {})[view] = (cm(mn - rn), cm((ml - mf) - (rl - rf)))
    lines = ["%-9s  front: filled %+5.1f cm, reach %+5.1f cm   back: filled %+5.1f cm, reach %+5.1f cm   side: front %+5.1f cm, back %+5.1f cm" % (
        (name,) + table[name]["front"] + table[name]["back"] + table[name]["side"]) for name, _, _ in reversed(BANDS)]
    hh = max(t.shape[0] for t in tiles)
    sheet = np.full((hh, sum(t.shape[1] for t in tiles), 3), 0.93, dtype=np.float32)
    x = 0
    for t in tiles:
        sheet[hh - t.shape[0]:, x:x + t.shape[1]] = t
        x += t.shape[1]
    return scores, lines, sheet


# ---------------------------------------------------------------------------------------------------------
# Pieces drawn alone (a helmet, a glove, a boot), each at its own scale: only shape and proportions compare.

# How a piece is looked at: (sideways, up, towards the viewer) as (axis, sign) of the model's x, y, z. A glove
# is drawn hanging, fingers down; the model's hand points sideways (+x) in the T-pose.
LOOKS = {"front": ((0, 1), (2, 1), (1, -1)), "side": ((1, 1), (2, 1), (0, 1)),
         "hand_back": ((1, 1), (0, -1), (2, 1)), "hand_side": ((2, 1), (0, -1), (1, -1))}


class Loose:
    def __init__(self, look, mpp, top, left):
        (ua, us), (va, vs), (da, ds) = LOOKS[look]
        self.x0 = self.y0 = 0
        self.px = lambda p: (left + us * p[:, ua] / mpp, top - vs * p[:, va] / mpp, ds * p[:, da])


def piece(tris, look, drawn, pad=30):
    """One piece of the model over its drawing, both made equally tall. Returns (overlap, width:height of the
    drawing and of the model, [model's width minus the drawing's in each quarter from the top, as a share of
    the height], picture). The drawing may be mirrored (a left or a right glove): the better way counts."""
    (ua, us), (va, vs), _ = LOOKS[look]
    pts = tris.reshape(-1, 3)
    u, v = us * pts[:, ua], vs * pts[:, va]
    h = drawn.shape[0]
    mpp = (v.max() - v.min()) / h
    wide = int(max(drawn.shape[1], (u.max() - u.min()) / mpp)) + 2 * pad
    shape = (h, wide)
    view = Loose(look, mpp, v.max() / mpp, pad - u.min() / mpp)
    view.x1, view.y1 = wide, h
    model = animal_ref.raster(view, tris, shape) >= 0
    best = None
    for flip in (False, True):
        ref = np.zeros(shape, dtype=bool)
        ref[:, pad:pad + drawn.shape[1]] = drawn[:, ::-1] if flip else drawn
        for shift in range(-wide // 2, wide // 2, 2):
            moved = np.roll(ref, shift, axis=1)
            score = float((moved & model).sum()) / max(1.0, float((moved | model).sum()))
            if best is None or score > best[0]:
                best = (score, moved)
    score, ref = best
    quarters = []
    for q in range(4):
        rows = slice(q * h // 4, (q + 1) * h // 4)
        quarters.append(float(model[rows].sum() - ref[rows].sum()) / (h // 4) / h)
    cols = np.where(model.any(axis=0))[0]
    tile = np.full(shape + (3,), 0.93, dtype=np.float32)
    tile[model & ref] = (0.62, 0.62, 0.62)
    tile[ref & ~model] = (0.9, 0.2, 0.15)
    tile[model & ~ref] = (0.15, 0.35, 0.95)
    return score, drawn.shape[1] / h, (cols[-1] - cols[0] + 1) / h, quarters, tile


_SHEETS = {}


def drawing(path, where):
    """One drawing of a sheet of pieces: where = (row "top"/"bottom", index in it from the left, or negative from
    the right). Returns its mask."""
    if path not in _SHEETS:
        found, (w, h) = blobs(path)
        _SHEETS[path] = {"top": sorted((b for b in found if (b[0][1] + b[0][3]) / 2 < h / 2), key=lambda b: b[0][0]),
                         "bottom": sorted((b for b in found if (b[0][1] + b[0][3]) / 2 >= h / 2), key=lambda b: b[0][0])}
    return _SHEETS[path][where[0]][where[1]][1]


def drawing_colors(path, where):
    """The same drawing's pixels (rgb 0..1), cut like its mask."""
    drawing(path, where)
    x0, y0, x1, y1 = _SHEETS[path][where[0]][where[1]][0]
    return animal_ref.load_image(path)[y0:y1, x0:x1, :3]


def sample(img, mask, row, col, rad, tall=None, inset=0.0):
    """The drawing's colour around a pixel: the mean of what lies inside the mask there, without the darkest
    quarter (the ink outline). A pixel outside the drawing moves along its row to the nearest drawn one."""
    row = int(min(mask.shape[0] - 1, max(0, row)))
    inside = np.where(mask[row])[0]
    if not len(inside):
        return None
    keep = max(min(4, len(inside) // 4), int(inset * len(inside)))  # this far from the outline (its ink and its shadow)
    col = int(min(inside[-1] - keep, max(inside[0] + keep, col)))
    tall = rad if tall is None else tall  # half the patch's height, when it differs from its half width
    r0, r1, c0, c1 = max(0, row - tall), row + tall + 1, max(0, col - rad), col + rad + 1
    px = img[r0:r1, c0:c1][mask[r0:r1, c0:c1]]
    if not len(px):
        return None
    light = px.sum(axis=1)
    return px[light >= np.quantile(light, 0.25)].mean(axis=0)


def pieces(path, table, tris_of):
    """Compares the pieces of `table` [(label, (row "top"/"bottom", index in the row, from the left or negative
    from the right), look, piece's name, left side only)] with the sheet's drawings; tris_of(name) gives the
    model's triangles. Returns ([(label, overlap, drawn ratio, model ratio, quarters)], picture)."""
    out, tiles = [], []
    for label, (row, index), look, name, left in table:
        tris = tris_of(name)
        if tris is None or not len(tris):
            continue
        if left:
            tris = tris[tris[:, :, 0].mean(axis=1) > 0]
        drawn = drawing(path, (row, index))
        if drawn.shape[0] > 360:  # every piece is judged at the same fineness
            step = drawn.shape[0] / 360.0
            ys = (np.arange(360) * step).astype(int)
            xs = (np.arange(int(drawn.shape[1] / step)) * step).astype(int)
            drawn = drawn[ys][:, xs]
        score, ratio_d, ratio_m, quarters, tile = piece(tris, look, drawn)
        out.append((label, score, ratio_d, ratio_m, quarters))
        tiles.append(tile)
    hh = max(t.shape[0] for t in tiles)
    sheet = np.full((hh, sum(t.shape[1] + 10 for t in tiles), 3), 1.0, dtype=np.float32)
    x = 0
    for t in tiles:
        sheet[:t.shape[0], x:x + t.shape[1]] = t
        x += t.shape[1] + 10
    return out, sheet
