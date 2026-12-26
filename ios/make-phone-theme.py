#!/usr/bin/env python3
"""Generate the phone theme, or the iPad variant with --tablet, from the Default theme.

The phone theme keeps the stock art. Below 768 logical pixels high it
places the minimap beside the turn controls so the reports above can
grow with the player's text setting. Narrow windows also stack the
menus and show three rows of resources. Only phone-sized iOS screens
select this theme (see display.cpp).

Historical changes, before the responsive layout:

Round 3 (22 Dec 2026), from hands-on feedback on round 2:
- Round 2 missed that every landscape iPhone actually runs the
  1024x600 *partial* resolution (logical height 660 < 768), whose
  [change]s silently restored the tiny 80x22 End Turn and shrank the
  sidebar unit-panel rows. The partial is now fixed up too.
- Menu/Actions were ~24 logical px tall because the top panel was only
  34; the panel is now 65, making the buttons ~60 tall.
- The top-bar crowding was the round-2 font growth landing in
  unchanged box/value widths (upkeep "0 (0)" ran into income). Upkeep
  and income boxes and values are widened; the status row is dropped
  20 px so it centres against the taller buttons.

Round 4 (22 Dec 2026), from hands-on feedback on round 3:
- The buttons still rendered small: gui::button::calculate_size()
  resets every button to its artwork's natural size, discarding the
  theme rect. Fixed in code (display.cpp re-applies the theme
  location on phone-sized screens), not here.
- The top-left buttons sat under the Dynamic Island / in the screen
  corner. Fixed in code (theme.cpp shifts top-bar objects right by
  the safe-area inset on phone-sized screens), not here.
- The six minimap toggle buttons (25 px checkboxes: zoom reset,
  terrain / units / villages layers, unit and terrain colour
  coding) are unusable on a phone, so they are REMOVED from this
  theme entirely (Aydin's ruling): the base resolution inlines the
  MINIMAP_THEME macro body from _initial.cfg with the [action]
  blocks stripped, and the 1024x600 partial [remove]s them and
  widens the minimap into their column. The minimap itself is
  unchanged.
- The sidebar "def" label (25 px) was narrower than the word at the
  phone font size and the defense value box (30 px) could not hold
  "100%" on one line; both are widened in the base resolution and
  in the partial's [change]s.

Round 5 (23 Dec 2026), Aydin's request:
- A "Next Unit" button (theme action running the stock "cycle"
  hotkey command) is stacked directly above End Turn in the sidebar.
  On a phone the map shows far less than on desktop, so jumping to
  the next unit with moves left earns a permanent button instead of
  a menu trip. It is defined once, in the base resolution; the
  1024x600 partial inherits it (a partial only overrides what it
  lists, and its End Turn [change] uses the same rect and anchors,
  so the stack lands identically there).

Round 9 (23 Dec 2026), from hands-on play on round 8 ("buttons are
bigger but info is still looking weird"), with the geometry measured
in spec space against the game's own font:
- Top bar: round 3 widened only upkeep/income, but at the phone
  font size (19) the remaining value boxes are sized for the
  desktop font (15). Measured with Lato at 19 px: turn "100/100"
  is 74.7 px in a 65 px value box and upkeep "-12 (34)" is 70.1 px
  in a 66 px box - draw_report ellipsizes both, so real mid-game
  values truncate. The income value box (68) also overshoots its
  own status box by 19 px. All six boxes and value rects are now
  widened so the worst-case strings fit with slack (the chain has
  ~500 px of empty bar to grow into; it still ends ~150 px clear
  of the minimap).
- Sidebar "def" pair: nothing was actually screen-clipped - the
  pair's right edge lands exactly on the sidebar art's inner frame
  line (the 181 px art stretched over the 242 px sidebar), which
  reads as clipping. The pair is inset 20 px left, which also
  aligns its right edge with the HP/XP value column's right edge.
"""
import re
import sys
from pathlib import Path
import argparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument("--output", type=Path)
parser.add_argument("--tablet", action="store_true", help="generate default_tablet.cfg")
args = parser.parse_args()
SRC = args.source_root / "data/themes/default.cfg"
filename = "default_tablet.cfg" if args.tablet else "default_phone.cfg"
DST = args.output or args.source_root / "data/themes" / filename

