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


def figures(path):
    """The sheet's upright figures: {view: mask (bool array cut to the figure's box)}, and the whole mask."""
    img = animal_ref.load_image(path)[:, :, :3]
    h, w = img.shape[:2]
    bg = np.median(np.concatenate([img[:8].reshape(-1, 3), img[-8:].reshape(-1, 3)]), axis=0)
    raw = np.abs(img - bg).sum(axis=2) > 0.11
    raw &= animal_ref.box_sum(raw, 2) > 12
    f = 4
    low = raw[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).mean(axis=(1, 3)) > 0.3
    label = np.zeros(low.shape, dtype=np.int32)
    boxes = []
    for y0, x0 in zip(*np.where(low)):
        if label[y0, x0]:
            continue
        n = len(boxes) + 1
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
        boxes.append((n, box, count))
    tallest = max(b[3] - b[1] for _, b, _ in boxes)
    upright = sorted((b for b in boxes if b[1][3] - b[1][1] > 0.75 * tallest), key=lambda b: b[1][0])
    if len(upright) < 3:
        raise RuntimeError("%s: %d upright figures found, front, side and back are needed" % (path, len(upright)))
    out = {}
    for view, (n, (x0, y0, x1, y1), _) in zip(VIEWS, upright):
        own = np.kron(label[y0:y1 + 1, x0:x1 + 1] == n, np.ones((f, f), dtype=bool))
        part = raw[y0 * f:(y1 + 1) * f, x0 * f:(x1 + 1) * f] & own
        part = animal_ref.fill_holes(np.pad(part, 2))[2:-2, 2:-2]
        rows, cols = np.where(part.any(axis=1))[0], np.where(part.any(axis=0))[0]
        out[view] = part[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    return out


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
