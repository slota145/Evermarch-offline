"""A building's model against its reference sheets (D-395): the judge of the compare-and-improve loop.

blender -b -P tools/models/building_check.py -- <name> [--level 0|1|2] [--fit massing|structure] [--out dir] [--no-ao]
                                                  [--views a,b] [--pose] [--palette] [--look turn,pitch[,span[,x,y,z]]] ...

The plan's "reference" lists the views of the sheets: {"name", "sheet", "part" (which drawing of the sheet, in
reading order), "kind" (front | back | west | east | top | game), "turn" (game views: where the camera stands,
degrees; 0 = before the front), "judge": true (takes no part in fitting), "ignore": [[lo, hi], ...] world boxes
left out (places where this view contradicts the others; say why in "_ignore"), "tag": only the plan's parts
with this "tag" are drawn in the view (the kit sheets: one plan holds every part of a sheet, each view one part)}.

For every view the checker lays the drawing on the model and prints
  fixed   overlap of the two filled outlines with the drawing at its mannequin's scale (sizes and shape),
  free    the overlap when the drawing may grow or shrink a few percent, and that scale (shape alone),
  miss / extra   area the model lacks / has too much, as shares of the drawing,
  edge    mean and 95th percentile distance between the two outlines, cm,
  open    overlap of what is drawn with see-through gaps kept (posts, beams, openings),
and writes <out>/<name>_<view>.png: the drawing | the model in its colours | the differences (red: missing,
blue: too much, yellow: the model's outline, grey: left out).

--fit moves the plan's "fit" dims one at a time and writes the better numbers back into the plan:
"massing" the sizes of the whole (boxes of level 0 against the filled outlines of the measuring views),
"structure" what lies inside the outline (level 1 against what is drawn, see-through gaps kept). Sizes that
no outline shows (a floor's height, a buttress hidden in the wall's outline) cannot be fitted: keep them out.

--views main,west looks at those views only. --pose lays every view where the last run put it (<out>/<name>_poses.json)
instead of looking for its place again: seconds instead of a minute while only the surface is worked on (the
numbers are then measured at the old places: run without it after the shape has changed).
--palette prints what colour the drawings give every material of the model (the pixels of a view under the
model's stone, timber, slate ...): the middle colour and the means of its lighter and darker halves, per view and
over all views. The model's own colours as painted in the same views stand beside them: where they differ, the
palette (building_kit.PALETTE or the plan's "palette") is off. Small things (tools, ingots) lie a few pixels
off in a drawing: read their colours from the picture instead.
--look 135,40,6,0,2,1 writes <out>/<name>_look_<n>.png: the model alone seen from that side (turn 0 = from before
the front, 180 = from behind; pitch; metres across the picture; the place looked at), to hunt for holes and faces
turned inside out; with --look and no --views the sheets are skipped.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import building_ref as br  # noqa: E402
import gen_buildings as gb  # noqa: E402

_sheets = {}
GLOW = ("fire", "fire_core", "ember", "hearth_lit")  # as building_kit.GLOW: drawn without shading
THIN = ("fire", "fire_core")  # leaves seen from both sides


def views_of(plan):
    out = []
    ref = plan.get("reference", {})
    folder = os.path.join(gb.ROOT, ref.get("sheets", "concept-art/referencje"))
    for spec in ref.get("views", []):
        path = os.path.join(folder, spec["sheet"])
        if path not in _sheets:
            _sheets[path] = br.Sheet(path)
        sheet = _sheets[path]
        box = sheet.parts[spec["part"]]
        mpp, ground = sheet.scale(box) or (0.01, box[3])
        v = br.View(sheet, spec["kind"], box, mpp, ground)
        v.name, v.judge = spec.get("name", spec["kind"]), bool(spec.get("judge", False))
        v.turn = float(spec.get("turn", 0.0))
        v.ignore = [(lo, hi) for lo, hi in spec.get("ignore", [])]
        v.tag = spec.get("tag")
        out.append(v)
    return out


def model(plan, level, painted=False, ao=True):
    kit = gb.build(plan, level)
    if painted:
        kit.paint(**({} if ao else {"rays": 0}))
    return kit


POSE = ("zero", "zero_y", "scale", "turn", "pitch", "persp")


def measure(view, tris, pose=None):
    """Register the view (fixed scale first, then free) and compare; the view is left at its free scale.
    pose: where an earlier run laid the view (see POSE): taken as it is."""
    if pose:
        for k in POSE:
            setattr(view, k, pose[k])
        out = view.compare(tris)
        out["fixed"] = float("nan") if view.kind == "game" else pose.get("fixed", float("nan"))
    elif view.kind == "game":
        view.register(tris, turns=(view.turn - 25.0, view.turn + 25.0))
        out = view.compare(tris)
        out["fixed"] = float("nan")
    else:
        view.scale = 1.0
        view.register(tris, scales=(1.0, 1.0, 1.0))
        fixed = view.compare(tris)
        view.register(tris)
        out = view.compare(tris)
        out["fixed"], out["fixed_edge"] = fixed["iou"], fixed.get("edge_cm", float("nan"))
    out["scale"], out["turn"], out["pitch"], out["persp"] = view.scale, view.turn, view.pitch, view.persp
    return out


def quick(views, tris, see_through=False):
    """Mean overlap of the measuring views at their mannequins' scale: what the fitter raises. see_through:
    the overlap of what is drawn, gaps kept (the measure of the structure: walls seen through the frame)."""
    total, n = 0.0, 0
    for v in views:
        if v.judge:
            continue
        v.scale = 1.0
        iou = v.register(tris, scales=(1.0, 1.0, 1.0), down=3, fine=False)
        if see_through:
            keep = ~v._left_out()
            a, b = v.reference(False) & keep, v.raster(tris, False) & keep
            iou = float((a & b).sum()) / max(1.0, float((a | b).sum()))
        total += iou
        n += 1
    return total / max(1, n)


def fit(raw, views, stage="massing", rounds=3):
    """Coordinate descent on the plan's "fit" dims: stage "massing" moves the sizes of the whole with the model
    of boxes (level 0) against the filled outlines, stage "structure" the heights and places inside the
    outline with the model of level 1 against what is seen through the frame."""
    names = raw.get("fit", {}).get(stage, [])
    dims = {k: gb.resolve(raw)["dims"][k] for k in names}
    level = 0 if stage == "massing" else 1
    score = lambda d: quick(views, model(gb.resolve(raw, d), level).triangles()[0], see_through=level > 0)
    best = score(dims)
    print("fit %s: start %.4f" % (stage, best))
    for step in (0.08, 0.04, 0.02)[:rounds]:
        for _pass in range(2):
            moved = False
            for k in names:
                for delta in (step, -step):
                    while True:
                        trial = dict(dims)
                        trial[k] = dims[k] + delta
                        s = score(trial)
                        if s > best + 1e-4:
                            best, dims, moved = s, trial, True
                            print("  %-12s %.3f -> %.4f" % (k, dims[k], best))
                        else:
                            break
            if not moved:
                break
    for k in names:
        raw["dims"][k] = round(dims[k], 3)
    return best


def picture(view, tris, colours, normals, glow, path, thin=None):
    fx, fy, w, h = view.frame()
    sheet = view.sheet.img
    ref = np.full((h, w, 3), (1.0, 0.0, 1.0), dtype=np.float32)
    sy, sx = slice(max(0, fy), min(sheet.shape[0], fy + h)), slice(max(0, fx), min(sheet.shape[1], fx + w))
    ref[sy.start - fy:sy.stop - fy, sx.start - fx:sx.stop - fx] = sheet[sy, sx]
    gap = np.ones((h, 6, 3), dtype=np.float32)
    br.save_image(path, np.concatenate([ref, gap, view.paint(tris, colours, normals, glow, thin=thin), gap, view.overlay(tris)], axis=1))


def palette(views, kit, tris, roles, normals, colours, glow, thin):
    """Print the drawings' colours per material next to the model's own in the same views (see --palette)."""
    bases = sorted({r.split("~")[0] for r in kit.roles})
    base_of = np.array([bases.index(r.split("~")[0]) for r in kit.roles])[roles]
    total = {}
    for v in views:
        ref = v.palette(tris, base_of, normals, bases)
        own = v.palette(tris, base_of, normals, bases, picture=v.paint(tris, colours, normals, glow, thin=thin))
        print("%s: the drawing's colour | the model's as painted there" % v.name)
        for name in bases:
            if name not in ref:
                continue
            r, o = ref[name], own.get(name)
            fmt = lambda c: "(%.2f, %.2f, %.2f)" % tuple(c)
            print("  %-10s %7d px  mid %s lit %s shade %s | mid %s" % (name, r["n"], fmt(r["mid"]), fmt(r["lit"]), fmt(r["shade"]), fmt(o["mid"]) if o else "-"))
            t = total.setdefault(name, [0, np.zeros(3), np.zeros(3)])
            t[0] += r["n"]
            t[1] += np.array(r["mid"]) * r["n"]
            if o:
                t[2] += np.array(o["mid"]) * r["n"]
    print("all views: the drawings' middle colour | the model's | the palette's colour that would close the gap")
    for name in bases:
        if name in total:
            n, ref, own = total[name]
            ref, own = ref / n, own / n
            now = np.array(kit.colour(name))
            want = now * ref / np.maximum(own, 1e-3)
            print("  %-10s %7d px  (%.2f, %.2f, %.2f) | (%.2f, %.2f, %.2f) | \"%s\": (%.2f, %.2f, %.2f)," % ((name, n) + tuple(ref) + tuple(own) + (name,) + tuple(np.clip(want, 0.0, 1.0))))


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    level, out, do_fit, rounds, ao, names, only, keep, looks, do_palette = 2, os.path.join(gb.ROOT, "build", "building_check"), "", 3, True, [], None, False, [], False
    i = 0
    while i < len(args):
        if args[i] == "--level":
            level, i = int(args[i + 1]), i + 1
        elif args[i] == "--out":
            out, i = args[i + 1], i + 1
        elif args[i] == "--no-ao":
            ao = False
        elif args[i] == "--fit":
            do_fit, i = args[i + 1], i + 1
        elif args[i] == "--views":
            only, i = args[i + 1].split(","), i + 1
        elif args[i] == "--pose":
            keep = True
        elif args[i] == "--palette":
            do_palette = True
        elif args[i] == "--look":
            looks.append([float(x) for x in args[i + 1].split(",")])
            i += 1
        else:
            names.append(args[i])
        i += 1
    os.makedirs(out, exist_ok=True)
    for name in names:
        raw = gb.read_plan(name)
        views = views_of(gb.resolve(raw))
        if do_fit:
            fit(raw, views, do_fit, rounds)
            with open(gb.plan_path(name), "w", encoding="utf-8") as f:
                f.write(dump(raw))
        plan = gb.resolve(raw)
        views = [v for v in views_of(plan) if (only is None and not looks) or (only is not None and v.name in only)]
        cache = {}

        def drawn(tag):
            """(kit, tris, roles, normals, colours, glow, thin) of the plan's parts carrying `tag` (None: all)."""
            if tag not in cache:
                sub = plan if tag is None else dict(plan, parts=[q for q in plan["parts"] if tag in (q.get("tag") if isinstance(q.get("tag"), list) else [q.get("tag")])])
                k = model(sub, level, painted=True, ao=ao)
                t, r, n, c = k.triangles()
                cache[tag] = (k, t, r, n, c, np.isin(r, [k.roles.index(x) for x in k.roles if x in GLOW]),
                              np.isin(r, [k.roles.index(x) for x in k.roles if x in THIN]))
            return cache[tag]

        kit, tris, roles, normals, colours, glow, thin = drawn(None)
        for n, spec in enumerate(looks):
            turn, pitch = spec[0], spec[1]
            span = spec[2] if len(spec) > 2 else 11.0
            centre = tuple(spec[3:6]) if len(spec) > 5 else (0.0, 0.0, 1.5)
            br.save_image(os.path.join(out, "%s_look_%d.png" % (plan["name"], n)), br.look(tris, colours, normals, glow, turn, pitch, centre, span, thin=thin))
        pose_path = os.path.join(out, "%s_poses.json" % plan["name"])
        poses = {}
        if os.path.isfile(pose_path):
            with open(pose_path, encoding="utf-8") as f:
                poses = json.load(f)
        print("%s, level %d: %d triangles" % (plan["name"], level, len(tris)))
        print("%-8s %-6s %6s %6s %6s %6s %6s %8s %8s %6s %s" % ("view", "kind", "fixed", "free", "scale", "miss", "extra", "edge cm", "95% cm", "open", ""))
        scores = []
        for v in views:
            _k, tris, _r, normals, colours, glow, thin = drawn(getattr(v, "tag", None))
            m = measure(v, tris, poses.get(v.name) if keep else None)
            poses[v.name] = dict({k: getattr(v, k) for k in POSE}, fixed=m["fixed"])
            note = "judge  turn %.0f pitch %.0f camera %.0f m" % (m["turn"], m["pitch"], 1.0 / max(1e-3, m["persp"])) if v.kind == "game" else ("judge" if v.judge else "")
            if v.ignore:
                note += "  (part left out)"
            print("%-8s %-6s %6.3f %6.3f %6.3f %6.3f %6.3f %8.1f %8.1f %6.3f %s" % (
                v.name, v.kind, m["fixed"], m["iou"], m["scale"], m["miss"], m["extra"], m.get("edge_cm", float("nan")),
                m.get("edge95_cm", float("nan")), m["open_iou"], note))
            if not v.judge:
                scores.append(m["fixed"])
            picture(v, tris, colours, normals, glow, os.path.join(out, "%s_%s.png" % (plan["name"], v.name)), thin)
        with open(pose_path, "w", encoding="utf-8") as f:
            json.dump(poses, f, indent=1)
        if scores:
            print("measuring views: mean %.3f, worst %.3f (aim: 0.90 and more)" % (float(np.mean(scores)), float(np.min(scores))))
        if keep:
            print("--pose: 'fixed' repeats the last full run; the other numbers are measured where that run laid the views")
        if do_palette and views:
            kit, tris, roles, normals, colours, glow, thin = drawn(None)
            palette([v for v in views if getattr(v, "tag", None) is None], kit, tris, roles, normals, colours, glow, thin)


