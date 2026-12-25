# Wesnoth Revival phone interface — design proposal

**Status:** design proposal; no implementation in this pass.\
**Scope:** iPhone-sized displays in portrait and landscape. The current iPad and desktop layouts remain unchanged.\
**Approval gate:** Aydin approves this design before implementation begins.

## Why this redesign

Aydin’s build 6 verdict was: “Functional but looks very weird, and once you go into drop down it's very difficult to use.” The supplied screenshot shows the desktop Actions menu, including keyboard shortcut labels, open over the map while the permanent right sidebar remains in place. The phone map is boxed into the remaining area and the menu is a long, small-text list.

Reference: [build 6 iPhone screenshot](aydin-build6-phone.jpg). It is evidence of the current layout and problem statement, not a target mockup.

## Design principles

1. Give the map the full screen canvas. Information and controls appear temporarily around the map and never reserve a permanent sidebar column.
2. Put the next useful action within a thumb’s reach. Targets are at least 44 pt high and wide, with visible spacing, text labels, and accessibility names.
3. Reveal commands from selection and game state. Do not show keyboard shortcuts in the phone interface.
4. Keep Wesnoth’s existing rules, art, campaigns, save/replay behavior, and action semantics. This is a new presentation and input layer, not a gameplay redesign.
5. Choose layouts from usable screen dimensions, orientation, and safe-area insets. Phone classification already exists in `src/display.cpp`; iPad and desktop continue using their existing theme path.

## Layout by orientation

### Portrait

```text
┌ safe area ──────────────────────────────┐
│ Menu     Turn 1 · 40 gold · 6/14 · TOD  │  slim glance strip
├─────────────────────────────────────────┤
│                                         │
│          full-width campaign map        │
│      pinch zoom · pan · tap a hex       │
│                            [minimap]    │  on-demand overlay button
│                                         │
├──────── contextual action tray ────────┤  only when relevant
│ [Move] [Attack] [Undo] ...              │  horizontal overflow, 48pt+
├──── dismissible selection card ─────────┤
│ [portrait] Arvith · HP 48/48 · XP 0/110 │  compact peek
│ MP 5/5 · defense 60% · [Details ▾]      │
├─────────────────────────────────────────┤
│ [Next Unit]                    [End Turn]│  persistent, 56pt controls
└─────────────────────────────────────────┘
```

The map remains behind transient overlays and uses the whole safe-area width. The selected unit card has compact and expanded snap states: the compact state shows portrait, identity and the most important values; the expanded state shows complete unit and attack details. A terrain selection uses the same card with a Unit/Terrain switch. Dismissal returns all available area to the map. The action tray sits above the card and contains only actions that apply now; it can scroll horizontally and does not become a second global menu. When there is no selection, the tray is absent.

The bottom navigation row remains reachable while the card is collapsed: Next Unit and End Turn have large labeled targets, with End Turn visually primary. The on-demand minimap opens as a dismissible overlay and closes without changing selection or map position.

### Landscape

```text
┌ safe area ──────────────────────────────────────────────────────┐
│ Menu   Turn 1 · 40 gold · 6/14 · income · TOD       [Minimap]   │
│                                                                  │
│                     full-width map                               │
│                                                                  │
│ [compact selected card] [contextual actions]          [Next Unit]│
│ [portrait · HP/XP/MP]  [Move] [Attack] [Undo]          [End Turn]│
└──────────────────────────────────────────────────────────────────┘
```

Landscape keeps the map full width and overlays a compact card and action tray along the lower edge instead of allocating a right rail. The selection card stays narrow while collapsed; a swipe or Details control expands it into a wide, shallow sheet. Next Unit and End Turn sit together in the lower safe-area corner, each with a 56 pt target. On shorter landscape screens the card and tray may stack; the map must retain a clear central play area and no control may sit under the sensor housing or rounded corners.

