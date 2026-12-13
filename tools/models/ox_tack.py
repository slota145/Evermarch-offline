"""Pack ox tack T1-T6 (D-378), built on the finished ox in Blender (imported by gen_animals.py).

Reference: concept-art/referencje/ref_wierzchowiec_wol_c.jpg (one ox per tier, left to right, top to bottom):
  T1 folded grey blanket, rope girth, rope halter with a knotted lead, one sack
  T2 pad and a wooden pack saddle (two bucks, side bars, leather seat), a sack each side, halter, two girths
  T3 green cloth with a light hem, pack saddle, a crate on the side, bedroll behind, an iron pot, breast strap
  T4 red cloth with gold hem, saddle with brass, a brass-bound chest, halter with a gold tassel
  T5 quilted leather over the shoulders, steel-fitted saddle, an iron-bound chest, harness straps
  T6 steel face plate, blue caparison with gold hem, steel chest, gilded horn tips and hooves

Built with horse_tack.Tack: shells of the ox's own faces pushed out (they keep the skin's weights) and loose
pieces that take the weights of the nearest vertex. Coordinates: metres, front is -Y, up is +Z, left is +X.
"""
import math

from mathutils import Matrix, Vector

import horse_tack
from horse_tack import C, Tack, _panel

C = dict(C, **{name: horse_tack.hexc(h) for name, h in {
    "wood": "8a6038", "wood_dark": "5e3f24", "wood_light": "a8794a", "sack": "b9a172", "sack_dark": "93804f",
    "grey_cloth": "7d7a72", "grey_cloth2": "67645d", "iron": "3a3a3c", "crate": "a07848", "seat": "6b3a22",
}.items()})

TRUNK = ("root", "spine", "chest")
FRONT_BUCK, BACK_BUCK = 0.02, 0.44   # the pack saddle's two bucks (y)
SEAT_Y = (FRONT_BUCK + BACK_BUCK) / 2
BUCK_HIGH = 0.14                     # how far the front buck's post stands above the back
HEAD_AXIS = Vector((0.0, -0.607, -0.795))  # poll to nose
NOSEBAND = Vector((0.0, -1.00, 0.98))
HEADSTALL = Vector((0.0, -0.74, 1.27))
CHEEK = Vector((0.115, -0.93, 1.02))      # the halter's ring on the cheek
HORN_TIP = (Vector((0.528, -0.955, 1.61)), Vector((0.523, -0.937, 1.56)))  # tip, a little down the horn (P(93,255,120), P(97,266,119))


def _arch(t, y, lift, low):
    """Points across the back at y, `lift` above the skin, from `low` metres under the top on the left over to
    the right."""
    top = t.top_z(y)
    pts = []
    for side in (1, -1):
        row = []
        for dz in (low, low * 0.65, low * 0.35, 0.08):
            p, n = t.surface(y, top - dz, side)
            row.append(Vector((p.x, y, p.z)) + Vector((n.x, 0, n.z)).normalized() * lift)
        pts.append(row)
    return pts[0] + [Vector((0, y, top + lift))] + list(reversed(pts[1]))


def _band(t, pts, w, h, color):
    """A board of w (along y) x h (outwards) bent along pts (a buck, a strap over the back)."""
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        out = d.cross(Vector((0, 1, 0))).normalized()
        if out.dot(Vector((p.x, 0, p.z - 0.8))) < 0:
            out = -out
        ring = [p + Vector((0, -w / 2, 0)) - out * h / 2, p + Vector((0, w / 2, 0)) - out * h / 2,
                p + Vector((0, w / 2, 0)) + out * h / 2, p + Vector((0, -w / 2, 0)) + out * h / 2]
        rings.append([t._vert(q) for q in ring])
    for i in range(len(rings) - 1):
        for k in range(4):
            q = [rings[i][k], rings[i][(k + 1) % 4], rings[i + 1][(k + 1) % 4], rings[i + 1][k]]
            mid = sum((v.co for v in q), Vector()) / 4
            t._face(q, color, mid - (pts[i] + pts[i + 1]) / 2)
    for r, d in ((rings[0], pts[0] - pts[1]), (rings[-1], pts[-1] - pts[-2])):
        t._face(list(r), color, d)


