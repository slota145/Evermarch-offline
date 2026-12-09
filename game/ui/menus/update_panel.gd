class_name UpdatePanel
extends WindowPanel
## "Updates" window: current/latest version, release notes, download + install.

var _current: Label
var _status: Label
var _notes: RichTextLabel
var _progress: ProgressBar
var _check_btn: Button
var _action_btn: Button


func _ready() -> void:
	set_title(tr("UPDATE_TITLE"))
	_current = Label.new()
	body.add_child(_current)
	_status = Label.new()
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.add_theme_color_override("font_color", Color("ffe9a8"))
	body.add_child(_status)
	_progress = ProgressBar.new()
	_progress.custom_minimum_size.y = 24
	_progress.visible = false
	body.add_child(_progress)
	_notes = RichTextLabel.new()
	TouchScroll.attach(_notes)
	_notes.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_notes.add_theme_font_size_override("normal_font_size", 18)
	body.add_child(_notes)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	body.add_child(row)
	_check_btn = Button.new()
	_check_btn.text = "UPDATE_CHECK"
	_check_btn.custom_minimum_size.y = 60
	_check_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_check_btn.pressed.connect(Updater.check)
	row.add_child(_check_btn)
	_action_btn = Button.new()
	_action_btn.custom_minimum_size.y = 60
	_action_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_action_btn.pressed.connect(_on_action)
	row.add_child(_action_btn)
	Updater.state_changed.connect(_refresh)
	Updater.progress_changed.connect(_on_progress)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)
	_refresh(Updater.state)


func open() -> void:
	super.open()
	if Updater.state == Updater.State.IDLE or Updater.state == Updater.State.ERROR:
		Updater.check()
	_refresh(Updater.state)


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(620, 900) if is_portrait else Vector2(760, 560))


func _on_action() -> void:
	match Updater.state:
		Updater.State.AVAILABLE:
			Updater.download()
		Updater.State.READY:
			Updater.install()


func _on_progress(downloaded: int, total: int) -> void:
	_progress.max_value = maxi(total, 1)
	_progress.value = downloaded
	_status.text = tr("UPDATE_DOWNLOADING") % [downloaded / 1048576.0, total / 1048576.0]


func _refresh(s: Updater.State) -> void:
	_current.text = tr("UPDATE_CURRENT") % BuildInfo.full_version()
	_progress.visible = s == Updater.State.DOWNLOADING
	_check_btn.disabled = s == Updater.State.CHECKING or s == Updater.State.DOWNLOADING
	_action_btn.visible = s == Updater.State.AVAILABLE or s == Updater.State.READY
	var latest := Updater.latest
	match s:
		Updater.State.CHECKING:
			_status.text = tr("UPDATE_CHECKING")
		Updater.State.UP_TO_DATE:
			_status.text = tr("UPDATE_UP_TO_DATE")
		Updater.State.AVAILABLE:
			_status.text = tr("UPDATE_AVAILABLE") % latest.display_version()
			_action_btn.text = "UPDATE_DOWNLOAD" if Updater.can_install_in_app() else "UPDATE_OPEN_PAGE"
		Updater.State.READY:
			_status.text = tr("UPDATE_READY")
			_action_btn.text = "UPDATE_INSTALL"
		Updater.State.ERROR:
			_status.text = Updater.error_text
		_:
			_status.text = ""
	if latest:
		_notes.text = "[b]%s[/b]  %s\n\n%s" % [latest.display_version(), latest.published, latest.notes]
	else:
		_notes.text = ""
