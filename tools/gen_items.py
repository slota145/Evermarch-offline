#!/usr/bin/env python3
"""Generates every item tier T1..T6 into game/data: items.json, recipes.json,
resource_nodes.json, plus item names in game/i18n/strings.csv.

Chains: raw resource (gathered or looted) -> refined (station) -> tools / weapons / armor.
T1..T3 values of the original chains are kept as they were; higher tiers grow about x2.7.
Replaces gen_gear.py. Edit the tables below and re-run:
    python3 tools/gen_items.py
"""
import csv
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..", "game")
TIERS = [1, 2, 3, 4, 5, 6]
GROWTH = 2.7


def grow(base):
    """Extends a list of values for the first tiers to all TIERS (x GROWTH per tier, rounded)."""
    out = list(base)
    while len(out) < len(TIERS):
        v = out[-1] * GROWTH
        step = 10 if v < 1000 else 50 if v < 10000 else 100
        out.append(int(round(v / step) * step))
    return out


# Materials per tier (D-173, D-174): pl/en names may be a list of 6 (one per tier) or a single
# name for all tiers; node colour likewise.
ORE_PL = ["Ruda miedzi", "Ruda żelaza", "Ruda kobaltu", "Ruda srebrzytu", "Ruda gwiezdnego żelaza", "Ruda mythrilu"]
ORE_EN = ["Copper ore", "Iron ore", "Cobalt ore", "Silverite ore", "Stariron ore", "Mythril ore"]
ORE_COLORS = ["c27a45", "9a9ea4", "5b7fc4", "d4dbe4", "8a7ad8", "8fb8e8"]
# Self-illumination of a node per tier (visual only): strength and how much it pulses (0..1).
NODE_GLOW = {"ore_t6": (0.7, 0.6)}
BAR_PL = ["Sztabka miedzi", "Sztabka żelaza", "Sztabka kobaltu", "Sztabka srebrzytu", "Sztabka gwiezdnego żelaza", "Sztabka mythrilu"]
BAR_EN = ["Copper bar", "Iron bar", "Cobalt bar", "Silverite bar", "Stariron bar", "Mythril bar"]
LOG_PL = ["Kłoda brzozowa", "Kłoda sosnowa", "Kłoda dębowa", "Kłoda cisowa", "Kłoda żelazodrzewu", "Kłoda srebrnego jesionu"]
LOG_EN = ["Birch log", "Pine log", "Oak log", "Yew log", "Ironwood log", "Silver ash log"]
PLANK_PL = ["Deska brzozowa", "Deska sosnowa", "Deska dębowa", "Deska cisowa", "Deska z żelazodrzewu", "Deska ze srebrnego jesionu"]
PLANK_EN = ["Birch plank", "Pine plank", "Oak plank", "Yew plank", "Ironwood plank", "Silver ash plank"]
STONE_PL = ["Wapień", "Piaskowiec", "Granit", "Bazalt", "Marmur", "Obsydian"]
STONE_EN = ["Limestone", "Sandstone", "Granite", "Basalt", "Marble", "Obsidian"]
BLOCK_PL = ["Blok wapienny", "Blok z piaskowca", "Blok granitowy", "Blok bazaltowy", "Blok marmurowy", "Blok obsydianowy"]
BLOCK_EN = ["Limestone block", "Sandstone block", "Granite block", "Basalt block", "Marble block", "Obsidian block"]
FIBER_PL = ["Len", "Konopie", "Bawełna", "Srebrna pokrzywa", "Nocny jedwab", "Gwiezdny len"]
FIBER_EN = ["Flax", "Hemp", "Cotton", "Silver nettle", "Nightsilk", "Starflax"]
CLOTH_PL = ["Tkanina lniana", "Tkanina konopna", "Tkanina bawełniana", "Tkanina pokrzywowa", "Tkanina z nocnego jedwabiu", "Tkanina z gwiezdnego lnu"]
CLOTH_EN = ["Linen", "Hemp cloth", "Cotton cloth", "Nettle cloth", "Nightsilk cloth", "Starlinen"]
HERB_PL = ["Rumianek", "Szałwia", "Dziurawiec", "Arnika", "Krwawnik księżycowy", "Smoczy kwiat"]
HERB_EN = ["Chamomile", "Sage", "St John's wort", "Arnica", "Moon yarrow", "Dragonbloom"]
_HIDE_PL = ["Cienka", "Lekka", "Średnia", "Gruba", "Twarda", "Pancerna"]
_HIDE_EN = ["Thin", "Light", "Medium", "Thick", "Tough", "Armored"]
HIDE_PL = [f"{a} skóra surowa" for a in _HIDE_PL]
HIDE_EN = [f"{a} raw hide" for a in _HIDE_EN]
LEATHER_PL = [f"{a} skóra garbowana" for a in _HIDE_PL]
LEATHER_EN = [f"{a} leather" for a in _HIDE_EN]