def _loft(t, base, rings, color, n=8, cap_color=None):
    """A round body standing on base: rings of (height, radius x, radius y); colour(i) or a colour."""
    vs = []
    for z, rx, ry in rings:
        vs.append([t._vert(base + Vector((rx * math.cos(2 * math.pi * k / n), ry * math.sin(2 * math.pi * k / n), z))) for k in range(n)])
    for i in range(len(vs) - 1):
        c = color(i) if callable(color) else color
        for k in range(n):
            q = [vs[i][k], vs[i][(k + 1) % n], vs[i + 1][(k + 1) % n], vs[i + 1][k]]
            mid = sum((v.co for v in q), Vector()) / 4
            axis = base + Vector((0, 0, (rings[i][0] + rings[i + 1][0]) / 2))
            t._face(q, c, mid - axis)
    t._face(list(vs[0]), cap_color or (color(0) if callable(color) else color), Vector((0, 0, -1)))
    t._face(list(vs[-1]), cap_color or (color(len(vs) - 2) if callable(color) else color), Vector((0, 0, 1)))


def _sack(t, at, size, color, tie):
    """A tied grain sack hanging with its bottom at `at`: round belly, a pinched neck and a flared top."""
    w, h = size
    prof = [(0.0, 0.55), (0.12, 0.92), (0.4, 1.0), (0.66, 0.9), (0.8, 0.55), (0.86, 0.32), (0.9, 0.32), (1.0, 0.5)]
    rings = [(h * z, w * r * 0.72, w * r) for z, r in prof]
    _loft(t, at, rings, lambda i: tie if i == 5 else (color if i % 2 else color * 0.9))


def _chest(t, centre, size, wood, metal, side):
    """A travel chest hanging on the side (size x across, y along, z up): a body, a rounded lid, metal bands
    and a lock plate on the outward face."""
    sx, sy, sz = size
    t.box(centre, (sx, sy, sz), wood)
    lid = centre + Vector((0, 0, sz / 2))
    t.cylinder(lid + Vector((0, -sy / 2, 0)), lid + Vector((0, sy / 2, 0)), sx / 2, wood * 0.9, n=8)
    for dy in (-sy * 0.32, sy * 0.32):  # bands over body and lid
        t.box(centre + Vector((0, dy, 0)), (sx + 0.012, 0.035, sz + 0.006), metal)
        t.cylinder(lid + Vector((0, dy - 0.0175, 0)), lid + Vector((0, dy + 0.0175, 0)), sx / 2 + 0.006, metal, n=8)
    for dy in (-sy / 2, sy / 2):  # corner strips
        for dz in (-sz / 2,):
            t.box(centre + Vector((0, dy, dz + 0.02)), (sx + 0.01, 0.02, 0.05), metal)
    face = centre + Vector((side * (sx / 2 + 0.01), 0, sz * 0.15))
    t.box(face, (0.016, 0.07, 0.09), metal)
    t.box(face + Vector((side * 0.008, 0, -0.01)), (0.008, 0.026, 0.034), metal * 0.6)


def _crate(t, centre, size, side):
    """A slatted wooden crate: light boards, darker frame and a diagonal brace on the outward face."""
    sx, sy, sz = size
    t.box(centre, (sx, sy, sz), C["crate"])
    out = centre + Vector((side * sx / 2, 0, 0))
    dark = C["wood_dark"]
    for dz in (-sz / 2 + 0.02, sz / 2 - 0.02):
        t.box(out + Vector((side * 0.008, 0, dz)), (0.016, sy, 0.04), dark)
    for dy in (-sy / 2 + 0.02, sy / 2 - 0.02):
        t.box(out + Vector((side * 0.008, dy, 0)), (0.016, 0.04, sz), dark)
    ang = math.atan2(sz - 0.06, sy - 0.06)
    rot = Matrix.Rotation(ang, 3, "X")
    t.box(out + Vector((side * 0.012, 0, 0)), (0.014, math.hypot(sy - 0.06, sz - 0.06), 0.035), dark, rot=rot)
    for dx in (-sx / 2, sx / 2):  # the top's frame
        t.box(centre + Vector((dx * 0.9, 0, sz / 2 + 0.006)), (0.03, sy, 0.014), dark)