Both orientations preserve the current selection, camera, zoom, and pending action when the phone rotates. A sheet may resize or collapse across rotation, but must not silently commit/cancel a move or clear replay state.

## Component inventory

Every current top-bar, menu, sidebar, map-information and dialog element has an explicit phone destination. “Cut” means removed from normal phone play, with any development-only command intentionally unavailable there.

| Current desktop element | Phone replacement or disposition |
|---|---|
| Turn number / scenario turn | Compact status strip; tap opens the full status sheet. |
| Gold | Compact status strip; full current balance, income and upkeep in the status sheet. |
| Villages held / total | Compact status strip; complete count and ownership detail in the status sheet. |
| Unit count | Full status sheet; omit from the narrow glance strip when space is tight. |
| Upkeep | Full status sheet. Never truncate or merge its signed value with income. |
| Income | Compact strip when width permits; always in the full status sheet. |
| Time of day / lawful-chaotic modifier | Small icon/label in the strip; tap for full modifier and forecast details. |
| Multiplayer countdown / observer indicator | Compact only while active; detailed state in the status sheet. |
| Battery | **Cut from game HUD**; iOS owns device battery display. |
| Menu button | Large labeled button opens a full-height touch-first menu sheet. No desktop menubar. |
| Objectives | Menu sheet item and an in-scenario objective card; preserve existing objective text and completion state. |
| Achievements | Menu sheet item; touch-first list/detail view. |
| Status table | Menu sheet item; full-screen scrollable table, not a compressed popup. |
| Statistics | Menu sheet item; full-screen scrollable report. |
| Unit list | Menu sheet item; searchable roster list with tap-to-center/select. |
| Load / autosaves / load help | Menu → Saves. Full-screen save list, clear manual/autosave grouping, date/scenario metadata, confirmation for destructive actions. Help stays linked from the screen. |
| Save / save replay / save map | Menu → Save. Primary Save is prominent; replay/map export remain named secondary choices only when available. Preserve existing file behavior. |
| Quick replay / replay turn | Menu → Replay. Full-screen list with turn/scenario context. |
| Replay toolbar (play/pause, step, speed and exit controls) | Collapsible bottom playback tray with labeled 44 pt+ controls and a readable progress/turn indicator; the map stays full-width. Exiting replay returns to the same live state. |
| Chat log | Menu → History/Chat; full-screen readable transcript. |
| Preferences | Menu → Settings; grouped, scrollable touch rows and native keyboard for text entry. |
| Help | Menu → Help; full-screen searchable help, with links to the current screen’s relevant topic. |
| Start/stop network, surrender | Menu → Multiplayer, shown only when valid for the current session; surrender has explicit confirmation. |
| Quit / quit to desktop | Menu → Leave Game; labeled return-to-title/quit actions and explicit confirmation. No ambiguous small icon. |
| Actions button and dropdown | **Replaced** by the contextual action tray. The global dropdown and keyboard shortcut labels are removed. |
| Unit and Terrain Details | Selection card; selecting a unit or hex updates the card. A dedicated Details action opens the expanded sheet. |
| Planning Mode | Tray toggle only when planning is available; active state remains visible and the queued plan gets its own review panel. |
| Next Unit (`n`) | Persistent Next Unit button. Shortcut text `n` is not displayed. |
| Speak (`m`) | Contextual Speak button when a selected unit can speak; otherwise available from the unit card’s More actions. Shortcut text `m` is not displayed. |
| Recruit (`cmd+r`) | Contextual Recruit button while a keep and valid recruit state are selected; opens the recruit sheet. Shortcut text is not displayed. |
| Recall (`alt+r`) | Contextual Recall button while valid; opens the recall sheet. Shortcut text is not displayed. |
| Show Enemy Moves (`cmd+v`) | Map Analysis submenu, available when the command applies. No shortcut label. |
| Best Possible Enemy Moves (`cmd+b`) | Map Analysis submenu, separate labeled action and clear active state. No shortcut label. |
| Show/Hide Labels | Map Display overlay toggle; state is visible in the overlay. |
| Enter Command (`:`) | **Cut from normal phone play.** Developer/test builds may expose it only in an explicitly enabled Advanced section with a touch keyboard. |
| Undo / Redo | Context tray after a reversible action; disabled with an explanation when unavailable. These retain existing replay/action semantics. |
| Whiteboard execute all / execute action / delete / reorder / toggle / suppose dead | Planning panel and selected planned-action tray. Keep each operation, with confirmation where it removes a plan or changes execution. The debug-only Supposed Dead operation is **cut** from normal play. |
| Continue planned action | Context tray when a selected unit has a pending plan. |
| Recruit / Recall in a map context menu | Same recruit/recall sheets as above, enabled only at a valid keep/context. No duplicate desktop submenu. |
| Rename unit | Unit card → More → Rename, with a full-width text field and system keyboard. |
| Zoom in / out / reset | Pinch and double-tap map gestures; also provide labeled Zoom +, Zoom − and Reset in Map Display for discoverability and accessibility. |
| Terrain/unit description | Tap the map hex to show the terrain card; tap a unit to show its card. The current details command is an alternate route to the same content. |
| Create unit / change side / kill unit | **Cut from normal play.** Keep only in developer/test builds behind an Advanced/developer gate. |
| Delay/update shroud | **Cut from normal play.** These are scenario/developer operations, not player phone actions. |
| Terrain labels / clear labels | Map Display overlay; clear is a labeled action with confirmation if the operation is destructive. |
| Permanent sidebar background and reserved column | **Removed on phone.** The map owns the available canvas; card and controls overlay temporarily. iPad/desktop retain the existing sidebar. |
| Unit portrait, name, type, level, alignment, race, abilities and traits | Selection card: portrait and name in compact state; complete identity and descriptive fields in expanded state. |
| Unit vision | Expanded unit card → tactical details, including current vision where the engine exposes it. |
| HP, XP, MP, defense and status effects | Compact card shows HP/XP/MP and key status; expanded card shows all values, terrain defense and full status descriptions. Use text and color/icon together. |
| Attacks list | Expanded unit card lists every attack in a full-width row with name, damage × strikes, range and specials; selecting an attack opens the combat prediction/weapon sheet. |
| Terrain panel / coordinates / terrain defense | Terrain card with terrain name/art, coordinates, movement cost and defense for the selected unit. Without a unit, show terrain basics and explain which values are unit-dependent. |
| Minimap and layer switches | Minimap is an on-demand overlay. Keep touch-sized controls for terrain, units, villages, and color coding inside the overlay; retain layer state when it closes. |
| Next Unit / End Turn sidebar actions | Persistent bottom controls in portrait; lower safe-area corner controls in landscape. 56 pt minimum height, text labels and visible action/progress state. |
| Recruit/Recall dialogs | Full-screen touch-first sheets with large list rows, search/filter, cost and unit details, selection summary and a distinct confirm button. Placement remains on the map and uses the engine’s existing rules. |
| Attack / weapon-choice dialogs | Large sheet or full-screen choice list. Show both weapons’ damage, strikes, range, specials, chance-to-hit and predicted outcomes before confirmation. Never force a choice by tiny row taps. |
| Objectives, story dialogue and scenario choices | Readable full-screen story/dialogue cards with large choice buttons. Preserve WML text/order and all branching; no choice is hidden behind a hover or context menu. |
| Save/load, settings and help dialogs | Full-screen touch-first surfaces as described above; preserve existing save compatibility and settings. |
| Squad-RPG roster, recovery, camp choices and scenario-specific panels | Use the same full-screen list/card primitives: roster rows with condition and identity; recovery displays downed/Lost/recovering states distinctly; camp choices are large explicit cards. Keep campaign-specific text, rules and WML outcomes unchanged. |

