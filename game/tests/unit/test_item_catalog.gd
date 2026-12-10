extends TestCase
## Item browsing tree (dev menu item picker).

func test_groups_follow_item_types() -> void:
	var gd := GameData.load_from_dir()
	var cat := ItemCatalog.build(gd.items)
	assert_eq(cat.keys() as Array[StringName], ItemCatalog.CATEGORY_ORDER)
	assert_true(cat[&"offhand"].has(&"shield"))
	assert_true(cat[&"back"].has(&"backpack"))
	assert_true(cat[&"resource"].has(&"log"))
	assert_true(cat[&"refined"].has(&"plank"))
	assert_true(cat[&"tool"].has(&"axe"))
	assert_true(cat[&"weapon"].has(&"fire_staff"))
	assert_true(cat[&"armor"].has(&"cloth"))
	var cloth: Array[StringName] = cat[&"armor"][&"cloth"]
	assert_eq(cloth[0], &"cloth_head_t1")
	assert_eq(cloth[1], &"cloth_chest_t1")
	assert_eq(ItemCatalog.tiers_of(gd.items, cloth), [1, 2, 3, 4, 5, 6] as Array[int])
	var total := 0
	for groups: Dictionary in cat.values():
		for ids: Array[StringName] in groups.values():
			total += ids.size()
	assert_eq(total, gd.items.size())


func test_group_strips_tier_suffix() -> void:
	var d := ItemDef.from_dict({"id": "ore_t12", "category": "resource"})
	assert_eq(d.group(), &"ore")
	d = ItemDef.from_dict({"id": "plain", "category": "resource"})
	assert_eq(d.group(), &"plain")
