#!/usr/bin/env bash
# Runs unit tests headless. Usage: tools/run_tests.sh [filter]
# Requires `godot` on PATH or GODOT=/path/to/godot.
set -euo pipefail
GODOT="${GODOT:-godot}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$GODOT" --headless --path "$ROOT/game" --import >/dev/null 2>&1 || true
ARGS=()
[[ -n "${1:-}" ]] && ARGS=(-- "--filter=$1")
"$GODOT" --headless --path "$ROOT/game" -s res://tests/run_tests.gd "${ARGS[@]}"
