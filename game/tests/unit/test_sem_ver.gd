extends TestCase


func test_parse_full() -> void:
	var v := SemVer.parse("1.2.3")
	assert_true(v.valid)
	assert_eq(str(v), "1.2.3")


func test_parse_with_prefix_and_suffix() -> void:
	assert_eq(str(SemVer.parse("v0.4.1-beta+77")), "0.4.1")


func test_parse_short() -> void:
	assert_eq(str(SemVer.parse("2")), "2.0.0")
	assert_eq(str(SemVer.parse("2.5")), "2.5.0")


func test_parse_invalid() -> void:
	assert_false(SemVer.parse("abc").valid)
	assert_false(SemVer.parse("1.2.3.4").valid)
	assert_false(SemVer.parse("").valid)


func test_compare() -> void:
	assert_true(SemVer.parse("0.2.0").is_newer_than(SemVer.parse("0.1.9")))
	assert_true(SemVer.parse("1.0.0").is_newer_than(SemVer.parse("0.99.99")))
	assert_eq(SemVer.parse("1.2.3").compare(SemVer.parse("1.2.3")), 0)
	assert_eq(SemVer.parse("1.2.3").compare(SemVer.parse("1.2.4")), -1)
