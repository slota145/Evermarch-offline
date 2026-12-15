"""Parts of town houses from the kit sheets (concept-art/referencje/ref_miasto_sciany/otwory/dachy.jpg): storeys of
stone or of a timber frame with plaster between its timbers, their doors and windows, chimneys.

A storey stands on a rectangle [x0, y0, x1, y1] (its outer faces). Its sides are named by where they look:
s (front, -y), e (+x), n (back, +y), w (-x). Along a side, s runs from its left end to its right end seen from
outside, z is up from the ground. Openings and bays are given in those measures.
Called as kind(kit, p, level) like building_parts (level 0 = massing boxes, 1 = structure, 2 = everything).
"""
import math

from mathutils import Vector as V

from building_kit import UP, Arch, Square

TIMBER = 0.2  # the frame's timbers: their width on the face
DEPTH = 0.14  # and how deep they are; they stand OUT proud of the plaster
OUT = 0.035


class Face:
    """One side of a rectangle: at(s, z, out) -> the point s along it, z up, `out` metres outside its plane."""

    def __init__(self, rect, side):
        x0, y0, x1, y1 = rect
        self.side = side
        if side == "s":
            self.o, self.a, self.n, self.length = V((x0, y0, 0)), V((1, 0, 0)), V((0, -1, 0)), x1 - x0
        elif side == "e":
            self.o, self.a, self.n, self.length = V((x1, y0, 0)), V((0, 1, 0)), V((1, 0, 0)), y1 - y0
        elif side == "n":
            self.o, self.a, self.n, self.length = V((x1, y1, 0)), V((-1, 0, 0)), V((0, 1, 0)), x1 - x0
        else:
            self.o, self.a, self.n, self.length = V((x0, y1, 0)), V((0, -1, 0)), V((-1, 0, 0)), y1 - y0

    def at(self, s, z, out=0.0):
        return self.o + self.a * s + UP * z + self.n * out

    def plane(self, out=0.0):
        return lambda s, z: self.at(s, z, out)


def _quad(kit, f, s0, s1, z0, z1, out, role, tone=1.0, shades=None):
    kit.face([f.at(s0, z0, out), f.at(s1, z0, out), f.at(s1, z1, out), f.at(s0, z1, out)], role, tone, shades)


def _timber(kit, f, a, b, out=OUT - DEPTH / 2.0, width=TIMBER, depth=DEPTH, ends=(False, False), role="timber", tone=None):
    """A straight timber on a face from (s, z) a to (s, z) b."""
    pa, pb = f.at(a[0], a[1], out), f.at(b[0], b[1], out)
    if (pb - pa).length < 0.02:
        return
    kit.beam([pa, pb], width, depth, role, up=f.n, ends=ends, wobble=0.02, tone=tone, back=False)


# -- doors and windows ------------------------------------------------------------------------------------------
def planks(kit, f, s0, s1, z0, top, out, role="wood", width=0.17, straps=(), ring=None):
    """A plank door filling s0..s1 from z0 up to top(s) (a number or a function), `out` from the face: planks of
    uneven tone over a dark backing, iron straps across at the given heights, a ring handle at (s, z)."""
    topf = top if callable(top) else (lambda s: top)
    rng = kit.rng
    n = max(2, int(round((s1 - s0) / width)))
    for i in range(n):
        a, b = s0 + (s1 - s0) * i / n, s0 + (s1 - s0) * (i + 1) / n
        cols = [a + (b - a) * k / 3.0 for k in range(4)]
        lift = rng.uniform(-0.004, 0.006)
        bottom = [f.at(c + (0.006 if k == 0 else -0.006 if k == 3 else 0.0), z0, out + lift) for k, c in enumerate(cols)]
        top_pts = [f.at(c + (0.006 if k == 0 else -0.006 if k == 3 else 0.0), topf(c), out + lift) for k, c in enumerate(cols)]
        t = rng.uniform(0.82, 1.1)
        for k in range(3):
            kit.face([bottom[k], bottom[k + 1], top_pts[k + 1], top_pts[k]], role, t, [0.9, 0.9, 1.0, 1.0])
    cols = [s0 + (s1 - s0) * k / 8.0 for k in range(9)]
    kit.face([f.at(c, z0, out - 0.01) for c in cols] + [f.at(c, topf(c), out - 0.01) for c in reversed(cols)], "dark", 1.0)
    for z in straps:
        a, b = s0 + 0.05, s1 - (s1 - s0) * 0.25
        kit.bar(f.at(a, z, out + 0.012), f.at(b, z, out + 0.012), 0.07, 0.014, "iron", up=f.n)
        kit.bar(f.at(b, z, out + 0.012), f.at(b + 0.09, z, out + 0.012), 0.11, 0.016, "iron", up=f.n, taper=0.5)
    if ring:
        s, z = ring
        c = f.at(s, z, out + 0.03)
        pts = [c + f.a * (0.055 * math.sin(2 * math.pi * k / 8)) + UP * (0.055 * math.cos(2 * math.pi * k / 8)) for k in range(9)]
        kit.tube(pts, 0.012, "iron", sides=4, caps=(False, False))
        kit.bar(f.at(s, z + 0.035, out + 0.01), f.at(s, z + 0.09, out + 0.01), 0.07, 0.02, "iron", up=f.n)


