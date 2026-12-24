#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Adapt English hints only in the assembled iOS bundle, before signing.

Source hashes pin the numbered WML lines. An upstream text or rule change
requires an explicit rebase instead of a silent partial rewrite.
"""
import hashlib
from textwrap import indent
from pathlib import Path
import sys

UNDO = "Open <b>Actions</b> and tap <b>Undo</b> to take back your last move."
SPEED = "For faster movement and combat, open <b>Menu</b>, then <b>Preferences</b>. In <b>General</b>, turn on accelerated speed and adjust the acceleration factor."
ROUTE = "To plan a journey over several turns, select a unit and tap a distant hex. The number on the route shows how many turns it will take. If move previews are on, tap the destination again to set off."
MOVE = ("The highlighted hexes show where {name} can move. A step on flat ground usually costs one <i>movement point</i>. "
        "Tap a highlighted hex to preview the route. Tap another to change it, or tap the same hex again to move. "
        "With move previews turned off, the first tap moves you. Use <b>Actions</b> then <b>Undo</b> to take back a move when allowed.")

PATCHES = {
    "tips.cfg": ("443962716bb49d9d014a0bbd198f7718e2c16e0dd04eac2777bee9b26e6981c7", {
        32: "Touch and hold a castle hex to choose <b>Recruit</b> or <b>Recall</b>. A unit placed closer to a village may reach it a turn earlier.",
        68: "Attacks deal <i>pierce</i>, <i>blade</i>, <i>impact</i>, <i>fire</i>, <i>cold</i> or <i>arcane</i> damage. Touch and hold a unit, then choose <b>Unit Description</b> to see its resistances and weaknesses.",
        160: "If you haven’t attacked or revealed new information, open <b>Actions</b> and tap <b>Undo</b> to reverse a move.",
        164: "Open <b>Actions</b> and choose <b>Show Enemy Moves</b> to see which hexes the enemy can reach.",
        265: SPEED,
    }),
    "campaigns/tutorial/utils/utils.cfg": ("f2c26a1d055b3731819f949554f54e14c62361780fc04403dfeede54985e5bfe", {
        65: UNDO,
        128: "<big>Tap to continue.</big>",
    }),
    "campaigns/tutorial/scenarios/01_Tutorial_part_1.cfg": ("c4a1ee7b95b56d63507bb249b7455ca656dc4e4a84f26cfabfc953bbd83d0f41", {
        161: "You’re playing as Konrad. Your mentor Delfador is across the river. Tap Konrad on the keep to see his abilities and stats on the right. To look around, drag the map or pinch to zoom.",
        169: "You’re playing as Li’sar. Your mentor Delfador is across the river. Tap Li’sar on the keep to see her abilities and stats on the right. To look around, drag the map or pinch to zoom.",
        175: "Tap Konrad",
        177: "Tap Li’sar",
        319: UNDO,
        360: MOVE.format(name="Konrad"),
        365: MOVE.format(name="Li’sar"),
        493: "Tap Konrad, then the quintain. Review the weapons and expected damage. Tap <b>Attack</b> when you’re ready, or cancel to reconsider.",
        498: "Tap Li’sar, then the quintain. Review the weapons and expected damage. Tap <b>Attack</b> when you’re ready, or cancel to reconsider.",
        581: "Each side gets a turn. When you’ve finished, tap <b>End Turn</b> at the bottom right. The other sides will take their turns. Check the flag at the top of the screen for the current turn and any turn limit.",
        740: "With your leader on a <i>keep</i>, touch and hold an empty castle hex, then choose <b>Recruit</b>. Recruit an Elvish Fighter. New recruits can act on your next turn.",
        989: "Touch and hold a unit, then choose <b>Unit Description</b> for its full details.",
        1040: "With move previews on, tap a reachable hex to check <i>defense</i> before moving. A higher percentage makes a unit harder to hit. Most units defend well in castles and villages but poorly in rivers. These quintains have a <i>magical</i> attack with a 70% chance to hit regardless of terrain.",
        1195: "After victory, the map turns gray. In <i>linger mode</i> you can inspect surviving units and their final positions. Tap <b>End Scenario</b> to continue the campaign.",
    }),
    "campaigns/tutorial/scenarios/02_Tutorial_part_2.cfg": ("f73cea99c31804530357ddf06c8c8661c8ab931b175b2639405cb3174a68d9e8", {
        292: "With your leader on the keep, touch and hold an empty castle hex and choose <b>Recall</b>. A veteran costs 20 gold. Look for experienced units with useful traits and abilities, and recruit fresh troops too.",
        324: "For details on healing, open <b>Menu</b>, choose <b>Help</b> and look under <i>Gameplay</i>.",
        333: "For abilities, weapon specials and traits, open <b>Menu</b> and choose <b>Help</b>.",
        477: "You forgot to recruit troops! " + UNDO,
        544: "You forgot to recruit troops! " + UNDO,
        557: "You forgot to capture a village! " + UNDO,
        611: ROUTE,
        713: "Open <b>Actions</b> and choose <b>Show Enemy Moves</b> to see where enemy units could reach. Check whether your wounded units are safe.",
        948: "Watch the sky image in the sidebar as turns pass. Time of day affects <i>Lawful</i>, <i>Neutral</i>, <i>Chaotic</i> and <i>Liminal</i> units differently. Check a unit’s alignment before deciding when to fight.",
        999: ROUTE,
        1008: "Open <b>Actions</b> and tap <b>Next Unit</b> to cycle through units that can still act. On phones, you can also tap <b>Next Unit</b> above <b>End Turn</b>. Check your plans before ending the turn.",
        1026: SPEED,
    }),
}

# The staged audit covers every transformed asset. These GUI transforms are
# deliberately separate from the line-pinned instruction edits above.
GUI_PATCHES = {
    "gui/window/message.cfg": "d7a32cbb5ce80bde23f57bf087ef7996985895a6300f6e062e658a041c42c34b",
    "gui/widget/button_default.cfg": "8922b876ffbf119681345062b8502f8c0beb392b797af16dd1d6e469bd925425",
    "campaigns/tutorial/gui/character_selection.cfg": "9ca443ac46a94cd270c1c4376e373d83e0f84258f2a6392d497246c323143864",
    "gui/window/unit_attack.cfg": "a6796076694b83cda00412a1cef174eaf4ae42250e55113019bb9de4909c7535",
    "gui/widget/unit_preview_pane.cfg": "803d9f95cff168de53328ddb51cbd84910f251261388638133443399cc001b60",
    "gui/window/attack_predictions.cfg": "6d677ddf63ac7db23f7db5158c2efd2b473127896b886d1226afbecdef1368ad",
    "gui/window/game_load.cfg": "987ad8ec8d69f619ff3c6ce0e10f78035844ef1f1cac11ad99b3b62390830ba9",
    "gui/window/outro.cfg": "0f3216247f0307a604ef29ca7fb39d98dbb39239282c882ffbd7b8cf86c4c073",
}
PATCHES.update({rel: (digest, {}) for rel, digest in GUI_PATCHES.items()})

def replace_section(text, start, end, replacement, rel):
    if text.count(start) != 1:
        raise SystemExit(f"Review touch transform: unexpected start anchor in {rel}")
    begin = text.index(start)
    finish = text.find(end, begin)
    if finish < 0:
        raise SystemExit(f"Review touch transform: unexpected end anchor in {rel}")
    return text[:begin] + replacement + text[finish + len(end):]

def prepare(app):
    if app.suffix != ".app" or app.is_symlink() or not app.is_dir():
        raise SystemExit("Expected an assembled iOS .app directory")
    changes = {}
    validated = {}
    for rel, (digest, replacements) in PATCHES.items():
        path = app / "data" / rel
        if app.resolve() not in path.resolve().parents:
            raise SystemExit(f"Bundle path escapes app: {rel}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise SystemExit(f"Review touch transform against changed source: {rel}")
        validated[rel] = raw
        if not replacements:
            continue
        lines = raw.decode("utf8").splitlines(keepends=True)
        for n, replacement in replacements.items():
            line = lines[n-1]
            # These help/continue paragraphs begin inside an existing multiline string.
            start = line.index('"') + 1 if line.count('"') == 2 else 0
            end = line.rindex('"')
            if start >= end or '"' in replacement or "\n" in replacement:
                raise SystemExit(f"Unexpected text boundary: {rel}:{n}")
            lines[n-1] = line[:start] + replacement + line[end:]
        changes[path] = "".join(lines).encode("utf8")

    button_rel = "gui/widget/button_default.cfg"
    button_text = validated[button_rel].decode("utf8")
    marker = "#undef _GUI_BUTTON_FONT_SIZE"
    definition = (
        '[button_definition]\n'
        '\tid = "revival_tutorial_hero"\n'
        '\tdescription = "Tutorial hero selection button."\n\n'
        '\t{_GUI_RESOLUTION () 112 160 88 16 6 (22) () 255}\n\n'
        '[/button_definition]\n\n'
    )
    # Keep the general-purpose buttons and message window intact.
    # Register the recovery window only in the iOS data loaded by the iOS launcher.
    layout = Path(__file__).with_name("revival-recovery.cfg").read_bytes()
    if hashlib.sha256(layout).hexdigest() != "71938d07c32c2e5660fe71e874b15adba4df6dc11094fad08e2ab39f85fecd87":
        raise SystemExit("Review touch transform: recovery dialog layout changed")
    message_rel = "gui/window/message.cfg"
    changes[app / "data" / message_rel] = validated[message_rel].rstrip() + b"\n\n" + layout
    definition += """[button_definition]
