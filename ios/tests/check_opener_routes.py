"""Verify the current Wesnoth iOS entry points dispatch to the expected family."""
import argparse
from pathlib import Path
import re

args = argparse.ArgumentParser()
args.add_argument("--tree", type=Path, required=True)
args.add_argument("--object-imports", type=Path)
opts = args.parse_args()
root = opts.tree / "src"
web = {
    "gui/dialogs/community_dialog.cpp": 6,
    "gui/dialogs/multiplayer/mp_method_selection.cpp": 1,
    "gui/dialogs/multiplayer/lobby.cpp": 1,
    "gui/widgets/label.cpp": 1,
}
local = {
    "gui/dialogs/game_load.cpp": 1,
    "gui/dialogs/game_cache_options.cpp": 1,
    "gui/dialogs/game_version_dialog.cpp": 1,
    "gui/dialogs/screenshot_notification.cpp": 2,
}
failures = []
for file in web | local:
    code = (root / file).read_text(encoding="utf8")
    wanted = (web.get(file, 0), local.get(file, 0))
    got = tuple(len(re.findall(r"desktop::"+fn+r"\b", code))
                for fn in ("open_object", "open_local_object"))
    if wanted != got:
        failures.append(f"{file} web/local route counts {got}, expected {wanted}")
label = (root / "gui/widgets/label.cpp").read_text(encoding="utf8")
if not re.search(r'Open link\?.*?yes_no_buttons.*?retval::OK.*?desktop::open_object\(link\)', label, re.S):
    failures.append("missing confirmation before opening a label")
if opts.object_imports:
    syms = opts.object_imports.read_text(encoding="utf8")
    if not syms.strip() or not all(sym in syms for sym in ("open_web_url", "open_local_object")):
        failures.append("device object lacks distinct native entry points")
    bad = re.findall(r"(?m)^.*\b_(?:fork|execlp|waitpid)\s*$", syms)
    if bad:
        failures.append("desktop symbols in iOS opener object")
print("Web routes:",sum(web.values()),"local routes:",sum(local.values()),"failures:",len(failures))
for error in failures:
    print("FAIL",error)
raise SystemExit(bool(failures))