def _pot(t, at):
    """An iron cooking pot hanging by its handle."""
    iron = C["iron"]
    _loft(t, at, [(0.0, 0.05, 0.05), (0.03, 0.09, 0.09), (0.09, 0.105, 0.105), (0.15, 0.095, 0.095), (0.165, 0.1, 0.1), (0.18, 0.1, 0.1)],
          lambda i: iron * (1.25 if i == 4 else 1.0))
    pts = [at + Vector((0, -0.1, 0.16)), at + Vector((0, -0.07, 0.25)), at + Vector((0, 0, 0.28)), at + Vector((0, 0.07, 0.25)),
           at + Vector((0, 0.1, 0.16))]
    t.tube(pts, 0.008, iron * 1.3, n=4)


def _bars(t, wood):
    """The pack saddle's side bars and two bucks; returns (back height at the seat, the bars' outer x and z)."""
    bars = {}
    for side in (1, -1):
        mid = (FRONT_BUCK + BACK_BUCK) / 2
        top = t.top_z(mid)
        p, n = t.surface(mid, top - 0.16, side)
        x, z = p.x + side * 0.035, p.z
        bars[side] = (x, z)
        tilt = math.atan2(n.z, abs(n.x))
        rot = Matrix.Rotation(side * -tilt, 3, "Y")
        t.box(Vector((x - side * 0.01, mid, z)), (0.03, BACK_BUCK - FRONT_BUCK + 0.22, 0.13), wood, rot=rot)
    for y, high in ((FRONT_BUCK, BUCK_HIGH), (BACK_BUCK, BUCK_HIGH - 0.02)):
        pts = _arch(t, y, 0.035, 0.18)
        _band(t, pts, 0.07, 0.045, wood)
        top = t.top_z(y) + 0.035
        t.box(Vector((0, y, top + high / 2)), (0.10, 0.075, high), wood)  # the buck's post and its cap
        t.box(Vector((0, y, top + high + 0.02)), (0.15, 0.10, 0.04), wood * 0.8)
    return bars


def _seat(t, color):
    """A padded leather seat between the bucks, an arch across the back."""
    n, ys = 7, [FRONT_BUCK + 0.05 + (BACK_BUCK - FRONT_BUCK - 0.10) * k / 4 for k in range(5)]
    rings = []
    for y in ys:
        back = t.top_z(y)
        ring = []
        for j in range(n):
            a = math.pi * (0.15 + 0.7 * j / (n - 1))
            ring.append(t._vert(Vector((0.17 * math.cos(a), y, back - 0.03 + 0.09 * math.sin(a)))))
        rings.append(ring)
    for k in range(len(rings) - 1):
        for j in range(n - 1):
            q = [rings[k][j], rings[k][j + 1], rings[k + 1][j + 1], rings[k + 1][j]]
            mid = sum((v.co for v in q), Vector()) / 4
            t._face(q, color, Vector((mid.x, 0, 0.3)))
    for ring, d in ((rings[0], Vector((0, -1, 0))), (rings[-1], Vector((0, 1, 0)))):
        t._face(list(ring), color * 0.75, d)


def _pad(t, color, trim, y0=-0.12, y1=0.58, low=0.34, lift=0.016):
    back = t.top_z(SEAT_Y)
    t.shell(lambda c, n, b: b in TRUNK and y0 < c.y < y1 and c.z > back - low, lift, color, trim=trim, lip=0.025)


def _girths(t, color, ys=(FRONT_BUCK + 0.03, BACK_BUCK - 0.03), half=0.03, low=0.14):
    """Girths from bar to bar under the belly (or round the blanket: `low` under the back)."""
    for y in ys:
        top = t.top_z(y) - low
        _strap(t, Vector((0, y, 0.9)), Vector((0, 1, 0)), TRUNK, half * 2, color, lift=0.02, keep=lambda p, top=top: p.z < top, closed=False)


def _head_band(t, at, half, color, offset=0.014):
    _strap(t, at, HEAD_AXIS, ("head",), half * 2, color, lift=offset * 0.6, thick=0.016, axis_reach=0.2)


