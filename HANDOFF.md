# Wesnoth Revival

- Codex thread `01a2a47f-ed95-7a73-941a-a63ad64924dc`
- Working directory `/Volumes/Mac-Development/MacMini/wesnoth-revival/src`
- Branch `revival/1.18.8-ios` on `github`

## Revision goal

Prepare an iPhone and iPad candidate for owner acceptance. Keep Wesnoth’s rules, art, campaigns, save compatibility, credits, unofficial status and free distribution. Preserve tap preview and confirmation, instant move, zoom and live resume.

## Current qualification · 24 December 2026

**Hold for qualification.** [The release checklist](ios/QUALIFICATION.md) tracks all 30 assessment items and the remaining work. Earlier observations apply only to the paths and builds tested. Device installs, capability changes and submission require separate authority.

The latest unsigned **1.18.8 (4)** device build is from `86ebd4c3f21`. All 598 Release steps passed. UUID `B518A02A-4489-313A-8EAC-EFEA352BF23B`, executable SHA-256 `993961e2b16bcb436e2239a88f1ae052248e12f4a8fad46bbbfdc32c927f5324`. The bundle declares iOS 17.0, both device families and both landscape orientations. No device run or simulator launch has been established.

- The new build includes the confirmation for Dismiss. Its Recall object matched the independent iOS 17 compilation byte for byte. It uses the same 79 checked libraries as the previous build. All 3,822 release objects target arm64 iOS 17.0. The executable is the only change across 20,677 bundle files compared with the build from `051e2ea9286`. The 20,671 runtime resources have digest `db9cd00c9620fa9c510959c9ca54950ea93e0fc1aef62444cb44cba2f49d3bd9`.
- The revised iOS screen-scale call preserves UIKit’s floating-point result. Both iOS SDKs failed the warning check before the fix. Device, simulator and Mac checks passed afterwards. The actual Release object matches the independently checked arm64 instructions. Verify the displayed DPI on hardware. Screen enumeration remains deprecated.
- The compiled iCloud directory getter returns an empty string. The download function returns immediately. The opt-in feedback call now links to UIKit. Physical feedback remains unverified. The signing documentation now separates profile keys from actual transfers.
- The intermediate package in `native52/attack71` reuses this executable with the packaging scripts from the compact Attack dialog commit. Only `unit_preview_pane.cfg` and `unit_attack.cfg` changed among 20,677 files. The revised resource digest is `7b4357b8eb6092b1490ba17c56f8d969dde49b01ee5e6521756824cbe35dff3e`. See its `package-audit.json` for exact source hashes.
- The latest unsigned package in `native52/attack72` keeps the same executable. Moving Close into the Damage Calculations header changed only `data/gui/window/attack_predictions.cfg` from `attack71`. The 20,671 resources have digest `474d309dc3cf79116837cf04d79b8f00f3e5da2997073e8c8053ed268800d2b3`. Its `package-audit.json` pins all inputs changed since `676556895d5`.
- Private evidence is under `logs/ios-review-20261224`. See `native52/device66` for the build, `package-audit.json`, `floor-linked.json` and `scale.disasm`. See `native53` for the failing and passing scale checks. The older work-root builds and defaults remain unchanged.

## Completed work and limits