text = SRC.read_text(encoding="utf-8")

def sub(pattern, repl, count=0, required=True):
    global text
    new, n = re.subn(pattern, repl, text, count=count)
    if required and n == 0:
        print("MISSING PATTERN:", pattern)
        sys.exit(1)
    text = new
    return n

# Theme identity.
sub(r"id=Default\n", "id=DefaultPhone\n", count=1)
sub(r'name= _ "theme\^Default"', 'name= _ "theme^Default (Phone)"', count=1)

# Touch long-form details route. The action entry comes first so the
# full live report is easy to reach on a touch device.
sub(r'(?m)(id=actions-menu\n[ \t]*title=.*\n[ \t]*image=.*\n[ \t]*items=)undo,',
    r'\1unit_terrain_details,undo,', count=1)
sub(r'"describeterrain,describeunit,renameunit,"',
    '"describeterrain,describeunit,unit_terrain_details,renameunit,"', count=1)

# Font macros: +4/+4/+3/+3 points, heights scaled to match.
for macro, old, new in [
    ("DEFAULT_FONT_NORMAL", 17, 21),
    ("DEFAULT_FONT_SMALL", 15, 19),
    ("DEFAULT_FONT_TINY", 13, 16),
    ("DEFAULT_FONT_REALLYTINY", 11, 14),
    ("DEFAULT_FONT_NORMAL_HEIGHT", 22, 27),
    ("DEFAULT_FONT_SMALL_HEIGHT", 19, 24),
    ("DEFAULT_FONT_TINY_HEIGHT", 17, 21),
    ("DEFAULT_FONT_REALLYTINY_HEIGHT", 15, 18),
    ("DEFAULT_FONT_REALLYTINY_HEIGHT_SHORTER", 13, 16),
]:
    sub(r"#define %s\n%d#enddef" % (macro, old),
        "#define %s\n%d#enddef" % (macro, new), count=1)

# Wider sidebar: the map area (and top panel) shrink from 842 to 782
# reference px, so the sidebar grows 182 -> 242 px (+33%). Everything in
# the sidebar anchors to sidebar-panel / the unit boxes, so it follows.
n = sub(r"\+842", "+782")
print("sidebar split replacements:", n)

# The canvas can be 1024 wide with a 242-wide sidebar and a 150-pixel
# left inset. Keep both rows inside x=632. Only widths >=1152 show a
# battery. At font scale 150 the engine gives 19-point reports a 34-pixel
# line box. The clock needs 16 pixels for its icon plus 122 for "12:59 AM".
sub(r'rect="=,=,\+782,\+27"', 'rect="=,=,+782,+78"', count=1)
sub(r'rect="=,=\+1,\+100,=-4"', 'rect="=,=+9,+100,+60"', count=1)

# Box name, icon id, value id, icon x/width, value x/width, row top.
rows = [
    ("turn", "icon-sideplaying", "turn", 202, 25, 229, 110, 2),
    ("gold", "gold-icon", "gold", 342, 17, 361, 81, 2),
    ("villages", "villages-icon", "villages", 445, 17, 464, 78, 2),
    ("units", "units-icon", "num-units", 545, 17, 564, 66, 2),
    ("upkeep", "upkeep-icon", "status-upkeep", 202, 25, 229, 108, 40),
    ("income", "income-icon", "status-income", 342, 25, 369, 86, 40),
    ("battery", None, "status-battery", 636, 0, 636, 108, 40),
    ("timeout", None, "report_countdown", 466, 0, 466, 152, 40),
]
# Edit ordinary objects, not [change] children of the base resolution.
sub(r"\{COUNTDOWN_THEME_STATUS \{DEFAULT_FONT_SMALL\}\}", """[report_countdown]
                id=report_countdown
                font_size={DEFAULT_FONT_SMALL}
                ref=timeout-box-center
                rect="=,=-3,+80,+20"
                xanchor=fixed
                yanchor=fixed
            [/report_countdown]""", count=1)

def top_rect(nid, rect):
    sub(r'(?m)^([ \t]+id=' + re.escape(nid) + r'\n(?:[ \t]+[^\[\]\n]*\n)*?[ \t]+rect=)"[^"]+"',
        lambda m: m[1] + '"' + rect + '"', count=1)

