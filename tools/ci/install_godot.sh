#!/usr/bin/env bash
# Downloads the Godot editor binary (and optionally export templates).
# Usage: tools/ci/install_godot.sh <version> <install_dir> [--templates]
# Puts the binary at <install_dir>/godot. Templates go where Godot looks for them.
set -euo pipefail

VERSION="${1:?godot version, e.g. 4.7.2}"
DIR="${2:?install dir}"
BASE="https://downloads.godotengine.org/?version=${VERSION}&flavor=stable"
mkdir -p "$DIR"

if [[ ! -x "$DIR/godot" ]]; then
  curl -fsSL -o "$DIR/godot.zip" "${BASE}&slug=linux.x86_64.zip&platform=linux.64"
  unzip -oq "$DIR/godot.zip" -d "$DIR"
  mv "$DIR/Godot_v${VERSION}-stable_linux.x86_64" "$DIR/godot"
  rm "$DIR/godot.zip"
fi
"$DIR/godot" --headless --version

if [[ "${3:-}" == "--templates" ]]; then
  TPL="$HOME/.local/share/godot/export_templates/${VERSION}.stable"
  if [[ ! -f "$TPL/version.txt" ]]; then
    curl -fsSL -o "$DIR/templates.tpz" "${BASE}&slug=export_templates.tpz&platform=templates"
    mkdir -p "$TPL"
    unzip -oq "$DIR/templates.tpz" -d "$DIR/tpl"
    mv "$DIR"/tpl/templates/* "$TPL/"
    rm -rf "$DIR/tpl" "$DIR/templates.tpz"
  fi
  echo "Templates: $(cat "$TPL/version.txt")"
fi
