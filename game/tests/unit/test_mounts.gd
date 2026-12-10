extends TestCase
## M8c: mounts (horse, ox) in the mount slot: carrying capacity, riding speed,
## mounting cast, thrown off by hits, lost on death in red/black zones.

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


func _equip(w: WorldState, id: StringName) -> void:
	w.player_inventory.add(id, 1)
	assert_eq(w.active_character().equipment.equip(id, w.player_inventory), "")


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


func test_mounts_exist_for_every_tier_with_stable_recipes() -> void:
	for t in range(1, GameData.MAX_TIER + 1):
		for kind in ["horse", "ox"]:
			var id := StringName("%s_t%d" % [kind, t])
			var def := gd.item(id)
			assert_true(def != null, String(id))
			assert_eq(def.equip_slot(), &"mount")
			assert_true(gd.recipes_for_station(&"stable").any(func(r: RecipeDef) -> bool: return r.outputs.has(id)), "recipe %s" % id)
	# Horse is fast, ox carries a lot.
	assert_true(gd.item(&"horse_t1").ride_speed > gd.item(&"ox_t1").ride_speed)
	assert_true(gd.item(&"ox_t1").carry > gd.item(&"horse_t1").carry * 3)


func test_mount_in_slot_raises_carrying_capacity() -> void:
	var w := _world()
	var base := w.player_inventory.total_capacity()
	_equip(w, &"ox_t2")
	assert_almost_eq(w.player_inventory.total_capacity(), base + gd.item(&"ox_t2").carry, 0.01)
	assert_true(w.active_character().equipment.unequip(&"mount", w.player_inventory).is_empty())
	assert_almost_eq(w.player_inventory.total_capacity(), base, 0.01)


func test_mounting_takes_a_cast_and_speeds_up() -> void:
	var w := _world()
	assert_eq(w.toggle_mount(w.sim_time), "MOUNT_NONE")
	_equip(w, &"horse_t1")
	assert_eq(w.toggle_mount(w.sim_time), "")
	assert_true(w.riding.casting())
	assert_almost_eq(w.ride_speed(), 1.0, 0.001, "not yet")
	_step(w, Riding.CAST + 0.2)
	assert_true(w.riding.mounted)
	assert_almost_eq(w.ride_speed(), gd.item(&"horse_t1").ride_speed, 0.001)
	assert_eq(w.toggle_mount(w.sim_time), "")
	assert_false(w.riding.mounted, "second press gets off")


func test_moving_cancels_the_mounting_cast() -> void:
	var w := _world()
	_equip(w, &"horse_t1")
	w.toggle_mount(w.sim_time)
	w.player_position += Vector3(2, 0, 0)
	_step(w, Riding.CAST + 0.2)
	assert_false(w.riding.mounted)
	assert_false(w.riding.casting())


func test_hit_throws_the_rider_off() -> void:
	var w := _world()
	_equip(w, &"horse_t1")
	w.toggle_mount(w.sim_time)
	_step(w, Riding.CAST + 0.2)
	var src := Combatant.new()
	src.id = &"test_src"
	src.team = &"monster"
	w.combat.add(src)
	w.combat._damage(src, w.player_unit, 5.0, "true", true)
	assert_false(w.riding.mounted)
	assert_eq(w.toggle_mount(w.sim_time), "MOUNT_IN_COMBAT")


func test_mount_lost_only_on_death_in_red_zone() -> void:
	var w := _world()
	_equip(w, &"horse_t1")
	var info := _kill_player(w, Vector3(0, 0.1, 60)) # yellow
	assert_eq(StringName(info["mount_lost"]), &"")
	assert_eq(w.active_character().equipment.item_in(&"mount"), &"horse_t1")
	w.respawn_player(w.sim_time)
	var w2 := _world()
	_equip(w2, &"ox_t1")
	var info2 := _kill_player(w2, Vector3(0, 0.1, 150)) # red
	assert_eq(StringName(info2["mount_lost"]), &"ox_t1")
	assert_eq(w2.active_character().equipment.item_in(&"mount"), &"")


func test_mount_survives_save_and_load() -> void:
	var w := _world()
	_equip(w, &"ox_t1")
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.active_character().equipment.item_in(&"mount"), &"ox_t1")
	assert_almost_eq(loaded.player_inventory.total_capacity(), loaded.player_inventory.capacity + gd.item(&"ox_t1").carry, 0.01)


func test_cast_ratio_grows_during_mounting() -> void:
	var w := _world()
	_equip(w, &"horse_t1")
	var t0 := w.sim_time
	assert_almost_eq(w.riding.cast_ratio(t0), 0.0, 0.001)
	w.toggle_mount(t0)
	assert_almost_eq(w.riding.cast_ratio(t0 + Riding.CAST / 2.0), 0.5, 0.01)
	_step(w, Riding.CAST + 0.2)
	assert_almost_eq(w.riding.cast_ratio(w.sim_time), 0.0, 0.001, "done")
