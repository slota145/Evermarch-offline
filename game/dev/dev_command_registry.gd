class_name DevCommandRegistry
extends RefCounted
## Registry and parser for developer console commands.
## A command handler receives PackedStringArray args and returns a String reply.

class Command:
	var name: String
	var usage: String
	var help: String
	var handler: Callable

var _commands: Dictionary[String, Command] = {}


func register(name: String, handler: Callable, help: String = "", usage: String = "") -> void:
	var cmd := Command.new()
	cmd.name = name.to_lower()
	cmd.handler = handler
	cmd.help = help
	cmd.usage = usage
	_commands[cmd.name] = cmd


func unregister(name: String) -> void:
	_commands.erase(name.to_lower())


func has(name: String) -> bool:
	return _commands.has(name.to_lower())


func names() -> PackedStringArray:
	var result := PackedStringArray(_commands.keys())
	result.sort()
	return result


func get_help(name: String) -> String:
	var cmd: Command = _commands.get(name.to_lower())
	if cmd == null:
		return ""
	return ("%s %s" % [cmd.name, cmd.usage]).strip_edges() + " - " + cmd.help


## Splits a command line into tokens; double quotes group words.
static func tokenize(line: String) -> PackedStringArray:
	var tokens := PackedStringArray()
	var current := ""
	var in_quotes := false
	var has_token := false
	for ch in line:
		if ch == "\"":
			in_quotes = not in_quotes
			has_token = true
		elif ch == " " and not in_quotes:
			if has_token:
				tokens.append(current)
			current = ""
			has_token = false
		else:
			current += ch
			has_token = true
	if has_token:
		tokens.append(current)
	return tokens


func execute(line: String) -> String:
	var tokens := tokenize(line.strip_edges())
	if tokens.is_empty():
		return ""
	var name := tokens[0].to_lower()
	var cmd: Command = _commands.get(name)
	if cmd == null:
		return "Unknown command: %s (type 'help')" % name
	var reply: Variant = cmd.handler.call(tokens.slice(1))
	return str(reply) if reply != null else ""
