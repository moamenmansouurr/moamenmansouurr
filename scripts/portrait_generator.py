#!/usr/bin/env python3
"""Portrait artwork studio: turns ONE original photo into several stylised versions.

    python scripts/portrait_generator.py --input assets/source/profile-original.jpg --style all

The original file is only ever read, never modified or overwritten.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

NAVY, DEEP, BLUE, BRIGHT, ICE, WHITE = (
    (13, 17, 23), (11, 61, 145), (0, 123, 255), (22, 139, 255), (88, 166, 255), (255, 255, 255))
STYLES = ["duotone", "halftone", "lineart", "pixel", "dither", "edges", "poster", "mono"]


def apply_theme(name: str) -> None:
    """Re-colour every style from a theme in profile.json (shared with generate_assets.py)."""
    global NAVY, DEEP, BLUE, BRIGHT, ICE, WHITE
    cfg = json.loads((Path(__file__).resolve().parent.parent / "profile.json").read_text(encoding="utf-8"))
    t = cfg["themes"][name]
    NAVY, DEEP, BLUE, BRIGHT, ICE, WHITE = (hex_rgb(t[k]) for k in ("navy", "deep", "accent", "bright", "ice", "white"))


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def ramp(gray: np.ndarray, stops: list[tuple[int, int, int]]) -> np.ndarray:
    """Map a uint8 grayscale array onto a multi-stop colour ramp -> HxWx3 uint8."""
    s = np.array(stops, dtype=np.float32)
    t = gray.astype(np.float32) / 255.0 * (len(s) - 1)
    i = np.clip(np.floor(t).astype(int), 0, len(s) - 2)
    f = (t - i)[..., None]
    return (s[i] * (1 - f) + s[i + 1] * f).astype(np.uint8)


def to_img(arr: np.ndarray) -> Image.Image:
    return Image.fromarray(arr, "RGB")


# ----------------------------------------------------------------------------- loading
def prepare(args) -> Image.Image:
    img = ImageOps.exif_transpose(Image.open(args.input)).convert("RGB")
    img = ImageOps.fit(img, (args.size, args.size), Image.LANCZOS, centering=(0.5, args.focus))
    if args.blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(args.blur))
    img = ImageEnhance.Brightness(img).enhance(args.brightness)
    img = ImageEnhance.Contrast(img).enhance(args.contrast)
    img = ImageEnhance.Color(img).enhance(args.saturation)
    return img


def gray_of(img: Image.Image) -> np.ndarray:
    return np.array(ImageOps.autocontrast(ImageOps.grayscale(img), cutoff=1))


def line_layers(lines: np.ndarray) -> dict:
    h, w = lines.shape
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = ICE
    rgba[..., 3] = lines
    transparent = Image.fromarray(rgba, "RGBA")
    dark = Image.new("RGBA", (w, h), NAVY + (255,))
    dark.alpha_composite(transparent)
    return {"transparent": transparent, "dark": dark.convert("RGB")}


# ----------------------------------------------------------------------------- styles
def style_duotone(img, args):
    g = gray_of(img)
    dark = hex_rgb(args.dark) if args.dark else NAVY
    light = hex_rgb(args.primary) if args.primary else BLUE
    return {
        "navy-blue": to_img(ramp(g, [dark, DEEP, light])),
        "navy-ice": to_img(ramp(g, [dark, light, ICE, WHITE])),
    }


def _halftone(gray, size, dot, bg, fg, invert, angle=45.0, ss=3):
    soft = cv2.GaussianBlur(gray, (0, 0), dot / 2.0)
    canvas = Image.new("RGB", (size * ss, size * ss), bg)
    draw = ImageDraw.Draw(canvas)
    th = np.deg2rad(angle)
    c, s = np.cos(th), np.sin(th)
    n = int(size * 1.5 / dot)
    for i in range(-n, n):
        for j in range(-n, n):
            x = size / 2 + (i * c - j * s) * dot
            y = size / 2 + (i * s + j * c) * dot
            if not (0 <= x < size and 0 <= y < size):
                continue
            lum = soft[int(y), int(x)] / 255.0
            lum = 1 - lum if invert else lum
            r = dot * 0.74 * np.sqrt(lum) * ss
            if r > 0.6:
                draw.ellipse((x * ss - r, y * ss - r, x * ss + r, y * ss + r), fill=fg)
    return canvas.resize((size, size), Image.LANCZOS)


def style_halftone(img, args):
    g, size, dot = gray_of(img), args.size, args.dot_size
    return {
        "navy-ice": _halftone(g, size, dot, NAVY, ICE, False),
        "navy-white": _halftone(g, size, dot, NAVY, WHITE, False),
        "white-blue": _halftone(g, size, dot, WHITE, BLUE, True),
    }


def style_lineart(img, args):
    g = gray_of(img)
    blur = cv2.GaussianBlur(255 - g, (0, 0), max(args.size / 150, 3))
    sketch = cv2.divide(g, np.maximum(255 - blur, 1), scale=256)
    lines = np.clip((255 - sketch.astype(np.int16) - 14) * (1.6 + args.edge_strength), 0, 255).astype(np.uint8)
    return line_layers(lines)


def style_pixel(img, args):
    p = args.pixel
    small = img.resize((p, p), Image.BOX)
    g_small = np.array(ImageOps.autocontrast(ImageOps.grayscale(small), cutoff=1))
    q = (np.floor(g_small / 256.0 * 6) / 5 * 255).astype(np.uint8)
    blue = to_img(ramp(q, [NAVY, DEEP, BLUE, ICE, WHITE])).resize((args.size, args.size), Image.NEAREST)
    colour = small.quantize(colors=8, method=Image.MEDIANCUT).convert("RGB")
    return {"blue": blue, "color": colour.resize((args.size, args.size), Image.NEAREST)}


def bayer(n: int = 8) -> np.ndarray:
    m = np.array([[0, 2], [3, 1]])
    while m.shape[0] < n:
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return (m + 0.5) / (n * n)


def style_dither(img, args):
    g = gray_of(img)
    side = max(args.size // args.dither_scale, 32)
    small = cv2.resize(g, (side, side), interpolation=cv2.INTER_AREA)
    fs = np.array(Image.fromarray(small).convert("1", dither=Image.FLOYDSTEINBERG))
    tiles = np.tile(bayer(8), (side // 8 + 1, side // 8 + 1))[:side, :side]
    ordered = (small / 255.0) > tiles

    def paint(bits, dark, light):
        a = np.where(bits[..., None], np.array(light, np.uint8), np.array(dark, np.uint8)).astype(np.uint8)
        return to_img(a).resize((args.size, args.size), Image.NEAREST)

    return {
        "floyd-blue": paint(fs, NAVY, ICE),
        "ordered-blue": paint(ordered, NAVY, BRIGHT),
        "floyd-white": paint(fs, NAVY, WHITE),
    }


def style_edges(img, args):
    g = cv2.GaussianBlur(gray_of(img), (0, 0), max(args.size / 400, 1.2))
    s = float(np.clip(args.edge_strength, 0.05, 1.0))
    high = int(230 - 160 * s)
    edges = cv2.dilate(cv2.Canny(g, high // 2, high), np.ones((2, 2), np.uint8))
    layers = line_layers(edges)
    return {"navy": layers["dark"], "transparent": layers["transparent"]}


def style_poster(img, args):
    g = gray_of(img)
    for _ in range(3):
        g = cv2.bilateralFilter(g, 9, 60, 9)
    lv = max(args.levels, 2)
    q = (np.floor(g / 256.0 * lv) / (lv - 1) * 255).clip(0, 255).astype(np.uint8)
    return {
        "blue": to_img(ramp(q, [NAVY, DEEP, BLUE, ICE, WHITE])),
        "editorial": to_img(ramp(q, [NAVY, BLUE, WHITE])),
    }


def style_mono(img, args):
    g = gray_of(img).astype(np.float32)
    rng = np.random.default_rng(7)
    grainy = np.clip(g + rng.normal(0, args.grain * 255, g.shape), 0, 255).astype(np.uint8)
    return {
        "grain": Image.fromarray(grainy, "L").convert("RGB"),
        "clean": Image.fromarray(g.astype(np.uint8), "L").convert("RGB"),
    }


STYLE_FUNCS = {n: globals()[f"style_{n}"] for n in STYLES}


# ----------------------------------------------------------------------------- outputs
def circle(img: Image.Image, size: int) -> Image.Image:
    img = img.convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    img.putalpha(ImageChops.multiply(img.getchannel("A"), mask.resize((size, size), Image.LANCZOS)))
    return img


def banner(img: Image.Image, w: int = 1600, h: int = 420) -> Image.Image:
    bg = Image.new("RGBA", (w, h), NAVY + (255,))
    art = img.convert("RGBA").resize((h, h), Image.LANCZOS)
    fade = np.tile(np.clip(np.arange(h) / (h * 0.35), 0, 1) * 255, (h, 1)).astype(np.uint8)
    art.putalpha(ImageChops.multiply(art.getchannel("A"), Image.fromarray(fade, "L")))
    bg.alpha_composite(art, (w - h - 40, 0))
    return bg.convert("RGB")


def has_alpha(im: Image.Image) -> bool:
    return im.mode == "RGBA" and im.getchannel("A").getextrema()[0] < 255


def save_all(style: str, variants: dict, args, out: Path):
    wanted = {o.strip() for o in args.outputs.split(",")}
    lossless = style in {"pixel", "dither"}  # flat colour art compresses well losslessly
    written = []

    def write(path: Path, image: Image.Image, **kw):
        if path.resolve() == Path(args.input).resolve():
            sys.exit("Refusing to overwrite the original photograph.")
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, **kw)
        written.append(path)

    for suffix, im in variants.items():
        stem = f"{style}-{suffix}"
        if "square" in wanted:
            write(out / "portraits" / f"{stem}.webp", im, quality=args.quality, lossless=lossless, method=6)
            if has_alpha(im):
                write(out / "portraits" / f"{stem}.png", im, optimize=True)
        if "circle" in wanted:
            write(out / "portraits" / f"{stem}-circle.webp", circle(im, args.avatar_size),
                  quality=args.quality, method=6)
        if "banner" in wanted:
            write(out / "banners" / f"{stem}-banner.webp", banner(im), quality=args.quality, method=6)
    return written


def pixel_gif(img: Image.Image, out: Path) -> Path:
    g = ImageOps.autocontrast(ImageOps.grayscale(img.resize((400, 400), Image.LANCZOS)), cutoff=1)
    frames = []
    for p in (6, 8, 12, 16, 24, 32, 48, 64, 96, 400):
        small = np.array(g.resize((p, p), Image.BOX))
        q = (np.floor(small / 256.0 * 6) / 5 * 255).clip(0, 255).astype(np.uint8)
        frame = to_img(ramp(q, [NAVY, DEEP, BLUE, ICE, WHITE])).resize((400, 400), Image.NEAREST)
        frames.append(frame.convert("P", palette=Image.ADAPTIVE, colors=32))
    path = out / "animations" / "pixel-resolve.gif"
    path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(path, save_all=True, append_images=frames[1:] + frames[-1:] * 6,
                   duration=160, loop=0, optimize=True)
    return path


def parse():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="original photo (never modified)")
    ap.add_argument("--style", default="all", choices=STYLES + ["all"])
    ap.add_argument("--out", default="assets", help="output root (default: assets)")
    ap.add_argument("--outputs", default="square,circle,banner", help="comma list: square,circle,banner")
    ap.add_argument("--size", type=int, default=1024, help="square render resolution")
    ap.add_argument("--avatar-size", type=int, default=512)
    ap.add_argument("--quality", type=int, default=86, help="WebP quality")
    ap.add_argument("--focus", type=float, default=0.35, help="vertical crop centre 0=top 1=bottom")
    ap.add_argument("--brightness", type=float, default=1.0)
    ap.add_argument("--contrast", type=float, default=1.1)
    ap.add_argument("--saturation", type=float, default=1.0)
    ap.add_argument("--blur", type=float, default=0.0, help="pre-blur radius (smoother results)")
    ap.add_argument("--edge-strength", type=float, default=0.5, help="0.05-1.0 (lineart/edges)")
    ap.add_argument("--dot-size", type=int, default=12, help="halftone grid spacing in px")
    ap.add_argument("--pixel", type=int, default=72, help="pixel-art grid resolution")
    ap.add_argument("--dither-scale", type=int, default=2, help="dither cell size multiplier")
    ap.add_argument("--levels", type=int, default=4, help="posterize tone levels")
    ap.add_argument("--grain", type=float, default=0.04, help="mono grain 0-0.2")
    ap.add_argument("--theme", default="electric-blue", help="palette from profile.json (electric-blue, ocean-teal, emerald, amber, graphite)")
    ap.add_argument("--dark", default=None, help="override duotone shadow colour (hex)")
    ap.add_argument("--primary", default=None, help="override duotone highlight colour (hex)")
    ap.add_argument("--gif", action="store_true", help="also write a small pixel-resolve GIF")
    return ap.parse_args()


def main():
    args = parse()
    if not Path(args.input).is_file():
        sys.exit(f"Input not found: {args.input}\n"
                 "Place your own original photo there, e.g. assets/source/profile-original.jpg")
    apply_theme(args.theme)
    img = prepare(args)
    out = Path(args.out)
    total = 0
    for style in (STYLES if args.style == "all" else [args.style]):
        files = save_all(style, STYLE_FUNCS[style](img, args), args, out)
        total += len(files)
        print(f"{style:9s} -> {len(files)} files")
    if args.gif:
        print("gif       ->", pixel_gif(img, out))
    print(f"done: {total} files under {out}/")


if __name__ == "__main__":
    main()