def per_tier(v, t):
    """The tier's entry of a per-tier list, or v itself when it is shared by all tiers."""
    return v[t - 1] if isinstance(v, list) else v


# Raw resources: id: (pl, en, values, weight, node shape or None for loot, tool, node color)
RAW = {
    "log": (LOG_PL, LOG_EN, grow([30, 90, 250]), 2.0, "tree", "axe", "4b6b3c"),
    "stone": (STONE_PL, STONE_EN, grow([30, 90, 250]), 3.0, "rock", "pickaxe", "8a8a84"),
    "ore": (ORE_PL, ORE_EN, grow([40, 120, 320]), 2.5, "ore", "pickaxe", ORE_COLORS),
    "fiber": (FIBER_PL, FIBER_EN, grow([30, 90, 250]), 0.5, "fiber", "sickle", "c9b56a"),
    "herb": (HERB_PL, HERB_EN, grow([40, 110, 300]), 0.3, "herb", "sickle", "6fae5a"),
    "hide": (HIDE_PL, HIDE_EN, grow([40, 110, 300]), 1.5, None, None, ""),
}
# Refined: id: (pl, en, raw, station, weight, fixed values for the first tiers)
REFINED = {
    "plank": (PLANK_PL, PLANK_EN, "log", "sawmill", 1.0, [80, 300, 900]),
    "block": (BLOCK_PL, BLOCK_EN, "stone", "stonemason", 2.0, [80, 300, 900]),
    "bar": (BAR_PL, BAR_EN, "ore", "smelter", 1.0, [100, 380, 1150]),
    "cloth": (CLOTH_PL, CLOTH_EN, "fiber", "loom", 0.5, []),
    "leather": (LEATHER_PL, LEATHER_EN, "hide", "tannery", 1.0, []),
}
REFINED_MARGIN = 1.13
# Tools: type: (pl, en, inputs at T1 (scaled by tier), fixed values for the first tiers)
TOOLS = {
    "axe": ("Topór", "Axe", {"plank": 2, "bar": 3}, [550, 4000, 18000]),
    "pickaxe": ("Kilof", "Pickaxe", {"plank": 3, "bar": 2}, [550, 4000, 18000]),
    "sickle": ("Sierp", "Sickle", {"plank": 2, "bar": 2}, []),
    "skinning_knife": ("Nóż do skórowania", "Skinning knife", {"plank": 1, "bar": 2}, []),  # skins carcasses (D-345)
}
TOOL_MARGIN = 1.15
WEAPONS = {  # type: (pl, en, inputs {material: count}, weight)
    "sword": ("Miecz", "Sword", {"bar": 4, "plank": 1}, 4.0),
    "bow": ("Łuk", "Bow", {"plank": 5}, 3.0),
    "fire_staff": ("Kostur ognia", "Fire staff", {"plank": 3, "bar": 2}, 3.0),
    "holy_staff": ("Kostur światła", "Holy staff", {"plank": 3, "block": 2}, 3.0),
    "battleaxe": ("Topór bojowy", "Battleaxe", {"bar": 4, "plank": 2}, 5.0),
    "dagger": ("Sztylet", "Dagger", {"bar": 2, "leather": 1}, 1.5),
    "spear": ("Włócznia", "Spear", {"plank": 3, "bar": 2}, 3.5),
    "crossbow": ("Kusza", "Crossbow", {"plank": 3, "bar": 2, "cloth": 1}, 4.0),
    "frost_staff": ("Kostur mrozu", "Frost staff", {"plank": 3, "cloth": 2}, 3.0),
    "nature_staff": ("Kostur natury", "Nature staff", {"plank": 3, "leather": 1, "herb": 2}, 3.0),
    "hammer": ("Młot", "Hammer", {"bar": 5, "block": 1}, 6.0),
}
ARMOR_TYPES = {  # type: (pl by slot, en by slot, material)
    "plate": ({"head": "Hełm płytowy", "chest": "Zbroja płytowa", "hands": "Rękawice płytowe", "feet": "Buty płytowe"},
              {"head": "Plate helmet", "chest": "Plate armor", "hands": "Plate gauntlets", "feet": "Plate boots"}, "bar"),
    "leather": ({"head": "Kaptur skórzany", "chest": "Kurtka skórzana", "hands": "Rękawice skórzane", "feet": "Buty skórzane"},
                {"head": "Leather hood", "chest": "Leather jacket", "hands": "Leather gloves", "feet": "Leather shoes"}, "leather"),
    "cloth": ({"head": "Kaptur maga", "chest": "Szata maga", "hands": "Rękawiczki maga", "feet": "Sandały maga"},
              {"head": "Mage cowl", "chest": "Mage robe", "hands": "Mage gloves", "feet": "Mage sandals"}, "cloth"),
}
ARMOR_COUNT = {"head": 3, "chest": 6, "hands": 2, "feet": 3}
ARMOR_WEIGHT = {"plate": 1.0, "leather": 0.6, "cloth": 0.35}
SLOT_WEIGHT = {"head": 4.0, "chest": 8.0, "hands": 2.5, "feet": 4.0}
# Off-hand (armory) and back items: type: (pl, en, category, station, inputs, weight, extra fields per tier)
GEAR_EXTRA = {
    "shield": ("Tarcza", "Shield", "offhand", "armory", {"bar": 2, "plank": 2}, 4.0, None),
    "book": ("Księga", "Tome", "offhand", "armory", {"cloth": 2, "leather": 1}, 1.5, None),
    "torch": ("Pochodnia", "Torch", "offhand", "armory", {"plank": 2, "cloth": 1}, 1.5, None),
    "cape": ("Peleryna", "Cape", "back", "loom", {"cloth": 3}, 1.5, None),
    "backpack": ("Plecak", "Backpack", "back", "tannery", {"leather": 3, "cloth": 1}, 2.0,
                 lambda t: {"carry": 30 + 15 * (t - 1), "bag_slots": 3 + t}),
}
GEAR_MARGIN = 1.25
# Potions (alchemy table): type: (pl, en, inputs at T1 (raw of the same tier)); a craft makes POTION_BATCH
POTIONS = {
    "potion_heal": ("Mikstura leczenia", "Healing potion", {"herb": 3}),
    "potion_energy": ("Mikstura energii", "Energy potion", {"herb": 2, "fiber": 1}),
    "potion_resist": ("Mikstura odporności", "Resistance potion", {"herb": 2, "ore": 1}),
    "potion_might": ("Mikstura siły", "Potion of might", {"herb": 2, "hide": 1}),
    "potion_swift": ("Mikstura szybkości", "Swiftness potion", {"herb": 2, "fiber": 2}),
    "potion_cleanse": ("Mikstura oczyszczenia", "Cleansing potion", {"herb": 3, "stone": 1}),
}
POTION_BATCH = 3
# Mounts (stable): type: (pl, en, inputs at T1 (scaled like tools), ride speed T1, +per tier, carry kg T1, +per tier)
MOUNTS = {
    "horse": ("Koń", "Horse", {"leather": 3, "herb": 4}, 1.6, 0.06, 20, 10),
    "ox": ("Wół", "Ox", {"leather": 2, "plank": 3, "herb": 4}, 1.1, 0.03, 120, 60),
}


