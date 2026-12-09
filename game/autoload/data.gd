extends Node
## Global access to static game data (items, recipes, nodes, rules).

var gd: GameData


func _ready() -> void:
	gd = GameData.load_from_dir()
	var errors := gd.validate()
	for e in errors:
		Log.error("Data: %s" % e)
	Log.info("Data: %d items, %d recipes, %d node types" % [gd.items.size(), gd.recipes.size(), gd.nodes.size()])


## Display name of an item (translated).
func item_name(id: StringName) -> String:
	var def := gd.item(id)
	return tr(def.name_key()) if def else String(id)