def glass(kit, f, s0, s1, z0, z1, out, frame=0.07, cross=True, arch=False):
    """A window's glass `out` from the face with a timber frame round it and a cross of glazing bars."""
    mid = (s0 + s1) / 2.0
    r = (s1 - s0) / 2.0
    spring = z1 - r if arch else z1
    top = (lambda s: spring + math.sqrt(max(0.0, r * r - (s - mid) ** 2))) if arch else (lambda s: z1)
    cols = [s0 + (s1 - s0) * k / 8.0 for k in range(9)]
    kit.face([f.at(c, z0, out - 0.02) for c in cols] + [f.at(c, top(c), out - 0.02) for c in reversed(cols)], "glass", 1.0,
             [0.75] * 9 + [1.1] * 9)
    w, d = frame, 0.06
    o = out + 0.005
    up = f.n
    kit.bar(f.at(s0, z0 + w / 2, o), f.at(s1, z0 + w / 2, o), w, d, "wood", up=up)
    kit.bar(f.at(s0 + w / 2, z0, o), f.at(s0 + w / 2, spring, o), w, d, "wood", up=up)
    kit.bar(f.at(s1 - w / 2, z0, o), f.at(s1 - w / 2, spring, o), w, d, "wood", up=up)
    if arch:
        pts = [f.at(mid - math.cos(math.pi * k / 8) * (r - w / 2), spring + math.sin(math.pi * k / 8) * (r - w / 2), o) for k in range(9)]
        kit.tube(pts, w / 2, "wood", sides=4, caps=(False, False))
    else:
        kit.bar(f.at(s0, z1 - w / 2, o), f.at(s1, z1 - w / 2, o), w, d, "wood", up=up)
    if cross:
        zm = z0 + (spring - z0) * 0.5
        kit.bar(f.at(s0 + w, zm, o - 0.01), f.at(s1 - w, zm, o - 0.01), 0.04, 0.035, "wood", up=up)
        kit.bar(f.at(mid, z0 + w, o - 0.01), f.at(mid, top(mid) - w, o - 0.01), 0.04, 0.035, "wood", up=up)


def shutter(kit, f, s0, s1, z0, z1, out, role="wood", hinges=True):
    """A shutter of upright boards lying on the face, with two battens behind (seen as their ends) and iron hinges."""
    rng = kit.rng
    n = max(2, int(round((s1 - s0) / 0.13)))
    for i in range(n):
        a, b = s0 + (s1 - s0) * i / n + 0.004, s0 + (s1 - s0) * (i + 1) / n - 0.004
        p = [f.at(a, z0, out), f.at(b, z0, out), f.at(b, z1, out), f.at(a, z1, out)]
        q = [v + f.n * 0.035 for v in p]
        t = rng.uniform(0.85, 1.08)
        kit.face(q, role, t)
        kit.face([p[3], p[2], q[2], q[3]], role, t * 1.15)  # top edge
        kit.face([p[0], p[3], q[3], q[0]], role, t * 0.7)
        kit.face([p[2], p[1], q[1], q[2]], role, t * 0.7)
    if hinges:
        for z in (z0 + (z1 - z0) * 0.22, z0 + (z1 - z0) * 0.78):
            kit.bar(f.at(s0 + 0.03, z, out + 0.04), f.at(s1 - 0.05, z, out + 0.04), 0.05, 0.012, "iron", up=f.n)