def round_value(v):
    step = 1 if v < 1000 else 5 if v < 10000 else 50
    return int(round(v / step) * step)


def main():
    items, recipes, nodes, names = [], [], [], []
    value = {}

    def item(iid, category, t, weight, stack, v, pl, en, **extra):
        items.append(dict({"id": iid, "category": category, "tier": t, "weight": weight, "max_stack": stack, "value": v}, **extra))
        value[iid] = v
        names.append((iid, f"{per_tier(pl, t)} T{t}", f"{per_tier(en, t)} T{t}"))

    def recipe(iid, station, inputs, time):
        recipes.append({"id": iid, "station": station,
                        "inputs": [{"item": m, "count": n} for m, n in inputs.items()],
                        "outputs": [{"item": iid, "count": 1}], "time": time})

    for key, (pl, en, values, weight, shape, tool, color) in RAW.items():
        for t in TIERS:
            iid = f"{key}_t{t}"
            item(iid, "resource", t, weight, 100, values[t - 1], pl, en)
            if shape:
                nodes.append({"id": f"{shape}_t{t}", "shape": shape, "item": iid, "tool_type": tool, "tier": t,
                              "charges": 3 + t, "yield": 1, "gather_time": 2.0 + 0.5 * (t - 1),
                              "respawn_time": 150 + 60 * (t - 1), "color": per_tier(color, t)})
                if f"{shape}_t{t}" in NODE_GLOW:
                    nodes[-1]["glow"], nodes[-1]["glow_pulse"] = NODE_GLOW[f"{shape}_t{t}"]

    for key, (pl, en, raw, station, weight, fixed) in REFINED.items():
        for t in TIERS:
            iid = f"{key}_t{t}"
            inputs = {f"{raw}_t{t}": 2}
            if t > 1:
                inputs[f"{key}_t{t - 1}"] = 1
            cost = sum(value[m] * n for m, n in inputs.items())
            v = fixed[t - 1] if t <= len(fixed) else round_value(cost * REFINED_MARGIN)
            item(iid, "refined", t, weight, 100, v, pl, en)
            recipe(iid, station, inputs, 1.0)

    for key, (pl, en, base, fixed) in TOOLS.items():
        for t in TIERS:
            iid = f"{key}_t{t}"
            inputs = {f"{m}_t{t}": n * min(t, 3) for m, n in base.items()}  # T3+ costs grow with materials
            cost = sum(value[m] * n for m, n in inputs.items())
            v = fixed[t - 1] if t <= len(fixed) else round_value(cost * TOOL_MARGIN)
            item(iid, "tool", t, 3.0, 1, v, pl, en, tool_type=key)
            recipe(iid, "workbench", inputs, 3.0)

    def gear(iid, extra, mats, weight, pl, en, t):
        inputs = {f"{m}_t{t}": n for m, n in mats.items()}
        cost = sum(value[m] * n for m, n in inputs.items())
        item(iid, extra.pop("category"), t, weight, 1, round_value(cost * GEAR_MARGIN), pl, en, **extra)
        recipe(iid, "armory", inputs, 3.0)

    for wtype, (pl, en, mats, weight) in WEAPONS.items():
        for t in TIERS:
            gear(f"{wtype}_t{t}", {"category": "weapon", "weapon_type": wtype}, mats, weight, pl, en, t)
    for atype, (pl, en, mat) in ARMOR_TYPES.items():
        for slot, n in ARMOR_COUNT.items():
            for t in TIERS:
                w = round(SLOT_WEIGHT[slot] * ARMOR_WEIGHT[atype], 1)
                gear(f"{atype}_{slot}_t{t}", {"category": "armor", "armor_type": atype, "slot": slot},
                     {mat: n}, w, pl[slot], en[slot], t)

    for mtype, (pl, en, base, speed, dspeed, carry, dcarry) in MOUNTS.items():
        for t in TIERS:
            iid = f"{mtype}_t{t}"
            inputs = {f"{m}_t{t}": n * min(t, 3) for m, n in base.items()}
            cost = sum(value[m] * n for m, n in inputs.items())
            item(iid, "mount", t, 0.0, 1, round_value(cost * GEAR_MARGIN), pl, en, mount_type=mtype,
                 ride_speed=round(speed + dspeed * (t - 1), 2), carry=carry + dcarry * (t - 1))
            recipe(iid, "stable", inputs, 5.0)

    for ptype, (pl, en, mats) in POTIONS.items():
        for t in TIERS:
            iid = f"{ptype}_t{t}"
            inputs = {f"{m}_t{t}": n for m, n in mats.items()}
            cost = sum(value[m] * n for m, n in inputs.items())
            item(iid, "potion", t, 0.3, 20, max(1, round_value(cost * GEAR_MARGIN / POTION_BATCH)), pl, en,
                 gear_type=ptype.removeprefix("potion_"))
            recipes.append({"id": iid, "station": "alchemy",
                            "inputs": [{"item": m, "count": n} for m, n in inputs.items()],
                            "outputs": [{"item": iid, "count": POTION_BATCH}], "time": 2.0})

    for gtype, (pl, en, cat, station, mats, weight, extra) in GEAR_EXTRA.items():
        for t in TIERS:
            iid = f"{gtype}_t{t}"
            inputs = {f"{m}_t{t}": n for m, n in mats.items()}
            cost = sum(value[m] * n for m, n in inputs.items())
            fields = {"gear_type": gtype}
            if extra:
                fields.update(extra(t))
            item(iid, cat, t, weight, 1, round_value(cost * GEAR_MARGIN), pl, en, **fields)
            recipe(iid, station, inputs, 3.0)

    def dump(name, data):
        with open(os.path.join(ROOT, "data", name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")

    dump("items.json", items)
    dump("recipes.json", recipes)
    dump("resource_nodes.json", nodes)

    strings_path = os.path.join(ROOT, "i18n", "strings.csv")
    rows = list(csv.reader(open(strings_path, encoding="utf-8")))
    have = {r[0]: i for i, r in enumerate(rows)}
    for iid, pl, en in names:
        key = "ITEM_" + iid.upper()
        if key in have:
            rows[have[key]] = [key, pl, en]
        else:
            rows.append([key, pl, en])
    with open(strings_path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    print(f"items: {len(items)}, recipes: {len(recipes)}, nodes: {len(nodes)}, names: {len(names)}")


if __name__ == "__main__":
    main()