boxes = []
for name, icon, value, x, iw, vx, vw, y in rows:
    # The nine transparent reference pieces span an additional 8 pixels.
    boxes.append(f"        {{STATUS_BOX_BORDERLESS {x} {y - 2} +{vx + vw - x - 8} +30 {name} top-panel fixed fixed}}")
    if icon:
        top_rect(icon, f"{x},{y + 8},+{iw},+17")
    top_rect(value, f"{vx},{y},+{vw},+34")

start_top = text.index("        {STATUS_BOX_BORDERLESS ")
end_top = text.index("        {COUNTDOWN_THEME}", start_top) + len("        {COUNTDOWN_THEME}")
assert text[start_top:end_top].count("{STATUS_BOX_BORDERLESS ") == 7
text = text[:start_top] + "\n".join(boxes) + text[end_top:]
# Each width reserves the same clock position with or without a battery.
a = text.index("        # If the device has no battery")
b = text.index("        [/no_battery]", a)
text = text[:a] + """        [no_battery]
            [remove]
                id=battery
            [/remove]
""" + text[b:]

# End Turn (base resolution): 168x44 -> 192x62 reference px, nudged to
# keep its corner anchor.
sub(r'rect="-173,-50,\+168,\+44"', 'rect="-198,-68,+192,+62"', count=1)

# Narrow phone and tablet windows share these three resource rows.
positions = {
    "turn": (106, 2), "upkeep": (254, 2),
    "villages": (106, 39), "units": (211, 39), "gold": (304, 39),
    "income": (106, 76), "timeout": (237, 76),
}

if args.tablet:
    from tablet_theme import render

    initial = (args.source_root / "data/themes/_initial.cfg").read_text(encoding="utf-8")
    DST.write_bytes(render(text, initial, rows, positions).encode("utf-8"))
    print("wrote", DST)
    sys.exit(0)

# Next Unit (round 5): a second sidebar action stacked directly above
# End Turn - same art, width and anchors, its rect shifted up by the
# End Turn height plus a 6 px gap (68 + 62 + 6 = 136). Defined only
# here, in the base resolution; the partials inherit it (see the
# docstring). "cycle" is the stock Next Unit hotkey command, so the
# button does exactly what pressing 'n' does.
sub(r'items=endturn\n            ref=sidebar-panel\n            rect="-198,-68,\+192,\+62"\n            xanchor=right\n            yanchor=bottom\n        \[/action\]',
    'items=endturn\n            ref=sidebar-panel\n            rect="-198,-68,+192,+62"\n            xanchor=right\n            yanchor=bottom\n        [/action]\n'
    '        [action]\n'
    '            id=button-nextunit\n'
    '            image=large-button\n'
    '            title= _ "Next Unit"\n'
    '            items=cycle\n'
    '            ref=sidebar-panel\n'
    '            rect="-198,-136,+192,+62"\n'
    '            xanchor=right\n'
    '            yanchor=bottom\n'
    '        [/action]',
    count=1)

# Unit panel "def" pair (base resolution): the label box (25 px) is
# narrower than the word at the phone TINY size, and the value box
# (30 px) cannot hold "100%" on one line - the value wrapped and
# crowded the level text beside it. Widen both; the pair stacks
# downward from the HP/XP/MP rows, so nothing else moves.
# Round 10: inset deepened to -22 and the defense value widened
# to 54 px - emulator text metrics on the bundled Lato show the
# worst-case defense string " 100%" otherwise ending ~6 px from
# the sidebar art's tile seam (device x ~1373), which reads as
# clipped. (Pixel measurement of the round-9 screenshot also
# showed the -19 inset had never taken effect on the phone -
# an install-side failure, not a data one; the values in this
# file were verified byte-identical in the round-9 package.)
# Round 9: the pair is also inset 20 px left (x1 +1 -> -19 relative
# to the MP label): its right edge otherwise lands exactly on the
# sidebar art's inner frame line, which reads as clipping. The
# defense value hangs off the label, so it follows automatically.
sub(r'text= _ "def"\n            rect="\+1,=,\+25,\+14"',
    'text= _ "def"\n            rect="-22,=,+32,+14"', count=1)
