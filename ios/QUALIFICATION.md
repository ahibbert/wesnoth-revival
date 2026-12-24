# iOS release checks

**Hold for qualification.** These numbers follow the 24 December assessment. The goal is an owner-reviewed candidate for iPhone and iPad. A host check or an unsigned build covers only the path described. Keep isolated test saves separate from owner data. See [the handoff](../HANDOFF.md) for the current revision, evidence locations and decisions.

## Progress and continuity

| ID | Evidence so far | Next check |
|---|---|---|
| 01 | Mac recovery opened gzip, bzip2 and plain saves. Title-screen Load opened a real campaign autosave in 11 host runs with single or mixed save lists. Declining deletion and cancelling preserved all four files. Loading a scenario start enabled difficulty selection and preserved the campaign through the guard’s first choice. | Terminate after a background save. Compare the restored turn, undo, units and gold on both devices. Confirm newer manual progress wins. |
| 02 | Local transaction and quiet-failure checks passed. | Inject low space, failed replacement and interrupted publication in a test container. Preserve the last good snapshot. |
| 03 | AI and Recruit use a pre-action checkpoint. Host checks covered both paths. | Interrupt combat, story, dialogs, recruit, enemy turns and replay. Compare the next action after restart. |
| 04 | Seven Continue, seven pending-recovery, four stale-index and nine confirmation cases passed on Mac. | Tap through title recovery with missing content, damaged saves and a newer manual game. |
| 05 | Cloud is retained. Device build 4 uses the local path. Store signing strips wildcard entitlements. | Verify a supported container and explicit entitlements separately, then transfer phone to tablet and back. Never infer transfer from live resume. |
| 06 | Isolated tests preserve divergent files, defer placeholders and report partial copies. The bridge is still inactive. | Provide explicit conflict copies, coordinate transfers and verify cancellation, deletion, account changes, retries and recovery isolation before activation. |
| 07 | The iPad switcher-only launch issue remains parked by owner decision. | Keep separate from ordinary launch. Reopen only on owner instruction or evidence of ordinary launch impact. |
| 08 | Device and simulator packages have been built. Neither establishes a launch. | Verify normal cold start, live return and process-death recovery separately, including offline use. |

## Controls and first play

| ID | Evidence so far | Next check |
|---|---|---|
| 09 | The iOS replay toolbar fits nine controls across one to three rows. At 800×540 and 150% text with a 150 px inset the Mac test exercised all commands and restored a 558×428 live map. Baran’s attacks fit at 800×540 and 1024×540. Both menus retained full details. At 150% text the 800×600 replay kept the weapon special and the 1434×660 replay kept the heading too. The tablet replay drill exercised nine controls at 1024×720 and 150% and restored a 748×642 live map. | Recheck full playback on the revised theme. Check spectator views, additional attacks and specials. Check both orientations, translations, map visibility and physical targets. |
| 10 | The iOS safe-area getter compiles. | Measure usable targets against both landscape insets on each device. |
| 11 | The phone HUD now separates the minimap and actions from unit reports. Eight live host layouts from 800×540 to 1434×660 showed two attack rows for Baran and Arvith. Earlier Attack checks covered switching weapons, closing predictions and cancelling at five settings. At 150% text the new tablet layout fit both units’ reports in five Mac render sizes from 1024×720 to 1366×1024. All six minimap toggles responded at their centers and edges at two sizes. | Resolve clipping in tablet windows below 1024×720. The original layout clipped at 1024×600 and 1024×719. Check other units, specials, statuses, translations, spectators, touch targets and End Scenario. |
| 12 | Host renders covered recovery prompts and tutorial hero choices. | Exercise sheets, scrolling, dismissal, keyboard overlap and iPad sizing independently. |
| 13 | Pinch conversion passed viewport boundary checks. | Verify focal point, limits and zoom persistence on glass. |
| 14 | Release and cancellation passed 32 base and 138 extended touch checks. Map details preserve selection. | Verify tap preview and confirmation, instant move, drag, long press, interruptions and multi-touch without duplicate orders. |
| 15 | Host checks cover field placement, chat resize, idle fields, modal isolation and ten coordinate cases. | Type, edit, cancel, dismiss and return from save, search, chat and editor fields with software and hardware keyboards. |
| 16 | Both Tutorial hero choices reached a first-turn save and reloaded on Mac. | Complete both parts from a clean profile using the displayed touch instructions. |
| 17 | Local hosting, exit guidance and language controls have host checks. | Check every reachable desktop action and return route on phone and tablet. |
| 18 | Local file policy and opener route tests passed. | Verify UIKit link, copy export, cancellation, missing destinations and offline errors. |

## Scope and playthroughs

