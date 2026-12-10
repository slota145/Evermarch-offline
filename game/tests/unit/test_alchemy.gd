extends TestCase
## M9c: potions from the alchemy table, two quick slots, effects and cooldown.

const KINDS := ["heal", "energy", "resist", "might", "swift", "cleanse"]

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world() -> WorldState:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	w.population.enabled = false
	return w


func _slot(w: WorldState, index: int, id: StringName, n: int = 3) -> void:
	w.player_inventory.add(id, n)
	assert_eq(w.active_character().equipment.set_potion(index, id), "")


func test_every_potion_has_a_recipe_and_effects() -> void:
	for kind in KINDS:
		assert_true((gd.combat["potions"]["types"] as Dictionary).has(kind), kind)
		for t in range(1, GameData.MAX_TIER + 1):
			var id := StringName("potion_%s_t%d" % [kind, t])
			var def := gd.item(id)
			assert_true(def != null and def.category == &"potion", String(id))
			var r: Array = gd.recipes_for_station(&"alchemy").filter(func(x: RecipeDef) -> bool: return x.outputs.has(id))
			assert_eq(r.size(), 1, "recipe %s" % id)
			assert_true(r[0].inputs.has(StringName("herb_t%d" % t)), "made from herbs")
	assert_true(gd.cities[&"dawnhold"].stations.has(&"alchemy"))


func test_healing_potion_heals_and_has_a_cooldown() -> void:
	var w := _world()
	_slot(w, 0, &"potion_heal_t1")
	w.player_unit.hp = 100.0
	assert_eq(w.drink_potion(0, w.sim_time), "")
	assert_true(w.player_unit.hp >= 100.0 + 249.0, "instant heal")
	assert_eq(w.player_inventory.count_of(&"potion_heal_t1"), 2)
	assert_eq(w.drink_potion(0, w.sim_time + 1.0), "POTION_COOLDOWN")
	assert_eq(w.drink_potion(1, w.sim_time), "POTION_EMPTY")
	assert_eq(w.drink_potion(0, w.sim_time + 31.0), "")


func test_higher_tier_is_stronger() -> void:
	var w := _world()
	_slot(w, 0, &"potion_heal_t4")
	w.player_unit.max_hp = 5000.0
	w.player_unit.hp = 100.0
	w.drink_potion(0, w.sim_time)
	assert_true(w.player_unit.hp > 100.0 + 250.0 * 1.5, "T4 heals more")


func test_buff_potions_and_cleanse() -> void:
	var w := _world()
	var t := w.sim_time
	_slot(w, 0, &"potion_might_t1")
	_slot(w, 1, &"potion_swift_t1")
	assert_eq(w.drink_potion(0, t), "")
	assert_eq(w.drink_potion(1, t), "")
	assert_almost_eq(w.player_unit.buff("damage_pct", t + 1.0), 15.0, 0.01)
	assert_true(w.player_unit.speed_mult(t + 1.0) > 1.2)
	# Cleanse removes a stun.
	w.player_unit.effects.append({"type": "stun", "amount": 0.0, "until": t + 10.0})
	w.player_unit.effects.append({"type": "dot", "amount": 5.0, "ticks_left": 5, "interval": 1.0, "next_tick": t + 1.0, "kind": "phys", "source": &"x", "until": INF})
	assert_true(w.player_unit.is_stunned(t + 1.0))
	_slot(w, 0, &"potion_cleanse_t1")
	assert_eq(w.drink_potion(0, t + 40.0), "")
	assert_false(w.player_unit.is_stunned(t + 41.0))
	assert_false(w.player_unit.effects.any(func(e: Dictionary) -> bool: return e["type"] == "dot"))


func test_one_kind_in_one_slot_and_saved() -> void:
	var w := _world()
	_slot(w, 0, &"potion_heal_t1")
	_slot(w, 1, &"potion_heal_t1")
	var eq := w.active_character().equipment
	assert_eq(eq.potions[0], &"")
	assert_eq(eq.potions[1], &"potion_heal_t1")
	assert_eq(eq.set_potion(0, &"log_t1"), "EQUIP_NOT_GEAR")
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.active_character().equipment.potions[1], &"potion_heal_t1")
