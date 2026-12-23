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
# Content scope (M1): core data + ALL official campaigns from the
# pinned 1.18.8 tree, English only (no translation catalogues are
# packaged, so the engine runs in English). The engine enumerates
# campaigns from data/campaigns at runtime, so copying the whole
# campaigns tree is sufficient. Editor tools stay out. Test data
# (data/test) IS packaged: unit-test mode (-u) sets the TEST define
# and core data/_main.cfg then unconditionally includes {test/}, so
# a bundle without it cannot load the game configuration at all in
# that mode - the on-device squad-RPG harness runs that way.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SRC_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
# Revival round 10: the build tree and the dist bundle live at the
# work-root (one level above this repo), which is where
# sign-and-install.sh and package-store-ipa.sh look for them. The
# old defaults pointed inside the repo, where a stale duplicate
# bundle silently shadowed the real one in round 9.
BUILD_DIR=${1:-"$SRC_ROOT/../build-ios"}
OUT=${2:-"$SRC_ROOT/../dist/Wesnoth.app"}
BIN="$BUILD_DIR/wesnoth.app/wesnoth"

[ -x "$BIN" ] || { echo "error: built executable not found at $BIN" >&2; exit 1; }

echo "Assembling $OUT"
rm -rf "$OUT"
mkdir -p "$OUT/data/campaigns"

cp "$BIN" "$OUT/wesnoth"
chmod +x "$OUT/wesnoth"
cp "$SCRIPT_DIR/Info.plist" "$OUT/Info.plist"

# Game data: whole directories the engine expects, minus the parts
# outside MVP scope (editor tools). data/test is included so the
# unit-test mode configuration load (data/_main.cfg {test/}) works.
for d in core ai gui lua multiplayer schema themes languages modifications hardwired test; do
	cp -R "$SRC_ROOT/data/$d" "$OUT/data/$d"
done
cp "$SRC_ROOT"/data/*.cfg "$SRC_ROOT"/data/*.txt "$OUT/data/"
cp -R "$SRC_ROOT/data/campaigns/." "$OUT/data/campaigns/"
python3 "$SCRIPT_DIR/prepare-touch-text.py" "$OUT"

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
