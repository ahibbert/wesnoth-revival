#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BIN="${WESNOTH_BIN:-$ROOT/../squad-rpg/.stage-c/engine-build/wesnoth}"
VARIANT="${1:?usage: run-trial.sh procedural|ai|fighter}"
case "$VARIANT" in procedural|ai|fighter) ;; *) echo "unknown variant: $VARIANT" >&2; exit 2;; esac
ARCHER="$ROOT/data/core/units/elves/Archer.cfg"
SCENARIO="$ROOT/data/multiplayer/scenarios/movement_animation_trial.cfg"
BACKUP="/tmp/wesnoth-move-trial.$$.${RANDOM}"
USERDATA="/tmp/wesnoth-move-trial-userdata.$$.${RANDOM}"
mkdir -p "$BACKUP"
cp "$ARCHER" "$BACKUP/Archer.cfg"
cleanup() {
  if [ -f "$BACKUP/Archer.cfg" ]; then
    cp "$BACKUP/Archer.cfg" "$ARCHER"
  else
    git -C "$ROOT" show HEAD:data/core/units/elves/Archer.cfg > "$ARCHER"
  fi
  rm -f "$SCENARIO"
  rm -rf "$USERDATA"
  rm -rf "$BACKUP"
}
trap cleanup EXIT INT TERM HUP
test -x "$BIN"
test ! -e "$SCENARIO" || { echo "refusing to overwrite existing scenario: $SCENARIO" >&2; exit 3; }
cp "$(dirname "$0")/synthetic-scenario.cfg" "$SCENARIO"

python3 - "$ARCHER" "$ROOT" "$VARIANT" <<'PY'
from pathlib import Path
import sys
cfg, root, variant = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
text = cfg.read_text()
if "[movement_anim]" in text:
    raise SystemExit("Archer already has movement animation; refusing to patch")
if variant in ("procedural", "ai"):
    folder = "archer-movement-" + variant
    prefix = "archer-proc" if variant == "procedural" else "archer-ai"
    block = f'''    [movement_anim]
        start_time=0
        [frame]
            image="units/elves-wood/{folder}/{prefix}-[01~06].png:100"
        [/frame]
    [/movement_anim]
'''
    anchor = "    [attack_anim]\n"
    if text.count(anchor) < 1:
        raise SystemExit("cannot find Archer attack animation insertion point")
    text = text.replace(anchor, block + anchor, 1)
cfg.write_text(text)
PY

echo "variant=$VARIANT bundle=host-synthetic scenario=movement_animation_trial"
echo "temporary Archer cfg patch and scenario are restored/removed on exit"
"$BIN" --data-dir "$ROOT" --userdata-dir "$USERDATA" --scenario movement_animation_trial --no-log-to-file