def window(kit, f, mid, w, sill, h, out=-0.09, kind="glass", frame_role="timber", arch=False):
    """A window centred at s = mid, w wide, from sill to sill + h, its glass `out` from the face.
    kind: glass | shutters (open, beside it) | closed (shutters shut) | bars (iron bars, no glass frame)."""
    s0, s1 = mid - w / 2.0, mid + w / 2.0
    z0, z1 = sill, sill + h
    if kind == "bars":
        cols = [s0 + (s1 - s0) * k / 8.0 for k in range(9)]
        kit.face([f.at(c, z0, out - 0.03) for c in cols] + [f.at(c, z1, out - 0.03) for c in reversed(cols)], "dark", 1.0)
        for k in range(1, 4):
            s = s0 + w * k / 4.0
            kit.bar(f.at(s, z0, out + 0.04), f.at(s, z1, out + 0.04), 0.035, 0.035, "iron", up=f.n)
        for z in (z0 + h * 0.36, z0 + h * 0.7):
            kit.bar(f.at(s0, z, out + 0.03), f.at(s1, z, out + 0.03), 0.03, 0.03, "iron", up=f.n)
        return
    if kind == "closed":
        cols = [s0 + (s1 - s0) * k / 8.0 for k in range(9)]
        kit.face([f.at(c, z0, out - 0.03) for c in cols] + [f.at(c, z1, out - 0.03) for c in reversed(cols)], "dark", 1.0)
        shutter(kit, f, s0, mid, z0, z1, out + 0.02)
        shutter(kit, f, mid, s1, z0, z1, out + 0.02)
        return
    glass(kit, f, s0, s1, z0, z1, out, arch=arch)
    if kind == "shutters":
        sw = w / 2.0 + 0.04
        shutter(kit, f, s0 - 0.1 - sw, s0 - 0.1, z0 - 0.02, z1 + 0.02, OUT + 0.005, hinges=False)
        shutter(kit, f, s1 + 0.1, s1 + 0.1 + sw, z0 - 0.02, z1 + 0.02, OUT + 0.005, hinges=False)


# -- storeys --------------------------------------------------------------------------------------------------
def _quoins(kit, rect, z0, z1, course=0.3, long=0.5, short=0.34, proud=0.015):
    """Big corner stones, long on one face and short on the other in turns, standing proud of both faces."""
    x0, y0, x1, y1 = rect
    rng = kit.rng
    n = max(1, int(round((z1 - z0) / course)))
    for cx, cy, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x1, y1, -1, -1), (x0, y1, 1, -1)):
        for k in range(n):
            za, zb = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
            lx, ly = (long, short) if (k + (cx == x1) + (cy == y1)) % 2 == 0 else (short, long)
            lx += rng.uniform(-0.04, 0.04)
            ly += rng.uniform(-0.04, 0.04)
            c = V((cx + sx * (lx / 2.0 - proud), cy + sy * (ly / 2.0 - proud), za + 0.006))
            kit.block(c, (lx, ly, zb - za - 0.012), "stone", tone=rng.uniform(0.95, 1.12), chamfer=0.07, jitter=0.01)