def _halter(t, strap, ring, lead=True, tassel=None):
    _head_band(t, NOSEBAND, 0.024, strap)
    _head_band(t, HEADSTALL, 0.024, strap)
    for side in (1, -1):
        p = Vector((CHEEK.x * side, CHEEK.y, CHEEK.z))
        t.cylinder(p, p + Vector((side * 0.02, 0, 0)), 0.03, ring, n=6)
        if tassel is not None:  # a tassel hanging from the cheek ring
            _loft(t, p + Vector((side * 0.03, 0, -0.16)), [(0.0, 0.03, 0.03), (0.09, 0.022, 0.022), (0.12, 0.012, 0.012), (0.14, 0.016, 0.016)], tassel, n=6)
    if lead:  # a lead from the left cheek ring, sagging back to the front buck
        a = Vector((CHEEK.x + 0.02, CHEEK.y, CHEEK.z))
        b = Vector((0.12, FRONT_BUCK - 0.02, t.top_z(FRONT_BUCK) + 0.03))
        pts = []
        for k in range(10):
            u = k / 9
            q = a.lerp(b, u)
            q.z -= 0.38 * math.sin(math.pi * u) * (1 - 0.25 * u)
            q.x = 0.12 + 0.2 * math.sin(math.pi * u)
            pts.append(q)
        t.tube(pts, 0.011, strap, n=4)


def _breast(t, color):
    """A breast strap round the front of the chest from the front buck."""
    back = t.top_z(FRONT_BUCK)

    _strap(t, Vector((0, -0.42, back - 0.42)), Vector((0, -0.53, 0.85)), ("chest", "neck", "spine"), 0.06, color, lift=0.02,
           keep=lambda p: p.y < FRONT_BUCK - 0.04, closed=False)


def _section(t, at, normal, bones, keep=None, axis_reach=None):
    """Where the plane through `at` (normal) cuts the ox's skin on `bones`: points ordered round the cut,
    with their outward directions. keep(p): which points count (an open strap); the loop is then cut at its
    largest gap, so the kept stretch comes out in one piece."""
    me = t.src.data
    normal = normal.normalized()
    pts = []
    for e in me.edges:
        a, b = e.vertices
        if t.main[a] not in bones or t.main[b] not in bones:
            continue
        da, db = (t.co[a] - at).dot(normal), (t.co[b] - at).dot(normal)
        if da * db >= 0:
            continue
        p = t.co[a].lerp(t.co[b], da / (da - db))
        if axis_reach is not None and ((p - at) - normal * (p - at).dot(normal)).length > axis_reach:
            continue
        pts.append(p)
    centre = sum(pts, Vector()) / len(pts)
    u = Vector((1, 0, 0)) if abs(normal.x) < 0.9 else Vector((0, 1, 0))
    u = (u - normal * u.dot(normal)).normalized()
    w = normal.cross(u)
    pts.sort(key=lambda p: math.atan2((p - centre).dot(w), (p - centre).dot(u)))
    merged = []
    for p in pts:  # neighbouring cuts of one face lie close together
        if not merged or (p - merged[-1]).length > 0.02:
            merged.append(p)
    if keep is not None:
        flags = [keep(p) for p in merged]
        if not all(flags):
            start = flags.index(False)
            merged = merged[start:] + merged[:start]
            merged = [p for p in merged if keep(p)]
    outs = []
    for p in merged:
        d = p - centre
        outs.append((d - normal * d.dot(normal)).normalized())
    return merged, outs, normal


def _strap(t, at, normal, bones, width, color, lift=0.012, thick=0.014, keep=None, closed=True, axis_reach=None):
    """A flat strap lying round the body in the plane through `at`: a girth, a breast strap, a halter band."""
    pts, outs, n = _section(t, at, normal, bones, keep, axis_reach)
    if len(pts) < 3:
        return
    rings = []
    for p, o in zip(pts, outs):
        base = p + o * lift
        rings.append([t._vert(q) for q in (base - n * width / 2, base + n * width / 2, base + o * thick + n * width / 2, base + o * thick - n * width / 2)])
    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        r0, r1 = rings[i], rings[(i + 1) % len(rings)]
        mid_o = (outs[i] + outs[(i + 1) % len(rings)]).normalized()
        for k, d in ((2, mid_o), (0, -mid_o), (1, n), (3, -n)):
            q = [r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]]
            t._face(q, color, d)
    if not closed:
        for r, i in ((rings[0], 0), (rings[-1], -1)):
            t._face(list(r), color * 0.8, pts[i] - pts[i - 1 if i else 1])


