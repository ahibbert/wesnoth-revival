#!/usr/bin/env python3
"""Generate data/themes/default_phone.cfg from data/themes/default.cfg.

The phone theme is the stock Default theme with legibility changes only:
bigger font macros, a wider sidebar, a taller top bar and a bigger
End Turn button. Same layout, same art. It is only ever selected on
phone-sized iOS screens (see display.cpp), so the stock theme file is
left untouched.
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

# Taller top panel: 27 -> 34 reference px (menu buttons stretch with it).
sub(r'rect="=,=,\+782,\+27"', 'rect="=,=,+782,+34"', count=1)

# Top-bar status boxes: 15 -> 20 px tall so the bigger numbers fit.
n = sub(r"(\{STATUS_BOX_BORDERLESS [^\n]*)\+15 ", r"\g<1>+20 ")
print("status box height replacements:", n)

# End Turn: 168x44 -> 178x54 reference px, nudged to keep its corner anchor.
sub(r'rect="-173,-50,\+168,\+44"', 'rect="-183,-60,+178,+54"', count=1)

header = (
    "# Revival (iOS): phone variant of the Default theme, generated from\n"
    "# data/themes/default.cfg by ios/make-phone-theme.py. Same layout and\n"
    "# art; larger fonts, wider sidebar, taller top bar, bigger End Turn.\n"
    "# Only selected on phone-sized iOS screens; never used elsewhere.\n\n"
)
open(DST, "w").write(header + text)
print("wrote", DST)
