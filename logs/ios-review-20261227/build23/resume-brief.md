# Wesnoth Revival — Build 23 resume: finish the trace build + top-bar gradient colour fix

## Standing authorisation (do not re-ask)
Aydin, 27 Dec 2026 06:35 AEDT, about processing/building in this tree: "Can I authorise this forever? It doesn't need to ask each time." Processing and building in the wesnoth-revival tree is authorised permanently. If an automated check stops you processing the tree, stop and report — never route around it.

## Where build 23 stands (coordinator-verified 27 Dec, ~07:59 AEDT)
Your previous run implemented the build-23 trace/share changes from `build23-brief.md`, then stopped when an automated tool check rejected a test-run command containing `rm -f`. Per the brief you did not retry. Current state: uncommitted trace/share changes in the working tree (revival_trace.*, revival_ios.*, theme.cpp, video.cpp, dispatcher.cpp, game_version dialog, game_version.cfg, source_lists, two updated ios/tests files, new ios/tests/diagnostics-share-export.py); the iOS target linked BEFORE your final source adjustment and has not been verified after it; the full test suite was not completed; nothing packaged, uploaded or committed; no build-23 HANDOFF section yet.

**Hard rule for this run: do not use `rm -f` (or `rm` generally) in shell commands.** To reset a results file, overwrite it with a first `>` redirection instead of deleting it. If an automated check rejects a command, stop and report exactly as before.

## Part 1 — finish build 23 exactly as `build23-brief.md` specifies
Re-read `build23-brief.md` in full and complete its remaining steps: verify the iOS Ninja `wesnoth` compile after your final source adjustment; run the FULL suites it lists (all `ios/tests/*.py`, phone_layout_test with the emulator, check_tablet_hud --theme-only, check_ios_menu --tree ., `git diff --check`, theme SHA-256 invariance for the three theme cfgs vs build 22's shipped values); bump the build number to 23 by the build-22 mechanism; package `dist/Wesnoth-build23.app`; GUI LaunchAgent upload route (clone the build-22 script/plist, bump 22→23) with the extended IPA audit from the brief §5; STOP after a successful upload + local audit (the coordinator does ASC verification, the push, and verifies `git ls-remote github`); commit source/tests/briefs/HANDOFF; write the build-23 HANDOFF section the brief requires. Remote is `github` ONLY, never `origin`.

## Part 2 — NEW: top-bar gradient colour fix (folds into build 23)
Aydin's build-22 verdict, 27 Dec 2026 07:56 AEDT, with his device screenshot: "Still a little bit of weird colour in the top bar".

Diagnosis (verified from the shipped asset `data/core/images/themes/classic/menubar-phone-gradient.png`, 1304×88 RGBA): centre alpha is 242/255 (~95% opaque) in a warm mid-brown (top-centre RGB 125,96,64; mid-centre 75,53,29) and the bottom edge is still at alpha ~150 — so over green terrain the bar renders as a muddy brown slab with a visible band edge, not the soft tint he asked for.

Fix — change the PARAMETERS in `ios/make-menubar-gradient.py` and regenerate. Never hand-edit the PNG. Leave `generate_icon()` and its output byte-identical.

New bar profile (neutral dark smoke, terrain shows through):
- RGB: near-neutral dark — (30, 25, 20) at the top edge easing smoothly to (14, 12, 10) at the bottom edge. No warm-brown dominance: R−B at centre must be ≤ 25.
- Alpha: peak ≈ 150 at the top edge, easing smoothly to 0 at the bottom edge. Reference anchors sampled at centre-x from the checked reference asset (copied to the tree root as `gradient-fixed.png`; `preview-fixed.png` shows it composited over Aydin's build-22 screenshot and reads as a soft shadow with legible counters): y=0 → 150, y=16 → 145, y=32 → 130, y=44 → 112, y=60 → 81, y=76 → 40, y=87 → 0. (A cos(p·π/2)^0.8-style falloff lands within a few points of every anchor; any smooth curve matching the anchors within ±10 alpha is acceptable.)
- Horizontal end fades retained, as a smooth cosine ramp over ~130 canvas px at each end (reference row 0: alpha 0 at x=0, ~19 at canvas x=30, ~41 at x=50, ~118 at x=100, full 150 at centre).
- Asset stays 1304×88, same path, same `~SCALE(652,44)` reference; bar rect, gear, counters, minimap, sidebar all untouched.

Test updates — `ios/tests/phone_layout_test.py` currently asserts the OLD opaque design (centre alpha ≥ 200, middle band ≥ 200). Replace those assertions with the new profile, keeping the idempotence check and the retained checks (end alpha < centre alpha; top row lighter than bottom row):
- centre-top alpha (pixel at width//2, 0) ≤ 160
- bottom-row alpha ≤ 8 across the centre band (x from 20% to 80% of width, y = height−1)
- R−B at centre (width//2, height//2) ≤ 25
- anchor spot-checks within ±12 alpha of the table above at y = 0, 32, 44, 60, 87 (centre-x)
Print a PASS line naming the new smoke profile. The phone generator must remain idempotent and the tablet theme output unchanged; all three theme cfg files stay byte-identical to build 22's shipped state (the gradient PNG is a data asset, not a theme cfg).

Record the gradient fix inside the build-23 HANDOFF section: Aydin's 07:56 verdict verbatim, the diagnosis numbers, the new profile, and the pixel-sample evidence from the updated test. Also add the dated state lines for both parts (trace finish + gradient fix) to HANDOFF and your final message — the coordinator posts them to Todoist task 6jG525P7HW9Hm8Hr verbatim.

## Final message
Report: compile result; every suite result; the gradient pixel-sample evidence (actual sampled values vs the assertions); IPA SHA-256/size; upload delivery id; commit hash(es); and the honest residual — gradient softness over real terrain is Aydin's to judge on device; host evidence is pixel/geometry only.
