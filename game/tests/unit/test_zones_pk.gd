extends TestCase
## M7b: zones, death penalties (durability, sacks), repairs, specializations,
## PK settings and simulated players fighting (hunters, bandits, the party).

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world(pop: bool = false) -> WorldState:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	w.population.enabled = pop
	return w


func _step(w: WorldState, seconds: float, dt: float = 0.1) -> void:
	var end := w.sim_time + seconds
	var t := w.sim_time
	while t < end - 0.0001:
		t += dt
		w.update(t)


func _kill_player(w: WorldState, at: Vector3) -> Dictionary:
	var got: Array[Dictionary] = []
	w.player_died.connect(func(info: Dictionary) -> void: got.append(info))
	w.player_position = at
	w.player_unit.position = at
	var src := Combatant.new()
	src.id = &"test_src"
	src.team = &"monster"
	w.combat.add(src)
	w.combat._damage(src, w.player_unit, 1.0e6, "true", true)
	w.combat.remove(&"test_src")
	return got[0] if not got.is_empty() else {}


## A simulated player standing still (long task) at `pos`, ready to fight.
func _agent(w: WorldState, prof: StringName, tier: int, pos: Vector3) -> Agent:
	for a in w.population.agents:
		if a.profession == prof and not a.owned:
			a.tier = tier
			a.online = true
			a.in_world = true
			a.route = PackedVector3Array()
			a.position = pos
			a.task = &"wait"
			a.busy_until = w.sim_time + 1.0e6
			a.inventory.clear()
			return a
	return null


func _park_monsters(w: WorldState, except: Combatant = null) -> void:
	for m in w.monsters.monsters:
		var u: Combatant = m["unit"]
		if u != except:
			u.alive = false
			m["respawn_at"] = 1.0e12


func test_zones_rings_without_a_world_map() -> void:
	var z := ZoneMap.new(gd)
	assert_eq(z.zone_at(Vector3(0, 0, -30)), ZoneMap.BLUE, "town")
	assert_eq(z.zone_at(Vector3(0, 0, 6)), ZoneMap.BLUE, "spawn")
	assert_eq(z.zone_at(Vector3(0, 0, 60)), ZoneMap.YELLOW)
	assert_eq(z.zone_at(Vector3(0, 0, 150)), ZoneMap.RED)
	assert_eq(z.area_at(Vector3(80, 0, 260)), "")
	assert_true(z.bag_loss(ZoneMap.RED, &"full"))
	assert_false(z.bag_loss(ZoneMap.RED, &"off"), "no PK: red acts like yellow")
	assert_false(z.bag_loss(ZoneMap.YELLOW, &"full"))
	assert_true(z.gather_bonus(ZoneMap.BLACK) > 0.0)


func test_death_in_yellow_wears_gear_and_keeps_bag() -> void:
	var w := _world()
	w.player_inventory.add(&"log_t1", 5)
	var info := _kill_player(w, Vector3(0, 0.1, 60))
	assert_eq(info["zone"], ZoneMap.YELLOW)
	assert_false(info["sack"])
	var eq := w.active_character().equipment
	assert_almost_eq(eq.durability_of(&"weapon"), 100.0 - gd.rules["zones"]["types"]["yellow"]["durability_loss"], 0.01)
	assert_eq(w.player_inventory.count_of(&"log_t1"), 5)
	assert_true(w.sacks.is_empty())


func test_death_in_red_drops_sack_and_walking_over_it_picks_it_up() -> void:
	var w := _world()
	w.player_inventory.add(&"log_t1", 5)
	var info := _kill_player(w, Vector3(0, 0.1, 150))
	assert_true(info["sack"])
	assert_eq(w.player_inventory.used_slots(), 0, "bag lost")
	assert_eq(w.sacks.size(), 1)
	assert_eq(int(w.sacks[0]["items"][&"log_t1"]), 5)
	assert_eq(w.active_character().equipment.item_in(&"weapon"), &"sword_t1", "gear is never lost")
	w.respawn_player(w.sim_time)
	w.player_position = Vector3(0.5, 0.1, 150)
	_step(w, 0.2)
	assert_eq(w.player_inventory.count_of(&"log_t1"), 5, "picked up")
	assert_true(w.sacks.is_empty())


func test_pk_off_keeps_bag_in_red_and_sacks_expire() -> void:
	var w := _world()
	w.pk_mode = &"off"
	w.player_inventory.add(&"log_t1", 5)
	var info := _kill_player(w, Vector3(0, 0.1, 150))
	assert_false(info["sack"])
	assert_eq(w.player_inventory.count_of(&"log_t1"), 5)
	var inv := Inventory.new(gd)
	inv.add(&"stone_t1", 2)
	w.drop_sack(Vector3(10, 0, 150), inv, &"x")
	assert_eq(w.sacks.size(), 1)
	w.respawn_player(w.sim_time)
	_step(w, 2.0, 1.0)
	w.update(w.sim_time + 31.0 * 60.0)
	assert_true(w.sacks.is_empty(), "expired")