## Core flow walkthroughs

1. **Select → move → attack → weapon choice → undo.** Tap a unit to select and open its compact card; reachable hexes use the existing map preview. A destination tap previews its path and costs; the tray exposes a labeled Move commit, with a deliberate second tap on the same destination as an equivalent route. This retains the current tap-preview/confirmation behavior. The existing Instant Move preference remains independent and keeps its current execution/animation semantics; the phone sheet adds no new move mode. After movement, the tray offers Undo while valid. Tap an enemy to preview attacks; choose Attack to open the weapon sheet, compare prediction and confirm. Undo remains available only if the engine says the action can be reversed. No desktop shortcut is shown.
2. **Recruit/recall from a keep.** Select the keep or tap Recruit/Recall in the contextual tray. A full-screen list shows unit art/name, cost, level, availability and a details pane. Confirming returns to the map with valid placement highlighted; tap a legal hex and confirm placement. Cancel returns to the same map location, selection and gold.
3. **End Turn / Next Unit.** Both remain persistently reachable at the bottom. Next Unit cycles using the existing command and centers the camera on the chosen unit. End Turn surfaces pending plans or required decisions before ending, then runs the engine’s normal turn transition. The label changes to End Scenario when the engine says that is the action.
4. **Menu, saves, settings and help.** Tap Menu for a full-height sheet with grouped Game, Saves, Display, Help and Session sections. Load/save and other dialogs replace the sheet with full-screen lists. Close returns to the same game state. Multiplayer-only and session-ending actions are shown only when valid, with explicit confirmation for surrender or leaving.
5. **Objectives and dialogue.** A scenario-start objective panel is readable without covering a desktop-style sidebar. Tapping Objectives later reopens the same content. Dialogue and branch choices use large vertically arranged buttons; the player can read the full text and select a branch without precision tapping. The underlying scenario/WML sequence is unchanged.
6. **Squad-RPG campaign.** The phone uses the common menu, card, list and dialogue surfaces, but campaign screens can add the squad-specific content they need: roster condition/recall state, downed markers, recovery timers, camp choice cards and story text. These remain scenario-driven; the phone layer changes presentation only.

