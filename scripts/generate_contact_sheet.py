#!/usr/bin/env python3
"""Build a labelled comparison sheet of every generated square portrait."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

NAVY, SURFACE, GRAY, WHITE = (13, 17, 23), (22, 27, 34), (139, 148, 158), (255, 255, 255)


def font(size):
    for name in ("DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="assets/portraits")
    ap.add_argument("--out", default="assets/previews/portrait-contact-sheet.png")
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--thumb", type=int, default=300)
    a = ap.parse_args()
    files = sorted(p for p in Path(a.dir).glob("*.webp") if not p.stem.endswith("-circle"))
    if not files:
        raise SystemExit(f"No portraits in {a.dir}. Run portrait_generator.py first.")
    t, pad, label = a.thumb, 24, 34
    rows = -(-len(files) // a.cols)
    sheet = Image.new("RGB", (a.cols * (t + pad) + pad, rows * (t + label + pad) + pad + 70), NAVY)
    d = ImageDraw.Draw(sheet)
    d.text((pad, 22), "Portrait styles - pick your favourite", font=font(26), fill=WHITE)
    for i, p in enumerate(files):
        x, y = pad + (i % a.cols) * (t + pad), 70 + pad + (i // a.cols) * (t + label + pad)
        im = Image.open(p).convert("RGBA").resize((t, t), Image.LANCZOS)
        tile = Image.new("RGBA", (t, t), SURFACE + (255,))
        tile.alpha_composite(im)
        sheet.paste(tile.convert("RGB"), (x, y))
        d.text((x, y + t + 8), p.stem, font=font(15), fill=GRAY)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out, optimize=True)
    print(f"{len(files)} portraits -> {a.out}")


if __name__ == "__main__":
    main()
