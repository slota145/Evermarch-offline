extends TestCase

var reg: DevCommandRegistry


func before_each() -> void:
	reg = DevCommandRegistry.new()
	reg.register("echo", func(args: PackedStringArray) -> String: return " ".join(args), "Echo args", "<text>")


func test_tokenize() -> void:
	assert_eq(DevCommandRegistry.tokenize("give  iron_ore 10"), PackedStringArray(["give", "iron_ore", "10"]))
	assert_eq(DevCommandRegistry.tokenize("say \"hello world\" x"), PackedStringArray(["say", "hello world", "x"]))
	assert_eq(DevCommandRegistry.tokenize("   "), PackedStringArray())


func test_execute() -> void:
	assert_eq(reg.execute("echo a b"), "a b")
	assert_eq(reg.execute("ECHO x"), "x", "commands are case-insensitive")


func test_unknown_command() -> void:
	assert_true(reg.execute("nope").begins_with("Unknown command"))


func test_help() -> void:
	assert_true(reg.has("echo"))
	assert_eq(reg.get_help("echo"), "echo <text> - Echo args")
	assert_eq(reg.names(), PackedStringArray(["echo"]))
