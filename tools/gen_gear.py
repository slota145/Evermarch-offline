#!/usr/bin/env python3
"""Generates combat gear and monster loot into game/data/items.json and recipes.json
(weapons, armor, hides, cloth) plus their names in game/i18n/strings.csv.

Idempotent: removes previously generated entries (categories weapon/armor and the
loot ids) and adds them again. Edit the tables below and re-run:
    python3 tools/gen_gear.py
"""
import csv
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..", "game")
TIERS = [1, 2, 3]

LOOT = {  # id: (pl, en, values per tier, weight)
    "hide": ("Skóra", "Hide", [40, 110, 300], 1.5),
    "cloth": ("Tkanina", "Cloth", [40, 110, 300], 0.5),
}
WEAPONS = {  # type: (pl, en, inputs {material: count}, weight)
    "sword": ("Miecz", "Sword", {"bar": 4, "plank": 1}, 4.0),
    "bow": ("Łuk", "Bow", {"plank": 5}, 3.0),
    "fire_staff": ("Kostur ognia", "Fire staff", {"plank": 3, "bar": 2}, 3.0),
    "holy_staff": ("Kostur światła", "Holy staff", {"plank": 3, "block": 2}, 3.0),
}
ARMOR_TYPES = {  # type: (pl adjective by slot, en, material)
    "plate": ({"head": "Hełm płytowy", "chest": "Zbroja płytowa", "feet": "Buty płytowe"},
              {"head": "Plate helmet", "chest": "Plate armor", "feet": "Plate boots"}, "bar"),
    "leather": ({"head": "Kaptur skórzany", "chest": "Kurtka skórzana", "feet": "Buty skórzane"},
                {"head": "Leather hood", "chest": "Leather jacket", "feet": "Leather shoes"}, "hide"),
    "cloth": ({"head": "Kaptur maga", "chest": "Szata maga", "feet": "Sandały maga"},
              {"head": "Mage cowl", "chest": "Mage robe", "feet": "Mage sandals"}, "cloth"),
}
ARMOR_COUNT = {"head": 3, "chest": 6, "feet": 3}
ARMOR_WEIGHT = {"plate": 1.0, "leather": 0.6, "cloth": 0.35}
SLOT_WEIGHT = {"head": 4.0, "chest": 8.0, "feet": 4.0}
STATION = "armory"


def main():
    items_path = os.path.join(ROOT, "data", "items.json")
    recipes_path = os.path.join(ROOT, "data", "recipes.json")
    items = json.load(open(items_path, encoding="utf-8"))
    recipes = json.load(open(recipes_path, encoding="utf-8"))
    loot_ids = {f"{k}_t{t}" for k in LOOT for t in TIERS}
    items = [i for i in items if i["category"] not in ("weapon", "armor") and i["id"] not in loot_ids]
    recipes = [r for r in recipes if r.get("station") != STATION]
    value = {i["id"]: i["value"] for i in items}
    names = []

    for key, (pl, en, values, weight) in LOOT.items():
        for t in TIERS:
            iid = f"{key}_t{t}"
            items.append({"id": iid, "category": "resource", "tier": t, "weight": weight, "max_stack": 100, "value": values[t - 1]})
            value[iid] = values[t - 1]
            names.append((iid, f"{pl} T{t}", f"{en} T{t}"))

    def add_gear(iid, extra, inputs, weight, pl, en, t):
        cost = sum(value[f"{m}_t{t}"] * n for m, n in inputs.items())
        items.append(dict({"id": iid, "tier": t, "weight": weight, "max_stack": 1, "value": int(round(cost * 1.25))}, **extra))
        recipes.append({"id": iid, "station": STATION,
                        "inputs": [{"item": f"{m}_t{t}", "count": n} for m, n in inputs.items()],
                        "outputs": [{"item": iid, "count": 1}], "time": 3.0})
        names.append((iid, f"{pl} T{t}", f"{en} T{t}"))

    for wtype, (pl, en, inputs, weight) in WEAPONS.items():
        for t in TIERS:
            add_gear(f"{wtype}_t{t}", {"category": "weapon", "weapon_type": wtype}, inputs, weight, pl, en, t)
    for atype, (pl, en, mat) in ARMOR_TYPES.items():
        for slot, n in ARMOR_COUNT.items():
            for t in TIERS:
                w = round(SLOT_WEIGHT[slot] * ARMOR_WEIGHT[atype], 1)
                add_gear(f"{atype}_{slot}_t{t}", {"category": "armor", "armor_type": atype, "slot": slot},
                         {mat: n}, w, pl[slot], en[slot], t)

    json.dump(items, open(items_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(recipes, open(recipes_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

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
    print(f"items: {len(items)}, recipes: {len(recipes)}, names: {len(names)}")


if __name__ == "__main__":
    main()
