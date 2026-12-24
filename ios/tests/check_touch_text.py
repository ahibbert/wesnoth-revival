"""Verify package-only touch instructions without altering upstream WML."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import re
import shutil
import subprocess
import sys

TEXT_FILES = ["tips.cfg", "campaigns/tutorial/utils/utils.cfg",
              "campaigns/tutorial/scenarios/01_Tutorial_part_1.cfg",
              "campaigns/tutorial/scenarios/02_Tutorial_part_2.cfg"]
GUI_FILES = ["gui/widget/button_default.cfg",
             "campaigns/tutorial/gui/character_selection.cfg"]
MESSAGE = "gui/window/message.cfg"
FILES = TEXT_FILES + GUI_FILES + [MESSAGE]
DESKTOP = re.compile(r"mouse|click|hover|hotkey|keyboard|spacebar|<b>(?:u|n|space|shift|F1)</b>", re.I)
parser = argparse.ArgumentParser()
parser.add_argument("--tree", type=Path, default=Path(__file__).resolve().parents[2])
root = parser.parse_args().tree.resolve()
script = root / "ios/prepare-touch-text.py"
package = (root / "ios/package-app.sh").read_text(encoding="utf8")

def structure(text):
    return re.sub(r'"[^"]*"', '""', text)

with TemporaryDirectory(prefix="wesnoth-touch-") as tmp:
    app = Path(tmp)/"Wesnoth.app"
    out = app/"data"
    before = {}
    for rel in FILES:
        dest = out/rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/"data"/rel, dest)
        before[rel] = dest.read_bytes()
    cmd = [sys.executable, str(script), str(app)]
    if script.exists():
        subprocess.run(cmd,check=True)
    contents = {k:(out/k).read_text(encoding="utf8") for k in FILES}
    hits = [(k,n) for k,text in contents.items() for n,line in enumerate(text.splitlines(),1)
            if (k != MESSAGE or "label =" in line) and not line.lstrip().startswith("#") and DESKTOP.search(line)]
    assert not hits, f"{len(hits)} desktop-only prompts remain: {hits[:5]}"
    assert 'python3 "$SCRIPT_DIR/prepare-touch-text.py" "$OUT"' in package
    for k in TEXT_FILES:
        text = contents[k]
        assert before[k] == (root/"data"/k).read_bytes()
        assert structure(text) == structure(before[k].decode("utf8")), k
        for tag in ("b","i","big"):
            assert text.count(f"<{tag}>")==text.count(f"</{tag}>"),(k,tag)
    first, second = contents[FILES[2]], contents[FILES[3]]
    for label in ("Tap Konrad","Tap Li’sar","preview","tap the same hex","Undo","Recruit","Attack","pinch","drag","End Turn","End Scenario"):
        assert label in first, label
    for label in ("Next Unit","Recall","Actions","Show Enemy Moves","Help","Undo"):
        assert label in second, label
    assert "Tap to continue" in contents[FILES[1]]
    assert "With move previews turned off, the first tap moves you." in first
    button_rel, selector_rel = GUI_FILES
    button_before = before[button_rel].decode("utf8")
    marker = "#undef _GUI_BUTTON_FONT_SIZE"
    definition = ('[button_definition]\n'
                  '\tid = "revival_tutorial_hero"\n'
                  '\tdescription = "Tutorial hero selection button."\n\n'
                  '\t{_GUI_RESOLUTION () 112 160 88 16 6 (22) () 255}\n\n'
                  '[/button_definition]\n\n')
    assert 'id = "revival_recovery"' in contents[MESSAGE], "missing scoped recovery dialog"
    recovery = (root / "ios/revival-recovery.cfg").read_text(encoding="utf8")
    assert contents[MESSAGE] == before[MESSAGE].decode("utf8").rstrip() + "\n\n" + recovery
    assert recovery.count('definition = "revival_recovery_choice"') == 2
    assert "click_dismiss = false" in recovery
    for choice in ('id = "ok"', 'id = "cancel"', 'label = _ "Cancel"', 'label = _ "Open Save"'):
        assert recovery.count(choice) == 1, choice
    definition += """[button_definition]
id = "revival_recovery_choice"
    description = "Large choices for recovery fallback confirmation."

    {_GUI_RESOLUTION () 128 208 88 32 16 (22) () 255}
[/button_definition]

"""
    assert button_before.count(marker) == 1
    assert contents[button_rel] == button_before.replace(marker, definition + marker, 1)
    selector_before = before[selector_rel].decode("utf8")
    button_line = "                            [button]\n"
    addition = button_line + '                                definition = "revival_tutorial_hero"\n'
    assert selector_before.count(button_line) == 2
    assert contents[selector_rel] == selector_before.replace(button_line, addition, 2)
    for k in FILES:
        assert before[k] == (root/"data"/k).read_bytes(), k

    # Mixed already-transformed output must fail without partially rewriting it.
    (out/FILES[0]).write_bytes(before[FILES[0]])
    mixed_snapshot = {k:(out/k).read_bytes() for k in FILES}
    mixed = subprocess.run(cmd, capture_output=True)
    assert mixed.returncode != 0 and mixed_snapshot == {k:(out/k).read_bytes() for k in FILES}, \
        "fail closed on mixed partially transformed inputs"
    print("PASS mixed partial-transform guard")

    # Drift in the last GUI input must reject the complete seven-file transform
    # before writing even the earlier text outputs.
    for k in FILES:
        (out/k).write_bytes(before[k])
    (out/selector_rel).write_bytes(before[selector_rel] + b"\n# drift\n")
    snapshot = {k:(out/k).read_bytes() for k in FILES}
    bad = subprocess.run(cmd, capture_output=True)
    assert bad.returncode != 0 and snapshot == {k:(out/k).read_bytes() for k in FILES}, "fail closed on mixed inputs"
    (out/selector_rel).write_bytes(before[selector_rel])
    (out/MESSAGE).write_bytes(before[MESSAGE] + b"\n# drift\n")
    snapshot = {k:(out/k).read_bytes() for k in FILES}
    altered = subprocess.run(cmd, capture_output=True)
    assert altered.returncode != 0 and snapshot == {k:(out/k).read_bytes() for k in FILES}, "message layout drift changed another file"
    print("PASS touch text, recovery choices and scoped Tutorial chooser sizing. Original WML structure, exact GUI transforms, upstream files and seven-input fail-closed guard verified.")
