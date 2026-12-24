"""Compact phone geometry acceptance; spec space only, not device proof.

Run from any directory with --emulator pointing to round10-theme_emu.py.
The baseline and candidate roots must contain data/themes/_initial.cfg.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys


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
    assert objects["top-panel"][3] == 78
    # The stock comparison selects the 800 fallback here. Pin the existing
    # compact replay offsets instead, moving the whole strip with the band.
    assert objects["replay-panel"] == (0, 78, screen[0] - 242, 41)
    for i, nid in enumerate(("playreplay", "stopreplay", "resetreplay", "nextturn", "nextside", "nextmove")):
        assert objects["button-" + nid] == (7 + 34*i, 83, 30, 30)
    assert objects["show-what"] == (222, 87, 100, 10)
    assert objects["button-continue"] == (337, 87, 100, 10)
    assert objects["skip-animation"] == (452, 89, 80, 10)
    assert objects["menu-main"][2:] == (100, 60)
    assert not overlap(*actions)
    assert actions[0][1] + actions[0][3] < actions[1][1]
    for nid in ("mini-map", "unit-weapons", "unit-description", "unit-type", "unit-traits", "unit-abilities", "unit-race", "unit-hp", "unit-xp", "unit-moves", "unit-defense"):
        assert all(not overlap(objects[nid], a) for a in actions), (nid, objects[nid], actions)
    assert not overlap(objects["mini-map"], objects["unit-weapons"])
    assert objects["unit-weapons"][3] >= 72, objects["unit-weapons"]


def check_unit_rows(result, screen):
    """Guard measured 100% and 150% line heights on the 540-high phone panel."""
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
    assert active["top-panel"]["device"][3] == 78
    map_right = active["map-area"]["device"][2]
    assert active["main-map"]["device"] == active["map-area"]["device"] == (0, 78, map_right, screen[1]-78)
    assert all(active[n]["device"][2:] == (100, 60) for n in controls[:2])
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
                assert y >= 0 and y+h <= 78 and x+w <= map_right
                box = (x+inset, y, w, h)
                assert x+inset+w <= map_right, ("safe shift crosses sidebar", inset, name, box)
                assert not any(overlap(box, o["device"]) for o in sidebar), ("top/sidebar collision", inset, name)
                assert not any(overlap(box, prior) for prior in shifted), ("top collision", inset, name, box)
                shifted.append(box)


def check_preserved(before, after, screen):
    """Keep sidebar, action targets, narrow HUD and replay behavior intact."""
    assert (before["resolution"], before["fits"]) == (after["resolution"], after["fits"])
    def collect(result):
        return {(o["tag"], o["id"]): o for o in result["objects"]}
    old, new = collect(before), collect(after)
    has_bar = screen[0] >= 1024
    names = {"menu-main", "actions-menu", "turn", "icon-sideplaying", "gold", "villages", "num-units",
             "status-upkeep", "status-income", "status-battery", "report_countdown",
             "gold-icon", "villages-icon", "units-icon", "upkeep-icon", "income-icon"}
    replay = {"replay-panel", "button-playreplay", "button-stopreplay", "button-resetreplay",
              "button-nextturn", "button-nextside", "button-nextmove", "button-continue", "show-what", "skip-animation"}
    for key in old.keys() | new.keys():
        tag, name = key
        if tag == "change" and (name.startswith("battery-box-") or name == "report_countdown"):
            assert key not in new
            continue
        assert key in old and key in new, key
        if not has_bar:
            # This mode always hid battery and relocated the clock. Compare
            # the new direct timer with its formerly active relocated box.
            if name == "report_countdown":
                assert new[key]["device"] == old["change", name]["device"]
                assert new[key]["font_size"] == old[key]["font_size"]
                continue
            if name.startswith("timeout-box-"):
                continue  # borderless references behind the former hidden slot
        elif name in replay or (tag == "change" and name == "main-map"):
            x,y,w,h = old[key]["device"]
            assert new[key]["device"] == (x,y+13,w,h), key
            continue
        elif name in names or name in ("top-panel", "map-area", "main-map"):
            continue
        elif name.partition("-box-")[0] in ("turn", "gold", "villages", "units", "upkeep", "income", "battery", "timeout") and "-box-" in name:
            continue
        assert old[key] == new[key], (screen, "unexpected change", key)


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emulator", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    engine = load_engine(args.emulator)
    check_details_route(args.candidate)
    print("PASS unit and terrain details menu/report route")
    rows = []
    failures = []
    for screen in ((1024,600), (1024,767), (1024,768), (1151,600), (1152,600), (1170,540), (1266,585), (1266,599), (1266,600), (1266,660), (1024,540), (1023,540), (1000,660), (1434,660), (1180,820)):
        before = resolve(engine, args.baseline, screen)
        after = resolve(engine, args.candidate, screen)
        row = {"screen": screen, "baseline": before, "candidate": after}
        if screen[0] >= 1024 and screen[1] < 600:
            try:
                check_compact(after, screen)
                check_unit_rows(after, screen)
                check_terrain_rows(after, screen)
                check_top_variants(after, screen)
                row["check"] = "PASS compact regions and status variants/insets 0..150"
            except AssertionError as err:
                row["check"] = "FAIL " + str(err)
                failures.append((screen, str(err)))
            try:
                check_compact(before, screen)
                failures.append((screen, "baseline unexpectedly passed"))
            except AssertionError:
                row["baseline_acceptance"] = "FAIL as expected"
        else:
            check_preserved(before, after, screen)
            if screen[0] >= 1024:
                check_top_variants(after, screen)
                row["check"] = "PASS measured top rows, unchanged sidebar, replay offset"
            else:
                row["check"] = "PASS narrow fallback active controls unchanged; unsupported"
        rows.append(row)
        print(screen, before["resolution"], "->", after["resolution"], row["check"])
    original = (args.candidate / "data/themes/default_phone.cfg").read_bytes()
    subprocess.run([sys.executable, str(args.candidate / "ios/make-phone-theme.py")], check=True, capture_output=True)
    assert original == (args.candidate / "data/themes/default_phone.cfg").read_bytes(), "generator not idempotent"
    print("PASS generator idempotence")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2))
    if failures:
        raise SystemExit(str(failures))


if __name__ == "__main__":
    main()