def _hang(t, bars, side, y, depth):
    """Where a load hangs on the bar at y: just outside the body, `depth` (half its thickness) clear."""
    x, z = bars[side]
    p, _ = t.surface(y, z - 0.18, side)
    return Vector((side * (max(abs(x), abs(p.x)) + depth + 0.01), y, z))


def tack(src, light, tier, material, arm):
    """The tack of one tier as a mesh on the ox's skeleton."""
    t = Tack(src, light)
    back = t.top_z(SEAT_Y)
    if tier == 1:
        _pad(t, C["grey_cloth"], C["grey_cloth2"], y0=-0.06, y1=0.50, low=0.36, lift=0.018)
        _pad(t, C["grey_cloth2"], C["grey_cloth"] * 0.85, y0=0.02, y1=0.42, low=0.24, lift=0.04)
        _girths(t, C["rope"], ys=(SEAT_Y,), half=0.018, low=0.0)
        _head_band(t, NOSEBAND, 0.022, C["rope"], 0.018)
        _head_band(t, HEADSTALL, 0.022, C["rope"], 0.018)
        _strap(t, Vector((0, -0.46, 1.12)), Vector((0, -0.9, 0.45)), ("neck", "chest"), 0.035, C["rope"], lift=0.015, thick=0.03)  # a rope round the neck
        chin = Vector((0, NOSEBAND.y + 0.05, NOSEBAND.z - 0.12))
        pts = [chin, chin + Vector((0.02, 0.02, -0.1)), chin + Vector((0.03, 0.06, -0.24)), chin + Vector((0.03, 0.08, -0.36))]
        t.tube(pts, 0.016, C["rope"], n=5)
        t.box(pts[-1] + Vector((0, 0, -0.02)), (0.05, 0.05, 0.05), C["rope_dark"])  # the knot
        _loft(t, pts[-1] + Vector((0, 0, -0.13)), [(0.0, 0.03, 0.03), (0.1, 0.018, 0.018)], C["rope"], n=5)
        p, _ = t.surface(0.36, back - 0.30, 1)
        _sack(t, Vector((p.x + 0.11, 0.36, back - 0.62)), (0.15, 0.40), C["sack"], C["rope_dark"])
    elif tier == 2:
        _pad(t, C["blanket"], C["blanket2"])
        bars = _bars(t, C["wood"])
        _seat(t, C["seat"])
        _girths(t, C["leather_dark"])
        _halter(t, C["leather"], C["steel_dark"])
        for side in (1, -1):
            h = _hang(t, bars, side, SEAT_Y, 0.12)
            _sack(t, h + Vector((0, 0, -0.46)), (0.16, 0.42), C["sack"], C["rope_dark"])
    elif tier == 3:
        _pad(t, C["green"], C["green_trim"], low=0.40)
        bars = _bars(t, C["wood"])
        _seat(t, C["seat"])
        _girths(t, C["leather_dark"])
        _halter(t, C["leather"], C["steel"])
        _breast(t, C["leather"])
        for side in (1, -1):
            h = _hang(t, bars, side, SEAT_Y, 0.13)
            _crate(t, h + Vector((0, 0, -0.18)), (0.26, 0.40, 0.30), side)
        roll = t.top_z(BACK_BUCK + 0.13) + 0.07
        t.cylinder(Vector((0.30, BACK_BUCK + 0.13, roll)), Vector((-0.30, BACK_BUCK + 0.13, roll)), 0.085, C["bedroll"], spiral=C["cream"])
        p, _ = t.surface(BACK_BUCK + 0.14, back - 0.25, 1)
        _pot(t, Vector((p.x + 0.12, BACK_BUCK + 0.16, back - 0.52)))
    elif tier == 4:
        _panel(t, back - 0.22, back - 0.66, -0.08, 0.52, C["red"], C["gold"])
        _pad(t, C["red"], C["gold"], low=0.26)
        bars = _bars(t, C["wood"] * 0.85)
        for y in (FRONT_BUCK, BACK_BUCK):  # brass caps on the bucks
            t.box(Vector((0, y, t.top_z(y) + 0.035 + BUCK_HIGH + 0.04)), (0.12, 0.09, 0.03), C["brass"])
        _seat(t, C["seat"])
        _girths(t, C["leather_dark"])
        _halter(t, C["leather"], C["brass"], tassel=C["gold"])
        _breast(t, C["leather"])
        for side in (1, -1):
            h = _hang(t, bars, side, SEAT_Y, 0.13)
            _chest(t, h + Vector((0, 0, -0.17)), (0.26, 0.40, 0.26), C["wood"], C["brass"], side)
    elif tier == 5:
        def quilt(c, n):
            u, v = math.floor((c.y + c.z) / 0.11), math.floor((c.y - c.z) / 0.11)
            return C["quilt"] if (u + v) % 2 else C["quilt2"]
        faces = t.shell(lambda c, n, b: b in ("neck", "chest", "spine") and -0.50 < c.y < -0.04 and c.z > back - 0.42, 0.03, quilt,
                        trim=C["leather_dark"], lip=0.02)
        taken = []
        for f in faces:
            c = f.calc_center_median()
            if all((c - q).length > 0.14 for q in taken) and f.normal.z > -0.3:
                taken.append(c)
                t.stud(c, f.normal, 0.018, C["stud"])
        _pad(t, C["leather_dark"], C["leather"], y0=0.0, low=0.30)
        bars = _bars(t, C["wood_dark"])
        for y in (FRONT_BUCK, BACK_BUCK):  # steel caps
            t.box(Vector((0, y, t.top_z(y) + 0.035 + BUCK_HIGH + 0.04)), (0.13, 0.1, 0.035), C["steel"])
        _seat(t, C["seat"])
        _girths(t, C["leather_dark"], ys=(FRONT_BUCK + 0.03, SEAT_Y, BACK_BUCK - 0.03))
        _halter(t, C["leather"], C["steel"])
        _breast(t, C["leather_dark"])
        for side in (1, -1):
            h = _hang(t, bars, side, SEAT_Y, 0.14)
            _chest(t, h + Vector((0, 0, -0.18)), (0.28, 0.42, 0.28), C["wood_dark"], C["steel_dark"], side)
        t.shell(lambda c, n, b: b in ("root", "spine") and c.y > 0.62 and abs(c.z - (back - 0.12)) < 0.03, 0.02, C["leather_dark"])
    elif tier == 6:
        gold = C["gold"]
        t.shell(lambda c, n, b: b == "head" and -0.96 < c.y < -0.70 and n.y < 0.2 and n.z > -0.3 and abs(c.x) < 0.11, 0.024, C["steel"],
                trim=gold, lip=0.015)
        t.shell(lambda c, n, b: b in ("chest", "neck") and c.y < -0.25 and 0.62 < c.z < 1.0 and n.y < 0.1, 0.03, C["blue"], trim=gold, lip=0.03)
        _panel(t, back - 0.22, back - 0.72, -0.10, 0.60, C["blue"], gold, steps=9)
        _pad(t, C["blue"], gold, low=0.26)
        bars = _bars(t, C["steel_dark"])
        for y in (FRONT_BUCK, BACK_BUCK):
            t.box(Vector((0, y, t.top_z(y) + 0.035 + BUCK_HIGH + 0.04)), (0.13, 0.1, 0.035), gold)
        _seat(t, C["seat"])
        _girths(t, C["leather"])
        _halter(t, C["leather"], gold)
        for side in (1, -1):
            h = _hang(t, bars, side, SEAT_Y, 0.14)
            _chest(t, h + Vector((0, 0, -0.18)), (0.28, 0.42, 0.28), C["steel"], C["steel_dark"], side)
            tip, down = HORN_TIP  # gilded horn tips
            a, b = Vector((down.x * side, down.y, down.z)), Vector((tip.x * side, tip.y, tip.z))
            t.cylinder(a - (b - a) * 0.6, b + (b - a) * 0.1, 0.03, gold, n=6)
        t.shell(lambda c, n, b: "foot" in b and c.z < 0.07, 0.008, gold, rim=False)
    return t.finish("Tack_T%d" % tier, material, arm)
