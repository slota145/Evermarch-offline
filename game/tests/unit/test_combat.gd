extends TestCase
## Combat: gear and loadout, skills (costs, cooldowns, shapes, telegraphs), monsters
## (aggro, loot, respawn), player death, save of gear.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world() -> WorldState:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	w.population.enabled = false
	return w


func _step(w: WorldState, seconds: float, dt: float = 0.1) -> void:
	var end := w.sim_time + seconds
	var t := w.sim_time
	while t < end - 0.0001:
		t += dt
		w.update(t)


## Nearest matching monster to the start city (other cities have their own camps).
func _monster(w: WorldState, id: StringName, tier: int) -> Combatant:
	var home: Vector3 = gd.cities[w.home_city()].center
	var best: Combatant = null
	for m in w.monsters.monsters:
		if m["def"].id == id and m["tier"] == tier:
			var u: Combatant = m["unit"]
			if best == null or u.position.distance_to(home) < best.position.distance_to(home):
				best = u
	return best


func test_start_gear_and_loadout() -> void:
	var w := _world()
	var ch := w.active_character()
	assert_eq(ch.equipment.item_in(&"weapon"), &"sword_t1")
	var st := Loadout.stats(gd, ch.equipment)
	assert_true(st["max_hp"] > float(gd.combat["player"]["max_hp"]), "armor adds health")
	var b := w.player_skills()
	assert_eq(b.size(), 6)
	assert_eq(b[0], &"sword_slash")
	assert_eq(b[3], &"leather_head")
	ch.skill_choices["sword.q"] = "sword_bleed"
	assert_eq(w.player_skills()[0], &"sword_bleed")
	ch.skill_choices["sword.q"] = "fire_bolt" # not an option for a sword
	assert_eq(w.player_skills()[0], &"sword_slash")


func test_equip_and_unequip() -> void:
	var w := _world()
	var ch := w.active_character()
	ch.inventory.add(&"bow_t2", 1)
	assert_eq(ch.equipment.equip(&"bow_t2", ch.inventory), "EQUIP_MASTERY", "T2 needs bow level 10")
	ch.mastery.set_level(&"bow", 10)
	assert_eq(ch.equipment.equip(&"bow_t2", ch.inventory), "")
	assert_eq(ch.equipment.item_in(&"weapon"), &"bow_t2")
	assert_eq(ch.inventory.count_of(&"sword_t1"), 1, "old weapon back in the bag")
	w.refresh_player_unit()
	assert_eq(w.player_unit.auto_skill, &"bow_auto")
	assert_almost_eq(w.player_unit.power_of(&"bow_quick"), 1.3, 0.001)
	assert_almost_eq(w.player_unit.damage_pct, 5.0 + 3.0 + 10 * 0.5, 0.001, "leather + bow level bonus")
	assert_eq(ch.equipment.equip(&"log_t1", ch.inventory), "EQUIP_NOT_GEAR")
	assert_eq(ch.equipment.unequip(&"head", ch.inventory), "")
	assert_eq(ch.inventory.count_of(&"leather_head_t1"), 1)


func test_skill_costs_cooldowns_and_damage() -> void:
	var w := _world()
	var wolf := _monster(w, &"wolf", 1)
	w.player_position = wolf.position + Vector3(2, 0, 0)
	w.update(w.sim_time + 0.1)
	var hp := wolf.hp
	var energy := w.player_unit.energy
	assert_eq(w.combat.cast(&"player", &"sword_slash", w.sim_time, wolf.id), "")
	assert_true(wolf.hp < hp, "damaged")
	assert_true(w.player_unit.energy < energy, "energy spent")
	assert_eq(w.combat.cast(&"player", &"sword_slash", w.sim_time, wolf.id), "COMBAT_COOLDOWN")
	w.player_position = wolf.position + Vector3(30, 0, 0)
	w.update(w.sim_time + 0.1)
	_step(w, 3.5)
	assert_eq(w.combat.cast(&"player", &"sword_slash", w.sim_time, wolf.id), "COMBAT_OUT_OF_RANGE")


