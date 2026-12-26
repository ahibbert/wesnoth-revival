"""Phone geometry acceptance; spec space only, not device proof.

Run from any directory with --emulator pointing to round10-theme_emu.py.
Use the pre-reflow baseline from 64fc44cb541. The baseline root needs
data/themes/_initial.cfg and data/themes/default_phone.cfg from that commit.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image


def load_engine(path):
    spec = importlib.util.spec_from_file_location("theme_reference", path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    return engine


def resolve(engine, root, screen):
    engine.INITIAL_CFG = str(root / "data/themes/_initial.cfg")
    expanded = engine.expand_partialresolution(engine.load_theme(str(root / "data/themes/default_phone.cfg")))
    resolved = engine.Node("theme")
    engine.REF.x1 = engine.REF.y1 = engine.REF.x2 = engine.REF.y2 = 0
    engine.do_resolve_rects(expanded, resolved)
    resolutions = resolved.child_range("resolution")
    fits = [r for r in resolutions if int(r.attrs["width"]) <= screen[0] and int(r.attrs["height"]) <= screen[1]]
    chosen = fits[0] if fits else min(resolutions, key=lambda r: int(r.attrs["width"]) * int(r.attrs["height"]))
    sw, sh = int(chosen.attrs["width"]), int(chosen.attrs["height"])
    objects = engine.collect_objects(chosen)
    for o in objects:
        o["device"] = engine.apply_location(o["spec"], o["xanchor"], o["yanchor"], sw, sh, *screen)
    return {"resolution": chosen.attrs["id"], "fits": bool(fits), "objects": objects}


def overlap(a, b):
    x, y, w, h = a
    xx, yy, ww, hh = b
    return min(x+w, xx+ww) > max(x, xx) and min(y+h, yy+hh) > max(y, yy)


def check_compact(result, screen):
    assert result["fits"], "fallback selected rather than a fitting resolution"
    objects = {}
    # The reference also enumerates conditional replay/no_battery children;
    # find_ref and the active HUD use the first matching ordinary object.
    for obj in result["objects"]:
        if obj["id"]:
            objects.setdefault(obj["id"], obj["device"])
    for nid, rect in objects.items():
        # Hidden minimap controls and replay alternatives are not active HUD.
        if nid.startswith("minimap-button") or nid.startswith("replay"):
            continue
        if nid in ("main-map", "map-area", "sidebar-panel", "mini-map", "unit-weapons", "menu-main", "actions-menu", "button-nextunit", "button-endturn"):
            x, y, w, h = rect
            assert x >= 0 and y >= 0 and w > 0 and h > 0 and x+w <= screen[0] and y+h <= screen[1], (nid, rect)
    actions = [objects[n] for n in ("button-nextunit", "button-endturn")]
    assert all(r[2:] == (112, 62) for r in actions), actions
    band = 112 if screen[0] < 1024 else 78
    assert objects["top-panel"][3] == band
    # Keep the WML replay strip attached to the top bar before the native reflow.
    assert objects["replay-panel"] == (0, band, screen[0] - 242, 41)
    for i, nid in enumerate(("playreplay", "stopreplay", "resetreplay", "nextturn", "nextside", "nextmove")):
        assert objects["button-" + nid] == (7 + 34*i, band+5, 30, 30)
    assert objects["show-what"] == (222, band+9, 100, 10)
    assert objects["button-continue"] == (337, band+9, 100, 10)
    assert objects["skip-animation"] == (452, band+11, 80, 10)
    assert objects["menu-main"][2:] == (100, 54 if screen[0] < 1024 else 60)
    assert not overlap(*actions)
    assert actions[0][1] + actions[0][3] < actions[1][1]
    for nid in ("mini-map", "unit-weapons", "unit-description", "unit-type", "unit-traits", "unit-abilities", "unit-race", "unit-hp", "unit-xp", "unit-moves", "unit-defense"):
        assert all(not overlap(objects[nid], a) for a in actions), (nid, objects[nid], actions)
    assert not overlap(objects["mini-map"], objects["unit-weapons"])
    assert objects["unit-weapons"][3] == 72 + screen[1] - 540, objects["unit-weapons"]


def check_unit_rows(result, screen):
    """Guard measured 100% and 150% line heights on the compact phone panel."""
    active = {}
    for obj in result["objects"]:
        if obj["tag"] not in ("change", "remove"):
            active.setdefault(obj["id"], obj)
    # Natural Lato line heights measured on the software renderer. Widths
    # reserve separate labels and values, including 100/100 and 100%.
    sizes = {
        "label-hp": (16, 32), "label-xp": (16, 30), "label-mp": (16, 36),
        "label-def": (16, 34), "unit-hp": (16, 105), "unit-xp": (16, 105),
        "unit-moves": (16, 72), "unit-defense": (16, 64),
        "unit-description": (19, 128), "unit-side": (19, 50),
        "unit-type": (19, 140), "unit-level": (19, 64),
        "unit-alignment": (14, 130), "unit-race": (14, 80),
        "unit-traits": (14, 110), "unit-abilities": (14, 110),
    }
    heights = {14: (18, 26), 16: (20, 30), 19: (24, 34)}
    for name, (size, width) in sizes.items():
        obj = active[name]
        rect = obj["device"]
        assert obj["font_size"] == size and rect[2] >= width, (name, obj)
        for scale, height in zip((100, 150), heights[size]):
            assert rect[3] >= height, (name, scale, rect, height)
    checked = {}
    for name in (*sizes, "unit-status", "unit-vision", "unit-image", "unit-weapons",
                 "mini-map", "button-endturn", "button-nextunit"):
        rect = active[name]["device"]
        x, y, w, h = rect
        assert screen[0] - 242 <= x and x+w <= screen[0] and y >= 90 and y+h <= screen[1], (name, rect)
        for other, prior in checked.items():
            assert not overlap(rect, prior), (name, rect, other, prior)
        checked[name] = rect
    assert checked["unit-weapons"][2] >= 224


def check_terrain_rows(result, screen):
    """Reserve complete lines for position, terrain and the time-of-day counter."""
    # The 150% Arvith control needs 153x34 for '32,20 40%,1'.
    # A keep/village name can still exceed an entire row at large font sizes.
    limits = {"status-position": (208, 34), "terrain-description": (228, 30),
              "image-tod": (96, 30), "tod-stats": (54, 30),
              "status-terrain": (73, 30), "observers": (16, 16)}
    boxes = {}
    for name, (width, height) in limits.items():
        hits = [o for o in result["objects"] if o["id"] == name and o["tag"] not in ("change", "remove")]
        assert len(hits) == 1, (name, len(hits))
        rect = hits[0]["device"]
        x, y, w, h = rect
        assert w >= width and h >= height, (name, rect)
        assert screen[0] - 242 <= x and x+w <= screen[0] and 0 <= y and y+h <= 94, (name, rect)
        for other, box in boxes.items():
            assert not overlap(rect, box), (name, rect, other, box)
        boxes[name] = rect
    portrait, = (o for o in result["objects"] if o["id"] == "unit-image")
    assert portrait["device"] == (screen[0]-232, 99, 72, 72)


def check_top_variants(result, screen):
    active = {}
    for obj in result["objects"]:
        if obj["tag"] not in ("change", "remove"):
            active.setdefault(obj["id"], obj)
    # 19-point Lato with the 150% preference reaches a 34-pixel line.
    # Widths include the clock/battery images and measured long examples.
    widths = {"turn": 109, "gold": 80, "villages": 77, "num-units": 64,
              "status-upkeep": 95, "status-income": 80, "status-battery": 93,
              "report_countdown": 138}
    controls = ["menu-main", "actions-menu", "gold-icon", "villages-icon",
                "units-icon", "upkeep-icon", "income-icon", "icon-sideplaying"]
    band = 112 if screen[0] < 1024 else 78
    assert active["top-panel"]["device"][3] == band
    map_right = active["map-area"]["device"][2]
    assert active["main-map"]["device"] == active["map-area"]["device"] == (0, band, screen[0]-242, screen[1]-band)
    assert all(active[n]["device"][2:] == (100, 54 if screen[0] < 1024 else 60) for n in controls[:2])
    assert not any(o["tag"] == "change" and o["id"] == "report_countdown" for o in result["objects"])
    for name, minimum in widths.items():
        assert active[name]["font_size"] == 19
        assert active[name]["device"][2] >= minimum and active[name]["device"][3] >= 34, name
    sidebar = [o for o in active.values() if o["tag"] in ("position", "terrain_info", "terrain", "time_of_day", "tod_stats") and o["font_size"]]
    # Below 1152 theme::add_object always removes battery. On wider canvases
    # check both hardware states. The timer now stays put in both cases.
    for battery in ([False, True] if screen[0] >= 1152 else [False]):
        names = controls + [n for n in widths if battery or n != "status-battery"]
        for inset in range(151):
            shifted = []
            for name in names:
                obj = active[name]
                x, y, w, h = obj["device"]
                assert tuple(obj["spec"]) == tuple(obj["device"])
                assert y >= 0 and y+h <= band and x+w <= map_right
                box = (x+inset, y, w, h)
                assert x+inset+w <= map_right, ("safe shift crosses sidebar", inset, name, box)
                assert not any(overlap(box, o["device"]) for o in sidebar), ("top/sidebar collision", inset, name)
                assert not any(overlap(box, prior) for prior in shifted), ("top collision", inset, name, box)
                shifted.append(box)


def check_preserved(before, after, screen):
    """Tall phone canvases must still use the unmodified base layout."""
    def geometry(result):
        result = json.loads(json.dumps(result))
        for obj in result["objects"]:
            obj.pop("image", None)
        return result
    assert geometry(before) == geometry(after), (screen, "unexpected change to tall phone layout")


def check_details_route(root):
    """Keep the complete live report reachable from both phone menus."""
    theme = (root / "data/themes/default_phone.cfg").read_text(encoding="utf-8")
    actions = re.search(r"(?ms)^\s*id=actions-menu\s*$.*?^\s*items=([^\n]+)", theme)
    context = re.search(r"(?ms)is_context_menu=true(.*?)^\s*\[/menu\]", theme)
    assert actions and actions.group(1).split(",")[0] == "unit_terrain_details", "details must be the first Actions item"
    context_items = "".join(re.findall(r'"([^\"]*)"', context.group(1))) if context else ""
    assert "describeterrain,describeunit,unit_terrain_details," in context_items, "details must sit beside map description commands"

    handler = (root / "src/hotkey/hotkey_handler.cpp").read_text(encoding="utf-8")
    reports = (root / "src/reports.cpp").read_text(encoding="utf-8")
    header = (root / "src/reports.hpp").read_text(encoding="utf-8")
    assert 'unit_terrain_details_id = "unit_terrain_details"' in handler
    assert "cmd.id == unit_terrain_details_id" in handler and "HOTKEY_NULL" in handler
    assert 'menu_item["label"] = _("Unit and Terrain Details")' in handler
    assert "gui2::dialogs::message::close_button" in handler
    assert "reports::generate_details" in handler and "generate_details" in header
    assert "terrain_report_at(rc, terrain_hex)" in reports


def check_menu_safe_area_shift(root):
    """Keep the legacy shift for the shell; build 20's fitted HUD is manual."""
    source = (root / "src/theme.cpp").read_text(encoding="utf-8")
    match = re.search(r"for\(auto& o : menus_\) \{(?P<body>.*?)\n\s*\}", source, re.S)
    assert match, "theme::set_resolution must keep the menus_ safe-area loop"
    body = match.group("body")
    assert 'o.get_id() == "menu-main"' not in body, "Menu must not be exempted from the safe-area shift"
    assert re.search(r"\bshift_object\(o\);", body), "every menu must receive the safe-area shift"
    assert "phone_minimal_hud" in source and "!phone_minimal_hud" in source, "only the manually positioned 1024x540 phone HUD skips the legacy offset"