## Feasibility against the current engine

The existing phone layout is `data/themes/default_phone.cfg`, generated from the desktop theme by `ios/make-phone-theme.py`. The current iOS selector chooses `DefaultPhone` for phone-sized displays and `DefaultTablet` otherwise (`src/display.cpp`). Theme WML supports anchored panels, map/status objects, menu/action definitions, alternate resolutions and partial-resolution edits. It can implement a better fixed phone composition and can remove or resize existing themed elements. It is not a stateful bottom-sheet system and cannot by itself provide the new interactive card, conditional action tray, robust list/detail dialogs, touch keyboard, or gesture behavior.

The proposed shell is feasible without changing iPad/desktop selection, but a true from-scratch phone interface needs new GUI2 surfaces and C++ integration with existing map selection, action dispatch, undo/replay, recruiting/recalling, combat prediction, and safe-area/rotation state. WML can continue to own scenario wording and choices; the UI must render them through touch-first dialog layouts without changing their outcomes. This should be delivered as a new phone presentation path, not by replacing the shared default theme.

| Component | Main layer | Rough implementation estimate |
|---|---|---:|
| Phone shell, screen-class/orientation layout, safe areas, map canvas and status strip | Theme WML + C++ resolution/layout selection | 4–7 engineer-days |
| Unit/terrain bottom card, expanded details, attack rows and accessibility announcements | GUI2 + C++ selection/status bridge | 6–10 engineer-days |
| Contextual action tray, planning panel, move/attack preview, undo/redo and touch routing | GUI2 + C++ map/action integration | 8–13 engineer-days |
| Recruit, recall and weapon-choice touch sheets | GUI2 + existing C++ command/prediction paths | 6–10 engineer-days |
| Menu, save/load, settings/help, objective/dialogue surfaces | GUI2 + WML dialog integration + C++ routing | 6–10 engineer-days |
| Minimap overlay, map display controls and zoom discoverability | GUI2/theme + map/display C++ | 3–5 engineer-days |
| Squad-RPG-specific roster/recovery/camp presentation | GUI2 components + WML presentation hooks | 3–6 engineer-days |
| Translation, Dynamic Type/accessibility, rotation, regression and hardware acceptance | GUI2/theme/C++ qualification | 7–12 engineer-days |

