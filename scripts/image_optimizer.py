#!/usr/bin/env python3
"""Report (default) or re-encode (--apply) generated raster assets. Never touches assets/source."""
import argparse
from pathlib import Path

from PIL import Image

DIRS = ("portraits", "banners", "animations", "previews", "projects")
LIMIT_KB = 250


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="assets")
    ap.add_argument("--apply", action="store_true", help="re-encode PNG/WebP in place (lossy WebP is re-compressed)")
    ap.add_argument("--quality", type=int, default=84)
    a = ap.parse_args()
    before = after = 0
    for d in DIRS:
        for p in sorted((Path(a.root) / d).rglob("*")):
            if p.suffix.lower() not in {".png", ".webp", ".gif", ".jpg", ".jpeg"}:
                continue
            size = p.stat().st_size
            before += size
            if a.apply and p.suffix.lower() == ".png":
                Image.open(p).save(p, optimize=True)
            new = p.stat().st_size
            after += new
            flag = "  <-- large" if new / 1024 > LIMIT_KB else ""
            print(f"{p}: {size/1024:7.1f} KB -> {new/1024:7.1f} KB{flag}")
    print(f"total {before/1024:.0f} KB -> {after/1024:.0f} KB")


if __name__ == "__main__":
    main()
