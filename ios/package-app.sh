#!/bin/sh
# Revival for Wesnoth — assemble the iOS .app bundle from a completed
# CMake build tree.
#
# Usage: src/ios/package-app.sh [build-dir] [output-app]
#
# The bundle is UNSIGNED; signing and device installation are done by
# src/ios/sign-and-install.sh in a GUI session (SSH sessions cannot
# reach the signing keychain on this machine).
#
# Content scope for the MVP: core data + the tutorial and the opening
# campaign (Heir to the Throne), English only. Other campaigns are
# excluded by not copying them; the engine enumerates campaigns from
# data/campaigns at runtime, so nothing else needs adjusting.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SRC_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
BUILD_DIR=${1:-"$SRC_ROOT/build-ios"}
OUT=${2:-"$SRC_ROOT/dist/Wesnoth.app"}
BIN="$BUILD_DIR/wesnoth.app/wesnoth"

[ -x "$BIN" ] || { echo "error: built executable not found at $BIN" >&2; exit 1; }

echo "Assembling $OUT"
rm -rf "$OUT"
mkdir -p "$OUT/data/campaigns"

cp "$BIN" "$OUT/wesnoth"
chmod +x "$OUT/wesnoth"
cp "$SCRIPT_DIR/Info.plist" "$OUT/Info.plist"

# Game data: whole directories the engine expects, minus the parts
# outside MVP scope (test data, editor tools, other campaigns).
for d in core ai gui lua multiplayer schema themes languages modifications hardwired; do
	cp -R "$SRC_ROOT/data/$d" "$OUT/data/$d"
done
cp "$SRC_ROOT"/data/*.cfg "$SRC_ROOT"/data/*.txt "$OUT/data/"
cp -R "$SRC_ROOT/data/campaigns/tutorial" "$OUT/data/campaigns/tutorial"
cp -R "$SRC_ROOT/data/campaigns/Heir_To_The_Throne" "$OUT/data/campaigns/Heir_To_The_Throne"

# Fonts live outside data/ in the source tree; the engine resolves
# them relative to the game data root, which is the bundle root here.
cp -R "$SRC_ROOT/fonts" "$OUT/fonts"

# Images and sounds also live outside data/ in the source tree; the
# engine resolves them relative to the game data root (the bundle root
# here). Without images/ the title screen cannot load its logo or
# cursors, and the missing-image fallback (misc/blank.png) recurses
# until the stack overflows.
cp -R "$SRC_ROOT/images" "$OUT/images"
cp -R "$SRC_ROOT/sounds" "$OUT/sounds"

# App icons, generated from the upstream 512x512 icon.
ICON_SRC="$SRC_ROOT/packaging/icons/hicolor/512x512/apps/wesnoth-icon.png"
sips -z 120 120 "$ICON_SRC" --out "$OUT/AppIcon60x60@2x.png" >/dev/null
sips -z 152 152 "$ICON_SRC" --out "$OUT/AppIcon76x76@2x.png" >/dev/null
sips -z 167 167 "$ICON_SRC" --out "$OUT/AppIcon83.5x83.5@2x.png" >/dev/null
sips -z 1024 1024 "$ICON_SRC" --out "$OUT/AppIcon1024.png" >/dev/null

echo "Bundle size: $(du -sh "$OUT" | cut -f1)"
echo "Done: $OUT (unsigned)"