sub(r'id=unit-defense\n                font_size=\{DEFAULT_FONT_TINY\}\n                rect="=-5,\+0,\+30,\+14"',
    'id=unit-defense\n                font_size={DEFAULT_FONT_TINY}\n                rect="=-5,+0,+54,+14"', count=1)

# Replace both desktop partials. The engine selects the first matching
# resolution, so retaining the 600-high partial would mask the reflow.
start = text.index("    [partialresolution]")
end = text.index("[/theme]", start)
assert text[start:end].count("[partialresolution]") == 2
assert "id=1024x600" in text[start:end] and "id=800x600" in text[start:end]
text = text[:start] + text[end:]

# Minimap toggles (base resolution): inline the MINIMAP_THEME macro
# body from _initial.cfg with the [action] blocks stripped. This is
# done last, after every other substitution, so the body lands
# verbatim - exactly as the parse-time macro expansion would have
# produced it, minus the buttons. (In the base layout the buttons
# floated over the minimap's left edge, so no rect needs reclaiming
# here; the minimap itself is unchanged.)
INITIAL_SRC = args.source_root / "data/themes/_initial.cfg"
initial_text = INITIAL_SRC.read_text(encoding="utf-8")
mstart = initial_text.index("#define MINIMAP_THEME\n") + len("#define MINIMAP_THEME\n")
mend = initial_text.index("#enddef", mstart)
minimap_body = initial_text[mstart:mend]
minimap_body = re.sub(r"[ \t]*\[action\]\n.*?\[/action\]\n", "", minimap_body, flags=re.S)
assert "minimap-button" not in minimap_body
sub(r"\{MINIMAP_THEME\}", lambda m: minimap_body.rstrip("\n"), count=1)

# Compact phone only. The landscape 1024x540 resolution is the first fit on
# Aydin's iPhone 16 Pro Max canvas. Keep a small status bar to the right of
# the camera cutout, move Menu to a separate settings button, float the live
# minimap over the map, and give the remaining unit panel only the width its
# contents need. The 800-wide shell below keeps its existing behavior.
compact = """
    [partialresolution]
        id=1024x540-phone
        inherits=1024x768
        width=1024
        height=540
"""
def compact_change(nid, rect, **attrs):
    global compact
    compact += "        [change]\n            id=" + nid + "\n"
    compact += '            rect="' + rect + '"\n'
    for key, value in attrs.items():
        compact += "            " + key + "=" + value + "\n"
    compact += "        [/change]\n"

compact_change("screen", "0,0,1024,540")
# The top bar tightly wraps the six counters and clears the approximately
# 118px Dynamic Island cutout plus a small gap on the 1434px canvas.
compact_change("top-panel", "130,0,+546,+34", ref="screen", xanchor="fixed", yanchor="fixed",
               image='"themes/classic/menubar.png~SCALE(546,34)"')
# The sidebar art and its widgets now use a 230px panel.
compact_change("sidebar-panel", "=+794,0,+230,540", ref="screen",
               xanchor="right", yanchor="top",
               image='"themes/classic/sidebar.png~SCALE(230,700)"')
compact_change("map-area", "0,0,+794,540",
               xanchor="left", yanchor="top")
# Keep the replay strip 10px clear of the floating minimap frame.
compact_change("replay-panel", "0,138,+1060,+41", ref="screen",
               xanchor="fixed", yanchor="fixed")
compact_change("minimap-panel", "-134,=+44,+124,+124",
               ref="map-area", xanchor="right", yanchor="fixed",
               image='"themes/classic/minimap.png~SCALE(124,124)"')
compact_change("mini-map", "=+7,=+7,+110,+110", xanchor="right", yanchor="fixed")
# The original header consists of two 15px text wells and the time-of-day
# frame. Replace only the compact version with three unbroken rows.
for group in ("terrain-info", "terrain-description", "tod"):
    for part in ("topleft", "top", "topright", "left", "center", "right", "botleft", "bottom", "botright"):
        compact += f"        [remove]\n            id={group}-box-{part}\n        [/remove]\n"
