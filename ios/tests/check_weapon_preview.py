#!/usr/bin/env python3
"""Check private phone captures for cropped attacks and missing weapon details."""
import argparse
import re
from pathlib import Path


def check(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    starts = [i for i, s in enumerate(lines) if s.startswith("OBS33 begin unit_weapons ") and "leader=1" in s]
    if len(starts) != 1:
        raise ValueError(f"{path}: expected one selected leader preview, got {len(starts)}")
    first = starts[0]
    x, y, w, h = map(int, lines[first].split()[3].split(","))
    if (x, y, w, h) != (790, 324, 228, 72):
        raise ValueError(f"{path}: wrong preview geometry")
    requested, rows, icons = {}, [], []
    for line in lines[first + 1:]:
        if line.startswith("OBS33 begin "):
            break
        parts = line.split()
        if len(parts) < 6 or parts[2] != "unit_weapons":
            continue
        kind, idx = parts[1], parts[3]
        if kind == "want" and parts[-1].startswith("text:"):
            raw = bytes.fromhex(parts[-1][5:]).decode()
            requested[idx] = re.sub(r"<[^>]*>", "", raw).strip()
        if kind not in ("image", "text"):
            continue
        left, top, width, height = map(int, parts[4].split(","))
        natural = tuple(map(int, parts[5].split(",")))
        if kind == "image":
            actual = (width, height)
            icons.append(top)
        else:
            actual = tuple(map(int, parts[6].split(",")))
            rows.append((top, requested[idx]))
        if (actual != natural or left < x or top < y or left + actual[0] > x + w
                or top + actual[1] > y + h or actual[0] <= 0 or actual[1] <= 0):
            raise ValueError(f"{path}: cropped or misplaced element: {line}")
    attacks = [(top, text) for top, text in rows if "×" in text]
    if [text for _, text in attacks] != ["8×4 sword", "28×2 lance"]:
        raise ValueError(f"{path}: missing or changed attack: {rows}")
    if attacks[0][0] >= attacks[1][0] or icons != [top for top, _ in attacks for _ in range(2)]:
        raise ValueError(f"{path}: expected two icons per attack: {icons}")
    print(f"PASS {path.parent.name} {attacks}")


def check_village(path, replay):
    """Check the normal save or paused replay with the Mac report observer."""
    log = path.read_text(encoding="utf-8")
    match = re.search(r"^W83 canvas=(\d+)x(\d+) replay=(\d) weapons=(\d+),(\d+),(\d+),(\d+)$", log, re.M)
    if not match:
        raise ValueError(f"{path}: missing display metrics")
    width, height, mode, x, y, w, h = map(int, match.groups())
    if mode != replay or (x, y, w, h) != (width - 234, 324, 228, height - 468):
        raise ValueError(f"{path}: wrong mode or sidebar geometry")
    rows = set()
    for line in log.splitlines():
        if not line.startswith("W83 text "):
            continue
        _, _, available, need, value = line.split(" ", 4)
        left, top, aw, ah = map(int, available.split(","))
        tw, th = map(int, need.split(","))
        if not (x <= left and y <= top and 0 < tw <= aw and 0 < th <= ah
                and left + aw <= x + w and top + ah <= y + h):
            raise ValueError(f"{path}: clipped weapon text: {line}")
        rows.add((top, re.sub(r"<[^>]*>", "", value).strip()))
    # The first frame may show either hero. The observer then selects Baran.
    first = y + (34 if replay and height == 660 else 0)
    if not any(top == first and value == "6×2 staff" for top, value in rows):
        raise ValueError(f"{path}: missing staff row: {rows}")
    if not any(top > first and value == "8×4 fireball" for top, value in rows):
        raise ValueError(f"{path}: missing fireball row: {rows}")
    if replay and height == 600 and (y+68, "magical") not in rows:
        raise ValueError(f"{path}: middle replay lost weapon special: {rows}")
    if replay and height == 660 and not {(y, "Attacks"), (y+102, "magical")} <= rows:
        raise ValueError(f"{path}: taller replay lost heading or special: {rows}")
    bodies = re.findall(r"^W83 start (\w+)\n(.*?)\nW83 end$", log, re.M | re.S)
    if [route for route, _ in bodies] != ["context", "actions"] or bodies[0][1] != bodies[1][1]:
        raise ValueError(f"{path}: expected matching details via both menus")
    for item in ("<b>Baran</b>", "Defense: 60%", "Attacks: 1/1", "6×2 staff",
                 "8×4 fireball", "Weapon special: magical", "Encampment (Castle)"):
        if item not in bodies[0][1]:
            raise ValueError(f"{path}: details missing {item}")
    for route in ("context", "actions"):
        if not re.search(rf"^W83 returned {route} commands=\d+ attacks=1 hits=42 move=5$", log, re.M):
            raise ValueError(f"{path}: missing return from {route}")
    print(f"PASS {path.parent.name} {width}x{height} replay={mode} preview and full details")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metrics", type=Path, nargs="+")
    parser.add_argument("--village", choices=("live", "replay"), help="check the Return to the Village observer log")
    args = parser.parse_args()
    for capture in args.metrics:
        if args.village:
            check_village(capture, args.village == "replay")
        else:
            check(capture)
