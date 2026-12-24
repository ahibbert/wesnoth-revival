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
    clipped = sorted(set(re.findall(r"^M82 (\w+) .* fits=0$", log, re.M)))
    assert not clipped, (path, "cropped reports", clipped)
    bounds = tuple(map(int, match[3].split(",")))
    assert bounds == (0, 78, width-276, height-78), (path, bounds)
    boxes = {key: tuple(map(int, value.split(","))) for key, value in
             re.findall(r"^R82 action (\S+) ([0-9,]+)$", log, re.M)}
    assert set(boxes) == {"menu-main", "actions-menu", "button-endturn",
                          *(f"minimap-button-{i}" for i in range(1, 7))}, (path, boxes)
    assert all(min(rect[2:]) >= 44 for rect in boxes.values()), boxes
    boxes["minimap"] = tuple(map(int, re.search(r"^R84 mini ([0-9,]+)$", log, re.M)[1].split(",")))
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
    assert "R82 hover 2" in log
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path, nargs="+")
    args = parser.parse_args()
    for capture in args.captures:
        check_capture(capture)
    check_generator(Path(__file__).resolve().parents[2])