func test_kill_wolf_gives_loot_and_it_respawns() -> void:
	var w := _world()
	var wolf := _monster(w, &"wolf", 1)
	var loot := {}
	w.player_looted.connect(func(items: Dictionary, _s: int, _l: int) -> void: loot.merge(items))
	var t := w.sim_time
	var guard := 0
	while wolf.alive and guard < 600:
		guard += 1
		w.player_position = wolf.position + Vector3(1.5, 0, 0)
		t += 0.1
		w.update(t)
		w.combat.cast(&"player", w.player_unit.auto_skill, t, wolf.id)
		w.combat.cast(&"player", &"sword_slash", t, wolf.id)
	assert_false(wolf.alive, "wolf killed")
	assert_true(w.player_unit.alive, "player survived a T1 wolf")
	assert_false(loot.has(&"hide_t1"), "hides stay on the carcass (D-345)")
	var c := w.carcass_of(wolf.id)
	assert_false(c.is_empty(), "the wolf lies as a carcass")
	assert_eq(Skinning.check(w.player_inventory, c, &"skinning_knife"), "", "start kit knife skins a T1 wolf")
	w.skin_carcass(c, w.player_inventory)
	assert_true(w.player_inventory.count_of(&"hide_t1") > 0, "hide skinned")
	w.player_position = Vector3(0, 0.1, 6)
	var lie := float(gd.rules.get("skinning", {}).get("carcass_seconds", 90.0))
	_step(w, maxf(gd.monsters[&"wolf"].respawn, lie + 5.0) + 1.0, 0.5)
	assert_true(wolf.alive, "respawned")


func test_monster_telegraph_can_be_dodged() -> void:
	var w := _world()
	var boar := _monster(w, &"boar", 2)
	var hits := []
	w.combat.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "damage" and e["id"] == &"player" and e["source"] == boar.id:
			hits.append(e))
	var tele := []
	w.combat.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "telegraph" and e["id"] == boar.id:
			tele.append(e))
	w.player_position = boar.position + Vector3(5, 0, 0) # in special range, out of bite range
	_step(w, 0.3)
	assert_eq(tele.size(), 1, "charge telegraphed")
	w.player_position = boar.position + Vector3(0, 0, 9) # step out of the line
	_step(w, 1.5)
	assert_eq(hits.size(), 0, "dodged")


func test_player_dies_and_respawns_in_town() -> void:
	var w := _world()
	var died := []
	w.player_died.connect(func(_info: Dictionary) -> void: died.append(true))
	w.generate_world()
	var bandit := _monster(w, &"bandit", 3)
	w.player_position = bandit.position + Vector3(1.5, 0, 0)
	var t := w.sim_time
	while w.player_unit.alive and t < w.sim_time + 300.0:
		t += 0.1
		w.update(t)
		w.player_position = bandit.position + Vector3(1.5, 0, 0)
	assert_false(w.player_unit.alive)
	assert_eq(died.size(), 1)
	w.respawn_player(t)
	assert_true(w.player_unit.alive)
	assert_almost_eq(w.player_unit.hp, w.player_unit.max_hp, 0.01)
	assert_true(gd.cities[w.nearest_city(w.player_position)].is_inside(w.player_position))


func test_area_skill_and_dot() -> void:
	var w := _world()
	var ch := w.active_character()
	ch.equipment.wear(&"fire_staff_t1")
	w.refresh_player_unit()
	var wolves: Array[Combatant] = []
	for m in w.monsters.monsters:
		if m["def"].id == &"wolf" and m["tier"] == 1:
			wolves.append(m["unit"])
	var center := wolves[0].position
	w.player_position = center + Vector3(6, 0, 0)
	w.update(w.sim_time + 0.1)
	for u in wolves:
		u.position = center + Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)) * 0.0
	var before := wolves[0].hp
	assert_eq(w.combat.cast(&"player", &"fire_meteor", w.sim_time, &"", center), "")
	assert_eq(wolves[0].hp, before, "not yet: telegraph")
	_step(w, 1.3)
	for u in wolves.slice(0, 3):
		assert_true(u.hp < u.max_hp or not u.alive, "all wolves in the circle hit")
	wolves[1].restore() # the meteor kills T1 wolves; bring one back for the burn test
	wolves[1].position = w.player_position + Vector3(3, 0, 0)
	assert_eq(w.combat.cast(&"player", &"fire_ignite", w.sim_time + 0.2, wolves[1].id), "")
	var mid := wolves[1].hp
	_step(w, 3.0)
	assert_true(wolves[1].hp < mid or not wolves[1].alive, "burning")


func test_gear_saved_and_old_saves_get_gear() -> void:
	var w := _world()
	var ch := w.active_character()
	ch.equipment.wear(&"holy_staff_t2")
	ch.skill_choices["holy_staff.w"] = "holy_flash"
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.active_character().equipment.item_in(&"weapon"), &"holy_staff_t2")
	assert_eq(loaded.player_skills()[1], &"holy_flash")
	assert_eq(loaded.player_unit.auto_skill, &"holy_auto")
	var v4 := {"version": 4, "seed": 1, "sim_time": 0.0, "player": {"silver": 5, "active": "c1"},
		"characters": [{"id": "c1", "name": "X"}], "nodes": {}, "markets": {}, "agents": {}}
	var old := WorldState.new(gd)
	old.apply_dict(SaveMigrations.migrate(v4))
	assert_eq(old.active_character().equipment.item_in(&"weapon"), &"sword_t1")


