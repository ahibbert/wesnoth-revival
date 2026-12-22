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

text = text[:start] + block + text[end:]

header = (
    "# Revival (iOS): phone variant of the Default theme, generated from\n"
    "# data/themes/default.cfg by ios/make-phone-theme.py. Same layout and\n"
    "# art; larger fonts, wider sidebar, taller top bar with finger-sized\n"
    "# Menu/Actions buttons, bigger End Turn (base and 1024x600 partial\n"
    "# resolutions). Only selected on phone-sized iOS screens; never\n"
    "# used elsewhere.\n\n"
)
open(DST, "w").write(header + text)
print("wrote", DST)
