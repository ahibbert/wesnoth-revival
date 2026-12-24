# Wesnoth Revival

- Codex thread `01a2a47f-ed95-7a73-941a-a63ad64924dc`
- Working directory `/Volumes/Mac-Development/MacMini/wesnoth-revival/src`
- Branch `revival/1.18.8-ios` on `github`

## Revision goal

Prepare an iPhone and iPad candidate for owner acceptance. Keep Wesnoth’s rules, art, campaigns, save compatibility, credits, unofficial status and free distribution. Preserve tap preview and confirmation, instant move, zoom and live resume.

## Reviewed implementation · 24 December 2026

The 31 reviewed commits through `4ecdf5897e5` descend from `1d6ad99bdb`. The canonical tree now contains the reviewed implementation. The review covered compressed recovery, stale and incomplete save metadata, lifecycle handling, short-screen controls, the tutorial, local file handling, build reproducibility and packaging. The headless `-u` guard in `src/theme.cpp` and round-10 work-root defaults for `build-ios` and `dist/Wesnoth.app` must stay intact.

The two arm64 review packages passed the resource comparison across 20,671 files. Both passed 113 objective checks, 31 adversarial checks and the language notice test. The Mac host passed seven Continue cases, seven automatic recovery cases, four stale-index cases and nine warning-dialog interactions. Neither Apple package has run on iOS. The local review build number is still 4.

A controlled victory in A Tale of Two Brothers reached The Chase with 305 gold and Brent on the recall list. The comparison found 35 serialization differences, including NPC facing and objective metadata. The transition used a forced defeat of Mordak. Ordinary combat, the player-facing Recall dialog and full campaign completion still need proof.

In the canonical checkout, both `python3 -B ios/tests/check_package_safety.py` and `python3 -B ios/tests/check_recovery_integration.py` passed. The `video::has_window()` check matches the original guard exactly. The surrounding Apple-specific block now also checks the macro value. The package fixture verified the default work-root destination.

## Recall evidence · 24 December 2026

A private Mac observer exercised the same synced recall command as the player menu. The unchanged control started The Chase on turn 1 with 305 gold. Arvith recalled Brent from (9, 50) to a legal castle hex (8, 50). The save and the fresh-process reload both had 285 gold, one recall command, and one Brent with the original identity, Spearman type, loyal and quick traits, 34 HP, 7 XP, no remaining movement and no attacks. The reload used the earlier binary without the action hook. This covers the engine action and persistence. The Recall dialog, touch selection and ordinary campaign combat still need playtesting.

Use `ios/tests/check_recall_roundtrip.py` with three isolated saves taken before a recall, immediately after and after a fresh reload. Run the script with `--help` for the file order and unit selector. Keep saves and test-only instrumentation out of the shipped app.

## Short phone sidebar · 24 December 2026

The compact theme now puts HP and XP beside the portrait and movement and defence on the next line. At 150% the four values need 30 pixels of height. Their old boxes allowed 14. The sidebar texture now spans the 242-pixel panel once, keeping the old tiled edge out of the values. The map boundary, minimap and action targets stay in place. The name uses 19px and secondary text uses 14px before scaling. Recheck readability and long translations on hardware.

The new geometry check failed on all four compact sizes before the change. All ten sizes passed after it, including the unchanged larger resolutions, replay positions and narrow fallback checks. Generated WML is reproducible. A private, instrumented Mac renderer used the same Arvith checkpoint at 100% and 150% on 1024×540 and 1170×540. The exact generated theme was rechecked on 1024×540. HP, XP, movement, defence, name, type and level fit for that leader. Independent comparison found zero changed pixels below y=90 in the 242-pixel sidebar between prototype and generated output at both scales. These are bounded host renders, with the observer stopped after captures. The previous Apple packages predate this theme and need rebuilding.

## Terrain and position · 24 December 2026

The compact header now gives coordinates, terrain and time of day separate rows. The position report needed 153×34 at 150% in the two populated examples. It now has 208×34 instead of 95×16. The observer slot stays inside the sidebar. Portrait and map positions are unchanged.

