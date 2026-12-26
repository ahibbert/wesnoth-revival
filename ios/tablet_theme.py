"""Build the tablet resolution from the shared touch theme and upstream minimap."""
import re


def render(text, initial, rows, positions):
    # The full tablet resolution remains the stock iPad layout. Explicit
    # partials below keep its controls and reports usable on short canvases.
    start = text.index("    [partialresolution]")
    text = text[:start] + text[text.index("[/theme]", start):]
    text = text.replace("id=DefaultPhone", "id=DefaultTablet\n    hidden=yes", 1)
    text = text.replace('name= _ "theme^Default (Phone)"', 'name= _ "theme^Default"', 1)
    text = text.replace("id=1024x768", "id=1024x720-tablet", 1).replace("height=768", "height=720", 1)

    # Keep the stock commands, overlays, tooltips and checkbox types. Only
    # the map and six controls are needed from the minimap macro. The two
    # desktop terrain wells are replaced by full-width reports below.
    start = initial.index("#define MINIMAP_THEME\n") + len("#define MINIMAP_THEME\n")
    controls = initial[start:initial.index("    {STATUS_BOX ", start)]
    assert controls.count("[action]") == 6
    start = text.index("        {MINIMAP_THEME}")
    end = text.index("        [menu]", start)
    text = text[:start] + controls + "        {STATUS_BOX =+8 260 +72 +72 unit sidebar-panel right fixed}\n\n" + text[end:]

    def change(name, rect, **attrs):
        nonlocal text
        # Edit exactly one leaf, retaining other attributes regardless of
        # whether its reference precedes or follows its id.
        matches = list(re.finditer(r"(?m)^([ \t]+)id=" + re.escape(name) + r"[ \t]*$", text))
        if len(matches) != 1:
            raise ValueError(f"expected one tablet object {name}, found {len(matches)}")
        match = matches[0]
        begin = text.rindex("[", 0, match.start())
        end = text.index("[/", match.end())
        block = text[begin:end]
        attrs["rect"] = f'"{rect}"'
        for key, value in attrs.items():
            pattern = r"(?m)^([ \t]+)" + key + "=.*$"
            block, count = re.subn(pattern, lambda m: m[1] + key + "=" + value, block)
            if count == 0:
                pos = block.index("\n") + 1
                block = block[:pos] + match[1] + key + "=" + value + "\n" + block[pos:]
        text = text[:begin] + block + text[end:]

    change("screen", "0,0,1024,720")
    change("top-panel", "=,=,+748,+78")
    # Rect width/height expressions are extents, not absolute far edges.
    # `=+100` means the full reference width plus 100; use literal extents
    # for these two fixed-width toolbar buttons.
    change("menu-main", "=,=,+100,+60", ref="top-panel")
    change("actions-menu", "+100,=,+100,+60", ref="top-panel")
    change("map-area", "=,+0,+748,720")
    change("sidebar-panel", "+0,0,1024,720", image='"themes/classic/sidebar.png~SCALE(276,1024)"')
    # Keep the minimap next to the turn controls, with the whole cluster
    # ending on the screen's right and bottom edges.
    change("minimap-panel", "-422,-154,+154,+154", ref="sidebar-panel",
           xanchor="right", yanchor="bottom",
           image='"themes/classic/minimap.png~SCALE(154,154)"')
    change("mini-map", "=+2,=+2,+150,+150")
    for i in range(6):
        change(f"minimap-button-{i+1}", f"=+{168 + (i%2)*52},{6 + (i//2)*52},+48,+48",
               ref="sidebar-panel")
    change("button-endturn", "-198,-62,+192,+62", xanchor="right", yanchor="bottom")
    next_unit = '''        [action]
            id=button-nextunit
            image=large-button
            title= _ "Next Unit"
            items=cycle
            ref=sidebar-panel
            rect="-198,-130,+192,+62"
            xanchor=right
            yanchor=bottom
        [/action]
'''
    endturn_end = text.index("        [/action]", text.index("id=button-endturn")) + len("        [/action]\n")
    text = text[:endturn_end] + next_unit + text[endturn_end:]

    # One status row: all values use the same 34 px line box at y=22;
    # the cells follow a shared grid across the top panel.
    status = (
        ("turn", 202, 66, "icon-sideplaying", 17, "turn", 221, 47),
        ("gold", 268, 66, "gold-icon", 17, "gold", 287, 47),
        ("villages", 334, 72, "villages-icon", 17, "villages", 353, 53),
        ("units", 406, 62, "units-icon", 17, "num-units", 425, 43),
        ("upkeep", 468, 72, "upkeep-icon", 17, "status-upkeep", 487, 53),
        ("income", 540, 68, "income-icon", 17, "status-income", 559, 49),
        ("timeout", 608, 72, None, 0, "report_countdown", 608, 72),
        ("battery", 680, 68, None, 0, "status-battery", 680, 68),
    )
    for name, x, _width, icon, icon_width, value, value_x, value_width in status:
        if icon:
            change(icon, f"=+{x},=+30,=+{x + icon_width},=+47", ref="top-panel")
        change(value, f"=+{value_x},=+22,=+{value_x + value_width},=+56", ref="top-panel")

    # The generated status-box backgrounds came from the phone theme's two
    # resource rows. Keep the same boxes and widths on iPad, but put every
    # segment behind the single status baseline above. Their old y=0/y=38
    # coordinates left an empty upper strip and a second ragged green row.
    box_rows = (
        ("turn", 202, 58), ("gold", 268, 58), ("villages", 334, 64),
        ("units", 406, 54), ("upkeep", 468, 64), ("income", 540, 60),
        ("timeout", 608, 64), ("battery", 680, 60),
    )
    for name, x, width in box_rows:
        old = re.compile(
            r"(?m)^(\s*\{STATUS_BOX_BORDERLESS )\d+ \d+ [^\n]* "
            + re.escape(name) + r" top-panel fixed fixed\}$"
        )
        text, count = old.subn(
            lambda match: f"{match[1]}{x} 20 +{width} +30 {name} top-panel fixed fixed}}",
            text,
        )
        if count != 1:
            raise ValueError(f"expected one generated status background for {name}, found {count}")
    change("observers", "=+248,168,+20,+20", ref="sidebar-panel")
    change("image-tod", "=+8,226,+114,+30", ref="sidebar-panel")

    # Reserve the measured 150% line height for every text row. Keep
    # optional status/vision and trait/ability pairs in distinct cells.
    for name, x, y, width, height, size in (
        ("status-position", 8, 162, 236, 34, 19),
        ("terrain-description", 8, 196, 260, 30, 15),
        ("tod-stats", 126, 226, 58, 30, 16),
        ("status-terrain", 188, 226, 80, 30, 16),
        ("label-hp", 94, 258, 44, 30, 16),
        ("unit-hp", 138, 258, 130, 30, 16),
        ("label-xp", 94, 288, 44, 30, 16),
        ("unit-xp", 138, 288, 130, 30, 16),
        ("unit-status", 94, 318, 82, 30, 16),
        ("unit-vision", 178, 318, 90, 30, 16),
        ("label-mp", 8, 348, 44, 30, 16),
        ("unit-moves", 52, 348, 78, 30, 16),
        ("label-def", 142, 348, 46, 30, 16),
        ("unit-defense", 188, 348, 80, 30, 16),
        ("unit-description", 8, 378, 192, 34, 19),
        ("unit-side", 200, 378, 68, 34, 19),
        ("unit-type", 8, 412, 180, 34, 19),
        ("unit-level", 188, 412, 80, 34, 19),
        ("unit-alignment", 8, 446, 156, 26, 14),
        ("unit-race", 164, 446, 104, 26, 14),
        ("unit-traits", 8, 472, 158, 26, 14),
        ("unit-abilities", 166, 472, 102, 26, 14),
        ("unit-weapons", 8, 498, 260, 148, 16),
    ):
        change(name, f"=+{x},{y},+{width},+{height}", ref="sidebar-panel", font_size=str(size))

    compact = """
    [partialresolution]
        id=1024x540-tablet
        inherits=1024x720-tablet
        width=1024
        height=540
"""

    def partial_change(block, name, rect, **attrs):
        block += "        [change]\n            id=" + name + "\n"
        block += '            rect="' + rect + '"\n'
        for key, value in attrs.items():
            block += "            " + key + "=" + value + "\n"
        return block + "        [/change]\n"

    compact = partial_change(compact, "screen", "0,0,1024,540")
    compact = partial_change(compact, "sidebar-panel", "+0,0,1024,540")
    compact = partial_change(compact, "map-area", "=,+0,+748,540")
    compact = partial_change(compact, "minimap-panel", "-264,-110,-154,+0",
                             ref="sidebar-panel", xanchor="right", yanchor="bottom",
                             image="themes/classic/minimap-800.png")
    compact = partial_change(compact, "mini-map", "=+2,=+2,+106,+106", yanchor="bottom")
    compact = partial_change(compact, "button-endturn", "-146,-48,+0,+0",
                             xanchor="right", yanchor="bottom", image="large-button")
    compact = partial_change(compact, "button-nextunit", "-146,-102,+0,-54",
                             xanchor="right", yanchor="bottom", image="large-button")
    compact = partial_change(compact, "observers", "=+248,4,+20,+20", ref="sidebar-panel")
    compact = partial_change(compact, "status-position", "=+8,0,+236,+30",
                             ref="sidebar-panel", font_size="16")
    compact = partial_change(compact, "terrain-description", "=+8,30,+260,+30",
                             ref="sidebar-panel", font_size="15")
    compact = partial_change(compact, "image-tod", "=+8,60,+114,+30", ref="sidebar-panel")
    compact = partial_change(compact, "tod-stats", "=+126,60,+58,+30", ref="sidebar-panel", font_size="16")
    compact = partial_change(compact, "status-terrain", "=+188,60,+80,+30", ref="sidebar-panel", font_size="16")
    compact = partial_change(compact, "unit-box-topleft", "=+8,92,+3,+3", ref="sidebar-panel")
    for name, x, y, width, height in (
        ("label-hp", 94, 90, 44, 30), ("unit-hp", 138, 90, 130, 30),
        ("label-xp", 94, 120, 44, 30), ("unit-xp", 138, 120, 130, 30),
        ("unit-status", 94, 150, 82, 20), ("unit-vision", 178, 150, 90, 20),
        ("label-mp", 8, 170, 44, 30), ("unit-moves", 52, 170, 78, 30),
        ("label-def", 142, 170, 46, 30), ("unit-defense", 188, 170, 80, 30),
        ("unit-description", 8, 200, 192, 34), ("unit-side", 200, 200, 68, 34),
        ("unit-type", 8, 234, 180, 34), ("unit-level", 188, 234, 80, 34),
        ("unit-alignment", 8, 268, 156, 26), ("unit-race", 164, 268, 104, 26),
        ("unit-traits", 8, 294, 158, 26), ("unit-abilities", 166, 294, 102, 26),
        ("unit-weapons", 8, 320, 260, 72),
    ):
        compact = partial_change(compact, name, f"=+{x},{y},+{width},+{height}",
                                 ref="sidebar-panel")
    for index in range(6):
        x = 122 + (index % 3) * 50
        y = -146 + (index // 3) * 46
        compact = partial_change(compact, f"minimap-button-{index+1}",
                                 f"=+{x},{y},+46,+44", ref="sidebar-panel",
                                 yanchor="bottom")
    compact += "    [/partialresolution]\n"

    narrow = """
    [partialresolution]
        id=800x540-tablet
        inherits=1024x540-tablet
        width=800
        height=540
"""
    narrow = partial_change(narrow, "screen", "0,0,800,540")
    narrow = partial_change(narrow, "top-panel", "0,0,+524,+112")
    narrow = partial_change(narrow, "map-area", "=,+0,+524,540")
    narrow = partial_change(narrow, "sidebar-panel", "+0,0,800,540")
    narrow = partial_change(narrow, "menu-main", "=,=,=+100,=+54", ref="top-panel")
    narrow = partial_change(narrow, "actions-menu", "=,=+54,=+100,=+108", ref="top-panel")
    # Match the phone's three resource rows while retaining the tablet map
    # and sidebar widths. The disabled battery slot remains engine-managed.
    for name, icon, value, _, iw, _, vw, _ in rows:
        if name == "battery":
            continue
        x, y = positions[name]
        if icon:
            narrow = partial_change(narrow, icon, f"{x},{y+8},+{iw},+17")
            x += iw + 2
        narrow = partial_change(narrow, value, f"{x},{y},+{vw},+34")
    compact += narrow + "    [/partialresolution]\n"
    text = text.replace("[/theme]", compact + "[/theme]", 1)
    return "# Generated by ios/make-phone-theme.py --tablet from the Default theme.\n" + text
