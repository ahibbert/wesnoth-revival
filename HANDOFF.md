# Wesnoth Revival

- Codex thread `01a2a47f-ed95-7a73-941a-a63ad64924dc`
- Working directory `/Volumes/Mac-Development/MacMini/wesnoth-revival/src`
- Branch `revival/1.18.8-ios` on `github`

## Revision goal

Prepare an iPhone and iPad candidate for owner acceptance. Keep Wesnoth’s rules, art, campaigns, save compatibility, credits, unofficial status and free distribution. Preserve tap preview and confirmation, instant move, zoom and live resume.

## Current qualification · 24 December 2026

**Hold for qualification.** [The release checklist](ios/QUALIFICATION.md) tracks all 30 assessment items and the remaining work. Earlier observations apply only to the paths and builds tested. Device installs, capability changes and submission require separate authority.

The latest unsigned **1.18.8 (4)** device build is from `e05bda8ec9b`. All 598 Release steps passed. UUID `490BDB48-018C-391F-9055-D30B6DB64674`, executable SHA-256 `3bc4c6750e4bdfcfb6d8929269b9f84cb1f07901b2567efdbbab8c8705f54365`. The bundle declares iOS 17.0, both device families and both landscape orientations. No device run or simulator launch has been established.

- The new build includes all three save fixes and uses the same 79 checked libraries as the previous build. All 3,822 release objects target arm64 iOS 17.0. The executable is the only change across 20,677 bundle files compared with the build from `3449cff9802`. The 20,671 runtime resources have digest `db9cd00c9620fa9c510959c9ca54950ea93e0fc1aef62444cb44cba2f49d3bd9`.
- The revised iOS screen-scale call preserves UIKit’s floating-point result. Both iOS SDKs failed the warning check before the fix. Device, simulator and Mac checks passed afterwards. The actual Release object matches the independently checked arm64 instructions. Verify the displayed DPI on hardware. Screen enumeration remains deprecated.
- The compiled iCloud directory getter returns an empty string. The download function returns immediately. The opt-in feedback call now links to UIKit. Physical feedback remains unverified. The signing documentation now separates profile keys from actual transfers.
- Private evidence is under `logs/ios-review-20261224`. See `native52/device60` for the build, `package-audit.json`, `floor-linked.json` and `scale.disasm`. See `native53` for the failing and passing scale checks. The older work-root builds and defaults remain unchanged.

## Completed work and limits