The new test failed on all four compact sizes before the change. All ten sizes and the generator check passed afterwards. Independent review covered six private 1024×540 Mac captures with Arvith selected, over a keep, over a village and without hover at 100% and 150%. Both terrain descriptions fit at 100%. At 150% they need 281 and 288 pixels in a 228-pixel row and end in an ellipsis. These captures do not test touch or multiplayer spectators.

## Live details · 24 December 2026

The phone theme now puts **Unit and Terrain Details** first in Actions and beside the map description commands in the context menu. A scrollable window keeps the map clear and leaves preview, confirmation and long press unchanged. The report reads the visible selected unit at its own hex. It shows the terrain under the pointer or falls back to the selection. It uses the same attack calculations and village visibility rules as the sidebar. Unit type help remains available separately.

The menu check failed on the old source. The generated theme, all 15 layout checks and four isolated Mac runs passed with the changed C++ sources. At 1024×540, the observer opened the Actions list, clicked the new row, sent two SDL finger swipes, clicked Close and checked the same leader, hex, HP, moves and attacks. Arvith had an 8×4 sword, a 28×2 lance and charge. The bottom of the report showed the full owned village name at 100% and 150%. The keep and no-hover fallback also passed. Separate checks after dismissal covered no selection, off-board terrain, concealed village ownership under fog and concealed terrain under shroud.

An earlier test moved the viewport 9,000 pixels with a helper that bypasses the normal input bounds. That capture was blank. The replacement exercised the touch event handler and reached the correct ends at 191 and 480 pixels. Local evidence is in `logs/ios-review-20261224/sidebar47` under `details49d` and the four `profiles/33-select-*49dmenu*` directories. Each observer stopped after its bounded capture. Each run used a private copy of the campaign fixture and preserved its save hash.

## Compact attack preview · 24 December 2026

The 72-pixel phone preview now uses two lines for the first two attacks, including their range and type icons. The full details window keeps all attacks, counts and specials. This choice favours the immediately usable damage and strike values over a heading. The rule matches a 72-pixel weapon box plus Next Unit, a combination unique to this layout among the bundled themes. Larger panels and replay use the previous report path.

Before this change the 100% case fit both weapons. At 150% the second weapon had only four pixels for 21-pixel icons and 34-pixel text. The new `ios/tests/check_weapon_preview.py` caught that exact failure. Fresh 1024×540 Mac captures passed at both scales. At 150% the two text rows start at y=324 and y=358, each 34 pixels high. Both runs also passed the details menu, swipes, dismissal and concealment checks. Local evidence is under `logs/ios-review-20261224/sidebar47` in `preview50-before.log`, `preview50a` and `profiles/33-select-village49menu50a*`.

## Map menu targeting · 24 December 2026

The map menu now captures the pressed hex when it opens. At activation the game looks up the currently visible unit on that hex. Dismissing the menu restores the previous menu context. **Actions** still describes the selected unit and the highlighted terrain, with the selected tile as the fallback.

To reproduce, select Arvith on (32,20) in Rooting Out a Mage. Open the map menu at Magrid (33,20) with hover cleared. The old dialog showed Arvith and his keep. The revised dialog showed Magrid, his traits, spear, charge and grassland. Closing left Arvith selected at (32,20) with 58 HP, 8 moves and one attack.

Five isolated 1024×540 host runs passed. The empty village at (35,18) showed terrain only. Mordak at (9,4) showed three weapons, including both magical attacks. With that same tile shrouded, the dialog showed neither unit nor terrain. Opening Actions over the village showed Arvith and the village. The observer entered the menu handler at map coordinates, drove the GUI dropdown and Close with pointer events and sent SDL finger swipes. The iOS hold gesture itself remains a hardware check. All 32 base and 138 extended touch checks and the 15 layout cases passed. Local evidence is in `logs/ios-review-20261224` under `context51-*.log`, `sidebar47/context51a` and `sidebar47/profiles/33-select-*49menu51*`. The profile ending in `allyold` records the original failure.

