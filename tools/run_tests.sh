#!/usr/bin/env bash
# Runs unit tests headless. Usage: tools/run_tests.sh [filter]
# Requires `godot` on PATH or GODOT=/path/to/godot.
set -euo pipefail
GODOT="${GODOT:-godot}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$GODOT" --headless --path "$ROOT/game" --import >/dev/null 2>&1 || true
ARGS=()
[[ -n "${1:-}" ]] && ARGS=(-- "--filter=$1")
LOG="$(mktemp)"
set +e
"$GODOT" --headless --path "$ROOT/game" -s res://tests/run_tests.gd "${ARGS[@]}" 2>&1 | tee "$LOG"
CODE=${PIPESTATUS[0]}
set -e
# Runtime/compile errors inside tests don't always fail an assertion: treat them as failures.
if grep -qE "SCRIPT ERROR|Parse Error|Compile Error" "$LOG"; then
  echo "Test run produced script errors (see above)." >&2
  CODE=1
fi
rm -f "$LOG"
exit $CODE
