extends TestCase

const VALID := '{"version": "0.2.0", "build": 42, "apk_url": "https://example.com/a.apk", "apk_sha256": "ABC", "apk_size": 1000, "notes": "- fix"}'


func test_parse_valid() -> void:
	var m := UpdateManifest.parse(VALID)
	assert_true(m != null)
	assert_eq(m.build, 42)
	assert_eq(m.apk_sha256, "abc", "hash lower-cased")
	assert_eq(m.display_version(), "v0.2.0+42")
	assert_eq(m.notes, "- fix")


func test_parse_invalid() -> void:
	assert_true(UpdateManifest.parse("not json") == null)
	assert_true(UpdateManifest.parse('{"build": 3}') == null)
	assert_true(UpdateManifest.parse('{"build": 3, "apk_url": "http://insecure"}') == null)
	assert_true(UpdateManifest.parse('{"build": 0, "apk_url": "https://x"}') == null)


func test_newer() -> void:
	var m := UpdateManifest.parse(VALID)
	assert_true(m.is_newer_than(41))
	assert_false(m.is_newer_than(42))
	assert_false(m.is_newer_than(50))
	assert_false(m.is_newer_than(0), "local builds aren't auto-updated")
