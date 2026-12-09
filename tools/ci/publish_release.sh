#!/usr/bin/env bash
# Publishes a GitHub Release "b<BUILD>" with the APK, PC zips and latest.json
# (read by the in-game updater via releases/latest/download/latest.json).
# Env: GH_TOKEN, BUILD, REPO. Run from the repo root after the exports.
set -euo pipefail

KEEP_RELEASES=10
TAG="b${BUILD}"
VERSION="$(sed -n 's/^config\/version="\(.*\)"/\1/p' game/project.godot)"
APK="build/android/evermarch.apk"
OUT="build/release"
mkdir -p "$OUT"
cp "$APK" "$OUT/evermarch.apk"
(cd build/windows && zip -qr "../../$OUT/evermarch-windows.zip" .)
(cd build/linux && zip -qr "../../$OUT/evermarch-linux.zip" .)

# Release notes: commit subjects since the previous release tag.
PREV="$(git describe --tags --abbrev=0 --match 'b*' 2>/dev/null || true)"
if [ -n "$PREV" ]; then
  NOTES="$(git log --no-merges --pretty='- %s' "$PREV"..HEAD)"
else
  NOTES="$(git log --no-merges --pretty='- %s' -10)"
fi
[ -n "$NOTES" ] || NOTES="- (bez zmian)"

SHA="$(sha256sum "$OUT/evermarch.apk" | cut -d' ' -f1)"
SIZE="$(stat -c %s "$OUT/evermarch.apk")"
printf '%s\n' "$NOTES" > "$OUT/.notes.txt"
python3 - "$OUT/latest.json" "$OUT/.notes.txt" "$VERSION" "$BUILD" "$REPO" "$TAG" "$SHA" "$SIZE" <<'PY'
import json, sys, datetime
out, notes_file, version, build, repo, tag, sha, size = sys.argv[1:]
json.dump({
    "version": version,
    "build": int(build),
    "apk_url": f"https://github.com/{repo}/releases/download/{tag}/evermarch.apk",
    "apk_sha256": sha,
    "apk_size": int(size),
    "page_url": f"https://github.com/{repo}/releases/tag/{tag}",
    "notes": open(notes_file, encoding="utf-8").read().strip(),
    "published": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
PY
rm "$OUT/.notes.txt"

gh release create "$TAG" "$OUT"/* \
  --repo "$REPO" \
  --target "$(git rev-parse HEAD)" \
  --title "Evermarch v${VERSION}+${BUILD}" \
  --notes "$NOTES" \
  --latest

# Keep only the newest releases (and their tags).
gh release list --repo "$REPO" --limit 100 --json tagName,createdAt \
  --jq 'sort_by(.createdAt) | reverse | .[].tagName' \
  | tail -n +$((KEEP_RELEASES + 1)) \
  | while read -r old; do gh release delete "$old" --repo "$REPO" --yes --cleanup-tag; done

echo "Published $TAG ($SIZE bytes, sha256 $SHA)"
