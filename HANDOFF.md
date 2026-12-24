# Wesnoth Revival

- Codex thread `01a2a47f-ed95-7a73-941a-a63ad64924dc`
- Working directory `/Volumes/Mac-Development/MacMini/wesnoth-revival/src`
- Branch `revival/1.18.8-ios` on `github`

## Revision goal

Prepare an iPhone and iPad candidate for owner acceptance. Keep Wesnoth’s rules, art, campaigns, save compatibility, credits, unofficial status and free distribution. Preserve tap preview and confirmation, instant move, zoom and live resume.

## Current milestone · 24 December 2026

The 31 reviewed commits through `4ecdf5897e5` descend from `1d6ad99bdb`. The canonical tree now contains the reviewed implementation. The review covered compressed recovery, stale and incomplete save metadata, lifecycle handling, short-screen controls, the tutorial, local file handling, build reproducibility and packaging. The headless `-u` guard in `src/theme.cpp` and round-10 work-root defaults for `build-ios` and `dist/Wesnoth.app` must stay intact.

The two arm64 review packages passed the resource comparison across 20,671 files. Both passed 113 objective checks, 31 adversarial checks and the language notice test. The Mac host passed seven Continue cases, seven automatic recovery cases, four stale-index cases and nine warning-dialog interactions. Neither Apple package has run on iOS. The local review build number is still 4.

A controlled victory in A Tale of Two Brothers reached The Chase with 305 gold and Brent on the recall list. The comparison found 35 serialization differences, including NPC facing and objective metadata. The transition used a forced defeat of Mordak. Ordinary combat, executing recall and full campaign completion still need proof.

In the canonical checkout, both `python3 -B ios/tests/check_package_safety.py` and `python3 -B ios/tests/check_recovery_integration.py` passed. The `video::has_window()` check matches the original guard exactly. The surrounding Apple-specific block now also checks the macro value. The package fixture verified the default work-root destination.

## Plan and next work

1. Exercise one real synced recall, verify its cost and unit identity, then reload without repeating the action. Check unavailable content and the effects of the round-trip differences.
2. Continue both tutorial routes and the short and long campaign checks. Inspect the remaining phone sidebar clipping and tablet controls in both orientations.
3. Recheck the release configuration and source package. Test cold launch, live return, termination, upgrades, offline play, interruptions and sustained performance on agreed hardware. Run fresh new-player and returning-player reviews on one unchanged candidate.

## Blockers and decisions

Hold for device testing and owner acceptance. Simulator discovery previously timed out. Aydin’s decisions on sidebar layout, online play, cloud, downloads and the editor are pending. Do not install over an owner app, interrupt live play or submit a release. The switcher-only iPad issue remains parked. The separate squad add-on stays local and outside this work.

## Coordination

Re-read this file and Git history before starting. Use one writer in this tree and integrate incoming commits without rewriting history. Use a login shell and direct Codex sessions under Aydin’s 23 December Wesnoth ruling. Keep private test profiles, saves and raw logs outside Git. Commit the handoff with each milestone and push the current branch through the established GUI route.

## Notes from Claude
