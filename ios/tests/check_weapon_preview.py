#!/usr/bin/env python3
"""Check a private 1024x540 Arvith capture for cropped attack rows."""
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metrics", type=Path, nargs="+")
    for capture in parser.parse_args().metrics:
        check(capture)
