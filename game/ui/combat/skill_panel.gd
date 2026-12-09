class_name SkillPanel
extends WindowPanel
## Choose skills for the buttons: Q and W have options per weapon type; E and the
## armor skills (head, chest, feet) are fixed by the worn item.

signal choices_changed

const SLOT_KEYS := ["SLOT_Q", "SLOT_W", "SLOT_E", "SLOT_HEAD", "SLOT_CHEST", "SLOT_FEET"]

var world: WorldState
var _list: VBoxContainer


func _ready() -> void:
	set_title(tr("SKILLS_TITLE"))
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 10)
	scroll.add_child(_list)
	ScreenLayout.layout_changed.connect(func(p: bool) -> void: set_body_size(Vector2(620, 1000) if p else Vector2(860, 600)))
	set_body_size(Vector2(620, 1000) if ScreenLayout.is_portrait else Vector2(860, 600))


func open_for(w: WorldState) -> void:
	world = w
	open()
	_build()


func _build() -> void:
	for c in _list.get_children():
		c.queue_free()
	var ch := world.active_character()
	var eq := ch.equipment
	var wt := String(Loadout.weapon_type(world.data, eq))
	var current := world.player_skills()
	_add_mastery(ch.mastery)
	for i in Loadout.BUTTON_SLOTS.size():
		var slot := Loadout.BUTTON_SLOTS[i]
		var head := Label.new()
		head.text = "%d · %s" % [i + 1, tr(SLOT_KEYS[i])]
		head.add_theme_font_size_override("font_size", 20)
		head.add_theme_color_override("font_color", Color("d9b25f"))
		_list.add_child(head)
		var opts := Loadout.options(world.data, eq, slot)
		if opts.is_empty():
			var l := Label.new()
			l.text = "SKILLS_NONE"
			_list.add_child(l)
			continue
		for sid in opts:
			var sk: SkillDef = world.data.skills[sid]
			var b := Button.new()
			b.toggle_mode = true
			b.button_pressed = current[i] == sid
			b.alignment = HORIZONTAL_ALIGNMENT_LEFT
			b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			b.custom_minimum_size.y = 64
			b.text = "%s%s\n%s" % ["● " if current[i] == sid else "", tr(sk.name_key()), SkillText.describe(sk, Loadout.skill_power(world.data, eq, sk))]
			b.add_theme_font_size_override("font_size", 15)
			b.pressed.connect(func() -> void:
				ch.skill_choices["%s.%s" % [wt, slot]] = String(sid)
				choices_changed.emit()
				_build())
			_list.add_child(b)


const MASTERY_TYPES: Array[StringName] = [&"sword", &"bow", &"fire_staff", &"holy_staff", &"plate", &"leather", &"cloth"]


## Specialization levels (weapon and armor types) with progress bars.
func _add_mastery(m: Mastery) -> void:
	var head := Label.new()
	head.text = "MASTERY_TITLE"
	head.add_theme_font_size_override("font_size", 20)
	head.add_theme_color_override("font_color", Color("d9b25f"))
	_list.add_child(head)
	var hint := Label.new()
	var levels := PackedStringArray()
	for tier in range(2, GameData.MAX_TIER + 1):
		levels.append(str(Mastery.required_level(world.data, tier)))
	hint.text = tr("MASTERY_HINT") % " / ".join(levels)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint.add_theme_font_size_override("font_size", 14)
	_list.add_child(hint)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 12)
	_list.add_child(grid)
	for type in MASTERY_TYPES:
		var l := Label.new()
		l.text = "%s · %d" % [tr("MASTERY_" + String(type).to_upper()), m.level(type)]
		l.custom_minimum_size.x = 220
		grid.add_child(l)
		var bar := ProgressBar.new()
		bar.show_percentage = false
		bar.custom_minimum_size = Vector2(0, 14)
		bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		bar.max_value = 1.0
		bar.step = 0.001
		bar.value = m.progress(type)
		grid.add_child(bar)