id = "revival_recovery_choice"
    description = "Large choices for recovery fallback confirmation."

    {_GUI_RESOLUTION () 128 208 88 32 16 (22) () 255}
[/button_definition]

"""
    if button_text.count(marker) != 1 or 'id = "revival_tutorial_hero"' in button_text:
        raise SystemExit("Review touch transform: unexpected default button anchor")
    changes[app / "data" / button_rel] = button_text.replace(marker, definition + marker, 1).encode("utf8")

    selector_rel = "campaigns/tutorial/gui/character_selection.cfg"
    selector = validated[selector_rel].decode("utf8")
    button_line = "                            [button]"
    selector_lines = selector.splitlines(keepends=True)
    matches = [i for i, line in enumerate(selector_lines) if line.rstrip("\r\n") == button_line]
    if len(matches) != 2 or selector.count('return_value = 1') != 1 or selector.count('return_value = 2') != 1:
        raise SystemExit("Review touch transform: unexpected Tutorial hero selector structure")
    if "revival_tutorial_hero" in selector:
        raise SystemExit("Review touch transform: Tutorial hero selector already transformed")
    for i in reversed(matches):
        selector_lines.insert(i + 1, '                                definition = "revival_tutorial_hero"\n')
    changes[app / "data" / selector_rel] = "".join(selector_lines).encode("utf8")

    attack_rel = "gui/window/unit_attack.cfg"
    attack = validated[attack_rel].decode("utf8")
    attack = attack.replace("\n\t\t\t{GUI_FILLER_ROW HEIGHT=10}\n", "\n", 1)
    if "{GUI_FILLER_ROW HEIGHT=10}" in attack:
        raise SystemExit("Review touch transform: duplicate attack-window filler")
    button_row = '''#define _GUI_BUTTON_ROW
[grid]

	[row]
		[column]
			grow_factor = 1
			border = "all"
			border_size = 5
			[button]
				id = "damage_calculation"
				definition = "default"
				label = _ "Damage Calculation"
			[/button]
		[/column]
		[column]
			border = "all"
			border_size = 5
			[button]
				id = "ok"
				definition = "default"
				label = _ "Attack"
			[/button]
		[/column]
		[column]
			border = "all"
			border_size = 5
			[button]
				id = "cancel"
				definition = "default"
				label = _ "Cancel"
			[/button]
		[/column]
	[/row]

[/grid]
#enddef'''
    attack = replace_section(attack, "#define _GUI_BUTTON_ROW", "#enddef", button_row, attack_rel)
    changes[app / "data" / attack_rel] = attack.encode("utf8")

    preview_rel = "gui/widget/unit_preview_pane.cfg"
    preview = validated[preview_rel].decode("utf8")
    preview_macros = {
        "#define _GUI_UNIT_PREVIEW_PANE_MINIMAL_LEFT": '''#define _GUI_UNIT_PREVIEW_PANE_MINIMAL_LEFT
	[grid]
		[row]
			[column]
				border = "right"
				border_size = 5
				[grid]
					[row]
						[column]
							{_GUI_UNIT_PREVIEW_PANE_TYPE_DRAWING}
						[/column]
					[/row]
					[row]
						[column]
							[button]
								id = "type_profile"
								definition = "default"
								label = _ "Profile"
							[/button]
						[/column]
					[/row]
				[/grid]
			[/column]
			[column]
				grow_factor = 1
				[label]
					id = "type_details_minimal"
					definition = "default_small"
					text_alignment = "right"
				[/label]
			[/column]
		[/row]
	[/grid]
#enddef''',
        "#define _GUI_UNIT_PREVIEW_PANE_MINIMAL_RIGHT": '''#define _GUI_UNIT_PREVIEW_PANE_MINIMAL_RIGHT
	[grid]
		[row]
			[column]
				grow_factor = 1
				[label]
					id = "type_details_minimal"
					definition = "default_small"
					text_alignment = "left"
				[/label]
			[/column]
			[column]
				border = "left"
				border_size = 5
				[grid]
					[row]
						[column]
							{_GUI_UNIT_PREVIEW_PANE_TYPE_DRAWING}
						[/column]
					[/row]
					[row]
						[column]
							[button]
								id = "type_profile"
								definition = "default"
								label = _ "Profile"
							[/button]
						[/column]
					[/row]
				[/grid]
			[/column]
		[/row]
	[/grid]
#enddef''',
    }
    for start, replacement in preview_macros.items():
        preview = replace_section(preview, start, "#enddef", replacement, preview_rel)
    changes[app / "data" / preview_rel] = preview.encode("utf8")

    predictions_rel = "gui/window/attack_predictions.cfg"
    predictions = validated[predictions_rel].decode("utf8")
    # Move the existing translated controls together inside a nested grid.
    # The outer grid must still have one column in every row.
    window_start = predictions.index("[window]")
    row_start = "\n\t\t\t[row]"
    row_end = "\n\t\t\t[/row]"
    window = predictions[window_start:]
    if window.count(row_start) != 3 or window.count(row_end) != 3:
        raise SystemExit("Review touch transform: unexpected attack-prediction rows")
    first = window.index(row_start)
    body = window.index(row_start, first + 1)
    last = window.rindex(row_start)
    end = window.index(row_end, last) + len(row_end)
    columns = []
    for row, widget_id in ((window[first:body], "title"), (window[last:end], "cancel")):
        if row.count("[column]") != 1 or row.count(f'id = "{widget_id}"') != 1:
            raise SystemExit("Review touch transform: unexpected attack-prediction control")
        column = row[row.index("[column]"):row.index("[/column]") + len("[/column]")]
        columns.append(indent("\t" * 4 + column, "\t" * 3))
    header = (
        "\n\t\t\t[row]\n\t\t\t\t[column]\n\t\t\t\t\thorizontal_grow = true\n"
        "\t\t\t\t\t[grid]\n\t\t\t\t\t\t[row]\n"
        + "\n".join(columns)
        + "\n\t\t\t\t\t\t[/row]\n\t\t\t\t\t[/grid]\n\t\t\t\t[/column]\n\t\t\t[/row]\n"
    )
    predictions = predictions[:window_start] + window[:first] + header + window[body:last] + window[end:]
    changes[app / "data" / predictions_rel] = predictions.encode("utf8")

    load_rel = "gui/window/game_load.cfg"
    load_window = validated[load_rel].decode("utf8")
    minimap_size = "{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 260 ("
    compact_minimap_size = '{GUI_FORCE_WIDGET_MINIMUM_SIZE 260 "(min(260, max(90, screen_height - 450)))" ('
    # Reserve space for the footer. Use the existing row breaks between
    # options so large text does not push Cancel outside the dialog.
    for old, new, count in (
        (minimap_size, compact_minimap_size, 1),
        ("#[/row]", "[/row]", 2),
        ("#[row]", "[row]", 2),
        ("wrap = false", "wrap = true", 1),
    ):
        if load_window.count(old) != count:
            raise SystemExit(f"Review touch transform: unexpected Load layout at {old}")
        load_window = load_window.replace(old, new, count)
    # The widest filename and date set the width of every save row. Limit
    # both labels, leaving the linked sort headers and stored names intact.
    for field, limit in (("filename", 23), ("date", 10)):
        pad = "\n" + "\t" * 10
        cell = f'id = "{field}"{pad}definition = "default"{pad}linked_group = "{field}"'
        if load_window.count(cell) != 1:
            raise SystemExit(f"Review touch transform: unexpected Load column {field}")
        wrapped = f"{cell}{pad}wrap = true{pad}characters_per_line = {limit}"
        load_window = load_window.replace(cell, wrapped, 1)
    changes[app / "data" / load_rel] = load_window.encode("utf8")

    outro_rel = "gui/window/outro.cfg"
    outro = validated[outro_rel].decode("utf8")
    # A positive maximum height enables multiline layout. Leave room
    # below the credits for the same 88px button used by the tutorial.
    outro = replace_section(
        outro,
        'x = 0\n\t\t\t\t\ty = {GUI__TEXT_VERTICALLY_CENTRED}',
        'font_size = 80',
        'x = 24\n'
        '\t\t\t\t\ty = "((height - 110 - text_height) / 2)"\n'
        '\t\t\t\t\tw = "(width - 48)"\n'
        '\t\t\t\t\th = "(text_height)"\n'
        '\t\t\t\t\tmaximum_width = "(width - 48)"\n'
        '\t\t\t\t\tmaximum_height = "(height - 110)"\n'
        '\t\t\t\t\tfont_size = "(min(48, min(width / 32, height / 19)))"',
        outro_rel,
    )
    outro = replace_section(
        outro,
        '\n\t\t\t\t[text]\n\t\t\t\t\tx = "(screen_width - text_width - 20)"',
        '\n\t\t\t\t[/text]',
        '',
        outro_rel,
    )
    skip_button = '''		# The translated skip control remains available to touch users.
		[grid]
			[row]
				grow_factor = 1

				[column]
					horizontal_alignment = "right"
					vertical_alignment = "bottom"
					border = "all"
					border_size = 20

					[button]
						id = "cancel"
						definition = "revival_tutorial_hero"
						label = _ "Skip"
					[/button]
				[/column]
			[/row]
		[/grid]'''
    outro = replace_section(
        outro,
        '\t\t# No contents. The only text is drawn in the background by the canvas.\n\t\t[grid]',
        '\t\t[/grid]',
        skip_button,
        outro_rel,
    )
    changes[app / "data" / outro_rel] = outro.encode("utf8")

    for path, data in changes.items():
        path.write_bytes(data)
    print("Prepared touch instructions in", len(changes), "bundled files")

if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
