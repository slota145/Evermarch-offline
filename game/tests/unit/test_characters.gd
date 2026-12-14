extends TestCase
## Character slots (one world, several characters), inactive characters living as
## owned agents, and the party (follow, wages, gathering next to the leader).

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _add_nodes(w: WorldState, around: Vector3, radius: float) -> void:
	var i := w.nodes.size()
	for shape in ["tree", "rock", "ore"]:
		for n in gd.nodes_by_shape(StringName(shape)):
			for k in 3:
				var ang := TAU * i / 27.0
				w.add_node("n%d" % i, n, around + Vector3(cos(ang), 0, sin(ang)) * radius)
				i += 1


func _run(w: WorldState, seconds: float, step: float = 0.5) -> void:
	var end := w.sim_time + seconds
	var t := w.sim_time
	while t < end:
		t = minf(t + step, end)
		w.update(t)


func test_new_world_has_one_character_with_look_and_kit() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "Mira", "color": "b63d4a", "height": 1.1, "build": 0.9})
	assert_eq(w.characters.size(), 1)
	assert_eq(w.player_name, "Mira")
	assert_eq(w.active_character().color.to_html(false), "b63d4a")
	assert_eq(w.player_inventory.count_of(&"axe_t1"), 1)
	assert_true(w.player_inventory == w.active_character().inventory)


func test_second_character_lives_as_owned_agent() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	var b := w.create_character({"name": "B"}, w.sim_time)
	assert_eq(b.id, &"c2")
	var a: Agent = w.population.by_id.get(&"c2")
	assert_true(a != null and a.owned)
	assert_true(a.inventory == b.inventory, "agent works with the character's bag")
	assert_false(w.markets.values()[0].accounts.has(&"c2"), "no own market account")
	while w.characters.size() < w.max_characters():
		w.create_character({}, w.sim_time)
	assert_true(w.create_character({}, w.sim_time) == null, "slots are limited")


func test_owned_character_gathers_and_stores_in_town() -> void:
	var w := WorldState.create_new(gd, 2, {"name": "A"})
	var city: CityDef = gd.cities[w.home_city()]
	_add_nodes(w, city.center, 26.0)
	var b := w.create_character({"name": "B"}, w.sim_time)
	w.set_activity(b.id, &"tree", w.sim_time)
	_run(w, 2 * 3600.0, 1.0)
	var m := w.market(w.home_city())
	var stored := 0
	for id: StringName in m.claims:
		stored += int(m.claims[id])
	var in_bag := b.inventory.count_of(&"log_t1")
	assert_true(stored + in_bag > 0, "gathered logs (stored %d, bag %d)" % [stored, in_bag])
	assert_eq(b.inventory.count_of(&"axe_t1"), 1, "own tools don't wear out")
	# Fast-forward: abstract trips still store goods.
	w.set_activity(b.id, &"ore", w.sim_time)
	w.update(w.sim_time + 6 * 3600.0)
	assert_true(int(m.claims.get(&"ore_t1", 0)) > 0, "ore stored during fast-forward")


func test_switch_character_swaps_control() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	var b := w.create_character({"name": "B"}, w.sim_time)
	w.player_position = Vector3(3, 0.1, 4)
	w.active_character().inventory.add(&"log_t1", 5)
	assert_true(w.switch_to(b.id, w.sim_time))
	assert_eq(w.player_name, "B")
	assert_true(w.player_inventory == b.inventory)
	assert_false(w.population.by_id.has(&"c2"), "active character is not an agent")
	var a: Agent = w.population.by_id.get(&"c1")
	assert_true(a != null and a.owned, "previous character stays in the world")
	assert_eq(a.inventory.count_of(&"log_t1"), 5)
	assert_almost_eq(a.position.x, 3.0, 0.01)


func test_save_load_keeps_characters_and_party() -> void:
	var w := WorldState.create_new(gd, 4, {"name": "A"})
	var b := w.create_character({"name": "B", "color": "3db67a"}, w.sim_time)
	b.inventory.add(&"stone_t1", 3)
	w.set_activity(b.id, &"rock", w.sim_time)
	assert_eq(w.population.invite(b.id, 0, w.sim_time), "")
	_run(w, 5.0)
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.characters.size(), 2)
	assert_eq(loaded.active_id, &"c1")
	var lb := loaded.character(&"c2")
	assert_eq(lb.activity, &"rock")
	assert_eq(lb.color.to_html(false), "3db67a")
	var a: Agent = loaded.population.by_id.get(&"c2")
	assert_true(a != null and a.inventory == lb.inventory, "agent bag linked to character")
	assert_true(loaded.population.party.has(&"c2"), "party restored")
	# Delete: bag goes to town storage.
	loaded.population.dissolve_party(loaded.sim_time)
	assert_true(loaded.delete_character(&"c2", loaded.sim_time))
	assert_false(loaded.population.by_id.has(&"c2"))
	assert_true(int(loaded.market(loaded.home_city()).claims.get(&"stone_t1", 0)) >= 3)
	assert_false(loaded.delete_character(&"c1", loaded.sim_time), "active can't be deleted")


func test_v3_save_becomes_first_character() -> void:
	var v3 := {"version": 3, "seed": 3, "sim_time": 50.0, "player": {"name": "Stary", "position": [1, 0.1, 2],
		"inventory": {"slots": [{"id": "log_t1", "count": 4}]}, "silver": 77}, "nodes": {}, "markets": {}, "agents": {}}
	var w := WorldState.new(gd)
	w.apply_dict(SaveMigrations.migrate(v3))
	assert_eq(w.characters.size(), 1)
	assert_eq(w.player_name, "Stary")
	assert_eq(w.player_wallet.silver, 77)
	assert_almost_eq(w.player_position.z, 2.0, 0.01)