def check_shell_layout(result, screen):
    active = {}
    for obj in result["objects"]:
        if obj["tag"] not in ("change", "remove"):
            active.setdefault(obj["id"], obj)
    width, height = screen
    assert "sidebar-panel" not in active, "phone must not reserve/draw the desktop sidebar"
    assert "mini-map" not in active and "minimap-panel" not in active, "minimap is deferred to an on-demand surface"
    assert "actions-menu" not in active, "phone must not expose the global Actions dropdown"
    for hidden in (
        "status-position", "terrain-description", "unit-image",
        "unit-description", "unit-hp", "unit-xp", "unit-moves", "unit-weapons",
    ):
        assert hidden not in active, (hidden, "must not sit over the tappable map")

    top = active["top-panel"]["device"]
    map_rect = active["main-map"]["device"]
    assert top == (0, 0, width, 78), (screen, top)
    assert map_rect == (0, 78, width, height - 78), (screen, map_rect)

    controls = {}
    for name in ("menu-main", "button-nextunit", "button-endturn"):
        x, y, w, h = active[name]["device"]
        assert w >= 44 and h >= 44, (name, active[name]["device"])
        assert 0 <= x and x + w <= width and 0 <= y and y + h <= height, (name, active[name]["device"])
        controls[name] = (x, y, w, h)
    assert controls["menu-main"][0:2] == (0, 1)
    assert controls["menu-main"][2] >= 98 and controls["menu-main"][3] >= 54
    assert not overlap(controls["button-nextunit"], controls["button-endturn"])
    assert width - (controls["button-endturn"][0] + controls["button-endturn"][2]) >= 8
    for name in ("turn", "gold", "villages", "num-units", "status-upkeep", "status-income", "image-tod", "tod-stats"):
        x, y, w, h = active[name]["device"]
        assert y >= 0 and y + h <= top[3], (name, active[name]["device"], top)


