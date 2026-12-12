extends TestCase
## Character look: which armor pieces and skin pieces show, agent outfits, animation choice.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func test_from_equipment_reads_armor_types() -> void:
	var eq := Equipment.new(gd)
	eq.wear(&"plate_head_t1")
	eq.wear(&"leather_chest_t2")
	var o := Outfit.from_equipment(eq, gd)
	assert_eq(o.get(&"head"), &"plate")
	assert_eq(o.get(&"chest"), &"leather")
	assert_false(o.has(&"hands"))
	assert_false(o.has(&"feet"))


func test_every_armor_item_has_a_type_the_model_knows() -> void:
	for def: ItemDef in gd.items.values():
		if def.category == &"armor":
			assert_true(def.armor_type in Outfit.TYPES, String(def.id))
			assert_true(def.slot in Outfit.SLOTS, String(def.id))


func test_armor_piece_shows_only_when_that_type_is_worn() -> void:
	var o := {&"chest": &"leather", &"head": &"cloth"}
	assert_true(Outfit.shows("Chest_leather", o))
	assert_false(Outfit.shows("Chest_plate", o))
	assert_false(Outfit.shows("Feet_leather", o))
	assert_true(Outfit.shows("Head_robe", o))
	assert_true(Outfit.is_armor("Head_robe"))
	assert_false(Outfit.is_armor("Body"))


func test_body_and_underclothes_always_show_hair_without_a_helmet() -> void:
	assert_true(Outfit.shows("Body", {&"chest": &"plate", &"head": &"plate"}))
	assert_true(Outfit.shows("Undercloth", {}))
	assert_true(Outfit.shows("Hair", {&"chest": &"plate"}))
	assert_false(Outfit.shows("Hair", {&"head": &"leather"}))
	assert_eq(Outfit.shows("Skin", {}), null)
	assert_eq(Outfit.shows("Shorts", {}), null)


func test_clips_follow_the_tool_and_the_weapon() -> void:
	assert_eq(Outfit.gather_clip(&"skinning_knife"), &"skin")
	assert_eq(Outfit.attack_clip(&"bow"), &"bow")
	assert_eq(Outfit.attack_clip(&"fire_staff"), &"spell")
	assert_eq(Outfit.attack_clip(&"sword"), &"attack")
	assert_eq(Outfit.attack_clip(&"crossbow"), &"crossbow")
	assert_true(Outfit.is_pole(&"spear_t3"))
	assert_true(Outfit.is_pole(&"frost_staff_t1"))
	assert_false(Outfit.is_pole(&"sword_t2"))


func test_agent_outfit_is_stable_and_valid() -> void:
	for i in 50:
		var o := Outfit.for_agent(&"gather", 1 + i % 6, "agent_%d" % i)
		assert_eq(o, Outfit.for_agent(&"gather", 1 + i % 6, "agent_%d" % i))
		assert_true(o.has(&"chest"))
		for slot: StringName in o:
			assert_true(slot in Outfit.SLOTS)
			assert_true(o[slot] in Outfit.TYPES)
	assert_eq(Outfit.for_agent(&"craft", 1, "x").get(&"chest"), &"cloth")
	assert_eq(Outfit.for_agent(&"gather", 1, "x", true).get(&"head"), &"plate")


func test_clips() -> void:
	assert_eq(Outfit.gather_clip(&"axe"), &"woodcut")
	assert_eq(Outfit.gather_clip(&"pickaxe"), &"mine")
	assert_eq(Outfit.gather_clip(&"sickle"), &"gather")
	assert_eq(Outfit.tool_node(&"axe"), &"axe_t1")
	assert_eq(Outfit.tool_node(&"pickaxe", 4), &"pickaxe_t4")
	assert_eq(Outfit.tool_node(&"axe", 9), &"axe_t6")
	assert_eq(Outfit.tool_node(&"sickle", 2), &"sickle_t2")
	assert_eq(Outfit.tool_node(&""), &"")
	assert_eq(Outfit.weapon_node(&"sword", 3), &"sword_t3")
	assert_eq(Outfit.weapon_node(&"dagger", 0), &"dagger_t1")
	assert_eq(Outfit.weapon_node(&"holy_staff", 2), &"holy_staff_t2")
	assert_eq(Outfit.weapon_node(&"fists", 2), &"")
	assert_eq(Outfit.carry_slot(&"sword_t5"), &"belt_left")
	assert_eq(Outfit.carry_slot(&"dagger_t1"), &"belt_right")
	assert_eq(Outfit.carry_slot(&"axe_t1"), &"")
	assert_eq(Outfit.attack_clip(&"frost_staff"), &"spell")
	assert_eq(Outfit.attack_clip(&"sword"), &"attack")
	assert_eq(Outfit.attack_clip(&"crossbow"), &"crossbow")
	assert_true(Outfit.is_pole(&"spear_t3"))
	assert_true(Outfit.is_pole(&"frost_staff_t1"))
	assert_false(Outfit.is_pole(&"sword_t2"))
	assert_eq(Outfit.move_clip(0.0), &"idle")
	assert_eq(Outfit.move_clip(1.5), &"walk")
	assert_eq(Outfit.move_clip(5.5), &"run")


func test_offhand_places() -> void:
	assert_eq(Outfit.offhand_node(&"shield", 2), &"shield_t2")
	assert_eq(Outfit.offhand_node(&"book", 9), &"book_t6")
	assert_eq(Outfit.offhand_node(&"heal", 1), &"", "potion-like gear has no model")
	assert_eq(Outfit.offhand_place(&"shield_t1", true), &"left_forearm")
	assert_eq(Outfit.offhand_place(&"shield_t1", false), &"back")
	assert_eq(Outfit.offhand_place(&"torch_t3", false), &"left_hand", "torch stays lit in hand")
	assert_eq(Outfit.offhand_place(&"torch_t3", false, true), &"", "put away for work")
	assert_eq(Outfit.offhand_place(&"book_t4", false), &"belt_back")
	assert_eq(Outfit.offhand_place(&"", true), &"")


func test_two_handed_carried_on_back() -> void:
	assert_eq(Outfit.weapon_node(&"battleaxe", 2), &"battleaxe_t2")
	assert_eq(Outfit.carry_slot(&"battleaxe_t2"), &"back_weapon")
	assert_eq(Outfit.carry_slot(&"hammer_t6"), &"back_weapon")
	assert_eq(Outfit.carry_slot(&"spear_t1"), &"back_spear")
	assert_eq(Outfit.weapon_node(&"bow", 3), &"bow_t3")
	assert_eq(Outfit.carry_slot(&"crossbow_t1"), &"back_crossbow")
	assert_eq(Outfit.drawn_place(&"bow_t3"), &"left_hand_bow")
	assert_eq(Outfit.drawn_place(&"sword_t3"), &"")
	assert_eq(Outfit.weapon_node(&"fire_staff", 3), &"fire_staff_t3")
	assert_eq(Outfit.carry_slot(&"nature_staff_t6"), &"back_spear")
