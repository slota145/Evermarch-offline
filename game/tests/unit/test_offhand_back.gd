extends TestCase
## M9b: off-hand (shield, tome, torch), gloves, back (cape or backpack).

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _char() -> PlayerCharacter:
	return PlayerCharacter.new(gd)


func _equip(ch: PlayerCharacter, id: StringName) -> String:
	ch.inventory.add(id, 1)
	return ch.equipment.equip(id, ch.inventory)


func test_items_exist_for_every_tier() -> void:
	for t in range(1, GameData.MAX_TIER + 1):
		for kind in ["shield", "book", "torch", "cape", "backpack", "plate_hands", "leather_hands", "cloth_hands"]:
			var id := StringName("%s_t%d" % [kind, t])
			assert_true(gd.item(id) != null, String(id))
			assert_true(gd.recipes.values().any(func(r: RecipeDef) -> bool: return r.outputs.has(id)), "recipe %s" % id)
	assert_eq(gd.item(&"shield_t1").equip_slot(), &"offhand")
	assert_eq(gd.item(&"cape_t1").equip_slot(), &"back")
	assert_eq(gd.item(&"plate_hands_t1").equip_slot(), &"hands")


func test_gloves_and_shield_add_stats() -> void:
	var ch := _char()
	var before := Loadout.stats(gd, ch.equipment)
	assert_eq(_equip(ch, &"plate_hands_t1"), "")
	assert_eq(_equip(ch, &"sword_t1"), "")
	assert_eq(_equip(ch, &"shield_t1"), "")
	var after := Loadout.stats(gd, ch.equipment)
	assert_true(after["armor"] > before["armor"] + 25.0, "gloves + shield armor")
	assert_true(after["max_hp"] > before["max_hp"] + 100.0)


func test_two_handed_weapon_blocks_the_off_hand() -> void:
	var ch := _char()
	_equip(ch, &"sword_t1")
	assert_eq(_equip(ch, &"shield_t1"), "")
	assert_eq(_equip(ch, &"hammer_t1"), "", "two-handed weapon goes on")
	assert_eq(ch.equipment.item_in(&"offhand"), &"", "shield moved to the bag")
	assert_eq(ch.inventory.count_of(&"shield_t1"), 1)
	assert_eq(ch.equipment.equip(&"shield_t1", ch.inventory), "EQUIP_TWO_HANDED")
	# Worn directly (dev / agents) the shield gives nothing next to a two-handed weapon.
	ch.equipment.wear(&"sword_t1")
	ch.equipment.wear(&"shield_t1")
	ch.equipment.wear(&"bow_t1")
	assert_eq(ch.equipment.usable(&"offhand"), &"")


func test_backpack_adds_carry_and_bag_slots() -> void:
	var ch := _char()
	var base := ch.inventory.slots.size()
	var cap := ch.inventory.total_capacity()
	assert_eq(_equip(ch, &"backpack_t2"), "")
	var bp := gd.item(&"backpack_t2")
	assert_eq(ch.inventory.slots.size(), base + bp.bag_slots)
	assert_almost_eq(ch.inventory.total_capacity(), cap + bp.carry, 0.01)
	# Fill the extra slots: the backpack can't come off.
	for i in ch.inventory.slots.size():
		if ch.inventory.slots[i].is_empty():
			ch.inventory.slots[i] = {"id": &"log_t1", "count": 1}
	assert_eq(ch.equipment.unequip(&"back", ch.inventory), "EQUIP_BAG_FULL")
	# Empty most of the bag: it comes off, items squeeze into the base slots.
	for i in ch.inventory.slots.size():
		if i % 3 != 0:
			ch.inventory.slots[i] = {}
	var logs := ch.inventory.count_of(&"log_t1")
	assert_eq(ch.equipment.unequip(&"back", ch.inventory), "")
	assert_eq(ch.inventory.slots.size(), base)
	assert_eq(ch.inventory.count_of(&"log_t1"), logs, "no items lost")
	assert_eq(ch.inventory.count_of(&"backpack_t2"), 1)


func test_cape_or_backpack_share_the_back_slot() -> void:
	var ch := _char()
	_equip(ch, &"backpack_t1")
	assert_eq(_equip(ch, &"cape_t1"), "")
	assert_eq(ch.equipment.item_in(&"back"), &"cape_t1")
	assert_eq(ch.inventory.count_of(&"backpack_t1"), 1)
	assert_eq(ch.inventory.slots.size(), ch.inventory.base_slots)


func test_backpack_items_survive_save_and_load() -> void:
	var ch := _char()
	ch.id = &"c1"
	_equip(ch, &"backpack_t3")
	var last := ch.inventory.slots.size() - 1
	ch.inventory.slots[last] = {"id": &"ore_t1", "count": 7}
	var saved: Dictionary = JSON.parse_string(JSON.stringify(ch.to_dict()))
	var loaded := _char()
	loaded.load_dict(saved)
	assert_eq(loaded.equipment.item_in(&"back"), &"backpack_t3")
	assert_eq(loaded.inventory.count_of(&"ore_t1"), 7)
	assert_eq(loaded.inventory.slots.size(), ch.inventory.slots.size())
