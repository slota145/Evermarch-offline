"""Buildings of the towns from their plans (D-394, D-395): one merged, painted mesh per building.

blender -b -P tools/models/gen_buildings.py -- [name ...] [--level 0|1|2] [--out dir] [--no-ao] [--sheet-colours]

A plan (tools/models/buildings/<name>.json) holds
- "dims": named sizes in metres; a value may be a number or "=expression" of the sizes above it,
- "parts": what the building is made of, in order: {"kind": "wall", ...} with places and sizes as numbers or
  "=expressions" of the dims (kinds: building_parts, building_props, building_house and building_trades PARTS),
- "palette": colours of its materials (sRGB values) where they differ from building_kit.PALETTE,
- "lean": true: round stones without their lower slopes (12 triangles instead of 18; stations and houses),
- "anchors": named places the game needs: "door" (where a visitor stands, on the ground before the entrance:
  the game puts it on the lot's door point), "sign" (the name floating over the building), "fire" (a warm light),
  "smoke" (the chimney's mouth),
- "solids": [[x0, y0, x1, y1, top], ...] boxes standing on the ground that nobody walks through,
- "reference": the views of its reference sheets (see building_check.py), "fit": the dims the fitter may move.

Levels: 0 = massing (boxes; what building_check.py fits to the outlines), 1 = structure, 2 = everything.
The .glb goes to game/assets/models/buildings/<name>.glb: mesh "<Name>" (materials "Painted" and "Glow",
vertex colours "Col" as sRGB values: the painted colours of the sheets turned into what the game's light shows
as them, see building_colours.py; --sheet-colours keeps the sheets' own, for a look outside the game),
front towards -Y in Blender = +Z in the game, standing on the ground,
x = 0 and y = 0 at the middle of its frame), meshes "<Name>_Far" (level 0, painted: seen from afar) and
"<Name>_Shadow" (boxes and timber frame: casts the shadow), an empty "Anchor_<name>" per anchor and an empty "Solid_<n>" per
solid (at the box's middle, its scale = half the box's size). The game reads them in world/sectors/building_model.gd.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PLANS = os.path.join(HERE, "buildings")
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "game", "assets", "models", "buildings")

SAFE = {"min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "pi": math.pi,
        "radians": math.radians, "round": round}


def plan_path(name):
    return name if os.path.isfile(name) else os.path.join(PLANS, name + ".json")


def read_plan(name):
    with open(plan_path(name), encoding="utf-8") as f:
        raw = json.load(f)
    raw.setdefault("name", os.path.splitext(os.path.basename(plan_path(name)))[0])
    return raw


def resolve(raw, dims=None):
    """The plan with every "=expression" worked out. dims: sizes that replace the plan's (the fitter's trials)."""
    scope = dict(SAFE)
    out_dims = {}
    for key, value in raw.get("dims", {}).items():
        if dims and key in dims:
            value = dims[key]
        out_dims[key] = scope[key] = float(eval(value[1:], {"__builtins__": {}}, scope)) if isinstance(value, str) else float(value)

    def work(v):
        if isinstance(v, str) and v.startswith("="):
            return float(eval(v[1:], {"__builtins__": {}}, scope))
        if isinstance(v, list):
            return [work(x) for x in v]
        if isinstance(v, dict):
            return {k: work(x) for k, x in v.items()}
        return v

    plan = {k: work(v) for k, v in raw.items() if k != "dims"}
    plan["dims"] = out_dims
    return plan


# Parts drawn as they are in the far and shadow meshes: thin timber whose outline and shadow show (the frame's arches);
# everything else casts the shadow of its boxes (level 0).
SHADOW_KINDS = {"post": 1, "beam": 1, "brace": 1}
# Plans in sub-folders of buildings/ (kit/: the kit sheets' parts laid out like the sheets, for the judge) are not
# exported with the town's buildings.


def build(plan, level=2, levels=None):
    """The building's mesh (unpainted) as a Kit. levels: {part kind: level} overriding `level`."""
    import building_house
    import building_parts
    import building_props
    import building_trades
    from building_kit import Kit
    kinds = dict(building_parts.PARTS)
    kinds.update(building_props.PARTS)
    kinds.update(building_house.PARTS)
    kinds.update(building_trades.PARTS)
    kit = Kit(seed=plan.get("seed", 1), palette=plan.get("palette"), lean=plan.get("lean", False))
    for part in plan["parts"]:
        if part.get("off"):
            continue
        lv = (levels or {}).get(part["kind"], level)
        off, turn = part.get("offset"), part.get("turn", 0.0)
        if off or turn:  # "offset": [x, y(, z)] and "turn" (degrees round z): the part built there
            at = (off[0], off[1], off[2] if len(off) > 2 else 0.0) if off else (0.0, 0.0, 0.0)
            with kit.place(at, math.radians(turn)):
                kinds[part["kind"]](kit, part, lv)
        else:
            kinds[part["kind"]](kit, part, lv)
    return kit


