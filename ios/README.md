# iOS patch set — Revival for Wesnoth

Everything iOS-specific in this fork lives in this directory or in small,
clearly grouped commits on top of the pinned upstream tag (see the branch
name for the exact base tag). The goal is a patch set that stays small and
forward-portable as upstream 1.18.x advances.

Contents:

- toolchain-ios.cmake — chainload toolchain for the vcpkg/CMake build
  (arm64 device target, no signing during compilation).
- build-ios.sh — the repeatable M0 build: vcpkg dependency install
  (pinned manifest baseline), CMake configure (game target only), build.

Platform patches to upstream files (kept minimal, one concern per commit):

- CMake: the APPLE block must not require AppKit/IOKit on iOS
  (UIKit/Foundation instead), and desktop-only probes (X11, DBus,
  Readline) must not leak into the iOS configuration.

Runtime notes:

- The game boots through SDL's iOS application delegate; lifecycle
  hardening (suspend/resume, audio-session handling) is M1 work.
- Saves and preferences live in the app container; bundled game data is
  read from the app bundle.
