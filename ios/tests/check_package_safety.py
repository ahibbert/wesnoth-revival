"""Harmless offline packaging fixtures; fake sips, no Apple build/signing."""
import argparse
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--before', action='store_true', help='verify the diagnosed unsafe baseline')
parser.add_argument('--bash', default='C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else 'bash')
args = parser.parse_args()
tree = Path(__file__).resolve().parents[2]
workspace = tree.parent
script_text = (tree / 'ios/package-app.sh').read_text(encoding='utf8')
if args.before:
    script_text = (workspace / 'baseline/ios/package-app.sh').read_text(encoding='utf8')
    anchor = 'cp -R "$SRC_ROOT/data/campaigns/." "$OUT/data/campaigns/"\n'
    assert anchor in script_text
    script_text = script_text.replace(anchor, anchor + 'python3 "$SCRIPT_DIR/prepare-touch-text.py" "$OUT"\n')
print('MODE:', 'exact baseline plus cycle 01-03 touch invocation' if args.before else 'candidate')
print('SCRIPT_SHA256:', hashlib.sha256(script_text.encode()).hexdigest())

with tempfile.TemporaryDirectory(prefix='package safety fixture ') as temp:
    base = Path(temp)
    src, build, tools = (base / n for n in ('checkout with spaces', 'build with spaces', 'fake tools'))
    for name in ('core', 'ai', 'gui', 'lua', 'multiplayer', 'schema', 'themes', 'languages',
                 'modifications', 'hardwired', 'test', 'campaigns'):
        path = src / 'data' / name
        path.mkdir(parents=True)
        (path / 'fixture.cfg').write_text('fixture\n')
    for name in ('fonts', 'images', 'sounds', 'ios', 'packaging/icons/hicolor/512x512/apps'):
        (src / name).mkdir(parents=True, exist_ok=True)
    touch_files = ('tips.cfg', 'campaigns/tutorial/utils/utils.cfg',
                   'campaigns/tutorial/scenarios/01_Tutorial_part_1.cfg',
                   'campaigns/tutorial/scenarios/02_Tutorial_part_2.cfg',
                   'gui/widget/button_default.cfg',
                   'campaigns/tutorial/gui/character_selection.cfg', 'gui/window/message.cfg',
                   'gui/window/unit_attack.cfg', 'gui/widget/unit_preview_pane.cfg',
                   'gui/window/attack_predictions.cfg', 'gui/window/game_load.cfg',
                   'gui/window/outro.cfg')
    for rel in touch_files:
        target = src / 'data' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tree / 'data' / rel, target)
    originals = {rel: (src / 'data' / rel).read_bytes() for rel in touch_files}
    (src / 'data/readme.txt').write_text('fixture text\n')
    (src / 'packaging/icons/hicolor/512x512/apps/wesnoth-icon.png').write_bytes(b'fake icon')
    shutil.copyfile(tree / 'ios/Info.plist', src / 'ios/Info.plist')
    shutil.copyfile(tree / 'ios/prepare-touch-text.py', src / 'ios/prepare-touch-text.py')
    shutil.copyfile(tree / 'ios/revival-recovery.cfg', src / 'ios/revival-recovery.cfg')
    script = src / 'ios/package-app.sh'
    script.write_text(script_text, encoding='utf8', newline='\n')
    binary = build / 'wesnoth.app/wesnoth'
    binary.parent.mkdir(parents=True)
    binary.write_text('#!/bin/sh\nexit 0\n', newline='\n')
    binary.chmod(0o755)
    tools.mkdir()
    (tools / 'python3').write_text('#!/bin/bash\nexec ' + shlex.quote(sys.executable.replace('\\', '/')) + ' "$@"\n', newline='\n')
    (tools / 'sips').write_text('''#!/bin/bash
set -eu
echo sips >> "$CALL_LOG"
if [ "${RACE_OUTPUT:-}" != "" ]; then mkdir -p "$RACE_OUTPUT"; fi
if [ "${FAIL_SIPS:-0}" = 1 ]; then echo 'fixture sips failure' >&2; exit 9; fi
cp "$4" "$6"
''', newline='\n')
    for tool in tools.iterdir():
        tool.chmod(0o755)
    log = base / 'calls.log'
    def run(out, default_output=False, **overrides):
        log.write_text('')
        tool_path = str(tools).replace('\\', '/')
        if os.name == 'nt':
            tool_path = '/' + tool_path[0].lower() + tool_path[2:]
        argv = [str(script).replace('\\', '/'), str(build).replace('\\', '/')]
        if not default_output:
            argv.append(str(out).replace('\\', '/'))
        command = 'umask 077; export PATH=' + shlex.quote(tool_path + ':/usr/bin:/bin') + '; exec bash ' + shlex.join(argv)
        result = subprocess.run([args.bash, '-c', command], cwd=base, text=True, capture_output=True,
                                env=dict(os.environ, CALL_LOG=str(log), **overrides))
        print('CASE:', out.name, 'exit=', result.returncode)
        if result.stderr:
            print(result.stderr.strip())
        assert not list(out.parent.glob('.wesnoth-package.*')), 'private stage leaked'
        return result

    sentinel = base / 'existing.app'
    sentinel.mkdir()
    (sentinel / 'keep').write_text('preserve me')
    # A valid executable followed by a missing later source input distinguishes
    # the old destructive entry point from a complete preflight.
    shutil.rmtree(src / 'sounds')
    result = run(sentinel)
    assert result.returncode != 0
    assert (sentinel / 'keep').exists() != args.before
    print('PASS:', 'baseline deletes existing sentinel before later failure' if args.before else 'existing sentinel untouched')
    absent = base / 'missing-input.app'
    result = run(absent)
    assert result.returncode != 0
    assert absent.exists() == args.before
    assert log.read_text() == ''
    print('PASS:', 'baseline leaves partial destination' if args.before else 'missing later input leaves destination absent')
    (src / 'sounds').mkdir()
    if args.before:
        print('BASELINE REPRODUCED: 2 unsafe outcomes; all mutations confined to disposable fake fixture')
        sys.exit(0)

    # Existing empty directories are also forbidden, never treated as replaceable.
    empty = base / 'empty.app'
    empty.mkdir()
    assert run(empty).returncode != 0 and list(empty.iterdir()) == []
    for out in (src / 'overlap.app', build / 'overlap.app', base / 'bad-extension',
                base / 'x/../ambiguous.app'):
        assert run(out).returncode != 0 and not out.exists()
    print('PASS: source/build overlap, ambiguous path and non-app destination rejected')
    alias = base / 'alias'
    try:
        alias.symlink_to(src, target_is_directory=True)
    except OSError as error:
        print('SKIP: real symlink fixture unavailable:', error)
    else:
        assert run(alias / 'aliased.app').returncode != 0
        assert not (src / 'aliased.app').exists()
        print('PASS: symlinked ancestor rejected')

    failed = base / 'failed-icons.app'
    assert run(failed, FAIL_SIPS='1').returncode != 0 and not failed.exists()
    changed = src / 'data/tips.cfg'
    changed.write_bytes(originals['tips.cfg'] + b'changed\n')
    rejected = base / 'failed-touch.app'
    assert run(rejected).returncode != 0 and not rejected.exists()
    changed.write_bytes(originals['tips.cfg'])
    print('PASS: assembly/icon and touch-hash failures leave destination absent')

    race = base / 'concurrent.app'
    assert run(race, RACE_OUTPUT=str(race)).returncode != 0
    assert race.is_dir() and list(race.iterdir()) == []
    print('PASS: destination created during assembly remains untouched; no nested publish')

    success = base / 'unsigned result.app'
    result = run(success)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Done:' in result.stdout and '(unsigned)' in result.stdout
    assert (success / 'wesnoth').read_bytes() == binary.read_bytes()
    if sys.platform == 'darwin':
        for path in (success, *success.rglob('*')):
            if not path.is_symlink():
                assert path.stat().st_mode & (0o555 if path.is_dir() else 0o444) == (0o555 if path.is_dir() else 0o444)
        print('PASS: bundle readable/traversable under caller umask 077')
    else:
        print('LIMIT: POSIX bundle permission assertions require Darwin; caller umask 077 exercised')
    assert (success / 'Info.plist').read_bytes() == (src / 'ios/Info.plist').read_bytes()
    assert (success / 'fonts').is_dir() and (success / 'images').is_dir() and (success / 'sounds').is_dir()
    assert len(list(success.glob('AppIcon*.png'))) == 4
    for rel, original in originals.items():
        assert (src / 'data' / rel).read_bytes() == original
        assert (success / 'data' / rel).read_bytes() != original
    assert 'Tap Konrad' in (success / 'data' / touch_files[2]).read_text(encoding='utf8')
    staged_message = (success / 'data/gui/window/message.cfg').read_text(encoding='utf8')
    assert 'id = "revival_recovery"' in staged_message
    assert staged_message.count('definition = "revival_recovery_choice"') == 2
    staged_button = (success / 'data' / touch_files[4]).read_text(encoding='utf8')
    staged_selector = (success / 'data' / touch_files[5]).read_text(encoding='utf8')
    assert staged_button.count('id = "revival_tutorial_hero"') == 1
    assert staged_button.count('{_GUI_RESOLUTION () 112 160 88 16 6 (22) () 255}') == 1
    assert staged_selector.count('definition = "revival_tutorial_hero"') == 2
    staged_attack = (success / 'data/gui/window/unit_attack.cfg').read_text(encoding='utf8')
    staged_preview = (success / 'data/gui/widget/unit_preview_pane.cfg').read_text(encoding='utf8')
    assert '{GUI_FILLER_ROW HEIGHT=10}' not in staged_attack
    assert staged_attack.count('id = "damage_calculation"') == 1
    footer = staged_attack[staged_attack.index('#define _GUI_BUTTON_ROW'):]
    assert all(f'id = "{button}"' in footer for button in ('damage_calculation', 'ok', 'cancel'))
    assert footer[:footer.index('#enddef')].count('[row]') == 1
    for name in ('MINIMAL_LEFT', 'MINIMAL_RIGHT'):
        start = staged_preview.index(f'#define _GUI_UNIT_PREVIEW_PANE_{name}')
        end = staged_preview.index('#enddef', start)
        pane = staged_preview[start:end]
        assert pane.count('id = "type_details_minimal"') == 1
        assert pane.count('id = "type_profile"') == 1
        assert pane.index('{_GUI_UNIT_PREVIEW_PANE_TYPE_DRAWING}') < pane.index('id = "type_profile"')
    staged_predictions = (success / 'data/gui/window/attack_predictions.cfg').read_text(encoding='utf8')
    prediction_window = staged_predictions[staged_predictions.index('[window]'):]
    prediction_header = prediction_window[:prediction_window.index('{_GUI_DATA_COLUMN')]
    assert 'id = "title"' in prediction_header and 'id = "cancel"' in prediction_header
    assert 'label = _ "Close"' in prediction_header and prediction_window.count('id = "cancel"') == 1
    assert prediction_window.count('{_GUI_DATA_COLUMN') == 2
    assert '"base_damage"' in staged_predictions and '"chance_to_hit"' in staged_predictions
    assert '_GUI_HP_GRAPH' in staged_predictions
    staged_load = (success / 'data/gui/window/game_load.cfg').read_text(encoding='utf8')
    compact_size = '{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 "(min(260, max(90, screen_height - 450)))" ('
    assert staged_load.count(compact_size) == 1
    assert "characters_per_line = 23" in staged_load and "characters_per_line = 10" in staged_load
    assert staged_load.count("wrap = true") == 3
    assert "wrap = true" in staged_load and "#[row]" not in staged_load
    for widget in ("show_replay", "change_difficulty", "cancel_orders", "delete", "ok", "cancel"):
        assert sum(line.strip() == f'id = "{widget}"' for line in staged_load.splitlines()) == 1, widget
    assert '{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 260 (' not in staged_load
    assert 'id = "slblSummary"' in staged_load and 'vertical_scrollbar_mode = "auto"' in staged_load
    staged_outro = (success / 'data/gui/window/outro.cfg').read_text(encoding='utf8')
    assert 'maximum_width = "(width - 48)"' in staged_outro
    assert 'maximum_height = "(height - 110)"' in staged_outro
    assert 'font_size = "(min(48, min(width / 32, height / 19)))"' in staged_outro
    assert 'y = "((height - 110 - text_height) / 2)"' in staged_outro
    assert 'text = _ "Press ESC to skip"' not in staged_outro
    assert staged_outro.count('id = "cancel"') == 1
    assert 'label = _ "Skip"' in staged_outro
    assert 'border_size = 20' in staged_outro
    assert 'definition = "revival_tutorial_hero"' in staged_outro
    assert 'font_family = "script"' in staged_outro and 'text = "(outro_text)"' in staged_outro
    # A subsequent call cannot silently replace the newly published app.
    before = {str(p.relative_to(success)): p.read_bytes() for p in success.rglob('*') if p.is_file()}
    assert run(success).returncode != 0
    assert before == {str(p.relative_to(success)): p.read_bytes() for p in success.rglob('*') if p.is_file()}
    print('PASS: fresh bundle, four text and eight scoped GUI transformations, original inputs, icons and repeat preservation')
    default = base / 'dist/Wesnoth.app'
    assert run(default, default_output=True).returncode == 0
    assert (default / 'wesnoth').is_file()
    print('PASS: unchanged work-root default output location assembles successfully')
print('ALL PACKAGE SAFETY FIXTURES PASS (fake executable/icons; no signing or native validation)')