def stone_storey(kit, p, level):
    """A storey of stone walls. rect, z0, z1 (top), thick, quoins (True), sides: {"s": [opening, ...], ...} where an
    opening is {"kind": "arch_door" | "door" | "bars" | "window" | "shutters" | "arch_window", "at": s of its middle,
    "w": width, "h": height, "sill": z of its foot (doors: z0)}; stones: {"course": [lo, hi], "length": [lo, hi]}."""
    rect = p["rect"]
    z0, z1 = p.get("z0", 0.0), p["z1"]
    if level == 0:
        kit.box((rect[0], rect[1], z0), (rect[2], rect[3], z1), "stone", skip="b")
        return
    stones = p.get("stones", {})
    course, lens = tuple(stones.get("course", (0.25, 0.33))), tuple(stones.get("length", (0.38, 0.62)))
    q = 0.32 if p.get("quoins", True) else 0.0
    thick = p.get("thick", 0.45)
    for side in "senw":
        f = Face(rect, side)
        holes = []
        for o in p.get("sides", {}).get(side, []):
            kind, mid, w, h = o["kind"], o["at"], o["w"], o["h"]
            foot = o.get("sill", z0)
            if kind in ("arch_door", "arch_window"):
                holes.append((o, Arch(mid, w, foot, foot + h, o.get("ring", 0.22))))
            else:
                holes.append((o, Square(mid, w, foot, foot + h, o.get("ring", 0.16), sill=kind not in ("door",))))
        kit.masonry(f.plane(), q, f.length - q, z0, z1, "stone", course, lens, openings=[h for _o, h in holes],
                    proud=(0.03, 0.05), inset=0.05, edge=0.5)
        if level < 2:
            continue
        for o, hole in holes:
            kind, mid, w, h = o["kind"], o["at"], o["w"], o["h"]
            foot = o.get("sill", z0)
            depth = min(thick * 0.55, 0.26)
            if isinstance(hole, Arch):
                kit.arch(f.plane(), hole, "stone", depth=depth, reveal="stone_dark")
            else:
                kit.lintel(f.plane(), hole, "stone", depth=depth, reveal="stone_dark")
            if kind in ("arch_door", "door"):
                r = w / 2.0
                spring = hole.spring if isinstance(hole, Arch) else foot + h
                top = (lambda s, mid=mid, r=r, spring=spring: spring + math.sqrt(max(0.0, r * r - (s - mid) ** 2))) if kind == "arch_door" else foot + h
                planks(kit, f, mid - r, mid + r, foot, top, -depth + 0.02, straps=(foot + 0.35, foot + min(h - 0.4, 1.45)),
                       ring=(mid + r * 0.55, foot + 1.0))
            else:
                window(kit, f, mid, w, foot, h, -depth + 0.04, kind=o.get("look", "bars" if kind == "bars" else "glass"),
                       arch=kind == "arch_window")
    if q > 0.0:
        _quoins(kit, rect, z0, z1)
    if p.get("cap", True):  # the wall's top, seen where nothing stands on it
        x0, y0, x1, y1 = rect
        t = thick
        ring = [((x0, y0), (x1, y0), (x1 - t, y0 + t), (x0 + t, y0 + t)), ((x1, y0), (x1, y1), (x1 - t, y1 - t), (x1 - t, y0 + t)),
                ((x1, y1), (x0, y1), (x0 + t, y1 - t), (x1 - t, y1 - t)), ((x0, y1), (x0, y0), (x0 + t, y0 + t), (x0 + t, y1 - t))]
        for quad in ring:
            kit.face([V((x, y, z1 - 0.01)) for x, y in quad], "stone", 0.85)


