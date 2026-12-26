#!/usr/bin/env python3
"""Generate the compact-phone Wesnoth bar and palette-matched settings icon."""
from pathlib import Path
import math

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
BAR_PATH = ROOT / "data/core/images/themes/classic/menubar-phone-gradient.png"
ICON_PATH = ROOT / "images/icons/action/settings-phone.png"


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def generate_bar():
    # 2x pixels for the 652x44 canvas-pixel theme rect.
    width, height, scale = 1304, 88, 2
    top, bottom = (30, 25, 20), (14, 12, 10)
    alpha_anchors = ((0, 150), (16, 145), (32, 130), (44, 112), (60, 81), (76, 40), (87, 0))
    image = Image.new("RGBA", (width, height))
    pixels = image.load()
    for y in range(height):
        p = y / (height - 1)
        rgb = mix(top, bottom, p)
        for (y0, a0), (y1, a1) in zip(alpha_anchors, alpha_anchors[1:]):
            if y <= y1:
                t = (y - y0) / (y1 - y0)
                eased = (1.0 - math.cos(math.pi * t)) / 2.0
                row_alpha = round(a0 + (a1 - a0) * eased)
                break
        for x in range(width):
            px = x / scale
            edge_distance = min(1.0, px / 130.0, (652.0 - px) / 130.0)
            horizontal = 0.5 - 0.5 * math.cos(math.pi * max(0.0, edge_distance))
            alpha = max(0, min(255, round(row_alpha * max(0.0, horizontal))))
            pixels[x, y] = (*rgb, alpha)
    image.save(BAR_PATH, format="PNG", optimize=False)


def generate_icon():
    source_path = ROOT / "images/icons/action/settings.png"
    source = Image.open(source_path).convert("RGBA")
    pix = source.load()
    dark, light = (120, 84, 40), (220, 178, 106)
    for y in range(source.height):
        for x in range(source.width):
            r, g, b, a = pix[x, y]
            if a == 0:
                continue
            luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            shade = max(0.0, min(1.0, (luminance - 0.08) / 0.78))
            pix[x, y] = (*mix(dark, light, shade), a)
    source.save(ICON_PATH, format="PNG", optimize=False)


if __name__ == "__main__":
    generate_bar()
    generate_icon()
    print(f"generated {BAR_PATH}")
    print(f"generated {ICON_PATH}")
