# Elvish Archer movement animation trial

## Frame sets

`prepare_frames.swift` generates two six-frame, 72×72 PNG cycles from the checked-in male Archer base sprite:

- `data/core/images/units/elves-wood/archer-movement-procedural/archer-proc-01..06.png`: only source pixels are translated. The sequence bobs by 0/−1/0/+1/0/−1 pixels and alternates the lower-body strip by one pixel. No new colors or pixels are introduced.
- `data/core/images/units/elves-wood/archer-movement-ai/archer-ai-01..06.png`: six poses cropped from the generated horizontal sheet in the private evidence directory. Edge-connected neutral background is removed; each crop is nearest-neighbor fit to 72×72 with transparent padding. AI frames do not preserve the base palette or pixel-art rendering exactly.

Image generation prompt summary: create six sequential side-view walking poses for the supplied Wesnoth Elvish Archer, retaining green hood/clothing, brown bow/quiver, tan face, dark outline and 72×72 sprite proportions; transparent-looking background, no added equipment or characters. The generated source is `logs/ios-review-20261226/movement-animation-trial/archer-ai-generated-sheet.png` (2172×724 RGB, SHA-256 `888ef9c5727d22ee7e95769bb37bae9eb1f5c4be4775bfa7857853e3c7f9aa98`).

## Reversible WML swap and synthetic scene

`run-trial.sh procedural|ai|fighter` installs a small `[movement_anim]` block into `data/core/units/elves/Archer.cfg`, copies `synthetic-scenario.cfg` to the multiplayer scenario directory, then launches the local host engine with unique throwaway userdata. On exit it restores Archer.cfg and removes the temporary scenario and userdata. `fighter` leaves Archer unchanged and uses the shipped Elvish Fighter hand-drawn animation in the same synthetic scene. The scenario contains no campaign or owner save data. Do not run two variants concurrently; the temporary core config file is shared.

## Review criteria and current result

Judge four things at normal game zoom: (1) identity consistency across frames and with the base sprite; (2) palette cleanliness and edge/background artifacts; (3) movement readability during an actual map move; and (4) generation/cleanup effort per unit.

The procedural set is the strongest technical fit so far: it is reproducible, palette-exact by construction, and costs one script run after the base sprite is supplied. Its deliberately small 0–1 px offsets may read as a subtle bob more than a convincing walk; this must be judged in the engine. The AI set has more pose variation, but visual inspection shows a softer, more painterly appearance and weaker identity/palette fidelity than Wesnoth's pixel art. Cropping and cleaning six frames required this generation plus one scripted extraction pass; per-unit cost is materially higher and would still need manual frame review/repair.

No in-engine capture was available in this session. `run-trial.sh fighter` was tried from the shell and via `launchctl submit` in the Aqua GUI session. The process stayed alive, but Computer Use did not list or attach to it; `screencapture` returned `could not create image from display`. The temporary scenario was removed and Archer.cfg restored after termination. Therefore there are no valid stills or footage for procedural Archer, AI Archer, or the Elvish Fighter reference, and readability at game zoom is unscored. The native GUI capture blocker and exact commands are recorded in the private evidence directory and HANDOFF. Do not treat sprite-sheet inspection as an in-engine verdict.