| ID | Evidence so far | Next check |
|---|---|---|
| 19 | Owner retained the sidebar, online play, cloud, downloads and editor. | Exercise every menu entry and alternate entry. Create, edit, save and reopen a map by touch. |
| 20 | Online and community content remain unqualified. | Check trust, login, disconnect, reconnect, moderation, interrupted downloads, removal and saves with missing content. Use isolated or explicitly authorised endpoints. |
| 21 | Seventeen campaign openings reached first-turn Mac saves. A controlled Two Brothers victory carried gold and roster forward. At 1024×540 with 100% and 150% text, Recall preserved Brent through a reload and Cancel preserved the roster and gold. Dismiss now asks on iOS even at low XP. Both answers passed host save and replay checks. The last sorted row was reachable at both scales and two heights. A clean game and a resumed game reached leader defeat, End Scenario and the title screen. A turn-four retry won through map clicks and combat. Nine survivors entered The Chase with 292 gold. Six paid recalls survived the next autosave. After three defeats, a turn-14 victory carried 282 gold and eight playable units through the Guarded Castle opening. The 332-command replay preserved all 14 autosave histories. Guarded Castle ended in rescue and victory on turn 15. The next save matched 144 bonus gold and seven survivor IDs and XP values. The linked beginner run finished Return to the Village on turn 12, reached both journal pages and returned to title. A restart with the saved preferences displayed the bronze laurel. The clean control had none. The iOS credits layout now fits all seven Two Brothers pages at 150% on 1024×540 and 1366×1024 host layouts. Timed completion, Skip and Esc returned to title and preserved EASY completion. | Check longer and translated credits, replay controls, target spacing, physical scrolling, timeout defeat, an entire short campaign, a long campaign checkpoint and each advertised opening by touch. |
| 22 | The final Village replay played to victory on the host. All 518 command positions, 12 gold balances and 253 on-map unit records matched. Mac checks also covered earlier saves, undo and redo. Three unique descriptors survive. Fresh scenario setup varied NPC direction. The full Mac reload preserved facing and objectives. AI identity survives initialization. Two deterministic enemy turns matched on commands and units. Repeated loads retain one default C++ engine and preserve named engines. Two ordinary-randomness runs kept all 17 replay commands across reload and reached turn three. The Chase showed the same objective text from carryover and a full save. Two restarts from turn five preserved the first 107 commands through the subsequent autosaves. Three tag orders retained the same signpost and item operations in 12 Mac runs. | Check visible scenery and ordinary pickups. Review the idle turn-two cross-tag ordering difference. Check other scenarios, faction, player fields and child order. Test upgrades of real progress and a fresh-process reload on device. |
| 23 | AI checkpoints serialize a full save. Device cost is unmeasured. | Compare cold launch, Continue with 200 saves, combat, AI, save time, pan and zoom, memory, heat and storage through a 45-minute session. |
| 24 | The full unit and terrain reports are available in the scrollable details dialog. Long terrain and trait text still shortens on the phone at 125% and 150%. Tablet minimap targets grew from 25 to 48 logical pixels on each side. Physical touch size remains unverified. | Check long labels, contrast, accessible alternatives, scaling, color cues and readability with the owner. |
| 25 | The new light impact bridge passed six host checks. Physical feedback remains unverified. | Check opt-in haptics, silent mode, headphones, interruptions, mixing, volume and preference persistence. |

## Distribution and acceptance

| ID | Evidence so far | Next check |
|---|---|---|
| 26 | Local qualifications reuse 1.18.8 (4). Unsigned arm64 Release from `63a7c33da8c` passed 598 steps. Its three replay objects matched the targeted iOS 17 builds and the other 591 objects matched `86ebd4c3f21`. All 20,671 runtime resources matched the previous credits package. See the handoff for UUID and digests. | Assign the authorised distribution build its own identity. Reconcile source, assets, configuration and symbols. |
| 27 | A pinned offline restore built successfully at an earlier revision. | Reproduce the exact final source package, including Lua, overlays, tools and licences, with no private inputs. |
| 28 | Earlier inspection found file and timing imports and no privacy manifest. | Trace actual uses in app and dependencies, review data handling and verify declarations against the finished product. |
| 29 | Rights and distribution review remains open. | Confirm licences, notices, names, credits, unofficial status and free distribution for the final assets and source. |
| 30 | Packaging safety and default paths have fixture coverage. | Preserve signing boundaries, recovery products and symbols. Keep existing beta follow-up separate. No release submission is authorised here. |

Repeat affected checks after a change. Before recommending acceptance, resolve every serious issue and record the owner’s disposition of lesser issues. Obtain two clean reviews of the same build from fresh and returning players, then the owner’s assessment of feel and readability on both devices.
