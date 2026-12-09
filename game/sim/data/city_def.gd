class_name CityDef
extends RefCounted
## Static definition of a city (data/cities.json). Grows in M8/M9 (biome, buildings...).

var id: StringName
## Price multipliers keyed by item id or item category (item id wins).
var price_mod: Dictionary = {}


static func from_dict(d: Dictionary) -> CityDef:
	var c := CityDef.new()
	c.id = StringName(d["id"])
	c.price_mod = d.get("price_mod", {})
	return c


## Translation key of the city name, e.g. CITY_DAWNHOLD.
func name_key() -> String:
	return "CITY_" + String(id).to_upper()


## Base price of an item in this city (silver per unit).
func base_price(item: ItemDef) -> float:
	var mod := float(price_mod.get(String(item.id), price_mod.get(String(item.category), 1.0)))
	return maxf(1.0, item.value * mod)
