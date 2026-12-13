class_name VirtualGroup
extends RefCounted
## A crowd of simulated players of one trade and tier in one city who are never in
## the 3D world ("other sessions", D-375). One wallet and one warehouse for all of
## them; they trade through the city's real order book under their group id.

var id: StringName
var city: StringName
var profession: StringName
var kind: StringName # gather | craft | hunt
var tier: int = 1
var members: int = 0
## Members at world creation: careers never take a group below a share of it.
var planned: int = 0
var wallet := Wallet.new()
var stock: Inventory
## Units gathered since the last tool wore out (tools are real items in the stock).
var wear: float = 0.0
## Working tools / adventurers' gear (id -> count), kept out of the warehouse slots.
var tools: Dictionary[StringName, int] = {}
## Adventurers: wear carried over per kit slot (0..1 of an item).
var slot_wear: Dictionary = {}
## Recipe the crafters work on (empty = none).
var recipe: StringName = &""
## Open order ids in the city's book.
var order_ids: Array[int] = []
var next_step: float = 0.0
## Daily silver per member, smoothed (careers move members by it).
var income: float = 0.0
var silver_mark: int = 0
var stats := {"earned": 0, "spent": 0, "made": 0}


func _init(game_data: GameData) -> void:
	stock = Inventory.new(game_data, 64, 1.0e12)


func to_dict() -> Dictionary:
	return {
		"id": String(id), "city": String(city), "profession": String(profession), "kind": String(kind),
		"tier": tier, "members": members, "planned": planned, "silver": wallet.silver,
		"stock": _stock_counts(), "wear": wear, "tools": _str_keys(tools), "slot_wear": slot_wear.duplicate(), "recipe": String(recipe), "orders": order_ids.duplicate(),
		"next_step": next_step, "income": income, "silver_mark": silver_mark, "stats": stats.duplicate(),
	}


func load_dict(d: Dictionary) -> void:
	id = StringName(str(d.get("id", "")))
	city = StringName(str(d.get("city", "")))
	profession = StringName(str(d.get("profession", "")))
	kind = StringName(str(d.get("kind", "gather")))
	tier = int(d.get("tier", 1))
	members = int(d.get("members", 0))
	planned = int(d.get("planned", members))
	wallet.silver = int(d.get("silver", 0))
	stock.clear()
	var st: Dictionary = d.get("stock", {})
	for item: String in st:
		stock.add(StringName(item), int(st[item]))
	wear = float(d.get("wear", 0.0))
	tools.clear()
	slot_wear = (d.get("slot_wear", {}) as Dictionary).duplicate()
	var tl: Dictionary = d.get("tools", {})
	for k: String in tl:
		tools[StringName(k)] = int(tl[k])
	recipe = StringName(str(d.get("recipe", "")))
	order_ids.clear()
	for o: Variant in d.get("orders", []):
		order_ids.append(int(o))
	next_step = float(d.get("next_step", 0.0))
	income = float(d.get("income", 0.0))
	silver_mark = int(d.get("silver_mark", wallet.silver))
	var s: Dictionary = d.get("stats", {})
	for k: String in stats:
		stats[k] = int(s.get(k, 0))


## Items in the warehouse (id -> count).
func stock_counts() -> Dictionary[StringName, int]:
	var out: Dictionary[StringName, int] = {}
	for slot in stock.slots:
		if not slot.is_empty():
			out[slot["id"]] = out.get(slot["id"], 0) + int(slot["count"])
	return out


func _stock_counts() -> Dictionary:
	var out := {}
	var c := stock_counts()
	for id: StringName in c:
		out[String(id)] = c[id]
	return out


static func _str_keys(d: Dictionary) -> Dictionary:
	var out := {}
	for k: Variant in d:
		out[String(k)] = d[k]
	return out