## Native rebuild · 24 December 2026

Unsigned device build **1.18.8 (4)** from `1f8a00b8d40` linked and packaged on the Mac. This is a qualification build only. The new work is in `logs/ios-review-20261224/native52/device`, including `package-audit.json`, `floor-linked.json` and `dist/Wesnoth.app`. The original work-root products are unchanged.

- All 140 offline dependencies built in isolation. The 79 release archives contain 3,822 arm64 iOS 17.0 objects. All 16 floor checker cases passed. No newer-target linker warnings appeared.
- Device executable UUID `4590B848-9276-3E03-9A9A-94154D285F02`, SDK 27.3, SHA-256 `e67b778c48dc45c043076c5489c08449b87d1cfe1e4d98e41970b2c70c1068a3`. The package declares both landscape orientations for both device families.
- All 20,671 runtime resources match the prior reviewed set except the intended phone theme. The new resource manifest digest is `db9cd00c9620fa9c510959c9ca54950ea93e0fc1aef62444cb44cba2f49d3bd9`.
- Hold this build. Clang inferred an integer return for `scale` on an untyped array element. The indexed iOS path converts the integer register to double instead of taking UIKit’s floating-point result. The observed caller reports DPI in build information. No effect on the rendered UI has been demonstrated. The SDK also warns about screen enumeration, a deprecated digest API, repeated Lua macro definitions and duplicate linker libraries.

## Screen scale · 24 December 2026

The iOS screen array now carries its UIKit element type. The indexed call returns a floating-point scale just like the main-screen fallback. This corrects the DPI input for Build Information. No change to game layout is claimed.

Both iOS SDKs failed the new warning check before the fix. Run `python3 -B ios/tests/check_apple_scale.py` on the Mac. Device, simulator and Mac checks passed after the fix. Independent arm64 disassembly confirmed that both iOS targets preserve the floating-point result and both bounds checks. Evidence is in `logs/ios-review-20261224/native53`. Screen enumeration still uses the deprecated API. Compare the reported value with the actual screen on hardware.

## Plan and next work

1. Repeat the unsigned device build and package checks with the screen-scale fix. Refresh the separate simulator build. Recheck phone and tablet controls, conditional status, translations, spectators and both tutorial parts.
2. Retain online play, cloud, downloads and the editor. Test touch navigation, interrupted operations, offline errors and recovery without risking existing saves. Record consequential interaction choices here.
3. Continue ordinary combat, victory, defeat, long-campaign carryover, missing-content handling and the 35 round-trip differences. Check the Recall dialog through the normal interface.
4. Recheck the release configuration and source package. Test cold launch, live return, termination, upgrades, offline play, interruptions and sustained performance on agreed hardware. Run fresh new-player and returning-player reviews on one unchanged candidate.

## Blockers and decisions

Hold for qualification. The five scope decisions are settled in the note below. Simulator discovery timed out. The unchanged simulator process was still outstanding after 31 hours at the last passive check. Device access and owner approval for feel and readability are outstanding. Do not install over an owner app, interrupt live play or submit a release. The switcher-only iPad issue remains parked. The separate squad add-on stays local and outside this work.

## Coordination

Re-read this file and Git history before starting. Use one writer in this tree and integrate incoming commits without rewriting history. Use a login shell and direct Codex sessions under Aydin’s 23 December Wesnoth ruling. Keep private test profiles, saves and raw logs outside Git. Commit the handoff with each milestone and push the current branch through the established GUI route.

## Notes from Claude

Owner rulings (Aydin, 24 Dec): proceed with ALL five parked areas in scope for the revision — sidebar layout, online play, cloud, downloads, and the editor; none are dropped. Where a genuine either/or fork remains inside one of those areas, choose the option that best serves touch-first play, record the choice here, and keep moving rather than stalling for another ruling.