[Detailed handoff through the screen-scale fix](https://github.com/ahibbert/wesnoth-revival/blob/03315d9592e06aecfab128fdd29a14afc470450c/HANDOFF.md) includes the reproduction steps, evidence paths and comparison points.

- The first 31 reviewed commits through `4ecdf5897e5` covered recovery, failed saves, lifecycle, touch controls, tutorial, local file handling and packaging. Keep the `1d6ad99bdb` headless guard in `src/theme.cpp` and the round-10 default paths `build-ios` and `dist/Wesnoth.app`.
- A controlled Two Brothers victory transferred 305 gold and Brent to The Chase. Synced recall and reload preserved his identity, traits and stats with 285 gold left. Leader defeat passed in the opening scenario on Mac. The legal-action opening victory below used a turn-four retry.
- The phone sidebar now separates unit values and terrain reports. Both attack rows fit the tested Arvith case at 100% and 150%. The scrollable report shows complete details. Actions follows selection and the map menu follows the pressed hex. Five private host runs covered allied, empty, enemy, shrouded and Actions cases without changing the selection. Physical holds, translations, conditions and spectator views remain open.

## Save and campaign checks · 24 December 2026

[Detailed results and test paths through the engine fix](https://github.com/ahibbert/wesnoth-revival/blob/051e2ea9286c5255c2f005f9f4527055a2ea86ba/HANDOFF.md) include the earlier failures, independent reviews and limits.

- Local conflict tests preserve divergent saves, defer placeholders and report partial transfers. Eighteen cases and five timing checks passed in isolated folders. Keep the bridge inactive pending coordinated access, recovery, deletion and account tests. No cloud transfer has been demonstrated.
- Six host checks covered requests for light combat feedback. Ten field geometry cases and a host probe covered keyboard placement, chat resize and modal isolation. Check hits, misses, the opt-out, typing, dismissal, rotation, composition and real keyboards on both devices.
- Exact content triples remain unique through campaign expansion and reloading older saves. Missing version fields retain a known minimum without dereferencing an empty optional. The AI now retains identity without selecting a new algorithm. Before the engine fix, three reloads grew the plain C++ engine count from one to four per side. Clean and affected fixtures now retain one. The named C++ and Formula engines kept their IDs and order. First-match lookup of duplicate IDs was verified.
- In a deterministic Mac run of The Chase, uninterrupted and resumed play matched on 29 replay commands, 18 units, gold and 140 RNG calls at turn three. The strict comparison also matched AI configuration after the fix. An idle turn-two resave reorders engine blocks relative to other tag types. The strict comparator still reports that discrepancy. Same-type order is preserved. Check custom content and later turns separately.
- Two additional Mac runs used the original randomness setting. Each retained its own 17 replay commands, unit identities, HP, XP, facing, locations, gold and objectives on a fresh turn-two reload. Each continued through enemy combat to turn three with 34 commands. The two recordings differ from one another. In both pairs only cross-tag AI ordering differed in the strict comparison. All children of each tag type retained their order and contents. See `logs/ios-review-20261224/normal63/report.json`. Human turns used a test hook to request End Turn.
- At 1024×540 with 100% and 150% text, Cancel kept eight veterans and 305 gold. Recall placed Brent at (8, 50) and a fresh process retained him, 285 gold and one recall command. The Chase showed identical objective text after loading carryover and a full save. At 150% two simulated swipes exposed the last hint and Close returned to play. These Mac tests used the phone layout, a supplied hex and menu invocation, then SDL events on the rendered controls. Hardware taps, toolbar entry and iOS scrolling remain open. See `dialog64` and `sidebar47/profiles/d64{obj2,obj5,big3,can1,big2,yes1,yes2}` under the private evidence root.
- Dismiss now requires confirmation for every unit on iOS. The unmodified dialog removed a nonloyal level-one Brent at 7/42 XP even when the player then closed Recall with Cancel. In the Mac probe with the iOS branch enabled, No preserved the entire roster and replay at 100% and 150%. Yes removed only Brent and appended one disband command. Both retained 305 gold. The loyal warning and desktop behavior passed separately. See `ios/tests/check_recall_dismissal.py`, private `dialog64/native65.o` (iOS 17 Release compile), `dismiss65review.final` and `sidebar47/profiles/d64{refuse65,direct65,no65,yes65,largeNo65,largeYes65,loyal65,desktop65}`. Check physical target spacing and translations.
- In ten further Mac runs, the last entry in the stored roster was Magrid. The lowest rendered row was Hann. The probe checked his name and row position, scrolled with simulated finger events, then selected him with mouse events. At 100% and 150% the last row needed two swipes at 1024×540 and one at 1024×768. All seven confirmed recalls across both veterans reloaded with 285 gold and one recorded recall. Three Cancel runs kept eight veterans and 305 gold. These sizes use a host renderer. Verify real iPad layout and finger input separately. See `sidebar47/profiles/d64hann67*`, `d64last67*` and `profiles/reload*`.
- Private evidence under `logs/ios-review-20261224` includes `cloud54`, `haptics55`, `keyboard56`, `content57`, `content58`, `facing59`, `identity60/matched.json`, `turn61/continuation.json`, `engine62` and `engine62trace.log`. Use `ios/tests/check_snapshot_reload.py` for full immediate resaves. Do not use a carryover-only save as a full snapshot.

## Campaign outcomes · 24 December 2026

- In Rooting Out a Mage, the test clicked End Turn and confirmed each empty turn. Enemy attacks killed Arvith on turn 13 in a clean 150% run and turn 10 after reloading a turn-eight save at 100%. Both showed his last words and Defeat. Screenshots show End Scenario, which returned to the title screen. At 150% the two-line label sits close to the button edges. Check translations, finger accuracy and truncated sidebar labels on hardware.
- Each later autosave retained the earlier replay commands. The last pre-defeat saves had 277 commands including 39 attacks and 175 including 24 respectively. A first capture hit its time bound on turn nine and its indexing script failed. Only a verified copy of its turn-eight autosave was reused. The two completed runs used faster display preferences, SDL mouse input and the Mac phone layout. No units or outcomes were forced. The test launched the campaign or save directly. See `dialog64/report69.json`, `dialog64/verify69.py` and `sidebar47/profiles/d64defeat69{a,b,c}`.

- A separate Mac run used legal map destinations, SDL mouse clicks, the default weapon in the Attack dialog and automatic camera positioning. The test used fast display settings and no delays. The first two combat attempts lost Arvith on turns four and five. Restoring the unchanged turn-four autosave at 150% text yielded victory on turn five. Tarek killed Mordak. End Scenario led into The Chase. No side changed controller. The 127-command replay includes 39 player moves and 11 player attacks. It keeps the exact command prefixes from turns one through five. Playback remains a separate check.
- The victory report showed 72 gold plus a 208 early finish bonus. The next scenario received 112 in addition to its 180 base. All nine player survivors kept their identities. Tarek rose from 11 to 27 XP and joined Arvith on the map. Seven veterans remained in reserve. See `dialog64/verify70.py`, `dialog64/report70.json` and `sidebar47/profiles/d64win70{d,e,f}`. The first three probe attempts failed while the test was tracking camera movement during animation. The corrected observer waits for player input.
- **Combat readability.** Tarek against Mordak at 1024×540 and 150% text reproduced a 143-pixel row in a 61-pixel viewport with Attack visible and hit chances hidden. The packaged iOS layout puts Profile below each portrait and keeps Damage Calculation, Attack and Cancel on one row. Combat rules, desktop layouts, strings and widget IDs are unchanged. The same test now shows the entire 143-pixel row, including 40% to hit and 60% retaliation.
- The Mac software renderer passed the selected weapon, retaliation and five controls at 1024×540 with 100%, 125% and 150% text, plus 1024×768 and 1434×660 at 150%. In the short 150% case, two synthetic swipes exposed the sword instead of the lance. Damage Calculation opened. The first attempt to press Close without scrolling failed because the button was below the viewport. One upward swipe revealed it. Closing and cancelling left Arvith on his original hex at 34 HP with an attack available. Check discoverability, translations, longer weapon specials and actual fingers on both devices.
- See private `dialog64/report71.json`, `sidebar47/profiles/d64switch71b/frames`, `attack71review.final` and `tmp/{touch-text,package-safety}-final.log`. The before case failed with exit 109. The revised layout, input drift and packaging fixtures passed. The independent review found no blocker in the four-file change.

- **Damage Calculations.** Close now sits beside the title on iOS. Its top edge moved from y=539 to y=18 in the 540-pixel window at 150%. The old package failed the first-open check with exit 119. A new grid regression test caught an invalid first draft before packaging. Nesting the header fixed it. All five settings above passed the initial hit test, both HP graph checks, return to the selected sword and Cancel with Arvith still free to act. At 150% the short window still scrolls slightly. All values in this example were visible. Close can move with the page during scrolling.
- See `dialog64/report72.json`, `sidebar47/profiles/d64{base,short}72/frames/predictions.png`, `tmp/pred72-grid-*.log` and `pred72review.final`. The ten-file transform and default package fixtures passed. These runs used the Mac renderer and synthetic events. Verify long translations, extra damage modifiers and physical touch separately.

## The original 35 differences

The original comparison used two routes into The Chase. A campaign transition goes through `connect_engine`. A campaign start save writes carryover and reconstructs the level on load. The following classifies all 35 differences in that fixture. No other campaign or multiplayer equivalence is implied.

| Count | Finding | Remaining check |
|---|---|---|
| 4 | Three repeated content descriptors and list length. Fixed on read and merge. | Verify a player upgrade on iOS. |
| 10 | Five units differed in both snapshot and replay start. Unspecified facing uses a separate process generator. Full reloads preserved saved directions. | Check replay presentation. |
| 5 | Three replay sides and two AI snapshot sides lacked generic fallback objectives. The authored human objectives survived. | The Chase matched in English on Mac. Verify other scenarios and iOS layouts. |
| 14 | Each section differed on one local player field and three faction ID and name pairs. Staging fills these fields. A direct rebuild left them empty. | Check online reservations, scripts, formulas and visible labels before deciding whether to change this. |
| 2 | The Lua save hook iterates persistent tags with `pairs`. Nine isolated saves kept identical item, item counter, used-item and objective payloads while their sequence varied. | The Chase item test passed for three orders. Check visually after sighting side three and verify real pickups elsewhere. |

The Chase places scenery at (10, 1). The signpost has no pickup event. Sighting side three reveals that part of the map. Twelve isolated Mac runs used three saves with different tag orders. Each started with one unnamed signpost. A Lua probe added a box and barrel there, removed the box and added a chest. The surviving item order, IDs, next ID, used-item data, and objectives matched between the uninterrupted and reloaded paths and after another reload. The original replay commands stayed unchanged. This checks the item API and saved data. It does not cover visibility, scripted pickups or other campaigns. See `dialog64/report68.json`, `dialog64/controller-j.inc`, `dialog64/verify68.py` and `sidebar47/profiles/d64item68*` under the private evidence root.

## Plan and next work

1. Continue The Chase from the verified first turn in `d64win70f`. Track party continuity, objectives and an unmodified save through the remaining scenarios. Keep scripted state checks separate from end-to-end play. Refresh the separate simulator build. Recheck phone and tablet controls, conditional status, translations, spectators and both tutorial parts.
2. Retain online play, cloud, downloads and the editor. Test touch navigation, interrupted operations, offline errors and recovery without risking existing saves. Record consequential interaction choices here.
3. Continue long-campaign carryover, missing-content handling and the remaining checks in the table.
4. Recheck the release configuration and source package. Test cold launch, live return, termination, upgrades, offline play, interruptions and sustained performance on agreed hardware. Run fresh new-player and returning-player reviews on one unchanged candidate.

## Blockers and decisions

Hold for qualification. The five scope decisions are settled in the note below. Simulator discovery timed out. The unchanged simulator process was still outstanding after 34 hours at the last passive check. Device access and owner approval for feel and readability are outstanding. Do not install over an owner app, interrupt live play or submit a release. The switcher-only iPad issue remains parked. The separate squad add-on stays local and outside this work. Preserve its settled design and never add a remote.

## Coordination

Re-read this file and Git history before starting. Use one writer in this tree and integrate incoming commits without rewriting history. Use a login shell and direct Codex sessions under Aydin’s 23 December Wesnoth ruling. Keep private test profiles, saves and raw logs outside Git. Commit the handoff with each milestone and push the current branch through the established GUI route.

## Notes from Claude

Owner rulings (Aydin, 24 Dec): proceed with ALL five parked areas in scope for the revision — sidebar layout, online play, cloud, downloads, and the editor; none are dropped. Where a genuine either/or fork remains inside one of those areas, choose the option that best serves touch-first play, record the choice here, and keep moving rather than stalling for another ruling.
