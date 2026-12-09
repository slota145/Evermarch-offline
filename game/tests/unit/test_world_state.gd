extends TestCase

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world() -> WorldState:
	var w := WorldState.create_new(gd, 7)
	w.add_node("n1", gd.nodes[&"tree_t1"], Vector3(1, 0, 1))
	w.add_node("n2", gd.nodes[&"rock_t1"], Vector3(2, 0, 2))
	return w


func test_new_world_has_start_kit() -> void:
	var w := _world()
	assert_eq(w.player_inventory.count_of(&"axe_t1"), 1)
	assert_eq(w.player_inventory.count_of(&"pickaxe_t1"), 1)


func test_save_roundtrip() -> void:
	var w := _world()
	w.sim_time = 123.5
	w.player_position = Vector3(4, 0.1, -3)
	w.player_inventory.add(&"log_t1", 7)
	w.nodes["n1"].harvest(100.0)
	var saved := JSON.parse_string(JSON.stringify(w.to_dict())) as Dictionary # like on disk
	var migrated := SaveMigrations.migrate(saved)
	assert_false(migrated.is_empty())
	var loaded := WorldState.new(gd)
	loaded.add_node("n1", gd.nodes[&"tree_t1"], Vector3(1, 0, 1))
	loaded.add_node("n2", gd.nodes[&"rock_t1"], Vector3(2, 0, 2))
	loaded.apply_dict(migrated)
	assert_eq(loaded.seed_value, 7)
	assert_almost_eq(loaded.sim_time, 123.5)
	assert_true(loaded.player_position.is_equal_approx(Vector3(4, 0.1, -3)))
	assert_eq(loaded.player_inventory.count_of(&"log_t1"), 7)
	assert_eq(loaded.nodes["n1"].charges, gd.nodes[&"tree_t1"].charges - 1)
	assert_eq(loaded.nodes["n2"].charges, gd.nodes[&"rock_t1"].charges)


func test_migration_rejects_bad_versions() -> void:
	assert_true(SaveMigrations.migrate({}).is_empty())
	assert_true(SaveMigrations.migrate({"version": WorldState.SAVE_VERSION + 1}).is_empty())
	assert_false(SaveMigrations.migrate({"version": WorldState.SAVE_VERSION}).is_empty())