func test_party_member_follows_leader() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	var b := w.create_character({"name": "B"}, w.sim_time)
	w.player_position = Vector3(0, 0.1, 10)
	assert_eq(w.population.invite(b.id, 0, w.sim_time), "")
	var a: Agent = w.population.by_id[b.id]
	for i in 40: # leader walks away (20 s)
		w.player_position += Vector3(0.25, 0, 0.0)
		_run(w, 0.5, 0.1)
	_run(w, 3.0, 0.1)
	var p := a.position_at(w.sim_time)
	assert_true(Vector2(p.x - w.player_position.x, p.z - w.player_position.z).length() < 4.0,
		"member near leader (%s vs %s)" % [p, w.player_position])
	w.population.leave_party(b.id, w.sim_time)
	assert_false(w.population.party.has(b.id))
	assert_ne(a.task, &"follow")


func test_party_member_gathers_next_to_resting_leader() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	var center := Vector3(0, 0, 30)
	_add_nodes(w, center, 5.0)
	var b := w.create_character({"name": "B"}, w.sim_time)
	w.set_activity(b.id, &"tree", w.sim_time)
	w.player_position = center
	w.population.invite(b.id, 0, w.sim_time)
	_run(w, 60.0, 0.25)
	assert_true(b.inventory.count_of(&"log_t1") > 0, "member gathered near the leader")
	var r := w.population.take_from_member(b.id, &"log_t1", 100, w.player_inventory, w.player_wallet)
	assert_eq(r["error"], "")
	assert_eq(r["silver"], 0, "own character gives for free")
	assert_true(w.player_inventory.count_of(&"log_t1") > 0)


func test_paid_agent_joins_and_leaves_when_unpaid() -> void:
	var w := WorldState.create_new(gd, 6, {"name": "A"})
	var pop := w.population
	var target: Agent = null
	for a in pop.agents:
		if not a.owned and a.online and a.in_world and a.task != &"craft":
			target = a
			break
	assert_true(target != null)
	var wage := pop.expected_wage(target)
	w.player_wallet.silver = wage + 10
	var before := target.wallet.silver
	assert_eq(pop.invite(target.id, wage, w.sim_time), "", "full wage is always accepted")
	assert_eq(w.player_wallet.silver, 10)
	assert_eq(target.wallet.silver, before + wage)
	# Buying from a member's bag costs silver.
	target.inventory.add(&"log_t1", 2)
	w.player_wallet.silver = 10000
	var r := pop.take_from_member(target.id, &"log_t1", 2, w.player_inventory, w.player_wallet)
	assert_eq(r["moved"], 2)
	assert_true(int(r["silver"]) > 0)
	w.player_wallet.silver = 0
	_run(w, 3700.0, 5.0)
	assert_false(pop.party.has(target.id), "left after the unpaid hour")


func test_save_summaries_carry_look_and_equipment() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "Mira", "height": 1.1, "build": 0.9, "portrait": 7})
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var rows := WorldState.summaries_from_save(saved)
	assert_eq(rows.size(), 1)
	assert_eq(int(rows[0]["portrait"]), 7)
	assert_eq(int(w.character_summaries()[0]["portrait"]), 7)
	assert_true(is_equal_approx(float(rows[0]["height"]), 1.1), "height in summary")
	assert_true(is_equal_approx(float(rows[0]["build"]), 0.9), "build in summary")
	assert_eq(rows[0]["equipment"], w.active_character().equipment.to_dict())
	assert_eq(w.character_summaries()[0]["equipment"], w.active_character().equipment.to_dict())


func test_portrait_defaults_and_clamps() -> void:
	var ch := PlayerCharacter.new(gd)
	ch.load_dict({"id": "c1", "name": "Old"}) # saves from before portraits
	assert_eq(ch.portrait, 1)
	ch.apply_look({"portrait": 99})
	assert_eq(ch.portrait, PlayerCharacter.PORTRAITS)
	var copy := PlayerCharacter.new(gd)
	ch.apply_look({"portrait": 4})
	copy.load_dict(JSON.parse_string(JSON.stringify(ch.to_dict())))
	assert_eq(copy.portrait, 4)


## D-384: the creator picks the starting city.
func test_new_character_starts_in_the_chosen_city() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	w.population.enabled = false
	assert_eq(w.active_character().home, w.home_city(), "default: the start city")
	assert_eq(w.player_position, WorldState.SPAWN)
	var ch := w.create_character({"name": "B", "city": "frostpeak"}, w.sim_time)
	assert_eq(ch.home, &"frostpeak")
	assert_eq(w.city_at(ch.position), &"frostpeak", "inside Frostpeak's walls")
	w.switch_to(ch.id, w.sim_time)
	assert_eq(w.nearest_city(w.player_position), &"frostpeak")
	var odd := w.create_character({"name": "C", "city": "atlantis"}, w.sim_time)
	assert_eq(odd.home, w.home_city(), "unknown city: the start city")
	# The home city survives a save and shows in the character list.
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var rows := WorldState.summaries_from_save(saved)
	var homes := rows.map(func(r: Dictionary) -> StringName: return r["home"])
	assert_true(homes.has(&"frostpeak"))
	for c: StringName in gd.cities:
		assert_false(gd.cities[c].start_info.is_empty(), "%s has creator info" % c)


## The market square spot (new characters, respawn) is free ground in every city.
func test_market_spot_is_walkable_in_every_city() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	for id: StringName in gd.cities:
		var c: CityDef = gd.cities[id]
		var p := w.market_spot(c)
		assert_true(c.is_inside(p), "%s: inside the walls" % id)
		assert_false(c.nav().is_blocked(p), "%s: not inside a building (%s)" % [id, p])