def _bay_cells(kit, f, s0, s1, z0, z1, fill, t, o):
    """Timbers of one bay of a frame wall between the stud centres s0, s1 and the sill / plate z0, z1 (their inner
    edges); returns [(s0, s1, z0, z1)] of the plastered cells left between them."""
    a, b = s0 + t / 2.0, s1 - t / 2.0
    kind = fill if isinstance(fill, str) else fill.get("fill", "plain")
    spec = {} if isinstance(fill, str) else fill
    cells = []
    if kind in ("plain", "diag", "diag_l", "cross", "arc_l", "arc_r"):
        cells.append((a, b, z0, z1))
        if kind in ("diag", "cross"):
            _timber(kit, f, (a + 0.02, z0), (b - 0.02, z1), width=t * 0.85, out=OUT - DEPTH / 2.0 - 0.005)
        if kind in ("diag_l", "cross"):
            _timber(kit, f, (b - 0.02, z0), (a + 0.02, z1), width=t * 0.85, out=OUT - DEPTH / 2.0 - 0.01)
        if kind in ("arc_l", "arc_r"):
            post_s, far_s = (a, b) if kind == "arc_l" else (b, a)
            hi = f.at(post_s, z1 - 0.06, OUT - DEPTH / 2.0)
            lo = f.at(post_s + (far_s - post_s) * 0.78, z0, OUT - DEPTH / 2.0)
            corner = f.at(post_s, z0, OUT - DEPTH / 2.0)
            kit.brace(hi, lo, DEPTH, t * 0.8, sag=0.32, segs=6, up=corner)
        return cells
    if kind == "rails":
        za, zb = z0 + (z1 - z0) / 3.0, z0 + 2.0 * (z1 - z0) / 3.0
        for z in (za, zb):
            _timber(kit, f, (a, z), (b, z), width=t * 0.9, out=OUT - DEPTH / 2.0 - 0.004)
        h = t * 0.45
        return [(a, b, z0, za - h), (a, b, za + h, zb - h), (a, b, zb + h, z1)]
    # openings: two studs either side, a rail under (windows) and over it
    w = spec.get("w", 0.9 if "window" in kind or kind in ("shutters", "closed") else 1.05)
    mid = spec.get("at", (a + b) / 2.0 - s0) + s0 if "at" in spec else (a + b) / 2.0
    sa, sb = mid - w / 2.0 - t / 2.0, mid + w / 2.0 + t / 2.0
    door = kind in ("door", "wide_door")
    sill = z0 if door else spec.get("sill", z0 + 0.62)
    head = sill + spec.get("h", 2.02 if door else 0.95)
    head = min(head, z1 - 0.12)
    for s in (sa, sb):
        if a + 0.05 < s < b - 0.05:
            _timber(kit, f, (s, z0), (s, z1), out=OUT - DEPTH / 2.0 - 0.003)
    rails = [head + t * 0.45] + ([] if door else [sill - t * 0.45])
    for z in rails:
        _timber(kit, f, (a, z), (b, z), width=t * 0.9, out=OUT - DEPTH / 2.0 - 0.006)
    if sa - t / 2.0 > a + 0.05:
        cells.append((a, sa - t / 2.0, z0, z1))
    if sb + t / 2.0 < b - 0.05:
        cells.append((sb + t / 2.0, b, z0, z1))
    cells.append((sa + t / 2.0, sb - t / 2.0, head + t * 0.9, z1))
    if not door and sill - t * 0.9 > z0 + 0.05:
        cells.append((sa + t / 2.0, sb - t / 2.0, z0, sill - t * 0.9))
    s0w, s1w = sa + t / 2.0, sb - t / 2.0
    if door:
        straps = (sill + 0.32, sill + (head - sill) * 0.75)
        if kind == "wide_door":
            m = (s0w + s1w) / 2.0
            planks(kit, f, s0w, m - 0.005, sill, head, -0.06, straps=straps, ring=(m - 0.14, sill + 1.0))
            planks(kit, f, m + 0.005, s1w, sill, head, -0.06, straps=(), ring=(m + 0.14, sill + 1.0))
            for x0, x1 in ((s0w, m), (m, s1w)):  # Z battens
                _timber(kit, f, (x0 + 0.08, sill + 0.35), (x1 - 0.08, sill + (head - sill) * 0.72), width=0.09, depth=0.04, out=-0.06 + 0.035)
        else:
            planks(kit, f, s0w, s1w, sill, head, -0.06, straps=straps, ring=(s0w + (s1w - s0w) * 0.78, sill + 1.0))
    else:
        look = {"window": "glass", "shutters": "shutters", "closed": "closed", "bars": "bars"}.get(kind, "glass")
        window(kit, f, (s0w + s1w) / 2.0, s1w - s0w, sill, head - sill, -0.07, kind=look)
    return cells


