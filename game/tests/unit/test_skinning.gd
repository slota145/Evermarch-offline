extends TestCase
## Skinning a carcass (D-345): knife tier, time, bag space; carcasses in the world state;
## simulated hunters keep hides only with a knife.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _carcass(tier: int, items: Dictionary) -> Dictionary:
	return {"id": 1, "unit": &"m1", "monster": &"deer", "tier": tier, "pos": Vector3.ZERO,
		"items": items, "skin_time": 3.5, "expires": 100.0}


func test_animals_leave_hides_for_a_knife() -> void:
	for id: StringName in [&"hare", &"deer", &"boar", &"wolf", &"bear", &"wisent"]:
		var def: MonsterDef = gd.monsters[id]
		assert_true(def.skin_time > 0.0, "%s skin_time" % id)
		assert_true(def.loot.any(func(l: Dictionary) -> bool: return bool(l.get("skin", false))), "%s skins" % id)
	for t in range(1, 7):
		var knife := gd.item(StringName("skinning_knife_t%d" % t))
		assert_true(knife != null and knife.tool_type == &"skinning_knife", "knife T%d" % t)


func test_knife_must_reach_the_animal_tier() -> void:
	var inv := Inventory.new(gd, 10, 100.0)
	var c := _carcass(3, {&"hide_t3": 2})
	assert_eq(Skinning.check(inv, c, &"skinning_knife"), "SKIN_ERR_NO_KNIFE")
	inv.add(&"skinning_knife_t2", 1)
	assert_eq(Skinning.check(inv, c, &"skinning_knife"), "SKIN_ERR_NO_KNIFE")
	inv.add(&"skinning_knife_t4", 1)
	assert_eq(Skinning.check(inv, c, &"skinning_knife"), "")
	assert_eq(Skinning.best_knife(inv, &"skinning_knife", 3).tier, 4)


func test_better_knife_skins_faster() -> void:
	var t3 := gd.item(&"skinning_knife_t3")
	var t5 := gd.item(&"skinning_knife_t5")
	assert_almost_eq(Skinning.skin_time(4.0, t3, 3, 0.15), 4.0, 0.001)
	assert_almost_eq(Skinning.skin_time(4.0, t5, 3, 0.15), 2.8, 0.001)


func test_world_carcass_is_skinned_into_the_bag() -> void:
	var w := WorldState.create_new(gd, 7)
	assert_eq(w.player_inventory.count_of(&"skinning_knife_t1"), 1, "start kit")
	var c := w.add_carcass(&"m1", Vector3(3, 0, 4), gd.monsters[&"hare"], 1, {&"hide_t1": 1})
	assert_eq(w.carcass_of(&"m1"), c)
	assert_eq(Skinning.check(w.player_inventory, c, &"skinning_knife"), "")
	var taken := w.skin_carcass(c, w.player_inventory)
	assert_eq(int(taken.get(&"hide_t1", 0)), 1)
	assert_eq(w.player_inventory.count_of(&"hide_t1"), 1)
	assert_true(w.carcass_of(&"m1").is_empty())
	assert_true(w.carcasses.is_empty())


func test_carcass_rots_away() -> void:
	var w := WorldState.create_new(gd, 7)
	w.add_carcass(&"m1", Vector3.ZERO, gd.monsters[&"deer"], 1, {&"hide_t1": 2})
	w._update_carcasses(w.sim_time + 1.0)
	assert_eq(w.carcasses.size(), 1)
	w._update_carcasses(w.sim_time + 1000.0)
	assert_true(w.carcasses.is_empty())


func test_hunter_needs_a_knife_for_hides() -> void:
	var w := WorldState.create_new(gd, 7)
	var hunter: Agent = null
	for a in w.population.agents:
		if a.kind == &"hunt" and not w.population.is_bandit(a):
			hunter = a
			break
	assert_true(hunter != null, "a hunter")
	assert_eq(hunter.tool_type, &"skinning_knife")
	for slot in hunter.inventory.slots.duplicate():
		if not slot.is_empty() and gd.item(slot["id"]).tool_type == &"skinning_knife":
			hunter.inventory.remove(slot["id"], int(slot["count"]))
	var had := hunter.inventory.count_of(&"hide_t1") # hides from the warm-up
	assert_eq(w.population.take_skins(hunter, {&"hide_t1": 2}, 1), 0)
	assert_eq(hunter.inventory.count_of(&"hide_t1"), had)
	hunter.inventory.add(&"skinning_knife_t1", 1)
	assert_eq(w.population.take_skins(hunter, {&"hide_t1": 2}, 1), 2)
	assert_eq(hunter.inventory.count_of(&"hide_t1"), had + 2)
	assert_eq(w.population.take_skins(hunter, {&"hide_t3": 2}, 3), 0, "T1 knife can't skin a T3 animal")
