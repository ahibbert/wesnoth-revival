# iOS patch set — Revival for Wesnoth

Everything iOS-specific in this fork lives in this directory or in small,
clearly grouped commits on top of the pinned upstream tag (see the branch
name for the exact base tag). The goal is a patch set that stays small and
forward-portable as upstream 1.18.x advances.

Contents:

- toolchain-ios.cmake — chainload toolchain for the vcpkg/CMake build
  (arm64 device target, no signing during compilation).
- compile-device.sh — portable unsigned device compilation: explicit pinned
  vcpkg installation, CMake configure (game target only), build. The original
  ignored owner-local `build-ios.sh` is preserved as historical evidence.

## Portable unsigned compilation

Start from the complete candidate source checkout, based on Wesnoth commit
`1d6ad99bdb2102e5ead37fbd7ccc3c8e0d454c1a`, with this candidate patch set
applied. Record the resulting commit and any working-tree changes; the Windows
review subset alone is insufficient to compile the game. Initialize the Lua
submodule from the pinned source gitlink (`git submodule update --init --
src/modules/lua`): its required commit is
`1ab3208a1fceb12fca8f24ba57d6e13c5bff15e3`. Do not substitute system Lua.

On an admitted macOS host with Xcode and the iPhoneOS SDK, prepare these tools
on the qualified external development volume and expose their executables in
the caller's PATH: Bash, Python 3, Git, CMake **3.31.6**, Ninja, pkg-config
**0.29.2**, GNU m4/autoconf/automake/libtool and autoconf-archive. Set
`ACLOCAL_PATH` to the prepared GNU aclocal macro directory when needed. The
recovered recipe does not specify Ninja/GNU tool versions or tool archive
checksums; record actual versions and verified provenance in the native build
receipt rather than inventing pins. Python 3 is also used by unsigned packaging.

Prepare and bootstrap vcpkg separately at commit
`10ceb139a610ebf3c6aa49cdc4a4b7f3db5d3f2b` with clean tracked files. The wrapper
does not bootstrap or update tools or initialize submodules. Its explicit vcpkg
install may obtain missing dependency sources or cached packages. Keep the
tracked `ios/manifest/vcpkg.json`, `ios/overlay-triplets/arm64-ios-revival.cmake`,
both `ios/overlay-ports/{icu,sdl2}/portfile.cmake` files, SDL2's
`0005-uiscene-lifecycle.patch`, and `ios/toolchain-ios.cmake` with the source.
These preserve the existing ICU/SDL overlays, arm64 device target and iOS 17.0
floor. The explicit iOS manifest install is followed by
`VCPKG_MANIFEST_MODE=OFF` during game configuration.

Use fresh owned paths on the qualified external volume, for example:

```bash
SOURCE='/Volumes/Mac-Development/YourProject/checkout'
VCPKG='/Volumes/Mac-Development/YourProject/vcpkg'
WORK='/Volumes/Mac-Development/YourProject/unsigned-candidate-01'
bash "$SOURCE/ios/compile-device.sh" --vcpkg-root "$VCPKG" --work-root "$WORK" --jobs 4 --dry-run
bash "$SOURCE/ios/compile-device.sh" --vcpkg-root "$VCPKG" --work-root "$WORK" --jobs 4
bash "$SOURCE/ios/package-app.sh" "$WORK/build-ios" "$WORK/dist/Wesnoth.app"
```

Work and vcpkg roots are required; output defaults are isolated beneath the
work root. Optional `--build-dir` and `--install-root` must remain beneath that
root and be disjoint. Jobs must be 1–8. Paths may contain spaces and the caller's
working directory need not be the checkout. Preflight validates required inputs,
pins, clean Lua, tools and output boundaries before dependency installation.
`--dry-run` performs read-only preflight and prints shell-escaped commands; it
does not install dependencies, configure, build or create output directories.
The original caller PATH and ACLOCAL_PATH remain in effect.

Compilation is Release/game-only with servers, MySQL, tests, translations and
system Lua disabled, matching the recovered M0 helper. Packaging includes the
existing English-only content scope. `package-app.sh` replaces the supplied
output app directory: pass a fresh owned output beneath the work root, never a
source/build root or the only usable bundle. It produces an **unsigned** app.

The offline check `python3 ios/tests/check_compile_route.py` (use `--bash` when
needed) exercises fake tools from a spaced checkout. It establishes wrapper
behavior, not native build success. Before declaring item 27 complete, retain a
clean-source native compile/package receipt with actual tool/SDK versions,
source and submodule identity, tracked/dirty/required ignored input inventory,
resolved commands, binary UUID/hash, retained symbols and expected bundle
content/version/title/theme/tutorial checks. Preserve upstream license and
copyright notices (including COPYING and dependency notices) with corresponding
source; confirm distribution rights and attribution separately before release.

Store packaging, signing, profiles, installation and upload require their
existing owner gates and private inputs. This route does not change development
or store entitlements, iCloud behavior, or authorize any of those operations.

Platform patches to upstream files (kept minimal, one concern per commit):

- CMake: the APPLE block must not require AppKit/IOKit on iOS
  (UIKit/Foundation instead), and desktop-only probes (X11, DBus,
  Readline) must not leak into the iOS configuration.

Runtime notes:

- The game boots through SDL's iOS application delegate; lifecycle
  hardening (suspend/resume, audio-session handling) is M1 work.
- Saves and preferences live in the app container; bundled game data is
  read from the app bundle.

