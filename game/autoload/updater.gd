extends Node
## In-game updater. Checks latest.json from GitHub Releases, downloads the APK,
## verifies SHA-256 and opens the Android package installer (via OS.shell_open,
## which Godot routes through its FileProvider). On PC it opens the release page.

signal state_changed(state: State)
signal progress_changed(downloaded: int, total: int)

enum State { IDLE, CHECKING, UP_TO_DATE, AVAILABLE, DOWNLOADING, READY, ERROR }

const MANIFEST_URL := "https://github.com/slota145/Evermarch-offline/releases/latest/download/latest.json"
const DOWNLOAD_DIR := "user://updates"

var state: State = State.IDLE
var latest: UpdateManifest
var error_text: String = ""
## Testing aid: pretend to be Android so download() fetches the APK on PC.
var simulate_android: bool = false

var _http: HTTPRequest
var _download_path: String = ""


func _ready() -> void:
	_http = HTTPRequest.new()
	_http.use_threads = true
	_http.timeout = 30.0
	add_child(_http)
	_http.request_completed.connect(_on_request_completed)
	_cleanup_old_downloads()


func can_install_in_app() -> bool:
	return OS.get_name() == "Android" or simulate_android


func check() -> void:
	if state == State.CHECKING or state == State.DOWNLOADING:
		return
	_set_state(State.CHECKING)
	_http.download_file = ""
	# Cache-buster: GitHub's CDN may briefly serve a stale latest.json.
	var err := _http.request("%s?t=%d" % [MANIFEST_URL, Time.get_unix_time_from_system()])
	if err != OK:
		_fail(tr("UPDATE_ERR_NETWORK") + " (%s)" % error_string(err))


func download() -> void:
	if latest == null or state == State.DOWNLOADING:
		return
	if not can_install_in_app():
		OS.shell_open(latest.page_url if not latest.page_url.is_empty() else latest.apk_url)
		return
	DirAccess.make_dir_recursive_absolute(DOWNLOAD_DIR)
	_download_path = DOWNLOAD_DIR.path_join("evermarch-b%d.apk" % latest.build)
	if FileAccess.file_exists(_download_path) and _hash_ok(_download_path):
		_set_state(State.READY)
		return
	_set_state(State.DOWNLOADING)
	_http.download_file = _download_path
	var err := _http.request(latest.apk_url)
	if err != OK:
		_fail(tr("UPDATE_ERR_NETWORK") + " (%s)" % error_string(err))


func install() -> void:
	if state != State.READY:
		return
	var path := ProjectSettings.globalize_path(_download_path)
	Log.info("Opening installer: %s" % path)
	var err := OS.shell_open(path)
	if err != OK:
		_fail(tr("UPDATE_ERR_INSTALL") + " (%s)" % error_string(err))


func _process(_delta: float) -> void:
	if state == State.DOWNLOADING:
		var total := _http.get_body_size()
		if total <= 0 and latest:
			total = latest.apk_size
		progress_changed.emit(_http.get_downloaded_bytes(), total)


func _on_request_completed(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		if state == State.CHECKING and code == 404:
			_fail(tr("UPDATE_ERR_NO_RELEASE"))
		else:
			_fail(tr("UPDATE_ERR_NETWORK") + " (result %d, HTTP %d)" % [result, code])
		return
	match state:
		State.CHECKING:
			latest = UpdateManifest.parse(body.get_string_from_utf8())
			if latest == null:
				_fail(tr("UPDATE_ERR_BAD_MANIFEST"))
			elif latest.is_newer_than(BuildInfo.build_number):
				Log.info("Update available: %s" % latest.display_version())
				_set_state(State.AVAILABLE)
			else:
				_set_state(State.UP_TO_DATE)
		State.DOWNLOADING:
			_http.download_file = ""
			if _hash_ok(_download_path):
				_set_state(State.READY)
			else:
				DirAccess.remove_absolute(_download_path)
				_fail(tr("UPDATE_ERR_CHECKSUM"))


func _hash_ok(path: String) -> bool:
	if latest == null or latest.apk_sha256.is_empty():
		return true
	return FileAccess.get_sha256(path) == latest.apk_sha256


func _fail(text_value: String) -> void:
	error_text = text_value
	Log.warn("Updater: %s" % text_value)
	_set_state(State.ERROR)


func _set_state(s: State) -> void:
	state = s
	state_changed.emit(s)


## Removes downloaded APKs that are not newer than the running build.
func _cleanup_old_downloads() -> void:
	var dir := DirAccess.open(DOWNLOAD_DIR)
	if dir == null:
		return
	for f in dir.get_files():
		var b := f.trim_prefix("evermarch-b").trim_suffix(".apk")
		if not b.is_valid_int() or b.to_int() <= BuildInfo.build_number:
			dir.remove(f)