func test_repair_costs_silver_and_restores_durability() -> void:
	var w := _world()
	var eq := w.active_character().equipment
	eq.damage_all(50.0)
	var cost := eq.repair_cost_all()
	assert_true(cost > 0)
	var before := w.player_wallet.silver
	assert_eq(w.repair_gear(), "")
	assert_eq(w.player_wallet.silver, before - cost)
	assert_almost_eq(eq.durability_of(&"chest"), 100.0, 0.001)
	assert_eq(w.repair_gear(), "REPAIR_NOTHING")


func test_broken_gear_gives_nothing_and_wear_survives_unequip() -> void:
	var w := _world()
	var ch := w.active_character()
	var eq := ch.equipment
	eq.damage_all(100.0)
	w.refresh_player_unit()
	assert_eq(w.player_unit.auto_skill, StringName(gd.combat["unarmed"]), "broken weapon = unarmed")
	assert_almost_eq(w.player_unit.max_hp, float(gd.combat["player"]["max_hp"]), 0.01, "broken armor = no hp")
	eq.repair_all()
	eq.damage_all(30.0)
	assert_eq(eq.unequip(&"weapon", ch.inventory), "")
	assert_eq(eq.equip(&"sword_t1", ch.inventory), "")
	assert_almost_eq(eq.durability_of(&"weapon"), 70.0, 0.001, "wear remembered")


func test_mastery_levels_from_kills_gate_tiers() -> void:
	var m := Mastery.new(gd)
	assert_eq(m.level(&"sword"), 0)
	m.add(&"sword", m.xp_for(10))
	assert_eq(m.level(&"sword"), 10)
	assert_true(m.can_use(gd.item(&"sword_t2")))
	assert_false(m.can_use(gd.item(&"sword_t3")))
	assert_true(m.can_use(gd.item(&"bow_t1")), "T1 has no requirement")
	var w := _world()
	var ch := w.active_character()
	var wolf: Combatant = null
	for mm in w.monsters.monsters:
		if mm["def"].id == &"wolf" and mm["tier"] == 1:
			wolf = mm["unit"]
	w.player_position = wolf.position + Vector3(1.5, 0, 0)
	w.update(w.sim_time + 0.1)
	w.combat._damage(w.player_unit, wolf, 1.0e6, "true", true)
	assert_true(ch.mastery.xp.get(&"sword", 0.0) > 0.0, "weapon fame")
	assert_true(ch.mastery.xp.get(&"leather", 0.0) > 0.0, "armor fame")
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_almost_eq(loaded.active_character().mastery.xp[&"sword"], ch.mastery.xp[&"sword"], 0.02)


func test_pk_modes_decide_who_fights() -> void:
	var c := CombatSystem.new(gd)
	var p := Combatant.new()
	p.team = &"player"
	var cit := Combatant.new()
	cit.team = &"citizen"
	var b := Combatant.new()
	b.team = &"bandit"
	var mon := Combatant.new()
	mon.team = &"monster"
	assert_false(c.is_enemy(p, cit))
	assert_true(c.is_enemy(mon, cit))
	assert_true(c.is_enemy(mon, b))
	assert_true(c.is_enemy(b, p))
	assert_true(c.is_enemy(b, cit))
	c.pk_mode = &"no_player"
	assert_false(c.is_enemy(b, p))
	assert_true(c.is_enemy(b, cit))
	c.pk_mode = &"off"
	assert_false(c.is_enemy(b, cit))
	assert_true(c.is_enemy(b, mon))


func test_hunter_kills_monster_and_keeps_loot() -> void:
	var w := _world()
	var wolf: Combatant = null
	for mm in w.monsters.monsters:
		if mm["def"].id == &"wolf" and mm["tier"] == 1:
			wolf = mm["unit"]
			break
	_park_monsters(w, wolf)
	var a := _agent(w, &"hunter", 2, wolf.position + Vector3(6, 0, 0))
	assert_true(a != null)
	a.inventory.add(&"skinning_knife_t1", 1) # hides come off only with a knife (D-345)
	_step(w, 0.3)
	assert_true(w.fighters.units.has(a.id), "outside town: a combat unit")
	_step(w, 40.0)
	assert_false(wolf.alive, "hunter killed the wolf")
	assert_true(a.inventory.count_of(&"hide_t1") > 0, "loot in the hunter's bag")