**Total planning range: about 43–73 engineer-days**, before owner review cycles. This is an informed planning estimate, not a commitment; it assumes one engineer familiar with Wesnoth’s GUI2/theme and iOS port and excludes new gameplay rules, new campaign content, art production, release packaging, and time waiting for hardware/owner decisions. The estimate is intentionally broad because the existing map screen is not a GUI2 container that can simply be rearranged into sheets.

### Suggested phases

0. **Design acceptance and technical spike — 2–4 days.** Aydin approves the interaction model. Then prove phone-only overlay composition and map input/selection wiring on a disposable phone build before full implementation. No implementation starts before the approval gate.
1. **Phone shell and map loop — 8–12 days.** Add phone-only orientation/safe-area layout, map-first canvas, glance status, selection card, contextual tray and persistent Next Unit/End Turn controls. Keep existing iPad/desktop routing untouched.
2. **Tactical and keep flows — 12–18 days.** Complete move/attack/weapon/undo, planning, recruit and recall surfaces using existing engine commands and predictions.
3. **Menus, saves and campaign surfaces — 12–20 days.** Add full-screen menu/save/load/settings/help/objective/dialogue flows, minimap overlay and Squad-RPG-specific roster/recovery/camp presentation.
4. **Qualification and owner iteration — 9–19 days plus hardware time.** Exercise both orientations, safe areas, smaller phones, text scaling, long translations, VoiceOver, network/spectator states, replay/save compatibility, touch target misses, and iPad/desktop non-regression. Aydin makes the on-device acceptance decision.

## Risks and design decisions to validate

- **Hardcoded sidebar assumptions:** current screen/status code and some widget/dialog paths may assume a right-side sidebar or derive available map area from it. Removing its width can affect camera sizing, selection, minimap, tooltips and modal placement. Audit these call sites before implementation.
- **Resolution breakpoints and rotation:** theme resolution selection is threshold-based and can reselect geometry on resize. Portrait and landscape safe insets differ; avoid a single “phone” geometry or orientation-only checks. Test near each breakpoint and preserve game state across the switch.
- **Dialog assumptions:** existing WML/GUI2 dialogs can use desktop-sized layouts, fixed button order and keyboard-centric controls. Wrapping them in a larger surface is not sufficient if the dialog’s content still clips or if a desktop cancel/confirm convention is ambiguous.
- **Map event ambiguity:** tapping to select, preview, move, attack, dismiss a sheet, or press an overlay must remain predictable. The proposal requires an explicit commit affordance after preview; selection and movement must not become accidental on a single ambiguous tap.
- **Constrained map visibility:** sheets and action trays cover a map area. Keep them dismissible, avoid hiding the selected unit or its target, and make sure a collapsed state remains useful without becoming another permanent rail.
- **Accessibility and localization:** 44 pt is a floor, not a guarantee. Dynamic Type, VoiceOver focus order, translated labels, large numbers, long weapon specials, color-blind cues and device safe areas need real layout tests.
- **iPad/desktop isolation:** selector changes must affect only phone-sized iOS displays. Existing iPad layouts and desktop menu/sidebar behavior are explicit regression gates.
- **Scenario integrity:** campaign-specific UI must render WML choices without suppressing, reordering or rewriting branches; this includes Squad-RPG rescue, Lost, camp and recovery states.

## Approval gate

This document is a design proposal only. **Aydin’s explicit approval of the phone design is required before any implementation work begins.** After approval, start with the bounded technical spike in Phase 0 and retain the iPad/desktop layout unchanged.
