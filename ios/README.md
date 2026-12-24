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

Pass `--offline` to append vcpkg's `--no-downloads --binarysource=clear` flags.
This prevents vcpkg from downloading dependency sources or using binary caches;
the pinned vcpkg checkout must already be bootstrapped and its required source
archives and build tools must already be present locally. Missing inputs fail
the install instead of being fetched. The default route is unchanged when
`--offline` is omitted.

Compilation is Release/game-only with servers, MySQL, tests, translations and
system Lua disabled, matching the recovered M0 helper. Packaging includes the
existing English-only content scope. Use a fresh absolute output path in an
owned directory outside the source and build trees. The script stages a new
unsigned bundle beside the destination, checks inputs and publishes only if the
destination remains absent. It leaves an existing bundle untouched. Keep each
result under a distinct work root and verify its executable and content hashes
before any later distribution step. The store and device helpers use their
own default paths, so a successful isolated package does not update those paths.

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
- **Gameplay layout.** When an iOS window requests the Default theme,
  a short drawable side of up to 1400 physical pixels selects
  `DefaultPhone`. Phone-sized windows keep the pixel-scale floor of 2
  in `video.cpp`, including in GUI2 dialogs. Larger drawables select
  `DefaultTablet`. It keeps the clock and six minimap switches. At
  1024×720 logical pixels or larger the minimap sits above the reports.
  Smaller windows down to 800×540 put it at the bottom beside the
  switches and End Turn. Below width 1024, Menu and Actions stack and
  the resource bar uses three rows. The compact weapon preview keeps
  two attacks visible when space is tight. Open Unit and Terrain Details
  for the full list. Explicit alternative themes are unchanged.
  Regenerate `data/themes/default_phone.cfg` and `default_tablet.cfg`
  from the repository root with `python3 ios/make-phone-theme.py` and
  `python3 ios/make-phone-theme.py --tablet`. Edit the generator and
  `ios/tablet_theme.py` when changing these layouts.
- **Tutorial.** The two hero buttons have a dedicated height of 88
  logical units. Their physical tap areas still need checking on iPhone
  and iPad.
- **Local saves.** The device builds inspected on 24 December use the local
  save directory. The platform bridge for iCloud is inactive in this build
  configuration. A profile change alone does not enable tested synchronization.
  Cloud saves remain in scope. The isolated merge check requires both
  histories to survive a name conflict and defers transfers when a cloud
  file is unavailable. A real two-device round trip, conflict resolution,
  account changes, deletion handling and coordinated transfers remain open.
  The private recovery directory stays local.
- **Suspend and resume.** The watch registers after SDL video startup. A fresh
  background transition can request one local recovery save at the next
  eligible gameplay boundary. Returning to foreground or starting another
  game invalidates stale requests. Recovery uses private generations and the
  exact compression suffix in the revival-recovery directory under user data.
  Existing player saves remain in the regular save directory. An incomplete
  write must never replace the last usable generation. Modal, story and AI
  interruptions still require separate runtime validation.
- **Continue.** The title menu uses a recent-save hint. Activation rechecks
  eligible saves, skips damaged data and respects newer manual progress.
  A cold launch can consume an automatic resume request once. The private
  snapshot remains available through Continue after the request is consumed.
- **Combat haptics.** The preference defaults to off. A displayed hit can
  request one light impact in the active iOS app. Run
  `python3 -B ios/tests/check_haptics.py` on the Mac to check dispatch and
  app state. Test feel, opt-out and misses on a phone before advertising it.

## Signing paths: DEV vs STORE (keep them separate)

Two signing paths exist and they are NOT interchangeable:

- **DEV — `ios/sign-and-install.sh`:** development profile
  (`ios/make-profile.py` / `ios/enable-icloud.py` regenerate it).
  This path copies iCloud keys when present in the profile. The current
  device build still uses local saves. Verify the bridge, container and
  actual save transfer on both devices before claiming sync.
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
