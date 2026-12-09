extends TestCase
## Validates the real data files shipped with the game.

func test_real_data_is_valid() -> void:
	var gd := GameData.load_from_dir()
	var errors := gd.validate()
	assert_eq(errors.size(), 0, "\n".join(errors))
	assert_true(gd.items.size() >= 24)
	assert_true(gd.recipes_for_station(&"smelter").size() >= 3)


func test_validation_catches_bad_refs() -> void:
	var gd := GameData.from_dicts(
		[{"id": "a", "weight": 1}],
		[{"id": "r", "station": "nowhere", "inputs": [{"item": "ghost", "count": 1}], "outputs": [{"item": "a", "count": 1}]}],
		[{"id": "n", "item": "ghost2"}],
		{"stations": ["smelter"]})
	var errors := "\n".join(gd.validate())
	assert_true("ghost" in errors)
	assert_true("nowhere" in errors)
	assert_true("ghost2" in errors)