def frame_storey(kit, p, level):
    """A storey of a timber frame with plaster between the timbers (the kit sheets' walls). rect, z0, z1 (top of
    its plate), thick (the wall's body behind the face), timber: width of the timbers, plaster: the plaster's role,
    sides: {"s": [bay, ...], ...}: bays from left to right seen from outside, each {"w": share of the side,
    "fill": plain | diag | diag_l | cross | arc_l | arc_r | rails | window | shutters | closed | bars | door |
    wide_door, "at": s of an opening's middle from the bay's left stud, "w": its width, "sill", "h"} or a fill's name
    (equal shares); a side not given is plain bays about 1.3 m wide. over: how far the plate runs past the corners, open: sides left without a wall ("sw")."""
    rect = p["rect"]
    z0, z1 = p.get("z0", 0.0), p["z1"]
    t = p.get("timber", TIMBER)
    role = p.get("plaster", "plaster")
    if level == 0:
        if not p.get("open"):
            kit.box((rect[0], rect[1], z0), (rect[2], rect[3], z1), role, skip="b")
        return
    over = p.get("over", 0.08)
    for side in "senw":
        if side in p.get("open", ""):  # an open side (a shed): no wall at all
            continue
        f = Face(rect, side)
        L = f.length
        bays = p.get("sides", {}).get(side)
        if bays is None:
            n = max(1, int(round(L / 1.3)))
            bays = ["plain"] * n
        shares = [b.get("share", 1.0) if isinstance(b, dict) else 1.0 for b in bays]
        total = sum(shares)
        # sill, plate and corner posts
        ends = (side in "sn", side in "sn")
        _timber(kit, f, (-over * (side in "sn"), z0 + t / 2.0), (L + over * (side in "sn"), z0 + t / 2.0), ends=ends,
                out=OUT - DEPTH / 2.0 + 0.004)
        _timber(kit, f, (-over * (side in "sn"), z1 - t / 2.0), (L + over * (side in "sn"), z1 - t / 2.0), ends=ends,
                out=OUT - DEPTH / 2.0 + 0.008)
        edges = [0.0]
        for sh in shares:
            edges.append(edges[-1] + L * sh / total)
        cuts = [t / 2.0] + edges[1:-1] + [L - t / 2.0]
        for k, s in enumerate(cuts):
            _timber(kit, f, (s, z0 + t), (s, z1 - t), out=OUT - DEPTH / 2.0 + (0.006 if k in (0, len(cuts) - 1) else 0.0))
        cells = []
        for k, bay in enumerate(bays):
            cells += _bay_cells(kit, f, cuts[k], cuts[k + 1], z0 + t, z1 - t, bay, t, 0)
        if level < 2:
            continue
        for s0, s1, za, zb in cells:
            if s1 - s0 > 0.04 and zb - za > 0.04:
                kit.patches(f.plane(0.0), s0 - 0.03, s1 + 0.03, za - 0.03, zb + 0.03, role, cell=p.get("cell", 0.7), relief=0.0, tone=(0.95, 1.04))
        # the wall's body behind the openings: a dark face, so nothing shows through between cells and timbers
        _quad(kit, f, 0.0, L, z0, z1, -0.15, "plaster", 0.5)


