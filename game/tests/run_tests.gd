extends SceneTree
## Minimal headless test runner.
## Usage (from repo root):
##   godot --headless --path game --import        # once, builds the class cache
##   godot --headless --path game -s res://tests/run_tests.gd
## Optional filter: append `-- --filter=<substring>` to run matching test files/methods.
## Exit code: 0 = all passed, 1 = failures.

const TEST_DIR := "res://tests/unit"


func _initialize() -> void:
	var filter := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--filter="):
			filter = arg.trim_prefix("--filter=")
	var files := _find_tests(TEST_DIR)
	files.sort()
	var passed := 0
	var failed := 0
	for path in files:
		var script: GDScript = load(path)
		if script == null or not script.can_instantiate() or script.get_script_method_list().is_empty():
			print("ERROR  cannot load %s" % path)
			failed += 1
			continue
		for method in script.get_script_method_list():
			var name: String = method["name"]
			if not name.begins_with("test_"):
				continue
			if not filter.is_empty() and not (filter in path or filter in name):
				continue
			var test: TestCase = script.new()
			if test.has_method("before_each"):
				test.call("before_each")
			test.call(name)
			if test.has_method("after_each"):
				test.call("after_each")
			var label := "%s::%s" % [path.get_file().get_basename(), name]
			if test._failures.is_empty():
				passed += 1
				print("  ok   %s" % label)
			else:
				failed += 1
				print("  FAIL %s" % label)
				for f in test._failures:
					print("         - %s" % f)
	print("\n%d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _find_tests(dir_path: String) -> PackedStringArray:
	var result := PackedStringArray()
	var dir := DirAccess.open(dir_path)
	if dir == null:
		return result
	for sub in dir.get_directories():
		result.append_array(_find_tests(dir_path.path_join(sub)))
	for file in dir.get_files():
		if file.begins_with("test_") and file.ends_with(".gd"):
			result.append(dir_path.path_join(file))
	return result