# MINIMAP_THEME declares a spare top-level [terrain] before the real
# [status][terrain]. Remove the former so [change] updates the report.
compact += "        [remove]\n            id=terrain-description\n        [/remove]\n"
compact_change("unit-box-topleft", "=+7,96,+3,+3", ref="sidebar-panel")
compact += "        [remove]\n            id=status-position\n        [/remove]\n"
# Place the optional observer icon inside the remaining right margin.
compact_change("observers", "=+210,4,+16,+16", ref="sidebar-panel")
compact_change("terrain-description", "=+8,34,+214,+30", ref="sidebar-panel")
compact_change("image-tod", "=+8,64,+96,+30", ref="sidebar-panel")
compact_change("tod-stats", "=+107,64,+54,+30", ref="sidebar-panel", font_size="16")
compact_change("status-terrain", "=+163,64,+67,+30", ref="sidebar-panel", font_size="16")
compact_change("button-nextunit", "1212,524,+104,+88", ref="screen",
               xanchor="fixed", yanchor="fixed")
compact_change("button-endturn", "1324,524,+104,+88", ref="screen",
               xanchor="fixed", yanchor="fixed", image="large-button")
# Keep HP and XP beside the portrait. Put movement and defence on a
# shared line below it. A 16px label needs a 30px line at 150% scale.
# Every row uses a direct reference so translated text and optional
# statuses cannot shift the next field. Coordinates are sidebar-relative.
for field, x, y, width, height, size in (
    ("label-hp", 88, 94, 37, 30, None),
    ("unit-hp", 125, 94, 105, 30, None),
    ("label-xp", 88, 124, 37, 30, None),
    ("unit-xp", 125, 124, 105, 30, None),
    ("unit-status", 88, 155, 64, 18, None),
    ("unit-vision", 152, 154, 78, 20, None),
    ("label-mp", 8, 174, 42, 30, None),
    ("unit-moves", 50, 174, 72, 30, None),
    ("label-def", 126, 174, 40, 30, None),
    ("unit-defense", 166, 174, 64, 30, None),
    ("unit-description", 8, 204, 167, 34, 19),
    ("unit-side", 175, 204, 55, 34, None),
    ("unit-type", 8, 238, 152, 34, None),
    ("unit-level", 160, 238, 70, 34, None),
    ("unit-alignment", 8, 272, 140, 26, 14),
    ("unit-race", 148, 272, 82, 26, 14),
    ("unit-traits", 8, 298, 112, 26, 14),
    ("unit-abilities", 120, 298, 110, 26, 14),
    ("unit-weapons", 8, 324, 222, 72, None),
):
    attrs = {"ref": "sidebar-panel"}
    if size is not None:
        attrs["font_size"] = str(size)
    compact_change(field, f"=+{x},{y},+{width},+{height}", **attrs)
# Build 20: six counter values share one baseline in a bar whose rect tightly
# wraps them. Menu is a separate 88x88 settings button docked below the bar and
# uses a transparent base and the shipped settings icon; native rendering
# centres and scales the glyph while preserving the full touch target.
compact_change("menu-main", "130,42,+88,+88", ref="screen",
               xanchor="fixed", yanchor="fixed",
               title="", image="misc/blank",
               overlay="icons/action/settings")
for nid, rect, size in (
    ("icon-sideplaying", "130,8,+25,+17", None),
    ("turn", "157,0,+86,+34", "16"),
    ("gold-icon", "251,8,+17,+17", None),
    ("gold", "270,0,+62,+34", "16"),
    ("villages-icon", "340,8,+17,+17", None),
    ("villages", "359,0,+52,+34", "16"),
    ("units-icon", "419,8,+17,+17", None),
    ("num-units", "438,0,+44,+34", "16"),
    ("upkeep-icon", "490,8,+25,+17", None),
    ("status-upkeep", "517,0,+72,+34", "16"),
    ("income-icon", "597,8,+25,+17", None),
    ("status-income", "624,0,+52,+34", "16"),
):
    attrs = {}
    if size is not None:
        attrs["font_size"] = size
    compact_change(nid, rect, **attrs)