def chimney(kit, p, level):
    """A chimney stack. at: [x, y] its middle, size: [x, y], z0: its foot, top, type: stone | brick,
    pots: how many clay pots on a brick stack, base: [height, widening] of a wider foot (stone)."""
    x, y = p["at"]
    sx, sy = p["size"]
    z0, top = p.get("z0", 0.0), p["top"]
    kind = p.get("type", "stone")
    rect = (x - sx / 2.0, y - sy / 2.0, x + sx / 2.0, y + sy / 2.0)
    if level == 0:
        kit.box((rect[0], rect[1], z0), (rect[2], rect[3], top), "stone" if kind == "stone" else "brick", skip="b")
        return
    rng = kit.rng
    cap_h = 0.21 if kind == "stone" else 0.12
    body_top = top - cap_h
    if kind == "stone":
        course, lens = (0.2, 0.27), (0.26, 0.42)
        role = "stone"
    else:
        course, lens = (0.11, 0.13), (0.24, 0.28)
        role = "brick"
    bh, bw = p.get("base", (0.0, 0.0))
    if bh > 0.0:  # a wider foot whose top slopes in to the stack (the sheet's stone chimney)
        wide = (rect[0] - bw, rect[1] - bw, rect[2] + bw, rect[3] + bw)
        for side in "senw":
            f = Face(wide, side)
            kit.masonry(f.plane(), 0.0, f.length, z0, z0 + bh, role, course, lens, proud=(0.015, 0.03), inset=0.03)
        zt = z0 + bh
        for side in "senw":
            fo, fi = Face(wide, side), Face(rect, side)
            kit.face([fo.at(0.0, zt), fo.at(fo.length, zt), fi.at(fi.length, zt + bw * 1.4), fi.at(0.0, zt + bw * 1.4)], "stone", 0.95)
        z0 = zt + bw * 0.4
    for side in "senw":
        f = Face(rect, side)
        kit.masonry(f.plane(), 0.0, f.length, z0, body_top, role, course, lens, proud=(0.012, 0.022), inset=0.025)
    g = 0.05
    kit.block(V((x, y, body_top - 0.01)), (sx + 2 * g, sy + 2 * g, cap_h), role, chamfer=0.06, jitter=0.006, tone=rng.uniform(0.95, 1.05))
    kit.face([V((x - sx / 2 + 0.05, y - sy / 2 + 0.05, top + 0.003)), V((x + sx / 2 - 0.05, y - sy / 2 + 0.05, top + 0.003)),
              V((x + sx / 2 - 0.05, y + sy / 2 - 0.05, top + 0.003)), V((x - sx / 2 + 0.05, y + sy / 2 - 0.05, top + 0.003))], "soot", 1.0)
    if kind != "stone" and level >= 2:
        n = p.get("pots", 1)
        for k in range(n):
            px = x + (k - (n - 1) / 2.0) * (sx / max(1, n))
            _pot(kit, V((px, y, top)), 0.14, 0.4)


def _pot(kit, base, r, h):
    """A clay chimney pot: a short tapered tube with a rolled lip."""
    sides = 8
    rings = [(0.0, r), (h * 0.75, r * 0.82), (h * 0.8, r * 0.98), (h, r * 0.95)]
    pts = []
    for z, rr in rings:
        pts.append([base + V((math.cos(2 * math.pi * k / sides) * rr, math.sin(2 * math.pi * k / sides) * rr, z)) for k in range(sides)])
    for i in range(len(pts) - 1):
        for k in range(sides):
            a, b = pts[i][k], pts[i][(k + 1) % sides]
            c, d = pts[i + 1][(k + 1) % sides], pts[i + 1][k]
            kit.face([a, b, c, d], "clay", 0.9 + 0.2 * (k % 2))
    inner = [base + V((math.cos(2 * math.pi * k / sides) * r * 0.7, math.sin(2 * math.pi * k / sides) * r * 0.7, h - 0.01)) for k in range(sides)]
    for k in range(sides):
        kit.face([pts[-1][k], pts[-1][(k + 1) % sides], inner[(k + 1) % sides], inner[k]], "clay", 1.1)
    kit.face(inner, "soot", 1.0)


def joists(kit, p, level):
    """Joist ends of an upper storey jettied out over the one below: rect (the lower storey's outer faces), z (top
    of the lower storey = foot of the upper one), over (how far the upper storey stands out), sides ("sn"),
    size [width, height], spacing. A board closes the underside between the two faces."""
    if level < 1:
        return
    rect, z, over = p["rect"], p["z"], p.get("over", 0.35)
    w, h = p.get("size", (0.15, 0.17))
    step = p.get("spacing", 0.55)
    for side in p.get("sides", "sn"):
        f = Face(rect, side)
        n = max(2, int(round(f.length / step)))
        for k in range(n + 1):
            sp = f.length * k / n
            kit.bar(f.at(sp, z - h / 2.0, -0.05), f.at(sp, z - h / 2.0, over + 0.06), w, h, "timber", up=UP,
                    tone=kit.rng.uniform(0.9, 1.05))
        if level >= 2:  # the underside between the joists, in shadow
            a, b = f.at(-0.02, z - h, 0.0), f.at(f.length + 0.02, z - h, 0.0)
            kit.face([b, a, a + f.n * over, b + f.n * over], "timber", 0.6)


