extends TestCase
## M9a: new weapon types (battleaxe, dagger, spear, crossbow, frost and nature
## staffs, hammer): items, recipes, skills, specializations, two-handed flag.

const NEW_TYPES: Array[StringName] = [&"battleaxe", &"dagger", &"spear", &"crossbow", &"frost_staff", &"nature_staff", &"hammer"]
const TWO_HANDED: Array[StringName] = [&"bow", &"battleaxe", &"spear", &"crossbow", &"hammer"]

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func test_items_and_recipes_for_every_tier() -> void:
	for wt in NEW_TYPES:
		for t in range(1, GameData.MAX_TIER + 1):
			var id := StringName("%s_t%d" % [wt, t])
			var def := gd.item(id)
			assert_true(def != null, String(id))
			assert_eq(def.weapon_type, wt)
			assert_true(gd.recipes_for_station(&"armory").any(func(r: RecipeDef) -> bool: return r.outputs.has(id)), "recipe %s" % id)


func test_each_type_has_auto_and_two_choices_for_q_and_w() -> void:
	for wt in NEW_TYPES:
		var eq := Equipment.new(gd)
		eq.wear(StringName("%s_t1" % wt))
		assert_eq(Loadout.auto_skill(gd, eq), StringName("%s_auto" % String(wt).trim_suffix("_staff")))
		assert_eq(Loadout.options(gd, eq, &"q").size(), 2, "%s q" % wt)
		assert_eq(Loadout.options(gd, eq, &"w").size(), 2, "%s w" % wt)
		assert_eq(Loadout.options(gd, eq, &"e").size(), 1, "%s e" % wt)
		var csv := FileAccess.get_file_as_string("res://i18n/strings.csv")
		for sid in Loadout.options(gd, eq, &"q") + Loadout.options(gd, eq, &"w") + Loadout.options(gd, eq, &"e") + [Loadout.auto_skill(gd, eq)]:
			assert_true(csv.contains("\nSKILL_%s," % String(sid).to_upper()), "name of %s" % sid)
		assert_true(csv.contains("\nMASTERY_%s," % String(wt).to_upper()), "mastery name %s" % wt)


func test_two_handed_flag() -> void:
	for wt: String in gd.combat["weapons"]:
		assert_eq(Loadout.is_two_handed(gd, StringName(wt)), TWO_HANDED.has(StringName(wt)), wt)


func test_auto_attack_damage_per_second_is_balanced() -> void:
	# Basic attacks stay within ±40% of the sword (60 per 1.2 s).
	for wt: String in gd.combat["weapons"]:
		var sk: SkillDef = gd.skills[StringName(gd.combat["weapons"][wt]["auto"])]
		var dmg := 0.0
		for e in sk.effects:
			if e.get("type") == "damage":
				dmg += float(e["amount"])
		var dps := dmg / sk.cooldown
		assert_true(dps >= 30.0 and dps <= 70.0, "%s auto dps %.0f" % [wt, dps])


func test_every_weapon_type_is_a_specialization() -> void:
	var types := Mastery.types(gd)
	for wt in NEW_TYPES:
		assert_true(types.has(wt), String(wt))
	var m := Mastery.new(gd)
	assert_true(m.can_use(gd.item(&"hammer_t1")))
	assert_false(m.can_use(gd.item(&"hammer_t2")), "T2 needs the hammer specialization")
	m.set_level(&"hammer", 10)
	assert_true(m.can_use(gd.item(&"hammer_t2")))


func test_new_weapon_kills_a_wolf() -> void:
	for wt in NEW_TYPES:
		var w := WorldState.create_new(gd, 1, {"name": "A"})
		w.population.enabled = false
		var ch := w.active_character()
		ch.equipment.wear(StringName("%s_t2" % wt))
		w.refresh_player_unit()
		var wolf: Combatant = null
		var home: Vector3 = gd.cities[w.home_city()].center
		for m in w.monsters.monsters:
			if m["def"].id == &"wolf" and m["tier"] == 1 and (wolf == null or m["unit"].position.distance_to(home) < wolf.position.distance_to(home)):
				wolf = m["unit"]
		w.player_position = wolf.position + Vector3(1.5, 0, 0)
		var t := w.sim_time
		var end := t + 60.0
		while wolf.alive and w.player_unit.alive and t < end:
			t += 0.1
			w.player_position = wolf.position + Vector3(1.5, 0, 0)
			w.combat.cast(&"player", w.player_unit.auto_skill, t, wolf.id)
			w.update(t)
		assert_false(wolf.alive, "%s killed the wolf" % wt)
