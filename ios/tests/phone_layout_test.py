"""Compact phone geometry acceptance; spec space only, not device proof.

Run from any directory with --emulator pointing to round10-theme_emu.py.
The baseline and candidate roots must contain data/themes/_initial.cfg.
"""
import argparse
import importlib.util
import json
from pathlib import Path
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
    assert objects["top-panel"][3] == 65
    assert objects["menu-main"][2:] == (100, 60)
    assert not overlap(*actions)
    assert actions[0][1] + actions[0][3] < actions[1][1]
    for nid in ("mini-map", "unit-weapons", "unit-description", "unit-type", "unit-traits", "unit-abilities", "unit-race", "unit-hp", "unit-xp", "unit-moves", "unit-defense"):
        assert all(not overlap(objects[nid], a) for a in actions), (nid, objects[nid], actions)
    assert not overlap(objects["mini-map"], objects["unit-weapons"])
    assert objects["unit-weapons"][3] >= 72, objects["unit-weapons"]


def check_top_variants(result, screen):
    active = {}
    for obj in result["objects"]:
        if obj["tag"] not in ("change", "remove"):
            active.setdefault(obj["id"], obj)
    ordinary = [active[n] for n in ("turn", "gold", "villages", "num-units", "status-upkeep", "status-income", "status-battery", "report_countdown")]
    no_battery_countdown = next(o for o in result["objects"] if o["tag"] == "change" and o["id"] == "report_countdown")
    variants = (ordinary, [o for o in ordinary if o["id"] not in ("status-battery", "report_countdown")] + [no_battery_countdown])
    map_right = active["map-area"]["device"][2]
    sidebar_reports = [o for o in result["objects"] if o["tag"] in ("position", "terrain_info", "terrain", "time_of_day", "tod_stats") and o["font_size"]]
    # Native theme.cpp's FIXED-spec equality and top-band/right-limit gate.
    # This is a parametric 0..150 logical-pixel envelope, not a measured inset.
    for inset in range(151):
        for variant in variants:
            shifted = []
            for obj in variant:
                x, y, w, h = obj["device"]
                if tuple(obj["spec"]) == tuple(obj["device"]) and y+h <= 65 and x+w <= map_right:
                    x += inset
                rect = (x,y,w,h)
                assert x+w <= map_right, ("safe shift crosses sidebar", inset, obj["id"], rect)
                assert not any(overlap(rect, report["device"]) for report in sidebar_reports), ("top/sidebar collision", inset, obj["id"])
                assert not any(overlap(rect, prior) for prior in shifted), ("top-value collision", inset, obj["id"])
                shifted.append(rect)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emulator", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    engine = load_engine(args.emulator)
    rows = []
    failures = []
    for screen in ((1170,540), (1266,585), (1266,599), (1266,600), (1266,660), (1024,540), (1023,540), (1000,660), (1434,660), (1180,820)):
        before = resolve(engine, args.baseline, screen)
        after = resolve(engine, args.candidate, screen)
        row = {"screen": screen, "baseline": before, "candidate": after}
        if screen[0] >= 1024 and screen[1] < 600:
            try:
                check_compact(after, screen)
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
            assert before == after, (screen, "existing layout changed")
            row["check"] = "PASS unchanged; narrow unsupported" if screen[0] < 1024 else "PASS unchanged"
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
