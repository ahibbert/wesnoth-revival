#!/usr/bin/env bash
# Unsigned iOS compilation. Preserve the owner-local ignored build-ios.sh.
set -euo pipefail
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }
usage() {
  echo 'Usage: compile-device.sh --vcpkg-root PATH --work-root PATH [--build-dir PATH] [--install-root PATH] [--jobs N] [--dry-run] [--offline]'
}
VCPKG_ROOT= WORK_ROOT= BUILD= INSTALL_ROOT= JOBS=4 DRY_RUN=0 OFFLINE=0
while (($#)); do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --offline) OFFLINE=1; shift ;;
    --help|-h) usage; exit 0 ;;
    --vcpkg-root|--work-root|--build-dir|--install-root|--jobs)
      (($# >= 2)) || fail "missing value for $1"
      case "$1" in
        --vcpkg-root) VCPKG_ROOT=$2 ;; --work-root) WORK_ROOT=$2 ;;
        --build-dir) BUILD=$2 ;; --install-root) INSTALL_ROOT=$2 ;; --jobs) JOBS=$2 ;;
      esac
      shift 2 ;;
    *) fail "unknown option: $1" ;;
  esac
done
[[ -n "$VCPKG_ROOT" && -n "$WORK_ROOT" ]] || { usage >&2; fail 'explicit vcpkg and owned work roots are required'; }
[[ "$JOBS" =~ ^[1-9][0-9]*$ && ${#JOBS} -le 2 ]] || fail 'jobs must be an integer from 1 to 8'
((JOBS <= 8)) || fail 'jobs must be an integer from 1 to 8'
# python3 is also needed by the unsigned packaging route. Resolve symlinks and
# nonexistent output paths without creating directories during preflight.
for tool in python3 git cmake ninja pkg-config m4 autoconf automake libtool xcrun; do
  command -v "$tool" >/dev/null || fail "required tool unavailable: $tool"
done
canonical() {
  local input=$1 resolved
  if command -v cygpath >/dev/null; then input=$(cygpath -w "$input"); fi
  resolved=$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$input")
  if command -v cygpath >/dev/null; then cygpath -u "$resolved"; else printf '%s\n' "$resolved"; fi
}
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
SRC=$(canonical "$SCRIPT_DIR/..")
VCPKG_ROOT=$(canonical "$VCPKG_ROOT")
WORK_ROOT=$(canonical "$WORK_ROOT")
BUILD=$(canonical "${BUILD:-$WORK_ROOT/build-ios}")
INSTALL_ROOT=$(canonical "${INSTALL_ROOT:-$WORK_ROOT/vcpkg-installed-ios}")
overlaps() { [[ "$1" == "$2" || "$1" == "$2/"* || "$2" == "$1/"* ]]; }
for output in "$WORK_ROOT" "$BUILD" "$INSTALL_ROOT"; do
  [[ "$output" != / ]] || fail 'root directory cannot be an output'
  overlaps "$output" "$SRC" && fail "output overlaps source: $output"
  overlaps "$output" "$VCPKG_ROOT" && fail "output overlaps vcpkg: $output"
done
overlaps "$BUILD" "$INSTALL_ROOT" && fail 'build and install roots must be disjoint'
[[ "$BUILD" == "$WORK_ROOT/"* && "$INSTALL_ROOT" == "$WORK_ROOT/"* ]] || fail 'build and install directories must be inside the owned work root'
for input in CMakeLists.txt .gitmodules ios/manifest/vcpkg.json ios/toolchain-ios.cmake \
  ios/overlay-triplets/arm64-ios-revival.cmake ios/overlay-ports/icu/portfile.cmake \
  ios/overlay-ports/sdl2/portfile.cmake ios/overlay-ports/sdl2/0005-uiscene-lifecycle.patch \
  src/modules/lua/lua.h; do
  [[ -f "$SRC/$input" ]] || fail "required source input missing: $input"
done
PIN=10ceb139a610ebf3c6aa49cdc4a4b7f3db5d3f2b
LUA_PIN=1ab3208a1fceb12fca8f24ba57d6e13c5bff15e3
[[ -x "$VCPKG_ROOT/vcpkg" && -f "$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake" ]] || fail 'vcpkg must already be checked out and bootstrapped'
[[ "$(git -C "$VCPKG_ROOT" rev-parse HEAD)" == "$PIN" ]] || fail "vcpkg revision must be $PIN"
VCPKG_STATUS=$(git -C "$VCPKG_ROOT" status --porcelain --untracked-files=no) || fail 'cannot inspect vcpkg status'
[[ -z "$VCPKG_STATUS" ]] || fail 'vcpkg tracked files must be clean'
python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))["builtin-baseline"] != sys.argv[2])' "$SRC/ios/manifest/vcpkg.json" "$PIN" || fail 'iOS manifest baseline differs from vcpkg pin'
LUA_LINK=$(git -C "$SRC" ls-files --stage -- src/modules/lua)
[[ "$LUA_LINK" == "160000 $LUA_PIN 0"$'\t'"src/modules/lua" ]] || fail 'source Lua gitlink differs from pinned input'
[[ "$(canonical "$(git -C "$SRC/src/modules/lua" rev-parse --show-toplevel)")" == "$SRC/src/modules/lua" ]] || fail 'Lua submodule is uninitialized'
[[ "$(git -C "$SRC/src/modules/lua" rev-parse HEAD)" == "$LUA_PIN" ]] || fail "Lua revision must be $LUA_PIN"
LUA_STATUS=$(git -C "$SRC/src/modules/lua" status --porcelain --untracked-files=all) || fail 'cannot inspect Lua status'
[[ -z "$LUA_STATUS" ]] || fail 'Lua submodule must be clean'
[[ "$(cmake --version)" == 'cmake version 3.31.6'* ]] || fail 'cmake 3.31.6 is required by the recovered recipe'
[[ "$(pkg-config --version)" == 0.29.2 ]] || fail 'pkg-config 0.29.2 is required by the recovered recipe'
SOURCE_REVISION=$(git -C "$SRC" rev-parse HEAD) || fail 'cannot inspect source revision'
printf 'Source: %s\nRevision: %s\nWork root: %s\n' "$SRC" "$SOURCE_REVISION" "$WORK_ROOT"
git -C "$SRC" status --short
SDK_PATH=$(xcrun --sdk iphoneos --show-sdk-path) || fail 'iPhoneOS SDK is unavailable'
[[ -n "$SDK_PATH" ]] || fail 'iPhoneOS SDK is unavailable'
printf 'iPhoneOS SDK: %s\n' "$SDK_PATH"
run() {
  printf 'command:'; printf ' %q' "$@"; printf '\n'
  if (( ! DRY_RUN )); then "$@"; fi
}
install_args=(
  --triplet arm64-ios-revival
  "--overlay-triplets=$SRC/ios/overlay-triplets"
  "--overlay-ports=$SRC/ios/overlay-ports"
  "--x-install-root=$INSTALL_ROOT"
  "--x-manifest-root=$SRC/ios/manifest"
)
if (( OFFLINE )); then
  install_args+=(--no-downloads --binarysource=clear)
fi
run "$VCPKG_ROOT/vcpkg" install "${install_args[@]}"
run cmake -S "$SRC" -B "$BUILD" -G Ninja \
  "-DCMAKE_TOOLCHAIN_FILE=$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake" \
  -DVCPKG_TARGET_TRIPLET=arm64-ios-revival \
  "-DVCPKG_OVERLAY_TRIPLETS=$SRC/ios/overlay-triplets" \
  "-DVCPKG_OVERLAY_PORTS=$SRC/ios/overlay-ports" \
  "-DVCPKG_INSTALLED_DIR=$INSTALL_ROOT" -DVCPKG_MANIFEST_MODE=OFF \
  "-DVCPKG_CHAINLOAD_TOOLCHAIN_FILE=$SRC/ios/toolchain-ios.cmake" \
  -DENABLE_GAME=ON -DENABLE_SERVER=OFF -DENABLE_CAMPAIGN_SERVER=OFF \
  -DENABLE_MYSQL=OFF -DENABLE_TESTS=OFF -DENABLE_NLS=OFF \
  -DENABLE_SYSTEM_LUA=OFF -DCMAKE_BUILD_TYPE=Release
run cmake --build "$BUILD" --target wesnoth -j "$JOBS"
