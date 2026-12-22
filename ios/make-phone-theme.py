#!/usr/bin/env python3
"""Generate data/themes/default_phone.cfg from data/themes/default.cfg.

The phone theme is the stock Default theme with legibility changes only:
bigger font macros, a wider sidebar, a much taller top bar with
finger-sized Menu/Actions buttons, wider top-bar status boxes where the
bigger numbers need them, a big End Turn button, and the 1024x600
partial resolution's overrides brought up to the same sizes. Same
layout, same art. It is only ever selected on phone-sized iOS screens
(see display.cpp), so the stock theme file is left untouched.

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
"""
import re
import sys

SRC = "/Volumes/Mac-Development/MacMini/wesnoth-revival/src/data/themes/default.cfg"
DST = "/Volumes/Mac-Development/MacMini/wesnoth-revival/src/data/themes/default_phone.cfg"

text = open(SRC).read()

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

# Taller top panel: 27 -> 65 reference px. The Menu and Actions buttons
# are sized from the panel (rect height "=-4"), so they grow from ~24
# to ~60 logical px tall - genuinely finger-sized.
sub(r'rect="=,=,\+782,\+27"', 'rect="=,=,+782,+65"', count=1)

# Top-bar status boxes: 15 -> 24 px tall so the bigger numbers fit.
n = sub(r"(\{STATUS_BOX_BORDERLESS [^\n]*)\+15 ", r"\g<1>+24 ")
print("status box height replacements:", n)

# Centre the status row against the taller buttons: drop it 20 px.
sub(r"(\{STATUS_BOX_BORDERLESS \+5 )=\+0 (\+95 \+24 turn)",
    r"\g<1>=+20 \g<2>", count=1)

# Widen the two boxes whose values overflowed at the bigger font size:
# upkeep ("0 (0)") ran into the income icon. The chain already extends
# past the top panel's right edge onto the sidebar background upstream;
# a few px more is harmless there.
sub(r"(\+3 =\+0 )\+85 (\+24 upkeep)", r"\g<1>+102 \g<2>", count=1)
sub(r"(\+3 =\+0 )\+60 (\+24 income)", r"\g<1>+76 \g<2>", count=1)

# And the matching value rects inside [status].
sub(r'rect="\+4,=-2,\+50,\+16"', 'rect="+4,=-2,+66,+16"', count=1)  # upkeep
sub(r'rect="\+4,=-2,\+60,\+16"', 'rect="+4,=-2,+68,+16"', count=1)  # income

# End Turn (base resolution): 168x44 -> 192x62 reference px, nudged to
# keep its corner anchor.
sub(r'rect="-173,-50,\+168,\+44"', 'rect="-198,-68,+192,+62"', count=1)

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
sub(r'text= _ "def"\n            rect="\+1,=,\+25,\+14"',
    'text= _ "def"\n            rect="+1,=,+32,+14"', count=1)
sub(r'id=unit-defense\n                font_size=\{DEFAULT_FONT_TINY\}\n                rect="=-5,\+0,\+30,\+14"',
    'id=unit-defense\n                font_size={DEFAULT_FONT_TINY}\n                rect="=-5,+0,+48,+14"', count=1)

# --- The 1024x600 partial resolution -----------------------------------
# This is the resolution every landscape iPhone actually selects
# (logical height ~660 < 768), and its [change]s override the base
# resolution. Round 2 did not touch it, so the phone kept the partial's
# tiny End Turn and shrunken unit-panel rows. Fix the same items here.
start = text.index("[partialresolution]")
end = text.index("[/partialresolution]", start) + len("[/partialresolution]")
block = text[start:end]

def bsub(old, new, count=1):
    global block
    n = block.count(old)
    if n != count:
        print("PARTIAL BLOCK: expected %d of %r, found %d" % (count, old, n))
        sys.exit(1)
    block = block.replace(old, new)

# End Turn: same big button as the base resolution, normal button art.
bsub("image=button_normal/button_H22", "image=large-button")
bsub('rect="-140,-24,+80,+22"', 'rect="-198,-68,+192,+62"')

