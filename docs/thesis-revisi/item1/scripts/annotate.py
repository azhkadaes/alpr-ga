"""Draws the numbered component boxes recorded by shoot.mjs onto its raw screenshots.

    python annotate.py NAME [NAME ...]    reads NAME-raw.png and NAME.json, writes NAME.png

Boxes come from DOM bounding rects (CSS pixels of the full page), scaled by the device scale factor.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1]
RED = (0xD3, 0x2F, 0x2F)
LINE = 3          # device pixels, i.e. 1.5 CSS px at 2x
RADIUS = 18
PAD = 5           # boxes sit just outside the component's edge
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 21)


def annotate(name):
    spec = json.loads((OUT / f"{name}.json").read_text())
    image = Image.open(OUT / f"{name}-raw.png").convert("RGB")
    draw = ImageDraw.Draw(image)
    scale = spec["scale"]
    width, height = image.size
    labels = []
    for number, box in enumerate(spec["boxes"], 1):
        # Stacked table rows share their borders, so their boxes sit just inside the row instead.
        pad = box.get("pad", PAD)
        x0 = max(LINE, box["x"] * scale - pad)
        y0 = max(LINE, box["y"] * scale - pad)
        x1 = min(width - LINE, (box["x"] + box["width"]) * scale + pad)
        y1 = min(height - LINE, (box["y"] + box["height"]) * scale + pad)
        draw.rectangle((x0, y0, x1, y1), outline=RED, width=LINE)
        labels.append((number, x0, (y0 + y1) / 2 if box.get("anchor") == "left-middle" else y0))
    placed = []
    for number, x, y in labels:
        cx = min(max(x, RADIUS + 2), width - RADIUS - 2)
        cy = min(max(y, RADIUS + 2), height - RADIUS - 2)
        # Labels of neighbouring boxes would cover each other; slide right along the box's top edge.
        while any(abs(cx - px) < 2 * RADIUS + 4 and abs(cy - py) < 2 * RADIUS + 4 for px, py in placed):
            cx += 2 * RADIUS + 4
        placed.append((cx, cy))
        draw.ellipse((cx - RADIUS, cy - RADIUS, cx + RADIUS, cy + RADIUS), fill=RED, outline="white", width=2)
        draw.text((cx, cy), str(number), fill="white", font=FONT, anchor="mm")
    image.save(OUT / f"{name}.png", optimize=True)
    print(f"{name}.png: {len(labels)} boxes")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        annotate(name)
