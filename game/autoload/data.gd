extends Node
## Global access to static game data (items, recipes, nodes, rules).

var gd: GameData


func _ready() -> void:
	gd = GameData.load_from_dir()
	var errors := gd.validate()
	for e in errors:
		Log.error("Data: %s" % e)
	Log.info("Data: %d items, %d recipes, %d node types" % [gd.items.size(), gd.recipes.size(), gd.nodes.size()])


const ITEM_ICON_DIR := "res://assets/icons/items/"
var _icons: Dictionary = {} # item id -> Texture2D or null (no icon yet)


## Painted icon of an item (assets/icons/items/<id>.png), or null when it has none yet:
## callers fall back to the coloured tile with the name.
func item_icon(id: StringName) -> Texture2D:
	if not _icons.has(id):
		var path := ITEM_ICON_DIR + String(id) + ".png"
		_icons[id] = load(path) as Texture2D if ResourceLoader.exists(path) else null
	return _icons[id]


const SKILL_ICON_DIR := "res://assets/icons/skills/"
const PORTRAIT_DIR := "res://assets/portraits/"
var _skill_icons: Dictionary = {} # skill id -> Texture2D or null


## Painted icon of a skill (assets/icons/skills/<id>.png), or null: the button shows its name.
func skill_icon(id: StringName) -> Texture2D:
	if not _skill_icons.has(id):
		var path := SKILL_ICON_DIR + String(id) + ".png"
		_skill_icons[id] = load(path) as Texture2D if ResourceLoader.exists(path) else null
	return _skill_icons[id]


## Character portrait 1..PlayerCharacter.PORTRAITS (out of range = the first one).
func portrait(index: int) -> Texture2D:
	var i := index if index >= 1 and index <= PlayerCharacter.PORTRAITS else 1
	return load(PORTRAIT_DIR + "portrait_%02d.png" % i) as Texture2D


## Display name of an item (translated).
func item_name(id: StringName) -> String:
	var def := gd.item(id)
	return tr(def.name_key()) if def else String(id)
