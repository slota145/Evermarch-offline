#!/usr/bin/env bash
# Stamps build metadata before export.
# Usage: tools/ci/prepare_build.sh <build_number> <commit_sha> <channel>
# - writes game/build_info.json (read by the BuildInfo autoload)
# - sets Android version/code and version/name in game/export_presets.cfg
set -euo pipefail

BUILD="${1:?build number}"
COMMIT="${2:?commit sha}"
CHANNEL="${3:-dev}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
GAME="$ROOT/game"

VERSION="$(sed -n 's/^config\/version="\(.*\)"/\1/p' "$GAME/project.godot")"
[[ -n "$VERSION" ]] || { echo "config/version not found in project.godot" >&2; exit 1; }

cat > "$GAME/build_info.json" <<JSON
{"version": "$VERSION", "build": $BUILD, "commit": "$COMMIT", "channel": "$CHANNEL"}
JSON

sed -i \
  -e "s/^version\/code=.*/version\/code=$BUILD/" \
  -e "s/^version\/name=.*/version\/name=\"$VERSION\"/" \
  "$GAME/export_presets.cfg"

echo "Prepared Evermarch $VERSION build $BUILD ($CHANNEL, ${COMMIT:0:7})"