func test_monster_attacks_gatherer_who_fights_back() -> void:
	var w := _world()
	var wolf: Combatant = null
	for mm in w.monsters.monsters:
		if mm["def"].id == &"wolf" and mm["tier"] == 1:
			wolf = mm["unit"]
			break
	_park_monsters(w, wolf)
	var a := _agent(w, &"woodcutter", 1, wolf.position + Vector3(3, 0, 0))
	_step(w, 4.0)
	assert_true(w.fighters.is_engaged(a.id) or not wolf.alive or a.task == &"dead" or a.task == &"travel",
		"the wolf saw the agent and a fight started (task %s)" % a.task)
	assert_true(wolf.hp < wolf.max_hp or not wolf.alive, "the agent hit back")


func test_bandit_robs_citizen_only_when_pk_allows() -> void:
	for mode: StringName in [&"full", &"off"]:
		var w := _world()
		w.pk_mode = mode
		_park_monsters(w)
		var spot := Vector3(10, 0, 152) # red zone
		var b := _agent(w, &"bandit", 3, spot)
		var v := _agent(w, &"woodcutter", 1, spot + Vector3(4, 0, 0))
		v.inventory.add(&"log_t1", 6)
		_step(w, 30.0)
		if mode == &"full":
			assert_eq(v.task, &"dead", "bandit killed the gatherer")
			assert_true(b.inventory.count_of(&"log_t1") > 0, "and took the bag")
		else:
			assert_ne(v.task, &"dead", "no PK: left alone")
			assert_eq(b.inventory.count_of(&"log_t1"), 0)


func test_bandit_ignores_player_when_excluded() -> void:
	var w := _world()
	w.pk_mode = &"no_player"
	_park_monsters(w)
	var spot := Vector3(10, 0, 152)
	var b := _agent(w, &"bandit", 3, spot)
	w.player_position = spot + Vector3(3, 0.1, 0)
	_step(w, 5.0)
	assert_almost_eq(w.player_unit.hp, w.player_unit.max_hp, 0.01)
	assert_false(w.fighters.is_engaged(b.id))
	w.pk_mode = &"full"
	_step(w, 5.0)
	assert_true(w.player_unit.hp < w.player_unit.max_hp, "with full PK the bandit attacks")


func test_party_member_helps_against_players_target() -> void:
	var w := _world()
	var b := w.create_character({"name": "B"}, w.sim_time)
	var wolf: Combatant = null
	for mm in w.monsters.monsters:
		if mm["def"].id == &"wolf" and mm["tier"] == 1:
			wolf = mm["unit"]
			break
	_park_monsters(w, wolf)
	w.player_position = wolf.position + Vector3(9, 0.1, 0)
	assert_eq(w.population.invite(b.id, 0, w.sim_time), "")
	var a: Agent = w.population.by_id[b.id]
	a.position = w.player_position + Vector3(1, -0.1, 0)
	_step(w, 0.5)
	var hits: Array[StringName] = []
	w.combat.event.connect(func(e: Dictionary) -> void:
		if e["type"] == "damage" and e["source"] == b.id:
			hits.append(e["id"]))
	w.player_unit.target = wolf.id
	_step(w, 3.0)
	assert_true(hits.has(wolf.id), "member joins the fight")
	assert_eq(w.fighters.units[b.id].team, &"player")


func test_save_keeps_pk_sacks_and_wear() -> void:
	var w := _world()
	w.pk_mode = &"no_player"
	var inv := Inventory.new(gd)
	inv.add(&"stone_t1", 2)
	w.drop_sack(Vector3(10, 0, 150), inv, &"c1")
	w.active_character().equipment.damage_all(20.0)
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	assert_eq(int(saved["version"]), WorldState.SAVE_VERSION)
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.pk_mode, &"no_player")
	assert_eq(loaded.combat.pk_mode, &"no_player")
	assert_eq(loaded.sacks.size(), 1)
	assert_eq(int(loaded.sacks[0]["items"][&"stone_t1"]), 2)
	assert_almost_eq(loaded.active_character().equipment.durability_of(&"head"), 80.0, 0.01)


func test_old_world_gets_hunters() -> void:
	var w := _world(true)
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var list: Array = saved["agents"]["agents"]
	saved["agents"]["agents"] = list.filter(func(d: Dictionary) -> bool: return d["profession"] != "hunter" and d["profession"] != "bandit")
	saved["version"] = 5
	saved.erase("world")
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	var hunters := loaded.population.agents.filter(func(a: Agent) -> bool: return a.profession == &"hunter")
	assert_true(hunters.size() > 0)
	assert_eq(loaded.pk_mode, &"full")
