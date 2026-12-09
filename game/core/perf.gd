class_name Perf
extends RefCounted
## Tiny per-frame section timer for the developer hitch monitor: code adds the
## microseconds of named sections, the monitor takes the totals once a frame and
## shows the biggest ones when a frame is long. Costs nothing while disabled.

static var enabled: bool = false
static var _acc: Dictionary[String, int] = {}


## Start time for a section (0 while disabled).
static func now() -> int:
	return Time.get_ticks_usec() if enabled else 0


## Adds the time since `since` (from `now()`) to section `key`.
static func add(key: String, since: int) -> void:
	if enabled and since > 0:
		_acc[key] = _acc.get(key, 0) + Time.get_ticks_usec() - since


## Section totals since the last call (µs), then starts again.
static func take() -> Dictionary[String, int]:
	var d := _acc
	_acc = {}
	return d
