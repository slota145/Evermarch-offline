class_name SaveMigrations
extends RefCounted
## Upgrades old save dictionaries to WorldState.SAVE_VERSION, one version at a time.
## To change the format: bump WorldState.SAVE_VERSION, write `_v<N>_to_v<N+1>(d) -> Dictionary`
## and register it in _steps().


static func _steps() -> Dictionary[int, Callable]:
	return {
		1: _v1_to_v2,
		2: _v2_to_v3,
		3: _v3_to_v4,
		4: _v4_to_v5,
		5: _v5_to_v6,
		6: _v6_to_v7,
	}


## Returns the migrated dict, or {} if the save is unusable (too new / corrupt / no path).
static func migrate(d: Dictionary) -> Dictionary:
	var v := int(d.get("version", 0))
	if v <= 0 or v > WorldState.SAVE_VERSION:
		return {}
	var steps := _steps()
	var out := d.duplicate(true)
	while v < WorldState.SAVE_VERSION:
		if not steps.has(v):
			return {}
		out = steps[v].call(out)
		v += 1
		out["version"] = v
	return out


## v2 (M4): wallet and markets. Old worlds get the starting silver.
static func _v1_to_v2(d: Dictionary) -> Dictionary:
	var p: Dictionary = d.get("player", {})
	if not p.has("silver"):
		p["silver"] = 2000
	d["player"] = p
	if not d.has("markets"):
		d["markets"] = {}
	return d


## v3 (M5): simulated players. Nothing to convert: a world without agents gets a
## fresh, warmed-up population when loaded.
static func _v2_to_v3(d: Dictionary) -> Dictionary:
	if not d.has("agents"):
		d["agents"] = {}
	return d


## v4 (M6): character slots. The single player becomes character "c1".
static func _v3_to_v4(d: Dictionary) -> Dictionary:
	var p: Dictionary = d.get("player", {})
	var ch := {"id": "c1", "name": p.get("name", "Wędrowiec"), "activity": "rest"}
	if p.has("position"):
		ch["position"] = p["position"]
	if p.has("inventory"):
		ch["inventory"] = p["inventory"]
	d["characters"] = [ch]
	d["player"] = {"silver": p.get("silver", 0), "active": "c1"}
	return d


## v5 (M7a): equipment. Existing characters get the basic starting gear.
static func _v4_to_v5(d: Dictionary) -> Dictionary:
	var gear := {"weapon": "sword_t1", "head": "leather_head_t1", "chest": "leather_chest_t1", "feet": "leather_feet_t1"}
	for ch: Dictionary in d.get("characters", []):
		if not ch.has("equipment"):
			ch["equipment"] = gear.duplicate()
	return d


## v6 (M7b): zones and PK. Worlds get the default PK setting and no dropped sacks;
## gear wear and specializations start fresh (full durability, level 0).
static func _v5_to_v6(d: Dictionary) -> Dictionary:
	if not d.has("world"):
		d["world"] = {"pk_mode": "full"}
	if not d.has("sacks"):
		d["sacks"] = []
	return d


## v7 (M11a): guilds. Nothing to convert: a world without guilds gets the simulated
## guilds founded from its current population when loaded.
static func _v6_to_v7(d: Dictionary) -> Dictionary:
	if not d.has("guilds"):
		d["guilds"] = {}
	return d
