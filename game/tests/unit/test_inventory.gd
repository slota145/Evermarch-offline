extends TestCase

var gd: GameData
var inv: Inventory


func before_each() -> void:
	gd = GameData.from_dicts(
		[{"id": "ore", "weight": 2.0, "max_stack": 10}, {"id": "axe", "weight": 3.0, "max_stack": 1}],
		[], [], {})
	inv = Inventory.new(gd, 3, 50.0)


func test_add_stacks_then_new_slots() -> void:
	assert_eq(inv.add(&"ore", 15), 0)
	assert_eq(inv.count_of(&"ore"), 15)
	assert_eq(inv.used_slots(), 2)
	assert_eq(inv.add(&"ore", 3), 0, "fills the partial stack")
	assert_eq(inv.used_slots(), 2)


func test_overflow_returns_leftover() -> void:
	assert_eq(inv.add(&"ore", 35), 5)
	assert_eq(inv.space_for(&"ore"), 0)
	assert_eq(inv.add(&"axe", 1), 1)


func test_unknown_item_rejected() -> void:
	assert_eq(inv.add(&"nope", 4), 4)


func test_remove() -> void:
	inv.add(&"ore", 12)
	assert_eq(inv.remove(&"ore", 5), 5)
	assert_eq(inv.count_of(&"ore"), 7)
	assert_eq(inv.remove(&"ore", 50), 7)
	assert_eq(inv.used_slots(), 0)


func test_weight_and_speed() -> void:
	inv.add(&"ore", 20) # 40 kg of 50
	assert_almost_eq(inv.total_weight(), 40.0)
	assert_eq(inv.speed_multiplier(), 1.0)
	inv.add(&"axe", 1) # 43
	inv.capacity = 20.0 # 215% load
	assert_almost_eq(inv.speed_multiplier(), 0.3)


func test_roundtrip() -> void:
	inv.add(&"ore", 13)
	inv.add(&"axe", 1)
	var other := Inventory.new(gd, 3, 1.0)
	other.load_dict(inv.to_dict())
	assert_eq(other.count_of(&"ore"), 13)
	assert_eq(other.count_of(&"axe"), 1)
	assert_almost_eq(other.capacity, 50.0)


func test_load_drops_unknown_items() -> void:
	inv.load_dict({"slots": [{"id": "removed_item", "count": 3}, {"id": "ore", "count": 2}]})
	assert_eq(inv.used_slots(), 1)
	assert_eq(inv.count_of(&"ore"), 2)