def paint(kit, ao=True, game=True, quiet=False):
    """Vertex colours; game: turned into the ones the game's light shows as the sheets' (building_colours.py)."""
    from building_kit import GLOW
    kit.paint(**({} if ao else {"rays": 0}))
    if game:
        import building_colours
        table = building_colours.Table()
        if table.ok:
            kit.recolour(table.to_game)
            new = sorted({r.partition("~")[0] for r in kit.roles} - set(table.roles) - set(GLOW))
            if new and not quiet:
                print("not on the colour chart yet (the grey curve alone is used): %s; run tools/models/building_colours.sh" % ", ".join(new))
        elif not quiet:
            print("no tools/models/building_colours.json: the sheets' colours go into the file; run tools/models/building_colours.sh")


def export(kit, plan, path, ao=True, game=True, extras=True):
    """game: the painted colours are turned into the ones the game's light shows as them (building_colours.py);
    without it the file carries the sheets' colours, as the judge paints them. extras: also "<Name>_Far" (the
    massing, level 0, painted: drawn from afar) and "<Name>_Shadow" (boxes and the timber frame: casts the
    building's shadow in place of the full mesh)."""
    import bpy
    from building_kit import materials
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint(kit, ao, game)
    name = plan["name"].capitalize()
    mats = materials()
    obj = kit.finish(name, mats)
    sizes = {}
    if extras:
        far = build(plan, 0, SHADOW_KINDS)
        paint(far, ao, game, quiet=True)
        sizes["far"] = far.finish(name + "_Far", mats)
        shadow = build(plan, 0, SHADOW_KINDS)
        paint(shadow, False, False, quiet=True)
        sizes["shadow"] = shadow.finish(name + "_Shadow", mats)
    for key, at in plan.get("anchors", {}).items():
        e = bpy.data.objects.new("Anchor_" + key, None)
        e.location = at
        bpy.context.collection.objects.link(e)
    for n, (x0, y0, x1, y1, top) in enumerate(plan.get("solids", [])):
        e = bpy.data.objects.new("Solid_%d" % n, None)
        e.location = ((x0 + x1) / 2.0, (y0 + y1) / 2.0, top / 2.0)
        e.scale = (abs(x1 - x0) / 2.0, abs(y1 - y0) / 2.0, top / 2.0)
        bpy.context.collection.objects.link(e)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_colors=True, export_normals=True,
                              export_texcoords=False, export_apply=True)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    lo = [min(v.co[i] for v in obj.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in obj.data.vertices) for i in range(3)]
    more = "".join(", %s %d" % (k, sum(len(p.vertices) - 2 for p in o.data.polygons)) for k, o in sizes.items())
    print("%s: %d triangles%s, x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f -> %s" % (name, tris, more, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], path))
    return obj


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    level, out, ao, game, names = 2, OUT, True, True, []
    i = 0
    while i < len(args):
        if args[i] == "--level":
            level, i = int(args[i + 1]), i + 1
        elif args[i] == "--out":
            out, i = args[i + 1], i + 1
        elif args[i] == "--no-ao":
            ao = False
        elif args[i] == "--sheet-colours":
            game = False
        else:
            names.append(args[i])
        i += 1
    names = names or sorted(f[:-5] for f in os.listdir(PLANS) if f.endswith(".json"))
    for name in names:
        plan = resolve(read_plan(name))
        export(build(plan, level), plan, os.path.join(out, plan["name"] + ".glb"), ao, game)


if __name__ == "__main__":
    main()
