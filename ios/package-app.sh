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
umask 022

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SRC_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
# Revival round 10: the build tree and the dist bundle live at the
# work-root (one level above this repo), which is where
# sign-and-install.sh and package-store-ipa.sh look for them. The
# old defaults pointed inside the repo, where a stale duplicate
# bundle silently shadowed the real one in round 9.
BUILD_DIR=${1:-"$SRC_ROOT/../build-ios"}
OUT=${2:-"$(dirname -- "$SRC_ROOT")/dist/Wesnoth.app"}
BIN="$BUILD_DIR/wesnoth.app/wesnoth"

# Admit only a fresh bundle outside source/build trees, before creating anything.
# Python is already required by prepare-touch-text.py. Do not use realpath/readlink
# flags that differ between the macOS and GNU command-line tools.
OUT=$(python3 - "$SRC_ROOT" "$BUILD_DIR" "$OUT" <<'PY'
import os
from pathlib import Path
import shutil
import sys

def fail(message):
    sys.exit("error: " + message)

try:
    src, build = (Path(p).resolve(strict=True) for p in sys.argv[1:3])
except OSError as error:
    fail("missing/unreadable source or build directory: " + str(error))
raw = sys.argv[3]
out = Path(os.path.abspath(raw))
if any(c in raw for c in "\n\r") or ".." in Path(raw).parts:
    fail("output must be an unambiguous fresh .app path")
if out.suffix != ".app" or out.parent == Path(out.anchor):
    fail("output must be a fresh .app in an owned output directory")
for part in (out, *out.parents):
    if part.is_symlink() or (hasattr(part, "is_junction") and part.is_junction()):
        fail("output aliases/symlinks are not allowed: " + str(part))
if os.path.lexists(out):
    fail("output already exists; leave it untouched and choose a fresh path: " + str(out))
for root in (src, build):
    if out == root or out in root.parents or root in out.parents:
        fail("output overlaps the source or build tree: " + str(out))
for part in out.parents:
    if part.exists() and not part.is_dir():
        fail("output parent is not a directory: " + str(part))
if not os.access(build / "wesnoth.app/wesnoth", os.X_OK):
    fail("built executable not found at " + str(build / "wesnoth.app/wesnoth"))
dirs = [src / "data" / d for d in
        "core ai gui lua multiplayer schema themes languages modifications hardwired test campaigns".split()]
dirs += [src / d for d in ("fonts", "images", "sounds")]
files = [src / "ios/Info.plist", src / "ios/prepare-touch-text.py",
         src / "ios/package-notices.py",
         src / "packaging/icons/hicolor/512x512/apps/wesnoth-icon.png"]
deps = src.parent / "vcpkg-installed-ios" / "arm64-ios-revival"
if not (deps / "share").is_dir():
    fail("missing iOS vcpkg triplet: " + str(deps))
if not list((deps / "share").glob("*/copyright")):
    fail("no vcpkg copyright files under " + str(deps / "share"))
files += [src / "data" / rel for rel in (
    "tips.cfg", "campaigns/tutorial/utils/utils.cfg",
    "campaigns/tutorial/scenarios/01_Tutorial_part_1.cfg",
    "campaigns/tutorial/scenarios/02_Tutorial_part_2.cfg",
    "gui/widget/button_default.cfg",
    "campaigns/tutorial/gui/character_selection.cfg",
    "gui/window/unit_attack.cfg", "gui/widget/unit_preview_pane.cfg",
    "gui/window/attack_predictions.cfg", "gui/window/game_load.cfg",
    "gui/window/outro.cfg")]
for pattern in ("*.cfg", "*.txt"):
    matches = list((src / "data").glob(pattern))
    if not matches:
        fail("missing input: data/" + pattern)
    files += matches
for path in dirs:
    if not path.is_dir() or not os.access(path, os.R_OK | os.X_OK):
        fail("missing/unreadable input directory: " + str(path))
    for parent, subdirs, names in os.walk(path, onerror=lambda e: fail(str(e))):
        files += [Path(parent) / name for name in names]
        for name in subdirs:
            if not os.access(Path(parent) / name, os.R_OK | os.X_OK):
                fail("unreadable input directory: " + str(Path(parent) / name))
for path in files:
    if not path.is_file() or not os.access(path, os.R_OK):
        fail("missing/unreadable input file: " + str(path))
for tool in ("cp", "chmod", "mkdir", "mktemp", "rm", "sips", "du", "cut"):
    if not shutil.which(tool):
        fail("required tool not found: " + tool)
if sys.platform not in ("darwin", "win32", "linux"):
    fail("atomic no-replace publication is unsupported on this platform")
print(out)
PY
)

echo "Assembling $OUT"
DEST=$OUT
mkdir -p "$(dirname -- "$DEST")"
STAGE=$(mktemp -d "$(dirname -- "$DEST")/.wesnoth-package.XXXXXX")
# Only this freshly created private staging directory is ever removed.
trap 'rm -rf -- "$STAGE"' EXIT
trap 'exit 1' HUP INT TERM
OUT="$STAGE/Wesnoth.app"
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

# Dependency notices are generated from the exact installed iOS vcpkg
# triplet for every assembled bundle.
python3 "$SCRIPT_DIR/package-notices.py" \
	"$SRC_ROOT/../vcpkg-installed-ios/arm64-ios-revival" \
	"$OUT/ThirdPartyNotices"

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

# Atomic publication must not replace even an empty directory created meanwhile.
# os.rename overwrites directories on POSIX, so use the native exclusive variant.
python3 - "$OUT" "$DEST" <<'PY'
import ctypes
import os
from pathlib import Path
import sys

source, dest = map(Path, sys.argv[1:])
try:
    # cp retains restrictive source modes even with umask 022. Make only the
    # owned bundle readable/traversable; never follow links back into inputs.
    for parent, dirs, files in os.walk(source, followlinks=False):
        directory = Path(parent)
        directory.chmod(directory.stat().st_mode | 0o555)
        for name in files:
            path = directory / name
            if not path.is_symlink():
                path.chmod(path.stat().st_mode | 0o444)
    for part in (dest, *dest.parents):
        if part.is_symlink() or (hasattr(part, "is_junction") and part.is_junction()):
            raise OSError("output path became an alias: " + str(part))
    if os.path.lexists(dest):
        raise FileExistsError("output already exists; left untouched: " + str(dest))
    if sys.platform == "win32":
        os.rename(source, dest)  # Windows rename fails if the destination exists.
    else:
        libc = ctypes.CDLL(None, use_errno=True)
        if sys.platform == "darwin":
            rename = libc.renamex_np
            rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
            result = rename(os.fsencode(source), os.fsencode(dest), 4)  # RENAME_EXCL
        else:
            rename = libc.renameat2
            rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
            result = rename(-100, os.fsencode(source), -100, os.fsencode(dest), 1)  # RENAME_NOREPLACE
        if result:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), str(dest))
except (OSError, AttributeError) as error:
    sys.exit("error: bundle publication failed; destination left untouched: " + str(error))
PY
OUT=$DEST
echo "Bundle size: $(du -sh "$OUT" | cut -f1)"
echo "Done: $OUT (unsigned)"
