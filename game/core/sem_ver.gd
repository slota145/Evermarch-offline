class_name SemVer
extends RefCounted
## Semantic version (MAJOR.MINOR.PATCH) with comparison.
## Used by BuildInfo and, later, by the in-game updater.

var major: int = 0
var minor: int = 0
var patch: int = 0
var valid: bool = false


static func parse(text: String) -> SemVer:
	var v := SemVer.new()
	var core := text.strip_edges().trim_prefix("v").get_slice("-", 0).get_slice("+", 0)
	var parts := core.split(".")
	if parts.size() < 1 or parts.size() > 3:
		return v
	var nums: Array[int] = [0, 0, 0]
	for i in parts.size():
		if not parts[i].is_valid_int() or int(parts[i]) < 0:
			return v
		nums[i] = int(parts[i])
	v.major = nums[0]
	v.minor = nums[1]
	v.patch = nums[2]
	v.valid = true
	return v


## Returns -1 if self < other, 0 if equal, 1 if self > other.
func compare(other: SemVer) -> int:
	var a: Array[int] = [major, minor, patch]
	var b: Array[int] = [other.major, other.minor, other.patch]
	for i in 3:
		if a[i] != b[i]:
			return -1 if a[i] < b[i] else 1
	return 0


func is_newer_than(other: SemVer) -> bool:
	return compare(other) > 0


func _to_string() -> String:
	return "%d.%d.%d" % [major, minor, patch]
