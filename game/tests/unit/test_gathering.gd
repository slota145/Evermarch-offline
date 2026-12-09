extends TestCase

var gd: GameData
var inv: Inventory


func before_each() -> void:
	gd = GameData.load_from_dir()
	inv = Inventory.new(gd, 10, 100.0)


func test_tool_requirements() -> void:
	var node := ResourceNodeState.new("n1", gd.nodes[&"ore_t2"], Vector3.ZERO)
	assert_eq(Gathering.check(inv, node), "GATHER_ERR_NO_TOOL")
	inv.add(&"pickaxe_t1", 1)
	assert_eq(Gathering.check(inv, node), "GATHER_ERR_NO_TOOL", "T1 tool can't mine T2")
	inv.add(&"axe_t3", 1)
	assert_eq(Gathering.check(inv, node), "GATHER_ERR_NO_TOOL", "wrong tool type")
	inv.add(&"pickaxe_t3", 1)
	assert_eq(Gathering.check(inv, node), "")
	assert_eq(Gathering.best_tool(inv, node.def).id, &"pickaxe_t3")


func test_better_tool_is_faster() -> void:
	var def := gd.nodes[&"tree_t1"]
	var t1 := Gathering.gather_time(def, gd.item(&"axe_t1"), 0.15)
	var t3 := Gathering.gather_time(def, gd.item(&"axe_t3"), 0.15)
	assert_almost_eq(t1, def.gather_time)
	assert_true(t3 < t1)


func test_depletion_and_respawn() -> void:
	var def := gd.nodes[&"tree_t1"]
	var node := ResourceNodeState.new("n1", def, Vector3.ZERO)
	for i in def.charges:
		assert_true(node.harvest(10.0))
	assert_true(node.is_depleted())
	assert_false(node.harvest(10.0))
	assert_false(node.update(10.0 + def.respawn_time - 1.0))
	assert_true(node.update(10.0 + def.respawn_time))
	assert_eq(node.charges, def.charges)
