class_name TestCase
extends RefCounted
## Base class for unit tests. Every method named `test_*` is a test.
## Optional hooks: before_each(), after_each().
## Run all tests: see tests/run_tests.gd.

var _failures: PackedStringArray = []


func assert_true(value: bool, msg: String = "") -> void:
	if not value:
		_fail("expected true" + _suffix(msg))


func assert_false(value: bool, msg: String = "") -> void:
	if value:
		_fail("expected false" + _suffix(msg))


func assert_eq(actual: Variant, expected: Variant, msg: String = "") -> void:
	if typeof(actual) != typeof(expected) or actual != expected:
		_fail("expected %s, got %s%s" % [var_to_str(expected), var_to_str(actual), _suffix(msg)])


func assert_ne(actual: Variant, unexpected: Variant, msg: String = "") -> void:
	if typeof(actual) == typeof(unexpected) and actual == unexpected:
		_fail("did not expect %s%s" % [var_to_str(actual), _suffix(msg)])


func assert_almost_eq(actual: float, expected: float, epsilon: float = 1e-5, msg: String = "") -> void:
	if absf(actual - expected) > epsilon:
		_fail("expected %f (±%f), got %f%s" % [expected, epsilon, actual, _suffix(msg)])


func fail(msg: String) -> void:
	_fail(msg)


func _fail(msg: String) -> void:
	_failures.append(msg)


func _suffix(msg: String) -> String:
	return "" if msg.is_empty() else " (%s)" % msg