def check_device_layout(result, screen):
    """Build-20 layout on the actual 1434x660 iPhone 16 Pro Max canvas."""
    assert result["resolution"] == "1024x540-phone", result["resolution"]
    assert result["fits"], "the device must select a fitting phone resolution"
    active = {}
    for obj in result["objects"]:
        if obj["id"] and obj["tag"] not in ("change", "remove"):
            active.setdefault(obj["id"], obj["device"])
    assert "actions-menu" not in active, "Actions stays absent"
    assert "report_countdown" not in active and "status-battery" not in active, "clock and battery are removed by the 20:44 amendment"
    assert "status-position" not in active, "phone hex coordinates are removed"
    assert active["top-panel"] == (130, 0, 652, 44), active["top-panel"]
    assert active["map-area"] == active["main-map"] == (0, 0, 1204, 660)
    assert active["replay-panel"] == (0, 138, 1060, 41), active["replay-panel"]
    assert active["sidebar-panel"] == (1204, 0, 230, 660), active["sidebar-panel"]
    assert active["sidebar-panel"][0] > 1192, "sidebar must be narrower than build 17/18"

    values = ("turn", "gold", "villages", "num-units", "status-upkeep", "status-income")
    icons = ("icon-sideplaying", "gold-icon", "villages-icon", "units-icon",
             "upkeep-icon", "income-icon")
    ys = {active[n][1] for n in values}
    hs = {active[n][3] for n in values}
    assert ys == {5} and hs == {34}, ("values must share one baseline", ys, hs)
    assert {active[n][1] for n in icons} == {13}, "counter icons share one line"
    row_ids = ("icon-sideplaying", "turn", "gold-icon", "gold", "villages-icon", "villages",
               "units-icon", "num-units", "upkeep-icon", "status-upkeep", "income-icon", "status-income")
    row = [active[n] for n in row_ids]
    row.sort()
    for a, b in zip(row, row[1:]):
        assert a[0] + a[2] <= b[0], ("top row overlap", a, b)
    bounds = (min(r[0] for r in row), min(r[1] for r in row),
              max(r[0] + r[2] for r in row), max(r[1] + r[3] for r in row))
    assert bounds == (222, 5, 768, 39), bounds
    bar = active["top-panel"]
    assert bar == (130, 0, 652, 44), bar
    assert bar[0] <= bounds[0] and bar[0] + bar[2] >= bounds[2]
    assert bar[1] <= bounds[1] and bar[1] + bar[3] >= bounds[3]
    assert active["menu-main"] == (130, 0, 88, 88), active["menu-main"]
    theme = (Path(__file__).resolve().parents[2] / "data/themes/default_phone.cfg").read_text(encoding="utf-8")
    menu_cfg = re.search(r"(?ms)\[change\]\s+id=menu-main\s+.*?\[/change\]", theme)
    assert menu_cfg and "overlay=icons/action/settings-phone" in menu_cfg.group(0), "Menu uses the palette-matched settings icon"
    assert 'menubar-phone-gradient.png~SCALE(652,44)' in theme, "top panel uses the phone gradient asset"
    assert "image=misc/blank" in menu_cfg.group(0) and re.search(r"(?m)^\s*title=\s*$", menu_cfg.group(0)), "Menu has no plate or text label"
    button_cpp = (Path(__file__).resolve().parents[2] / "src/widgets/button.cpp").read_text(encoding="utf-8")
    assert "set_phone_minimal_icon_only(theme_.is_phone_minimal_hud()" in (Path(__file__).resolve().parents[2] / "src/display.cpp").read_text(encoding="utf-8")
    assert "if(!phone_minimal_icon_only_)" in button_cpp and "constexpr int icon_size = 32;" in button_cpp
    assert "constexpr int icon_top_offset = 6;" in button_cpp
    assert "type_ != TYPE_IMAGE && !phone_minimal_icon_only_" in button_cpp, "icon-only Menu skips text drawing"
    glyph = (active["menu-main"][0] + (active["menu-main"][2] - 32) // 2,
             active["menu-main"][1] + 6, 32, 32)
    assert glyph == (158, 6, 32, 32), glyph
    assert bar[0] <= glyph[0] and glyph[0] + glyph[2] <= bar[0] + bar[2]
    assert bar[1] <= glyph[1] and glyph[1] + glyph[3] <= bar[1] + bar[3]
    assert active["menu-main"][0] + active["menu-main"][2] <= row[0][0]
    left_clearance = row[0][0] - (glyph[0] + glyph[2])
    right_clearance = bar[0] + bar[2] - (row[-1][0] + row[-1][2])
    assert left_clearance == 32 and right_clearance == 14, (left_clearance, right_clearance)
    cutout = (0, 0, 118, 118)
    assert active["menu-main"][0] == bar[0] and active["menu-main"][1] == bar[1]
    assert active["minimap-panel"] == (1070, 44, 124, 124), active["minimap-panel"]
    assert active["mini-map"] == (1077, 51, 110, 110), active["mini-map"]
    object_order = [o["id"] for o in result["objects"] if o["id"]]
    assert object_order.index("main-map") < object_order.index("minimap-panel") < object_order.index("mini-map"), "the unchanged interactive minimap is layered after the map"
    assert active["map-area"][0] <= active["minimap-panel"][0] and active["minimap-panel"][0] + active["minimap-panel"][2] <= active["map-area"][0] + active["map-area"][2]
    assert active["map-area"][1] <= active["minimap-panel"][1] and active["minimap-panel"][1] + active["minimap-panel"][3] <= active["map-area"][1] + active["map-area"][3]
    assert active["map-area"][0] + active["map-area"][2] - (active["minimap-panel"][0] + active["minimap-panel"][2]) == 10
    assert active["minimap-panel"][1] == active["top-panel"][1] + active["top-panel"][3]
    assert min(active["mini-map"][0] - active["minimap-panel"][0], active["mini-map"][1] - active["minimap-panel"][1],
               active["minimap-panel"][0] + active["minimap-panel"][2] - (active["mini-map"][0] + active["mini-map"][2]),
               active["minimap-panel"][1] + active["minimap-panel"][3] - (active["mini-map"][1] + active["mini-map"][3])) >= 5
    assert not overlap(active["minimap-panel"], active["top-panel"])
    assert not overlap(active["minimap-panel"], bar)
    assert not overlap(active["minimap-panel"], active["menu-main"])
    assert active["replay-panel"][1] >= active["menu-main"][1] + active["menu-main"][3], "replay panel clears the gear target"
    assert not overlap(active["replay-panel"], cutout), "replay panel clears camera cutout box"
    assert not overlap(active["replay-panel"], active["minimap-panel"]), "replay panel clears minimap frame"
    assert active["replay-panel"][0] + active["replay-panel"][2] <= active["minimap-panel"][0] - 10
    sidebar_items = ("terrain-description", "image-tod", "tod-stats", "status-terrain", "unit-image",
                     "label-hp", "unit-hp", "label-xp", "unit-xp", "unit-status", "unit-vision",
                     "label-mp", "unit-moves", "label-def", "unit-defense", "unit-description", "unit-side",
                     "unit-type", "unit-level", "unit-alignment", "unit-race", "unit-traits", "unit-abilities",
                     "unit-weapons", "button-nextunit", "button-endturn")
    for name in sidebar_items:
        x, y, w, h = active[name]
        assert x >= 1204 and x + w <= screen[0] and y >= 0 and y + h <= screen[1], (name, active[name])
    for index, name in enumerate(sidebar_items):
        for other in sidebar_items[index+1:]:
            assert not overlap(active[name], active[other]), (name, active[name], other, active[other])
    assert not overlap(active["button-nextunit"], active["button-endturn"])
    assert active["button-nextunit"] == (1212, 524, 104, 88), active["button-nextunit"]
    assert active["button-endturn"] == (1324, 524, 104, 88), active["button-endturn"]
    assert all(active[name][2] >= 88 and active[name][3] >= 88
               for name in ("button-nextunit", "button-endturn")), "phone controls meet the 44pt minimum target"
    display = (Path(__file__).resolve().parents[2] / "src/display.cpp").read_text(encoding="utf-8")
    assert 'panel.get_id().rfind("unit-box-", 0)' in display and 'reports_.find("unit-image")' in display
    assert 'label.get_id() == "label-hp"' in display and 'theme_.is_phone_minimal_hud()' in display

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emulator", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    engine = load_engine(args.emulator)
    check_details_route(args.candidate)
    check_menu_safe_area_shift(args.candidate)
    print("PASS Menu receives phone safe-area shift")
    print("PASS unit and terrain details menu/report route")
    rows = []
    device = resolve(engine, args.candidate, (1434, 660))
    check_device_layout(device, (1434, 660))
    print((1434, 660), device["resolution"], "PASS gradient bar with in-bar gear, minimap overlay, compact sidebar; clock/battery/coordinates absent")
    rows.append({"screen": (1434, 660), "resolution": device["resolution"],
                 "top_panel": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "top-panel")]["device"],
                 "map_area": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "map-area")]["device"],
                 "main_map": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "main-map")]["device"],
                 "replay_panel": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "replay-panel")]["device"],
                 "menu_gear": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "menu-main")]["device"],
                 "minimap": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "minimap-panel")]["device"],
                 "minimap_widget": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "mini-map")]["device"],
                 "sidebar": device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == "sidebar-panel")]["device"],
                 "actions_dropdown": "absent", "clock": "absent", "battery": "absent", "coordinates": "absent",
                 "sidebar_contents": {name: device["objects"][next(i for i, o in enumerate(device["objects"]) if o["id"] == name)]["device"]
                                      for name in ("terrain-description", "image-tod", "tod-stats", "status-terrain",
                                                   "unit-image", "label-hp", "unit-hp", "label-xp", "unit-xp",
                                                   "unit-status", "unit-vision", "label-mp", "unit-moves", "label-def",
                                                   "unit-defense", "unit-description", "unit-side", "unit-type", "unit-level",
                                                   "unit-alignment", "unit-race", "unit-traits", "unit-abilities", "unit-weapons",
                                                   "button-nextunit", "button-endturn")},
                 "check": "PASS phone loop round 3 HUD geometry"})
    print("sidebar content rects at 1434x660:")
    for name, rect in rows[0]["sidebar_contents"].items():
        print(f"  {name}: {rect}")
    for screen in ((390, 844), (402, 874), (800, 540), (800, 600), (874, 402), (844, 390), (956, 440)):
        result = resolve(engine, args.candidate, screen)
        check_shell_layout(result, screen)
        active = {obj["id"]: obj for obj in result["objects"]
                  if obj["id"] and obj["tag"] not in ("change", "remove")}
        row = {
            "screen": screen,
            "resolution": result["resolution"],
            "actions_dropdown": "absent",
            "time_of_day": active["image-tod"]["device"],
            "time_of_day_percent": active["tod-stats"]["device"],
            "check": "PASS full-width map, menu-only top strip, TOD in strip, turn controls",
        }
        rows.append(row)
        print(screen, result["resolution"], row["check"])
    original = (args.candidate / "data/themes/default_phone.cfg").read_bytes()
    tablet = (args.candidate / "data/themes/default_tablet.cfg").read_bytes()
    bar_asset = args.candidate / "data/core/images/themes/classic/menubar-phone-gradient.png"
    icon_asset = args.candidate / "images/icons/action/settings-phone.png"
    original_bar = bar_asset.read_bytes()
    original_icon = icon_asset.read_bytes()
    generator = args.candidate / "ios/make-menubar-gradient.py"
    subprocess.run([sys.executable, str(generator)], check=True, capture_output=True)
    assert original_bar == bar_asset.read_bytes(), "HUD asset generator not idempotent (gradient)"
    assert original_icon == icon_asset.read_bytes(), "HUD asset generator not idempotent (icon)"
    with Image.open(bar_asset) as gradient:
        gradient = gradient.convert("RGBA")
        assert gradient.size == (1304, 88), gradient.size
        top_rgb = gradient.getpixel((gradient.width // 2, 0))[:3]
        bottom_rgb = gradient.getpixel((gradient.width // 2, gradient.height - 1))[:3]
        end_alpha = gradient.getpixel((0, gradient.height // 2))[3]
        centre_alpha = gradient.getpixel((gradient.width // 2, gradient.height // 2))[3]
        centre_top_alpha = gradient.getpixel((gradient.width // 2, 0))[3]
        centre_mid_rgb = gradient.getpixel((gradient.width // 2, gradient.height // 2))[:3]
        assert end_alpha < centre_alpha, (end_alpha, centre_alpha)
        assert sum(top_rgb) > sum(bottom_rgb), (top_rgb, bottom_rgb)
        assert centre_top_alpha <= 160, centre_top_alpha
        assert centre_mid_rgb[0] - centre_mid_rgb[2] <= 25, centre_mid_rgb
        for y, expected in ((0, 150), (32, 130), (44, 112), (60, 81), (87, 0)):
            actual = gradient.getpixel((gradient.width // 2, y))[3]
            assert abs(actual - expected) <= 12, (y, actual, expected)
        for x in range(round(gradient.width * 0.2), round(gradient.width * 0.8)):
            assert gradient.getpixel((x, gradient.height - 1))[3] <= 8, (x, gradient.getpixel((x, gradient.height - 1)))
        samples = {y: gradient.getpixel((gradient.width // 2, y))[3] for y in (0, 16, 32, 44, 60, 76, 87)}
    with Image.open(icon_asset) as icon:
        icon = icon.convert("RGBA")
        assert icon.size == (30, 30), icon.size
        cyan = [(x, y, icon.getpixel((x, y))) for y in range(icon.height) for x in range(icon.width)
                if icon.getpixel((x, y))[3] > 10
                and icon.getpixel((x, y))[2] > icon.getpixel((x, y))[0] + 40
                and icon.getpixel((x, y))[1] > icon.getpixel((x, y))[0] + 40]
        assert not cyan, cyan[:5]
    print("PASS gradient smoke profile: dark neutral tint, soft horizontal fade, transparent bottom; settings icon unchanged and no cyan-dominant pixels")
    print("gradient centre alpha samples:", samples)
    subprocess.run([sys.executable, str(args.candidate / "ios/make-phone-theme.py")], check=True, capture_output=True)
    assert original == (args.candidate / "data/themes/default_phone.cfg").read_bytes(), "generator not idempotent"
    assert tablet == (args.candidate / "data/themes/default_tablet.cfg").read_bytes(), "phone generator changed tablet theme"
    print("PASS generator idempotence and tablet output unchanged")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2))
    print("PASS phone theme generator idempotence; tablet output unchanged")


if __name__ == "__main__":
    main()