# Unit-panel rows: undo the partial's shrink for the phone theme.
# Descriptive rows (type/level/alignment/traits/abilities/race/weapons)
# go to the phone SMALL size with matching row heights...
block = block.replace("{DEFAULT_FONT_TINY_HEIGHT}", "{DEFAULT_FONT_SMALL_HEIGHT}")
block = block.replace("{DEFAULT_FONT_TINY}", "{DEFAULT_FONT_SMALL}")
# ...the HP/XP/MP/def label+value rows go to exactly the base phone
# theme's sizes (TINY 16 px font, +14 rows, matching the +14 stacking
# offsets so nothing overlaps)...
block = block.replace("+{DEFAULT_FONT_REALLYTINY_HEIGHT_SHORTER}", "+14")
block = block.replace("{DEFAULT_FONT_REALLYTINY}", "{DEFAULT_FONT_TINY}")
# ...and the unit name keeps the phone NORMAL size.
bsub("id=unit-description\n            font_size={DEFAULT_FONT_SMALL}",
     "id=unit-description\n            font_size={DEFAULT_FONT_NORMAL}")

# Unit panel "def" pair (partial [change]s): same widening as the base
# resolution above. (At this point in the script the partial's font
# renames have already run, so the rows read {DEFAULT_FONT_TINY}.)
bsub('id=label-def\n            font_size={DEFAULT_FONT_TINY}\n            rect="+1,=,+25,+14"',
     'id=label-def\n            font_size={DEFAULT_FONT_TINY}\n            rect="+1,=,+32,+14"')
bsub('id=unit-defense\n            font_size={DEFAULT_FONT_TINY}\n            rect="=-5,+0,+30,+14"',
     'id=unit-defense\n            font_size={DEFAULT_FONT_TINY}\n            rect="=-5,+0,+48,+14"')

# Minimap toggles (partial): [remove] the six buttons and give their
# column to the minimap - its left edge moves from +43 (past the
# button column) to +13, the margin the stock base layout uses, and
# the width formula (=-8) extends it automatically. [remove]s are
# processed before [change]s when a partial resolution expands, and
# this [change] lands after MINIMAP_THEME_600's own mini-map change,
# so it wins.
assert block.count("[/partialresolution]") == 1
removes = "".join(
    "        [remove]\n            id=minimap-button-%d\n        [/remove]\n" % n
    for n in range(1, 7))
block = block.replace(
    "    [/partialresolution]",
    removes
    + "        [change]\n            id=mini-map\n"
    + '            rect="=+13,=+4,=-8,+158"\n        [/change]\n'
    + "    [/partialresolution]")

text = text[:start] + block + text[end:]

# Minimap toggles (base resolution): inline the MINIMAP_THEME macro
# body from _initial.cfg with the [action] blocks stripped. This is
# done last, after every other substitution, so the body lands
# verbatim - exactly as the parse-time macro expansion would have
# produced it, minus the buttons. (In the base layout the buttons
# floated over the minimap's left edge, so no rect needs reclaiming
# here; the minimap itself is unchanged.)
INITIAL_SRC = "/Volumes/Mac-Development/MacMini/wesnoth-revival/src/data/themes/_initial.cfg"
initial_text = open(INITIAL_SRC).read()
mstart = initial_text.index("#define MINIMAP_THEME\n") + len("#define MINIMAP_THEME\n")
mend = initial_text.index("#enddef", mstart)
minimap_body = initial_text[mstart:mend]
minimap_body = re.sub(r"[ \t]*\[action\]\n.*?\[/action\]\n", "", minimap_body, flags=re.S)
assert "minimap-button" not in minimap_body
sub(r"\{MINIMAP_THEME\}", lambda m: minimap_body.rstrip("\n"), count=1)

header = (
    "# Revival (iOS): phone variant of the Default theme, generated from\n"
    "# data/themes/default.cfg by ios/make-phone-theme.py. Same layout and\n"
    "# art; larger fonts, wider sidebar, taller top bar with finger-sized\n"
    "# Menu/Actions buttons, bigger End Turn (base and 1024x600 partial\n"
    "# resolutions). Only selected on phone-sized iOS screens; never\n"
    "# used elsewhere. Round 5: Next Unit button stacked above End\n"
    "# Turn. Round 4: minimap toggle buttons removed (the\n"
    "# minimap itself is unchanged and reclaims their column in the\n"
    "# partial); def label/value boxes widened.\n\n"
)
open(DST, "w").write(header + text)
print("wrote", DST)
