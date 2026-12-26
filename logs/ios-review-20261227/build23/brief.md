# Wesnoth Revival — Build 23: diagnostics trace + Share diagnostics export

## Standing authorisation (do not re-ask)
Aydin, 27 Dec 2026 06:35 AEDT, about processing/building in this tree: "Can I authorise this forever? It doesn't need to ask each time." Processing and building in the wesnoth-revival tree is authorised permanently. If an automated check stops you processing the tree, stop and report — never route around it.

## Source of the work
Aydin's direction, 27 Dec 2026 07:41 AEDT, verbatim: "Let's add these type of traces to all three ports to make it simple huh". The reference implementation is DCSS Revival build 20 (tree at /Volumes/Mac-Development/MacMini/dcss-revival/src, HANDOFF.md "Build 20" section): an always-on trace appended to a log file in the app's Documents, plus a "Share diagnostics" action presenting UIActivityViewController with the trace file, reachable without starting a game. That pattern just paid off — the exported DCSS trace is being used to diagnose its swipe failure from real device evidence. Wesnoth gets the same capability now. Starward is handled separately; this brief is Wesnoth only.

Precondition (coordinator confirms before you start): build 22 is shipped (ASC VALID + IN_BETA_TESTING, Internal Testers group) and its changes are committed. Build 23 builds on top of build 22's tree state. Do not redo or alter build 22's work.

Todoist: this work is the Wesnoth stream task `6jG525P7HW9Hm8Hr`. You have no Todoist tooling on this machine: record every state change (started / implemented / verified / shipped) as a dated line in HANDOFF.md and in your final message; the coordinator posts them to Todoist verbatim.

## Scope
- NEW capability only: a diagnostics trace + an in-app share/export action. No gameplay, theme, layout, save-format or iCloud changes. `data/themes/default.cfg`, `default_tablet.cfg` and `default_phone.cfg` stay byte-identical to build 22's shipped state.
- The trace must be cheap: no per-frame logging. The only high-frequency source (finger motion) is throttled (below). No gameplay data beyond UI events: never log typed text, save contents, or chat text — ids, coordinates and event kinds only.

## 1. Trace module — `src/revival_trace.hpp` / `src/revival_trace.cpp`
Add both files to the build wherever the other `revival_*` sources are compiled (find the existing list — e.g. src/CMakeLists.txt — and follow its pattern; the iOS target must include them).
- File: `wesnoth-revival-trace.log` in `filesystem::get_logs_dir()` (create the directory if it does not exist). That directory is already one of the policy-allowed export roots in `revival_open_ios.mm`, and `.log` files there are directly exportable — do not change that policy.
- API:
  - `void revival_trace::init()` — called once at startup, from the same place `revival_ios::install_suspend_watch()` is called (find the call site). Behaviour: apply the size cap (below), then append a session header: UTC timestamp, `TRACE SESSION START`, game version + revision (`game_config::version`, `game_config::revision`), and platform (`SDL_GetPlatform()` if available without new linkage risk, else omit).
  - `void revival_trace::log(const std::string& message)` — appends one line: UTC time (HH:MM:SS.mmm) + message. Thread-safe (mutex). Open-append-write-close per call is acceptable and preferred (crash-safe); events are rare by design.
  - Size cap: at `init()`, if the file exceeds 512 KiB, rename it to `wesnoth-revival-trace.old.log` (replacing any previous `.old`) and start a fresh file. One rotation generation only.
- The writer is plain C++ stdio and compiles on every platform (desktop dev builds included); platform-specific hooks below are gated exactly where the surrounding code is already gated.

## 2. Markers — what gets recorded
a) **Touch input, iOS layer.** In `src/revival_ios.cpp`, add `install_trace_watch()` next to the existing suspend/geometry watches (same registration discipline: atomic guard, SDL_AddEventWatch), called from the same startup site as `install_suspend_watch()`. The watch returns 1 always and never blocks. Record:
   - `SDL_FINGERDOWN` / `SDL_FINGERUP`: `touch down|up finger=<id> x=<norm> y=<norm>` plus window-pixel coords (SDL_GetWindowSize on the main window if cheaply available; normalised alone is acceptable — record which in HANDOFF).
   - `SDL_FINGERMOTION`: throttled to at most one line per finger per 150 ms.
   - `SDL_MOUSEBUTTONDOWN` / `SDL_MOUSEBUTTONUP`: `mouse down|up button=<n> x=<px> y=<px> clicks=<n>` (SDL synthesises these from touches; both layers mattered in the DCSS diagnosis).
   - `SDL_WINDOWEVENT` RESIZED / SIZE_CHANGED: `window resized <w>x<h>`.
   - `SDL_APP_DIDENTERFOREGROUND` / `SDL_APP_WILLENTERBACKGROUND`: lifecycle markers.