[Detailed handoff through the screen-scale fix](https://github.com/ahibbert/wesnoth-revival/blob/03315d9592e06aecfab128fdd29a14afc470450c/HANDOFF.md) includes the reproduction steps, evidence paths and comparison points.

- The first 31 reviewed commits through `4ecdf5897e5` covered recovery, failed saves, lifecycle, touch controls, tutorial, local file handling and packaging. Keep the `1d6ad99bdb` headless guard in `src/theme.cpp` and the round-10 default paths `build-ios` and `dist/Wesnoth.app`.
- A controlled Two Brothers victory transferred 305 gold and Brent to The Chase. Synced recall and reload preserved his identity, traits and stats with 285 gold left. The normal Recall dialog and ordinary victory remain open.
- The phone sidebar now separates unit values and terrain reports. Both attack rows fit the tested Arvith case at 100% and 150%. The scrollable report shows complete details. Actions follows selection and the map menu follows the pressed hex. Five private host runs covered allied, empty, enemy, shrouded and Actions cases without changing the selection. Physical holds, translations, conditions and spectator views remain open.

## Save conflicts · 24 December 2026

The iCloud bridge remains inactive. The latest unsigned device build includes the merge safeguards. In isolated folders, the old directory merger silently replaced the older of two different saves, ignored equal-time differences and counted failed transfers. The revised merger compares contents first. Conflicts leave both histories in place. A placeholder defers the batch and requests materialization. Each new file publishes exclusively. If a later file fails, the status includes the number already copied.

Seven of eight baseline wrapper cases failed before the change. All eight and ten additional cases now pass. Three of four flush-time changes failed in the first repair. A fifth test exposed an in-place change to the same staged file. All five now pass, including replacement of the source or staged file. The standalone C++ checks passed with and without assertions, and the actual filesystem source compiled with the arm64 iOS 17 Release flags. See `logs/ios-review-20261224/cloud54` for `before.log`, `complete.log`, `complete-edges.log` and `flush-{before,inplacebefore,complete}.log`.

The transfer is atomic per file. Earlier completed copies remain on a partial failure. A stale stage stops the next scan. Keep the bridge inactive until file coordination, conflict resolution, interrupted transfers, deletion and account changes are handled. The directory tests simulate the platform boundary. They do not qualify cloud use.

## Opt-in combat feedback · 24 December 2026

The prior device executable called a function containing only a return instruction. The new iOS-only UIKit bridge requests a light impact on the main thread while the app is active. The preference remains off by default. The attack display still requires a hit. The cloud and geometry branches were left unchanged.

`python3 -B ios/tests/check_haptics.py` runs six main-thread and worker-thread requests on the Mac with a UIKit stand-in. These passed, including inactive and background cases. The real bridge compiled for both iOS 17 SDK targets and the Mac retained the inert function. See `logs/ios-review-20261224/haptics55`. The complete device link passed the object and binary checks. Confirm an actual hit, miss, opt-out and interrupted battle on hardware.

## Keyboard placement · 24 December 2026

The latest device package includes the keyboard change. All three field objects reference the input area and the SDL text rectangle setter. A deliberate tap now sends the field bounds to SDL in window points before presenting the keyboard. Layout and origin changes follow the field that requested the keyboard. Composition uses the full field on iOS. Chat, search and command input use the floating box’s final location. The game refreshes that location when the display rebuilds its layout, without starting input again or taking over from a dialog.

The original field tap, field layout, chat open and chat move cases all passed an empty or stale rectangle to SDL. A first revision let an idle field take over. A second revision lacked a caller after chat resized. The final host fixture covered all three regressions. The resized chat bottom changed from 407 to 377 points. `ios/tests/check_keyboard_rect.py` exercises ten geometry cases and checks the call sites. All four affected translation units compiled for Mac and arm64 iOS. AI, Recruit, touch and recovery fixtures passed. Local evidence is under `logs/ios-review-20261224/keyboard56`. Check real keyboard avoidance, dismissal, composition, rotation, hardware input and chat with a modal on both devices.

## Campaign content descriptors · 24 December 2026

The prior Two Brothers boundary comparison included three duplicate content rows and the resulting list length change. The revised reader and requirement merger preserve the first occurrence of each exact ID, name and type within one add-on. Distinct entries keep their order. The current unsigned package includes this fix.

The focused native test failed 24 checks before and passed afterwards. Repeating the three requirement updates four times grew the original list to 15 and the duplicate fixture to 18. Both stay at three after the change. Two isolated Mac observers linked the old or new settings object against the same host inputs. The original scenario transition wrote six entries. The revised transition and a fresh load of the older six-entry save each wrote three. The original fixture stayed intact. Brent’s recall and fresh reload still passed with 305, 285 and 285 gold and one recall command.

The observer outputs also differed in unit facing. No full save-equivalence claim is made. See `logs/ios-review-20261224/content57` and `boundary57{old,new,legacy,recall,reload}.json`. The focused test is `ios/tests/revival_addon_content_test.cpp`, linked against the game libraries with optional isolated gzip fixtures.

## Required add-on versions · 24 December 2026

A second required entry could omit both version fields and trigger a read of an empty optional when a minimum was already known. The merger now retains that minimum and still promotes the add-on to required. A supplied version remains the fallback when the minimum is missing.

A private checked build substituted the throwing accessor for the single incoming optional read. The baseline raised the expected exception. Both the checked build and the normal production code passed the expanded native regression after the guard, including serialization, repeated unknowns, fallback, a lower minimum, an optional higher minimum and the two campaign fixtures. The changed object compiled for arm64 iOS 17. See `logs/ios-review-20261224/content58`. The updated device link passed.

## The Chase reload comparison · 24 December 2026

Three isolated starts of the same carryover save with the same Mac observer differed by six and five unit directions from the first run. All used the same game seed and 110 calls. A fresh process loading the first full snapshot preserved every direction, unit identity and objective across 18 replay-start and 17 snapshot units. The previously recalled save showed the same stability. Missing facing calls the process generator directly in `src/units/unit.cpp`. The deterministic game context replaces a different pointer. Leave that rule intact.

The historical 35 differences compared a campaign transition with a rebuilt scenario start. The four descriptor differences have a regression fix. Ten facing differences concern newly created units. Five objective differences concern generic defaults on three replay sides and two AI snapshot sides. The authored human objectives survived. `playcampaign.cpp` runs the connection setup on transition and `scenariostart_savegame` omits the starting position. A later rebuild can skip the default inserted by `mp::initial_level_config`. Check the objective display during play and replay. The 14 faction and player fields and two child-order changes still need review.

A separate full snapshot reload lost all three AI IDs, descriptions and ranks, and blanked three replay log IDs. No AI behaviour change has been established. See `logs/ios-review-20261224/facing59`, observer reports `facing59{a,b,c,reload}.json` and the earlier recall pair. The Mac observer linked the updated settings object with private host inputs. It is not the iOS binary.

## AI identity after reload · 24 December 2026

The holder now keeps the AI ID, description and rank separately from its executable configuration. A selected definition takes precedence. The fallback reads a single staged AI with a nonempty ID and no algorithm override. It never selects an algorithm. This change is in the game engine only. The separate add-on remains untouched.

Two isolated Mac runs of a full The Chase snapshot lost nine fields and three replay log identifiers before the change. The new `ios/tests/check_snapshot_reload.py` passes on immediate save and on save after initializing all three AIs. Initialization expands the AI configuration, so the second comparison uses `--initialized-reference` with the corresponding older engine run. Both retained the expected AI configuration, replay commands, game RNG, facing and objectives. Eleven extracted helper checks passed, including an explicit selection and ambiguous input. The manager compiled for arm64 iOS 17. No AI turn was played in this comparison. `logs/ios-review-20261224/identity60/matched.json` records the verified common input, four binaries, outputs and comparison commands.

## AI turns and reloads · 24 December 2026

A private host observer requested end turn on the human side. A copy of the same The Chase snapshot used deterministic mode. The original and revised AI holders each played twice into turn two. All four runs matched on 15 replay commands, including one recruit, five moves and an attack. The results also matched on all 18 units, the runtime AI configuration apart from labels, gold and RNG. Five uninterrupted and resumed runs into turn three matched on 29 commands, all units, stages, aspects, side gold and 140 RNG calls. These checks cover one scenario and skip the touch End Turn dialog.

The strict immediate-reload check on turn two reported moved engine blocks on sides 2 and 3. Engines, stages and aspects are consumed separately. Their order within each type was stable. A subsequent enemy turn after reload added a second plain C++ engine to each active side in both versions. The follow-up below resolves the duplicate engine in this case. Private evidence is in `logs/ios-review-20261224/turn61`, including `results.json`, `continuation.json` and `review.md`.

## Repeated engine entries · 24 December 2026

An instrumented Mac run showed that the first plain C++ entry created its dispatch engine and then parsed a second copy. Three active reloads grew each side from one to four C++ entries. The loader now reuses the anonymous default for the exact two-attribute descriptor with no children. Older duplicates normalize when the AI initializes. Named entries still take the ordinary parser path. A separate fixture exposed lost engine IDs during serialization. The base serializer now keeps nonempty IDs. IDs already missing from older files cannot be inferred.

The existing strict `ios/tests/check_snapshot_reload.py` failed on all three sides before the fix. It passed after three reloads of the clean fixture and three reloads of the four-copy fixture. Two named C++ entries and a named Formula engine kept their IDs and order over two reloads. An instrumented probe resolved all five engine lookups in order. A second test gave two entries the same ID and confirmed that the first match still wins. Direct play and resumed play matched through turn three, including the AI configuration and all replay commands. Both files compiled for arm64 iOS 17. This comparison used deterministic mode and the same private host harness. The earlier idle turn-two save still has a cross-tag ordering difference. The strict checker remains unchanged. Evidence is under `logs/ios-review-20261224/engine62` and `engine62trace.log`.

## Plan and next work

1. Refresh the unsigned package for the engine changes. Check faction, player and item-order differences. Refresh the separate simulator build. Recheck phone and tablet controls, conditional status, translations, spectators and both tutorial parts.
2. Retain online play, cloud, downloads and the editor. Test touch navigation, interrupted operations, offline errors and recovery without risking existing saves. Record consequential interaction choices here.
3. Continue ordinary combat, victory, defeat, long-campaign carryover, missing-content handling and the 35 round-trip differences. Check the Recall dialog through the normal interface.
4. Recheck the release configuration and source package. Test cold launch, live return, termination, upgrades, offline play, interruptions and sustained performance on agreed hardware. Run fresh new-player and returning-player reviews on one unchanged candidate.

## Blockers and decisions

Hold for qualification. The five scope decisions are settled in the note below. Simulator discovery timed out. The unchanged simulator process was still outstanding after 33 hours at the last passive check. Device access and owner approval for feel and readability are outstanding. Do not install over an owner app, interrupt live play or submit a release. The switcher-only iPad issue remains parked. The separate squad add-on stays local and outside this work.

## Coordination

Re-read this file and Git history before starting. Use one writer in this tree and integrate incoming commits without rewriting history. Use a login shell and direct Codex sessions under Aydin’s 23 December Wesnoth ruling. Keep private test profiles, saves and raw logs outside Git. Commit the handoff with each milestone and push the current branch through the established GUI route.

## Notes from Claude

Owner rulings (Aydin, 24 Dec): proceed with ALL five parked areas in scope for the revision — sidebar layout, online play, cloud, downloads, and the editor; none are dropped. Where a genuine either/or fork remains inside one of those areas, choose the option that best serves touch-first play, record the choice here, and keep moving rather than stalling for another ruling.