def dump(raw):
    """The plan as text: one line per part, like the hand-written file."""
    lines = ["{"]
    keys = list(raw.keys())
    for k in keys:
        v = raw[k]
        end = "," if k != keys[-1] else ""
        if k == "dims":
            lines.append('  "dims": {')
            items = list(v.items())
            lines += ['    %s: %s%s' % (json.dumps(a), json.dumps(b), "," if j < len(items) - 1 else "") for j, (a, b) in enumerate(items)]
            lines.append("  }" + end)
        elif k == "parts":
            lines.append('  "parts": [')
            lines += ["    " + json.dumps(part, ensure_ascii=False) + ("," if j < len(v) - 1 else "") for j, part in enumerate(v)]
            lines.append("  ]" + end)
        elif k in ("anchors", "solids"):
            items = list(v.items()) if isinstance(v, dict) else [(None, x) for x in v]
            body = ["    " + ("%s: " % json.dumps(a) if a is not None else "") + json.dumps(b) + ("," if j < len(items) - 1 else "") for j, (a, b) in enumerate(items)]
            lines += ['  %s: %s' % (json.dumps(k), "{" if isinstance(v, dict) else "[")] + body + ["  %s%s" % ("}" if isinstance(v, dict) else "]", end)]
        elif isinstance(v, dict) and k in ("reference", "palette"):
            lines.append("  %s: %s%s" % (json.dumps(k), json.dumps(v, ensure_ascii=False, indent=2).replace("\n", "\n  "), end))
        else:
            lines.append("  %s: %s%s" % (json.dumps(k), json.dumps(v, ensure_ascii=False), end))
    lines.append("}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