def dormer(kit, p, level):
    """A gabled dormer window on a slope of a gable roof (its ridge along x): x (middle), side (-1: the front slope
    at -y, +1: the back), out (how far its face stands from the ridge, m), w (width), wall (height of its face),
    pitch (rise / half width of its little roof), roof: the main roof's {y, eave, ridge}, role (the roof's tiles),
    window: look (glass | shutters | closed)."""
    roof = p["roof"]
    k = (roof["ridge"] - roof["eave"]) / roof["y"]
    side = p.get("side", -1)
    x, w = p["x"], p.get("w", 1.1)
    yf = p["out"]  # |y| of the face
    zb = roof["eave"] + (roof["y"] - yf) * k - 0.05  # where the face meets the main roof
    wall = p.get("wall", 1.05)
    zt = zb + wall
    pitch = p.get("pitch", 1.0)
    zr = zt + (w / 2.0 + 0.12) * pitch
    back = roof["y"] - (zr - roof["eave"]) / k  # |y| where its ridge runs into the main roof
    rect = [x - w / 2.0, side * yf, x + w / 2.0, side * yf + 0.1] if side < 0 else [x - w / 2.0, side * yf - 0.1, x + w / 2.0, side * yf]
    f = Face(rect, "s" if side < 0 else "n")
    L = f.length
    if level == 0:
        kit.face([f.at(0, zb), f.at(L, zb), f.at(L, zt), f.at(L / 2, zr), f.at(0, zt)], "plaster")
        return
    # the face: plaster, a corner post each side, a plate, the window
    kit.face([f.at(0, zb, -0.02), f.at(L, zb, -0.02), f.at(L, zt, -0.02), f.at(L / 2, zr - 0.05, -0.02), f.at(0, zt, -0.02)], "plaster", 1.0)
    for sp in (0.06, L - 0.06):
        kit.bar(f.at(sp, zb, 0.02), f.at(sp, zt, 0.02), 0.12, 0.1, "timber", up=f.n)
    kit.bar(f.at(-0.04, zt - 0.06, 0.03), f.at(L + 0.04, zt - 0.06, 0.03), 0.12, 0.12, "timber", up=UP)
    kit.bar(f.at(-0.04, zb + 0.06, 0.03), f.at(L + 0.04, zb + 0.06, 0.03), 0.12, 0.1, "timber", up=UP)
    window(kit, f, L / 2.0, min(0.6, L - 0.4), zb + 0.2, wall - 0.4, 0.035, kind=p.get("window", "glass"))
    # the cheeks: plaster triangles from the face's sides back to the roof
    for sx in (-1.0, 1.0):
        xs = x + sx * w / 2.0
        a, b = V((xs, side * yf, zb)), V((xs, side * yf, zt))
        c = V((xs, side * (roof["y"] - (zt - roof["eave"]) / k), zt))
        tri = [a, c, b] if sx * side > 0 else [a, b, c]
        kit.face(tri, "plaster", 0.85)
    # its roof: a small gable roof with the ridge along y, from 0.25 before the face back into the main roof
    y0, y1 = side * (yf + 0.25), side * back
    with kit.place(((x), (y0 + y1) / 2.0, 0.0), math.pi / 2.0):
        from building_parts import gable_roof
        gable_roof(kit, {"x": abs(y1 - y0) / 2.0, "y": w / 2.0 + 0.22, "eave": zt - 0.1, "ridge": zr + 0.05,
                         "role": p.get("role", "tile"), "tile": p.get("tile", (0.24, 0.32)), "lift": 0.03, "rows": p.get("rows"),
                         "ridge_over": 0.05, "verge": (0.1, 0.14), "cap": 0.3}, level)


PARTS = {"stone_storey": stone_storey, "frame_storey": frame_storey, "chimney": chimney, "joists": joists, "dormer": dormer}