b) **Theme/layout resolution.** At the existing "Revival diagnostic" block in `src/theme.cpp` (the PLAIN_LOG theme/resolution/inset lines and the resolved-HUD-rects line), mirror both lines into `revival_trace::log(...)` with the same content, and extend the rect list with `top-panel` and `sidebar`. This block already fires only on theme/resolution/inset change — keep that gating.
c) **Panel open/close.** Find the single central GUI2 dialog show path (`gui2::dialog::show` in src/gui/dialogs/dialog.cpp — verify it is the choke point; if dialogs funnel through a different single function, use that and record the choice in HANDOFF). Log `dialog open <id>` on entry and `dialog close <id> retval=<n>` on exit, using the dialog's id.
d) **Widget activations.** Find ONE central GUI2 point where a mouse left-button-down is dispatched to a widget (start from src/gui/core/event/dispatcher.cpp; if the widget id is not available there, use the equivalent single point in src/gui/widgets/widget.cpp). Log `widget activate <id>` only when the widget's id is non-empty. Do not scatter hooks across individual dialogs or widgets, and do not log text contents of any field.

## 3. Share diagnostics
- Native: declare `bool share_diagnostics();` in `src/revival_ios.hpp` (namespace revival_ios), documented like its neighbours. Implement the UIKit side in `src/revival_open_ios.mm`, reusing that file's `active_controller()` + presentation discipline: present `UIActivityViewController` with the trace file URLs (current log, plus `.old` if it exists) from `filesystem::get_logs_dir()`; anchor the popover to the centre of the root view like the existing action sheets. Off iOS, provide the inert stub wherever the other revival_ios stubs live, returning false.
- Before presenting, append a `TRACE SHARE EXPORT` marker via revival_trace::log.
- UI entry — the game_version (About) dialog, which is reachable without starting a game from the title screen's About button AND from Preferences → About:
  - `data/gui/window/game_version.cfg`: add a button, id `share_diagnostics`, label "Share diagnostics" (proper translatable string), placed with the dialog's existing action buttons (near `copy_all` / `open_stderr`) without disturbing the existing layout. The dialog also ships on desktop: the button is visible there too and its callback must behave sanely off iOS (revival_ios::share_diagnostics() returns false → use the dialog's existing "support not found" style feedback pattern, cf. the clipboard tooltip handling).
  - `src/gui/dialogs/game_version_dialog.cpp`: wire the button in pre_show alongside `copy_all`, callback → revival_ios::share_diagnostics().

## 4. Tests and verification
- Add a host source-contract test in `ios/tests/` (model it on DCSS's `ios/tests/diagnostics-share-export.py`): asserts the trace module files exist; the trace file name + logs-dir location; the 512 KiB cap; the event-watch install + the marker strings for (a); the theme.cpp mirror lines incl. top-panel/sidebar for (b); the dialog and widget hook points for (c)/(d); the `share_diagnostics` declaration, UIActivityViewController presentation and file selection in the .mm; the `share_diagnostics` button id + label in game_version.cfg; and the dialog wiring. 
- Run the FULL existing suites and keep them green: all `ios/tests/*.py`, `ios/tests/phone_layout_test.py --emulator ../round10-theme_emu.py`, `ios/tests/check_tablet_hud.py --theme-only`, `ios/tests/check_ios_menu.py --tree .`, `git diff --check`, theme SHA-256 invariance for all three theme files vs build 22's shipped values.
- Compile the iOS Ninja `wesnoth` target (`../tools/ninja -C ../build-ios wesnoth -j8`). If the host unit-test suite (src/tests) is buildable in this environment, also run the GUI2 window test covering game_version; if it is not buildable here, state that plainly in HANDOFF rather than skipping silently.
- Bump the build number to 23 by the same mechanism build 22 used (find it; the packaged app must report CFBundleVersion 23, CFBundleShortVersionString 1.18.8).

## 5. Ship build 23
Follow the build-21/22 route:
1. Compile, package unsigned `dist/Wesnoth-build23.app` (`ios/package-app.sh` route).
2. GUI LaunchAgent `io.wesnothrevival.build23` running `/tmp/wesnoth-build23-gui.sh` (clone the build-22 script/plist, bump 22→23). Extend the IPA audit: bundle `com.pebblerocket.wesnothrevival`, version 1.18.8 (23); the three theme files byte-identical to source; the app binary contains the strings `wesnoth-revival-trace.log` and `Share diagnostics`; 119 notices; profile UUID `68b4156a-51cc-4941-b3da-0908bfa36239`; signed Production iCloud container. Then `package-store-ipa.sh 23` + `altool` upload.
3. STOP after a successful upload + local audit. The coordinator performs the ASC verification (processing state, export-compliance PATCH, Internal Testers group membership) via the direct ASC API route — the queued ASC read that blocked build 22 is not yours to retry.
4. Commit (source, tests, this brief, HANDOFF) — the coordinator pushes via the `io.wesnothrevival.push` LaunchAgent (remote `github` ONLY, never `origin`) and verifies `git ls-remote github`.

## HANDOFF.md
Add a build-23 section: Aydin's 07:41 direction verbatim; what the trace records (the marker list, incl. the exact hook points chosen for (c) and (d) and why); the trace file name/location/cap; where Share diagnostics lives (About dialog — title screen and Preferences → About); test + compile results; IPA hash/size; upload delivery id; and the honest residual: the trace's value is proven on Aydin's next device session — nothing about device behaviour is claimed from host evidence.

## Final message
What was built (trace markers, hook points, share action + where it lives), verification results, build 23 number + upload state, IPA hash, commit hash, and the Todoist state-change lines for task `6jG525P7HW9Hm8Hr`.
