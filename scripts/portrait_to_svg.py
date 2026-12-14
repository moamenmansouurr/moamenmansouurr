#!/usr/bin/env python3
"""Turn a photo (yours, or your GitHub avatar) into an animated line drawing SVG.

    python scripts/portrait_to_svg.py --input assets/source/profile-original.jpg --circle

build_stats.py imports draw_svg() to redraw your GitHub avatar on every run.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent


def draw_svg(src, theme: dict, size=600, detail=0.5, min_length=28, max_paths=450, seconds=9.0,
             focus=0.35, circle=False, transparent=False, label="Animated line drawing portrait") -> tuple[str, int]:
    img = ImageOps.fit(ImageOps.exif_transpose(Image.open(src)).convert("L"), (size, size), Image.LANCZOS, centering=(0.5, focus))
    g = cv2.bilateralFilter(np.array(ImageOps.autocontrast(img, cutoff=1)), 9, 50, 9)
    high = int(200 - 140 * float(np.clip(detail, 0.1, 1.0)))
    edges = cv2.dilate(cv2.Canny(cv2.GaussianBlur(g, (0, 0), 1.4), high // 2, high), np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    cs = sorted((c for c in contours if cv2.arcLength(c, False) >= min_length), key=lambda c: -cv2.arcLength(c, False))[:max_paths]
    n, paths = len(cs), []
    for i, c in enumerate(cs):          # long structural lines first, fine detail last
        pts = cv2.approxPolyDP(c, 1.1, False).reshape(-1, 2)
        if len(pts) < 2:
            continue
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        paths.append(f'<path d="{d}" pathLength="1" style="animation-delay:{i / max(n, 1) * seconds * .55:.2f}s"/>')
    clip = f'<clipPath id="c"><circle cx="{size/2}" cy="{size/2}" r="{size/2-4}"/></clipPath>' if circle else ""
    panel = "" if transparent else (f'<circle cx="{size/2}" cy="{size/2}" r="{size/2-4}" fill="{theme["navy"]}"/>' if circle
                                    else f'<rect width="{size}" height="{size}" rx="24" fill="{theme["navy"]}"/>')
    cycle = seconds + 4
    css = (f"path{{fill:none;stroke:{theme['ice']};stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;"
           f"stroke-dasharray:1;stroke-dashoffset:1;animation:draw {cycle:.1f}s ease-in-out infinite}}"
           f"@keyframes draw{{0%{{stroke-dashoffset:1}}{seconds / cycle * 45:.1f}%{{stroke-dashoffset:0}}92%{{stroke-dashoffset:0;opacity:1}}"
           "98%{stroke-dashoffset:0;opacity:0}100%{stroke-dashoffset:1;opacity:0}}"
           "@media (prefers-reduced-motion: reduce){path{animation:none;stroke-dashoffset:0}}")
    inner = "".join(paths)
    body = f'{panel}<g clip-path="url(#c)">{inner}</g>' if circle else f"{panel}{inner}"
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}" role="img" '
           f'aria-label="{label}"><title>{label}</title><defs>{clip}<style>{css}</style></defs>{body}</svg>\n')
    return out, len(paths)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", default=str(ROOT / "assets" / "svg" / "portrait-drawing.svg"))
    ap.add_argument("--theme", default="electric-blue")
    ap.add_argument("--size", type=int, default=600)
    ap.add_argument("--detail", type=float, default=0.5, help="0.1 (few lines) .. 1.0 (many lines)")
    ap.add_argument("--min-length", type=int, default=28)
    ap.add_argument("--max-paths", type=int, default=450)
    ap.add_argument("--seconds", type=float, default=9.0)
    ap.add_argument("--focus", type=float, default=0.35, help="vertical crop centre 0=top 1=bottom")
    ap.add_argument("--circle", action="store_true")
    ap.add_argument("--transparent", action="store_true")
    a = ap.parse_args()
    if not Path(a.input).is_file():
        sys.exit(f"Input not found: {a.input}\nPlace your own photo at assets/source/profile-original.jpg")
    theme = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))["themes"][a.theme]
    svg, n = draw_svg(a.input, theme, a.size, a.detail, a.min_length, a.max_paths, a.seconds, a.focus, a.circle, a.transparent)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(svg, encoding="utf-8")
    print(f"{n} strokes, {len(svg)/1024:.0f} KB -> {a.out}")
    if len(svg) > 400_000:
        print("Warning: large file. Lower --detail or --max-paths for a lighter README.")


if __name__ == "__main__":
    main()
