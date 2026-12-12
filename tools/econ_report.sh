#!/usr/bin/env bash
# Economy report: simulates the world headless (default 30 days) and prints per-city
# prices, agents' silver and the effect of a player's big buy-out / dump vs a control run.
# Usage: GODOT=<path> tools/econ_report.sh [days=30] [after=7] [units=600] [cache=<file>]
set -euo pipefail
GODOT="${GODOT:-godot}"
cd "$(dirname "$0")/../game"
exec "$GODOT" --headless --path . -s res://tests/econ_report.gd -- "$@"
