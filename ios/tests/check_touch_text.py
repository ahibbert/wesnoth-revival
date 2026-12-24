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
             "campaigns/tutorial/gui/character_selection.cfg",
             "gui/window/unit_attack.cfg", "gui/widget/unit_preview_pane.cfg",
             "gui/window/attack_predictions.cfg", "gui/window/game_load.cfg",
             "gui/window/outro.cfg"]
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
    button_rel, selector_rel = GUI_FILES[:2]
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

    attack_rel, preview_rel, predictions_rel, load_rel = GUI_FILES[2:6]
    attack = contents[attack_rel]
    assert "{GUI_FILLER_ROW HEIGHT=10}" not in attack
    assert attack.count('id = "damage_calculation"') == 1
    button_start = attack.index('#define _GUI_BUTTON_ROW')
    button_end = attack.index('#enddef', button_start)
    footer = attack[button_start:button_end]
    assert all(footer.count(f'id = "{button}"') == 1 for button in ("damage_calculation", "ok", "cancel"))
    assert footer.count("[row]") == 1, "attack controls must share one footer row"
    preview = contents[preview_rel]
    for name in ("MINIMAL_LEFT", "MINIMAL_RIGHT"):
        start = preview.index(f"#define _GUI_UNIT_PREVIEW_PANE_{name}")
        end = preview.index("#enddef", start)
        pane = preview[start:end]
        assert pane.count('id = "type_details_minimal"') == 1
        assert pane.count('id = "type_profile"') == 1
        assert pane.index("{_GUI_UNIT_PREVIEW_PANE_TYPE_DRAWING}") < pane.index('id = "type_profile"')
    predictions = contents[predictions_rel]
    window = predictions[predictions.index("[window]"):]
    header = window[:window.index('{_GUI_DATA_COLUMN')]
    assert 'id = "title"' in header and 'label = _ "Damage Calculations"' in header
    assert 'id = "cancel"' in header and 'label = _ "Close"' in header
    assert window.count('id = "cancel"') == 1
    assert window.count('{_GUI_DATA_COLUMN') == 2
    # The outer grid has one column. Keep the two header cells in a nested
    # grid so the window builder accepts the single-column prediction row.
    rows = []
    grids = []
    for tag in re.findall(r"\[(/?(?:grid|row|column))\]", window):
        if tag == "grid":
            grids.append([])
        elif tag == "row":
            grids[-1].append(0)
        elif tag == "column":
            grids[-1][-1] += 1
        elif tag == "/grid":
            rows.append(grids.pop())
    assert not grids and rows[-1] == [1, 1] and rows[0] == [2], rows
    assert '"base_damage"' in predictions and '"chance_to_hit"' in predictions and '_GUI_HP_GRAPH' in predictions
    load_window = contents[load_rel]
    compact_size = '{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 "(min(260, max(90, screen_height - 450)))" ('
    assert load_window.count(compact_size) == 1
    # Keep the original controls and translations. Enable the two existing
    # row breaks between the three options and wrap the preview within its pane.
    expected = before[load_rel].decode("utf8").replace(
        "{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 260 (", compact_size, 1)
    expected = expected.replace("#[/row]", "[/row]").replace("#[row]", "[row]")
    for field, limit in (("filename", 23), ("date", 10)):
        marker = f'id = "{field}"'
        field_start = expected.index(marker, expected.index('id = "savegame_list"'))
        group = f'linked_group = "{field}"'
        pos = expected.index(group, field_start) + len(group)
        pad = "\n" + "\t" * 10
        expected = expected[:pos] + pad + "wrap = true" + pad + f"characters_per_line = {limit}" + expected[pos:]
    assert load_window == expected.replace("wrap = false", "wrap = true", 1)
    assert '{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 260 (' not in load_window
    assert 'id = "slblSummary"' in load_window and 'vertical_scrollbar_mode = "auto"' in load_window

    outro = contents["gui/window/outro.cfg"]
    assert 'maximum_width = "(width - 48)"' in outro
    assert 'maximum_height = "(height - 110)"' in outro
    assert 'font_size = "(min(48, min(width / 32, height / 19)))"' in outro
    assert 'y = "((height - 110 - text_height) / 2)"' in outro
    assert 'text = _ "Press ESC to skip"' not in outro
    assert outro.count('id = "cancel"') == 1
    assert 'label = _ "Skip"' in outro
    assert 'border_size = 20' in outro
    assert 'definition = "revival_tutorial_hero"' in outro
    assert 'font_family = "script"' in outro and 'text = "(outro_text)"' in outro
    # Preserve the complete fade and markup. Only change the canvas bounds,
    # the font scale and the controls at the bottom of this window.
    original = before["gui/window/outro.cfg"].decode("utf8")
    def credit_body(layout):
        return layout[layout.index('font_family = "script"'):layout.index("[/text]")]
    assert credit_body(outro) == credit_body(original)
    assert outro.count("[text]") == 1 and outro.count("[button]") == 1
    assert 'horizontal_alignment = "right"' in outro and 'vertical_alignment = "bottom"' in outro
    assert 'id = "cancel"' in outro and '{GUI_WINDOW_FULLSCREEN}' in outro
    # GUI_FORCE_WIDGET_MINIMUM_SIZE cannot override a button's max_height.
    assert '{_GUI_RESOLUTION () 112 160 88 16 6 (22) () 255}' in contents[button_rel]
    for k in FILES:
        assert before[k] == (root/"data"/k).read_bytes(), k

    # Mixed already-transformed output must fail without partially rewriting it.
    (out/FILES[0]).write_bytes(before[FILES[0]])
    mixed_snapshot = {k:(out/k).read_bytes() for k in FILES}
    mixed = subprocess.run(cmd, capture_output=True)
    assert mixed.returncode != 0 and mixed_snapshot == {k:(out/k).read_bytes() for k in FILES}, \
        "fail closed on mixed partially transformed inputs"
    print("PASS mixed partial-transform guard")

    # Drift in any pinned GUI input must reject the complete twelve-file transform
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
    (out/MESSAGE).write_bytes(before[MESSAGE])
    for rel in GUI_FILES[2:]:
        target = out/rel
        target.write_bytes(before[rel] + b"\n# drift\n")
        snapshot = {k:(out/k).read_bytes() for k in FILES}
        altered = subprocess.run(cmd, capture_output=True)
        assert altered.returncode != 0 and snapshot == {k:(out/k).read_bytes() for k in FILES}, \
            f"{rel} drift changed another file"
        target.write_bytes(before[rel])
    print("PASS touch text, recovery choices, Tutorial chooser, attack, Load and outro layouts. Original WML, pinned GUI transforms and twelve-input fail-closed guard verified.")
