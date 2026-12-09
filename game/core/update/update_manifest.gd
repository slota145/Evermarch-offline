class_name UpdateManifest
extends RefCounted
## Parsed latest.json published with each release by CI:
## {"version": "0.1.0", "build": 42, "apk_url": "...", "apk_sha256": "...",
##  "apk_size": 123, "page_url": "...", "notes": "...", "published": "..."}

var version: String = ""
var build: int = 0
var apk_url: String = ""
var apk_sha256: String = ""
var apk_size: int = 0
var page_url: String = ""
var notes: String = ""
var published: String = ""


## Returns null if the JSON is missing required fields.
static func parse(text: String) -> UpdateManifest:
	var d: Variant = JSON.parse_string(text)
	if not d is Dictionary:
		return null
	var dict: Dictionary = d
	if not dict.has("build") or not dict.has("apk_url"):
		return null
	var m := UpdateManifest.new()
	m.version = str(dict.get("version", ""))
	m.build = int(dict.get("build", 0))
	m.apk_url = str(dict.get("apk_url", ""))
	m.apk_sha256 = str(dict.get("apk_sha256", "")).to_lower()
	m.apk_size = int(dict.get("apk_size", 0))
	m.page_url = str(dict.get("page_url", ""))
	m.notes = str(dict.get("notes", ""))
	m.published = str(dict.get("published", ""))
	if m.build <= 0 or not m.apk_url.begins_with("https://"):
		return null
	return m


## Build numbers grow with every CI run, so they decide what's newer.
## Local builds (build 0) are never offered an update automatically.
func is_newer_than(current_build: int) -> bool:
	return current_build > 0 and build > current_build


func display_version() -> String:
	return "v%s+%d" % [version, build]
