#!/usr/bin/env python3
"""Regenerates the Orange badge font textures from tools/assets/orange_badge_master_128.png.

Minecraft samples font textures with nearest-neighbour filtering. A 128px glyph that is drawn only
9 GUI units tall therefore turns into scattered dots (very visible in the small tab list text).
So instead of one big texture we ship

  * orange:orange_badge       - 48px glyph, used by world-space name tags
  * orange:orange_badge_1..8  - one glyph per GUI scale whose texels map 1:1 to screen pixels
                                (9px * scale), used by the tab list

Run from the repository root:  python3 tools/make_badge_fonts.py   (needs Pillow)
"""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MASTER = ROOT / "tools/assets/orange_badge_master_128.png"
FONT_DIR = ROOT / "src/main/resources/assets/orange/font"
TEX_DIR = ROOT / "src/main/resources/assets/orange/textures/font"

GLYPH = ""
BASE_HEIGHT = 9      # glyph height in GUI units (matches the 9px tab list row pitch)
ASCENT = 8
MAX_SCALE = 8
NAME_TAG_SIZE = 48


# Partly covered edge pixels of a small glyph are only a few percent to half opaque and look dark gray on the
# dark tab list / name tag background. The alpha curve below drops the faintest ones and makes everything above
# about half coverage fully opaque, so the badge reads as clean white; the edge in between stays smooth.
ALPHA_LOW = 0.10
ALPHA_HIGH = 0.55


def whiten(alpha: Image.Image) -> Image.Image:
    lut = []
    for value in range(256):
        x = min(1.0, max(0.0, (value / 255.0 - ALPHA_LOW) / (ALPHA_HIGH - ALPHA_LOW)))
        lut.append(round(255 * x * x * (3 - 2 * x)))
    return alpha.point(lut)


def render(master: Image.Image, size: int) -> Image.Image:
    """White glyph with a crisp alpha channel, area-averaged down to size x size."""
    alpha = whiten(master.getchannel("A").resize((size, size), Image.LANCZOS))
    glyph = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    glyph.putalpha(alpha)
    return glyph


def write_font(name: str, texture: str) -> None:
    data = {
        "providers": [
            {
                "type": "bitmap",
                "file": f"orange:font/{texture}.png",
                "ascent": ASCENT,
                "height": BASE_HEIGHT,
                "chars": [GLYPH],
            }
        ]
    }
    (FONT_DIR / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    master = Image.open(MASTER).convert("RGBA")
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    render(master, NAME_TAG_SIZE).save(TEX_DIR / "orange_badge_font.png", optimize=True)
    write_font("orange_badge", "orange_badge_font")

    for scale in range(1, MAX_SCALE + 1):
        render(master, BASE_HEIGHT * scale).save(TEX_DIR / f"orange_badge_s{scale}.png", optimize=True)
        write_font(f"orange_badge_{scale}", f"orange_badge_s{scale}")

    print(f"wrote name tag font + {MAX_SCALE} tab list fonts")


if __name__ == "__main__":
    main()
