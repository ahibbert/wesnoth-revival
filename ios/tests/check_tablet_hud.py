#!/usr/bin/env python3
"""Check rendered Return to the Village tablet logs and the generated theme."""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def overlap(a, b):
    x, y, w, h = a
    u, v, p, q = b
    return x < u+p and u < x+w and y < v+q and v < y+h


def check_capture(path):
    log = path.read_text(encoding="utf-8")
    match = re.search(r"^R82 live side=1 turn=1 canvas=(\d+)x(\d+) map=([0-9,]+)$", log, re.M)
    assert match, (path, "missing turn-one load")
    assert "error image:" not in log and "error display:" not in log, path
    width, height = map(int, match.groups()[:2])
    compact = width < 1024 or height < 720
    if compact:
        expected = "800x540-tablet" if width < 1024 else "1024x540-tablet"
        assert f"theme {expected} resolution " in log, (path, "wrong short tablet resolution")
    clipped = sorted(set(re.findall(r"^M82 (\w+) .* fits=0$", log, re.M)))
    assert not clipped, (path, "cropped reports", clipped)
    bounds = tuple(map(int, match[3].split(",")))
    top = 112 if width < 1024 else 78
    assert bounds == (0, top, width-276, height-top), (path, bounds)
    boxes = {key: tuple(map(int, value.split(","))) for key, value in
             re.findall(r"^R82 action (\S+) ([0-9,]+)$", log, re.M)}
    assert set(boxes) == {"menu-main", "actions-menu", "button-endturn",
                          *(f"minimap-button-{i}" for i in range(1, 7))}, (path, boxes)
    assert all(min(rect[2:]) >= 44 for rect in boxes.values()), boxes
    boxes["minimap"] = tuple(map(int, re.search(r"^R84 mini ([0-9,]+)$", log, re.M)[1].split(",")))
    if compact:
        assert boxes["minimap"][2:] == (106, 106), (path, boxes["minimap"])
    else:
        assert min(boxes["minimap"][2:]) >= 150
    boxes["map"] = bounds
    for key, rect in boxes.items():
        x, y, w, h = rect
        assert min(x, y) >= 0 and x+w <= width and y+h <= height, (key, rect)
        for other, alt in boxes.items():
            assert key == other or not overlap(rect, alt), (key, rect, other, alt)
    lines = re.findall(r"^M82 (\w+) area=([0-9,]+) need=([0-9,]+) fits=(\d)$", log, re.M)
    required = {"turn", "gold", "upkeep", "income", "villages", "num_units", "report_countdown",
                "terrain", "position", "unit_hp", "unit_xp", "unit_moves", "unit_defense",
                "unit_type", "unit_weapons", "unit_traits"}
    assert required <= {line[0] for line in lines}, (path, "missing reports")
    for name, area, need, fits in lines:
        assert fits == "1", (path, name, area, need)
        x, y, _, _ = map(int, area.split(","))
        w, h = map(int, need.split(","))
        assert x+w <= width and y+h <= height, (name, area)
        for key, rect in boxes.items():
            assert not overlap((x, y, w, h), rect), (key, name, area)
    # Both brothers have two attacks. Count separate rows containing
    # weapon icons so a heading or a special cannot mask a lost attack.
    frames = re.split(r"^R82 hover [12]$", log, flags=re.M)
    assert len(frames) == 3 and "R82 hover 1" in log and "R82 hover 2" in log, path
    for frame in frames[:2]:
        rows = {int(y) for x, y in re.findall(r"^M82 unit_weapons area=(\d+),(\d+),", frame, re.M)
                if int(x) == width - 276 + 8 + 32}
        assert len(rows) >= 2, (path, "missing weapon rows", rows)
    if "T84 step=" in log:
        # The observer starts off the default zoom, then clicks the centre
        # and the lower-right corner of each button in command order.
        steps = [tuple(map(int, row)) for row in re.findall(
            r"^T84 step=(\d+) mask=(\d+) expected=\d+ commands=(\d+) zoom=(\d+)$", log, re.M)]
        assert len(steps) == 13 and "T84 passed" in log, path
        _, start, commands, zoom = steps[0]
        assert zoom != 72
        for i, (step, mask, count, size) in enumerate(steps):
            assert (step, count) == (i, commands)
            assert mask == (start ^ (1 << (i//2) if i % 2 else 0)), (i, mask)
            assert size == (72 if i == 1 else zoom), (i, size)
    print(f"PASS {path.parent.name} {width}x{height} controls and rendered reports")


def check_generator(root):
    with tempfile.TemporaryDirectory() as folder:
        for variant in ("phone", "tablet"):
            output = Path(folder) / f"default_{variant}.cfg"
            args = [sys.executable, str(root / "ios/make-phone-theme.py"), "--output", str(output)]
            if variant == "tablet":
                args.append("--tablet")
            subprocess.run(args, check=True, capture_output=True)
            assert output.read_bytes() == (root / "data/themes" / output.name).read_bytes(), output.name
    print("PASS phone and tablet regeneration")


def check_large_tablet_geometry(root):
    text = (root / "data/themes/default_tablet.cfg").read_text(encoding="utf-8")
    expected = {
        "menu-main": "=,=,+100,+60",
        "actions-menu": "+100,=,+100,+60",
        "minimap-panel": "-422,-154,+154,+154",
        "button-nextunit": "-198,-130,+192,+62",
        "button-endturn": "-198,-62,+192,+62",
    }
    for name, rect in expected.items():
        block = re.search(r"(?ms)^\s*id=" + re.escape(name) + r"\s*$.*?^\s*rect=\"([^\"]+)\"", text)
        assert block and block[1] == rect, (name, None if not block else block[1])

    status_rows = re.findall(
        r"(?m)^\s*\{STATUS_BOX_BORDERLESS (\d+) (\d+) \+(\d+) \+(\d+) "
        r"(turn|gold|villages|units|upkeep|income|timeout|battery) top-panel fixed fixed\}$",
        text,
    )
    assert len(status_rows) == 8, status_rows
    assert {int(row[1]) for row in status_rows} == {20}, status_rows
    assert {int(row[3]) for row in status_rows} == {30}, status_rows
    print("PASS tablet status backgrounds y=20: " + " ".join(
        f"{name}@{x}..{int(x) + int(width)}"
        for x, _y, width, _height, name in status_rows))

    for width, height in ((1373, 954), (1640, 2360)):
        boxes = {
            "Menu": (0, 0, 100, 60),
            "Actions": (100, 0, 100, 60),
            "minimap": (width - 422, height - 154, 154, 154),
            "NextUnit": (width - 198, height - 130, 192, 62),
            "EndTurn": (width - 198, height - 62, 192, 62),
        }
        for name, (x, y, w, h) in boxes.items():
            assert x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= width and y + h <= height, (width, height, name, (x, y, w, h))
        assert boxes["Menu"][0] + boxes["Menu"][2] == boxes["Actions"][0]
        assert boxes["NextUnit"][0] == boxes["EndTurn"][0]
        assert boxes["NextUnit"][1] + boxes["NextUnit"][3] + 6 == boxes["EndTurn"][1]
        print(f"PASS tablet rects {width}x{height}: " + " ".join(
            f"{name}={','.join(map(str, rect))}" for name, rect in boxes.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path, nargs="*")
    parser.add_argument("--theme-only", action="store_true")
    args = parser.parse_args()
    for capture in args.captures:
        check_capture(capture)
    root = Path(__file__).resolve().parents[2]
    check_generator(root)
    check_large_tablet_geometry(root)
    if not args.captures and not args.theme_only:
        parser.error("provide capture logs or --theme-only")
