# Revival for Wesnoth

**An unofficial iOS (iPhone and iPad) port of The Battle for Wesnoth 1.18.x.**

The Battle for Wesnoth once had an official iOS port, but it stalled at
version 1.14 while the game itself moved on. This project revives iOS
support on the current 1.18.x source, so the game can be played on modern
iPhones and iPads again.

Upstream's own README is preserved in this repository as
[README.upstream.md](README.upstream.md).

## Why this exists

This project exists to support the open source game and its community —
nothing else. It is a labour of love by a player who wants Wesnoth in his
pocket again, and who wants anything useful built here to be available to
the upstream project.

## Non-monetisation pledge

**This port is free, and it will not be monetised in any way — no price,
no ads, no in-app purchases, no paid content, ever.**

If you would like to give money, give it to the people who actually made
the game: the Wesnoth project accepts donations via the links on
[wesnoth.org](https://www.wesnoth.org). They earn it; this port just
carries their work to a new screen.

## Unofficial status and credit

This port is **not affiliated with, sponsored by, or endorsed by** the
Wesnoth project. All credit for the game — its code, art, music, campaigns
and design — belongs to the Wesnoth developers, artists, musicians and
community contributors who created it over more than two decades.

The project owner will contact the Wesnoth team once a working MVP
exists. Until then, nothing here should be read as speaking for them.

## Licence

- Game code: GNU General Public License v2 or later, as upstream.
- Art and music: under their upstream licences (GPL v2+ and
  CC BY-SA 4.0, as applicable to each work).
- This repository is the complete corresponding source for any binary
  distributed from it, including the iOS patch set under `ios/` and any
  platform commits on top of the pinned upstream tag.

## Status and scope

Work in progress. The MVP target is deliberately small:

- Pinned upstream base: the exact 1.18.x release tag (see branch name).
- iPhone and iPad, touch-first controls.
- The tutorial plus the opening of *Heir to the Throne*, English only,
  local saves. Multiplayer, add-ons and downloadable campaign packs are
  later work, if they happen at all.

## Building

Follow the [unsigned iOS build instructions](ios/README.md) to prepare
the pinned Lua submodule, tools and vcpkg checkout. Run
`bash ios/compile-device.sh --vcpkg-root "$VCPKG" --work-root "$WORK" --dry-run`
to check the inputs and inspect the commands. Remove `--dry-run` to build.

The script uses the `arm64-ios-revival` triplet and the baseline in
`ios/manifest/vcpkg.json`. CMake builds the Release game target with
`ios/toolchain-ios.cmake` chained through the vcpkg toolchain. Packaging
the unsigned app is a separate step described in the same instructions.

## A note for the Wesnoth team

This fork is public from the start, on purpose. Feedback is very welcome,
and anything here that is useful — build support, fixes, tooling — is
yours to take upstream under the GPL, with our thanks for the game.
