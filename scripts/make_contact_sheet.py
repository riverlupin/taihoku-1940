#!/usr/bin/env python3
"""
Pack 4 PNG renders into a single 2x2 labeled contact sheet (1280x720) to save 75% vision tokens.
Usage: python3 scripts/make_contact_sheet.py out_sheet.png img1.png img2.png img3.png img4.png
"""
import os
import sys
from PIL import Image, ImageDraw

def main():
    if len(sys.argv) < 3:
        print("Usage: make_contact_sheet.py <out.png> <img1> [img2 ...]", file=sys.stderr)
        sys.exit(1)
    out_path = sys.argv[1]
    inputs = sys.argv[2:6]
    tw, th = 640, 360
    canvas = Image.new("RGB", (tw * 2, th * 2), (24, 24, 28))
    draw = ImageDraw.Draw(canvas)
    positions = [(0, 0), (tw, 0), (0, th), (tw, th)]
    for idx, img_p in enumerate(inputs):
        if not os.path.isfile(img_p):
            continue
        im = Image.open(img_p).convert("RGB")
        im.thumbnail((tw, th), Image.Resampling.LANCZOS)
        ox, oy = positions[idx]
        px = ox + (tw - im.width) // 2
        py = oy + (th - im.height) // 2
        canvas.paste(im, (px, py))
        label = os.path.basename(img_p)
        draw.rectangle([ox + 6, oy + 6, ox + 12 + len(label) * 7, oy + 24], fill=(0, 0, 0))
        draw.text((ox + 10, oy + 9), label, fill=(255, 255, 180))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, optimize=True)
    print(f"[SHEET_OK] {out_path} ({os.path.getsize(out_path)//1024} KB)")

if __name__ == "__main__":
    main()