compact += """        [remove]
            id=report_countdown
        [/remove]
        [remove]
            id=status-battery
        [/remove]
"""
compact += """        [remove]
            id=actions-menu
        [/remove]
"""
compact += "    [/partialresolution]\n"
# At width 800 the 242-pixel sidebar and a 150-pixel left inset
# leave 408 pixels. Stack the menus in the first 100 and use the
# remaining 308 for three rows. Use absolute positions for the icons
# and values, just like the wider top bar. The disabled battery slot
# is removed by the engine below width 1152.
compact += """
    [partialresolution]
        id=800x540-phone
        inherits=1024x540-phone
        width=800
        height=540
"""
compact_change("screen", "0,0,800,540")
compact_change("top-panel", "0,0,+558,+112",
               image='"themes/classic/menubar.png~SCALE(558,112)"')
compact_change("map-area", "=,+0,+558,540")
compact_change("sidebar-panel", "+0,0,800,540")
compact_change("menu-main", "0,1,+100,+54", ref="top-panel")
for name, icon, value, _, iw, _, vw, _ in rows:
    if name == "battery":
        continue
    x, y = positions[name]
    if icon:
        compact_change(icon, f"{x},{y + 8},+{iw},+17")
        x += iw + 2
    compact_change(value, f"{x},{y},+{vw},+34")

# Phase 0/1 phone shell. Keep the existing iPhone selector and every iPad /
# desktop theme route unchanged. The map remains the input surface; no
# non-interactive report overlay covers it or passes taps through.
compact_change("top-panel", "0,0,+800,+78",
               xanchor="top", yanchor="fixed",
               image='"themes/classic/menubar.png~SCALE(800,78)"')
compact_change("map-area", "=,+0,+800,540")
compact_change("main-map", "=,=,=,=")
compact_change("menu-main", "0,1,+98,+54", ref="top-panel")

# One-line glance values in the upper row and economy values in the lower.
for name, icon, value, x, iw, vx, vw, y in rows:
    if name == "battery":
        continue
    compact_change(value, f"{vx},{y},+{vw},+34")
    if icon:
        compact_change(icon, f"{x},{y + 8},+{iw},+17")
compact_change("image-tod", "640,2,+96,+34", ref="top-panel", xanchor="fixed", yanchor="fixed")
compact_change("report_countdown", "466,40,+152,+34")
compact_change("tod-stats", "738,2,+58,+34", ref="top-panel", xanchor="fixed", yanchor="fixed", font_size="16")

# The first shell stage deliberately has no overlaid report sheet. Keep the
# full-width map as the only map hit surface and put the navigation controls
# at the lower right. Selection details and contextual actions require the
# GUI2/C++ state bridge and are deferred instead of being represented by a
# non-interactive theme panel that could pass taps through to the map.
compact_change("button-nextunit", "=+524,-68,+112,+62", ref="screen",
               xanchor="right", yanchor="bottom")
compact_change("button-endturn", "=+650,-68,+112,+62", ref="screen",
               xanchor="right", yanchor="bottom")

# Remove the permanent sidebar and its report/minimap objects. Full reports
# remain reachable through the existing Unit and Terrain Details menu route.
for hidden in (
    "sidebar-panel", "minimap-panel", "mini-map",
    "unit-box-topleft", "unit-box-top", "unit-box-topright",
    "unit-box-left", "unit-box-center", "unit-box-right",
    "unit-box-botleft", "unit-box-bottom", "unit-box-botright",
    "status-position", "status-terrain", "terrain-description",
    "unit-image", "label-hp", "unit-hp",
    "label-xp", "unit-xp", "label-mp", "unit-moves", "label-def",
    "unit-defense", "unit-status", "unit-vision", "unit-description",
    "unit-side", "unit-type", "unit-level", "unit-alignment",
    "unit-race", "unit-traits", "unit-abilities", "unit-weapons",
):
    compact += f"        [remove]\n            id={hidden}\n        [/remove]\n"
compact += "    [/partialresolution]\n"
text = text.replace("[/theme]", compact + "[/theme]", 1)

header = (
    "# Revival (iOS): phone variant generated from data/themes/default.cfg\n"
    "# by ios/make-phone-theme.py. Compact layouts place the minimap beside\n"
    "# the turn controls. Narrow windows stack the menus and resource rows.\n\n"
)
DST.write_bytes((header + text).encode("utf-8"))
print("wrote", DST)