func test_fast_forward_resets_monsters() -> void:
	var w := _world()
	var wolf := _monster(w, &"wolf", 1)
	wolf.hp = 1.0
	wolf.position += Vector3(10, 0, 0)
	w.update(w.sim_time + 3600.0)
	assert_almost_eq(wolf.hp, wolf.max_hp, 0.01)


func test_leashed_monster_walks_home_instead_of_healing_in_place() -> void:
	var w := _world()
	var bandit := _monster(w, &"bandit", 1)
	var m: Dictionary = w.monsters.by_id[bandit.id]
	var home: Vector3 = m["home"]
	var def: MonsterDef = m["def"]
	# Fight at the edge of its territory: monster beyond the leash, player right next to it.
	var away := Vector3(1, 0, 0) * (def.leash + 2.0)
	bandit.position = home + away
	w.player_position = home + away + Vector3(1.5, 0, 0)
	bandit.hp = bandit.max_hp * 0.5
	var t := w.sim_time
	for i in 10: # one second
		t += 0.1
		w.update(t)
		w.player_position = bandit.position + Vector3(1.5, 0, 0) # player follows it
	assert_true(bandit.position.distance_to(home) < away.length() - 2.0, "it walks home (%.1f m left)" % bandit.position.distance_to(home))
	assert_eq(bandit.target, &"", "ignores the player while returning")
	assert_true(bandit.hp < bandit.max_hp, "not instantly healed")
	# Back home it is healed and can be pulled again.
	w.player_position = home + Vector3(40, 0, 0)
	for i in 100:
		t += 0.1
		w.update(t)
	assert_true(bandit.position.distance_to(home) < def.wander + 2.0)
	assert_almost_eq(bandit.hp, bandit.max_hp, 0.5)
	w.player_position = bandit.position + Vector3(2, 0, 0)
	t += 0.1
	w.update(t)
	assert_eq(bandit.target, &"player", "aggro again after returning")


func test_hit_event_carries_skill_and_targets_for_effects() -> void:
	var w := _world()
	var wolf := _monster(w, &"wolf", 1)
	w.player_position = wolf.position + Vector3(2, 0, 0)
	w.update(w.sim_time + 0.1)
	var hits: Array[Dictionary] = []
	var tele: Array[Dictionary] = []
	w.combat.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "hit":
			hits.append(e)
		elif e["type"] == "telegraph":
			tele.append(e))
	assert_eq(w.combat.cast(&"player", &"sword_slash", w.sim_time, wolf.id), "")
	assert_eq(hits.size(), 1)
	assert_eq(hits[0]["skill"], &"sword_slash")
	assert_true((hits[0]["targets"] as Array).has(wolf.id))
	assert_false(gd.skills[&"sword_slash"].fx.is_empty(), "skill has fx data")
	w.player_unit.cooldowns.clear()
	assert_eq(w.combat.cast(&"player", &"sword_cleave", w.sim_time, wolf.id), "")
	assert_eq(tele[0]["skill"], &"sword_cleave")


func test_body_skill_follows_caster_who_moves_while_casting() -> void:
	var w := _world()
	var wolf := _monster(w, &"wolf", 1)
	var far := wolf.position + Vector3(9, 0, 0)
	w.player_position = far
	w.update(w.sim_time + 0.1)
	var hits: Array[Dictionary] = []
	w.combat.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "hit":
			hits.append(e))
	# Cleave is aimed at the wolf but cast from 9 m, out of its 5 m reach.
	assert_eq(w.combat.cast(&"player", &"sword_cleave", w.sim_time, &"", wolf.position), "")
	# The player walks up to the wolf before the swing lands.
	w.player_position = wolf.position + Vector3(1.5, 0, 0)
	_step(w, 0.8)
	assert_eq(hits.size(), 1)
	var origin: Vector3 = hits[0]["origin"]
	assert_true(origin.distance_to(Vector3(far.x, 0, far.z)) > 5.0, "swing leaves from the new position")
	assert_true((hits[0]["targets"] as Array).has(wolf.id), "and hits the wolf")


## D-383: cloth comes only from the loom; humanoids drop coins.
func test_no_enemy_drops_cloth() -> void:
	for id: StringName in gd.monsters:
		for l: Dictionary in gd.monsters[id].loot:
			assert_true(String(l["item"]) != "cloth", "%s drops cloth" % id)
	assert_true(gd.monsters[&"bandit"].silver_max > 0, "bandits still carry coins")
