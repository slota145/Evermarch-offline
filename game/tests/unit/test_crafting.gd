extends TestCase

var gd: GameData
var inv: Inventory


func before_each() -> void:
	gd = GameData.load_from_dir()
	inv = Inventory.new(gd, 10, 100.0)


func test_refine_t1() -> void:
	var r := gd.recipes[&"bar_t1"]
	inv.add(&"ore_t1", 5)
	assert_eq(Crafting.max_craftable(inv, r), 2)
	assert_eq(Crafting.craft(inv, r, 2), "")
	assert_eq(inv.count_of(&"bar_t1"), 2)
	assert_eq(inv.count_of(&"ore_t1"), 1)


func test_t2_needs_lower_tier_refined() -> void:
	var r := gd.recipes[&"bar_t2"]
	inv.add(&"ore_t2", 4)
	assert_eq(Crafting.max_craftable(inv, r), 0)
	assert_eq(Crafting.craft(inv, r), "CRAFT_ERR_MISSING")
	inv.add(&"bar_t1", 1)
	assert_eq(Crafting.craft(inv, r), "")
	assert_eq(inv.count_of(&"bar_t2"), 1)


func test_no_space() -> void:
	var small := Inventory.new(gd, 1, 100.0)
	small.add(&"ore_t1", 2)
	# Inputs are consumed only if outputs fit; here the only slot is the ore stack.
	assert_eq(Crafting.craft(small, gd.recipes[&"axe_t1"]), "CRAFT_ERR_MISSING")
	small.clear()
	small.add(&"log_t1", 2)
	assert_eq(Crafting.craft(small, gd.recipes[&"plank_t1"]), "CRAFT_ERR_NO_SPACE")
	assert_eq(small.count_of(&"log_t1"), 2, "nothing consumed on failure")