## Revival round 2 (2026-12-22): landscape, phone UI, iCloud, lifecycle

- **Landscape lock (iPhone + iPad):** `Info.plist`
  `UISupportedInterfaceOrientations` (both keys) lists only the two
  landscape orientations, backed by `SDL_HINT_ORIENTATIONS` set in
  `wesnoth.cpp` before SDL init.
- **Audio manners:** `SDL_HINT_AUDIO_CATEGORY=ambient` — respects the
  silent switch and mixes with other audio.
- **Phone UI legibility (phone-sized iOS only; short drawable side
  ≤1400 px — iPad/desktop bit-for-bit upstream):** a pixel-scale floor
  of 2 in `video.cpp`, plus the `DefaultPhone` theme
  (`data/themes/default_phone.cfg`, generated by
  `ios/make-phone-theme.py` from `default.cfg` — edit the generator,
  not the output) swapped in by `display.cpp` when the requested theme
  is "Default". GUI2 dialogs keep upstream sizing but inherit the
  pixel-scale floor.
- **iCloud save sync (`filesystem.cpp: revival_icloud_sync_saves`):**
  on launch (once, from `get_saves_dir()`) the local saves directory
  is merged two-way with `Documents/saves` in the app's ubiquity
  container — per-file newest-wins, nothing ever deleted, evicted
  files requested for download. Preferences are not synced. When the
  container is unavailable the game behaves exactly as upstream.
  Platform access lives in `src/revival_ios.{hpp,cpp}` (plain C++
  with Objective-C runtime bridges; inert stubs off iOS).
  **Portal gate:** the App Store Connect API enables the iCloud
  capability (`ios/enable-icloud.py` does this and regenerates the
  profile) but cannot assign an iCloud container — that step is
  portal/Xcode-only. Until container
  `iCloud.com.pebblerocket.wesnothrevival` is assigned to the App ID,
  profiles carry empty container arrays, the sync logs "iCloud
  container unavailable", and saves stay local. After assigning the
  container: re-run `ios/enable-icloud.py`, rebuild/reinstall —
  `sign-and-install.sh` already passes the iCloud entitlements
  through from the profile.
- **Suspend/resume:** an SDL event watch (`revival_ios`) flags
  `SDL_APP_WILLENTERBACKGROUND`; `play_controller` then writes a
  dedicated suspend save (`RevivalSuspendedSession`, never prompts,
  never touches manual saves) plus a plain-file marker
  (`revival_suspend.pending`). On the next launch, if the marker
  exists and its save is still the newest, `wesnoth.cpp` queues it
  into the normal load path — silent restore, no title screen. The
  marker is consumed either way, so a stale one can't resurrect an
  old session.
- **One-tap Continue (iOS, phone + iPad):** first title-menu entry,
  visible only when a non-replay save exists; loads the newest save
  via `game_launcher::load_latest_save()`. Desktop never shows it.
- **Combat haptics (iOS):** light impact haptic on a landed hit,
  behind the advanced preference `revival_combat_haptics`,
  default **off**.

## Signing paths: DEV vs STORE (keep them separate)

Two signing paths exist and they are NOT interchangeable:

- **DEV — `ios/sign-and-install.sh`:** development profile
  (`ios/make-profile.py` / `ios/enable-icloud.py` regenerate it).
  Entitlements pass through from the profile *including* the iCloud
  keys, so iCloud save sync works on the test devices.
- **STORE — `ios/package-store-ipa.sh`:** App Store profile
  (`ios/make-appstore-profile.py` regenerates it) → TestFlight IPA in
  `~/wesnoth-tf-out/`. The App Store profile's wildcard iCloud
  entitlements are **sanitised out** before signing: App Store
  validation rejected them on 22 Dec 2026 (errors 90045/90046/90211 —
  the API-created profile carries `icloud-services=*` and wildcard
  container arrays). Store builds therefore ship without iCloud
  entitlements until the container-assignment story changes; the game
  falls back to local saves, by design. Do not copy the dev
  entitlements into the store path.

Both scripts must run in the GUI session (LaunchAgent) — SSH cannot
reach the signing keychain.

## What Apple's validator demanded (TestFlight, 22 Dec 2026)

Six upload attempts; the fixes are now permanent repo state, not
one-off patches:

- `Info.plist` carries `CFBundleSupportedPlatforms=[iPhoneOS]`,
  `UIRequiredDeviceCapabilities=[arm64]`,
  `NSBluetoothAlwaysUsageDescription` (SDL's Bluetooth use) and
  `UIDeviceFamily=[1,2]`, so every bundle `package-app.sh` assembles
  has them.
- DT toolchain stamps (`DTSDKName`, `DTSDKBuild`, `DTPlatformVersion`,
  `DTXcode`, `DTXcodeBuild`, `DTCompiler`) are stamped by
  `package-store-ipa.sh`, derived live from the installed Xcode/SDK —
  never hardcode them.
- Icons: App Store rejects alpha channels. `package-app.sh` still
  emits the upstream (transparent) icons; `package-store-ipa.sh`
  flattens the loose bundle icons onto the opaque near-black navy
  (8, 11, 20) with `ios/flatten-icons.py` and compiles a real
  `Assets.car` with actool from `ios/Assets.xcassets` (the flattened
  shield-and-swords set). actool's partial plist supplies the
  canonical `CFBundleIcons` keys via `ios/merge-icon-keys.py`.
- `package-store-ipa.sh` ends with a local audit re-checking every
  item above inside the finished IPA.
