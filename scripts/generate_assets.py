#!/usr/bin/env python3
"""Generate the original SVG design system from profile.json.

    python scripts/generate_assets.py                       # default theme
    python scripts/generate_assets.py --theme ocean-teal    # other palette
    python scripts/generate_assets.py --icons brand         # official brand colours on logos
    python scripts/generate_assets.py --portrait assets/portraits/duotone-navy-blue-circle.webp

Everything is self-contained SVG: no external requests, system fonts, logos embedded as paths.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
ICONS = json.loads((ROOT / "assets" / "icons" / "icons.json").read_text(encoding="utf-8"))
SANS = "'Segoe UI', system-ui, -apple-system, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"

T: dict = {}          # active theme (filled by apply_theme)
OUT = ROOT / "assets" / "svg"
ICON_MODE = "mono"


def apply_theme(name: str) -> None:
    T.clear()
    T.update(CFG["themes"][name])


def svg(w, h, body, title, css="", defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{escape(title)}">\n<title>{escape(title)}</title>\n'
            f'<defs>{defs}<style>{css}{REDUCED}</style></defs>\n{body}\n</svg>\n')


def write(name, content):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(content, encoding="utf-8")
    print(f"  {name:28s} {len(content)/1024:6.1f} KB")


def grid_def():
    return (f'<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">'
            f'<path d="M40 0H0V40" fill="none" stroke="{T["ice"]}" stroke-opacity=".07"/></pattern>')


def bg_def():
    return (f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{T["navy"]}"/>'
            f'<stop offset=".6" stop-color="{T["mid"]}"/><stop offset="1" stop-color="{T["deep"]}"/></linearGradient>')


ANIM = (".flow{stroke-dasharray:3 13;animation:flow 3s linear infinite}@keyframes flow{to{stroke-dashoffset:-64}}"
        ".pulse{animation:pulse 3s ease-in-out infinite}@keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}"
        ".sweep{animation:sweep 9s ease-in-out infinite}@keyframes sweep{0%{transform:translateX(-500px)}60%,100%{transform:translateX(1500px)}}"
        ".orbit{transform-box:fill-box;transform-origin:center;animation:spin 24s linear infinite}"
        "@keyframes spin{to{transform:rotate(360deg)}}"
        ".bob{animation:bob 5s ease-in-out infinite}@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}"
        ".fade{animation:fade .7s ease both}@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}")

CIRCUITS = [
    "M560 70 H700 L740 110 H880 L910 80 H1100", "M520 160 H640 L680 200 H820 L850 170 H1000",
    "M600 250 H760 L790 220 H960 L990 250 H1140", "M800 20 V60 L830 90 H1000 V140 H1130",
    "M760 300 V270 L790 240 H900"]
NODES = [(700, 110), (880, 110), (910, 80), (820, 200), (990, 250), (1000, 140), (790, 220), (1100, 80)]


def portrait_uri(path: Path, px=360) -> str:
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    im = im.resize((px, px), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=82, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def badge(cx, cy, r, portrait: Path | None):
    """Right-hand header badge: your portrait if provided, else the initials monogram."""
    ring = (f'<circle cx="{cx}" cy="{cy}" r="{r+18}" fill="none" stroke="{T["ice"]}" stroke-opacity=".45" '
            f'stroke-dasharray="3 12" stroke-width="2.5" class="orbit"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r+6}" fill="{T["navy"]}" stroke="{T["accent"]}" stroke-width="4"/>')
    if portrait:
        return (ring + f'<clipPath id="pc"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
                f'<image href="{portrait_uri(portrait)}" x="{cx-r}" y="{cy-r}" width="{2*r}" height="{2*r}" '
                f'clip-path="url(#pc)" preserveAspectRatio="xMidYMid slice"/>')
    return (ring + f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{T["surface"]}"/>'
            f'<text x="{cx}" y="{cy+r*0.36:.0f}" text-anchor="middle" font-family="{SANS}" font-size="{r*0.95:.0f}" '
            f'font-weight="700" fill="{T["white"]}" letter-spacing="-3">{escape(CFG["initials"])}</text>')


def header(portrait):
    paths = "".join(
        f'<path d="{d}" fill="none" stroke="{T["ice"]}" stroke-opacity=".22" stroke-width="2" stroke-linejoin="round"/>'
        f'<path class="flow" style="animation-delay:-{i*0.7:.1f}s" d="{d}" fill="none" stroke="{T["ice"]}" '
        f'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>' for i, d in enumerate(CIRCUITS))
    nodes = "".join(f'<circle class="pulse" style="animation-delay:-{i*0.4:.1f}s" cx="{x}" cy="{y}" r="5" fill="{T["bright"]}"/>'
                    for i, (x, y) in enumerate(NODES))
    sweep = (f'<g clip-path="url(#hclip)"><rect class="sweep" x="0" y="-40" width="140" height="400" '
             f'fill="url(#glint)" transform="rotate(18 70 160)"/></g>')
    defs = (grid_def() + bg_def() + '<clipPath id="hclip"><rect width="1280" height="320"/></clipPath>'
            f'<linearGradient id="glint" x1="0" x2="1"><stop offset="0" stop-color="{T["ice"]}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{T["ice"]}" stop-opacity=".12"/><stop offset="1" stop-color="{T["ice"]}" stop-opacity="0"/></linearGradient>')
    body = (f'<rect width="1280" height="320" fill="url(#bg)"/><rect width="1280" height="320" fill="url(#grid)"/>'
            f'<g transform="translate(150 0)">{paths}{nodes}</g>{sweep}{badge(1090, 160, 104, portrait)}'
            f'<g class="fade"><text x="80" y="140" font-family="{SANS}" font-size="62" font-weight="700" fill="{T["white"]}">{escape(CFG["name"])}</text></g>'
            f'<rect class="fade" style="animation-delay:.2s" x="82" y="162" width="72" height="4" rx="2" fill="{T["accent"]}"/>'
            f'<g class="fade" style="animation-delay:.35s"><text x="80" y="212" font-family="{SANS}" font-size="25" fill="{T["ice"]}">{escape(CFG["title"])}</text></g>'
            f'<g class="fade" style="animation-delay:.5s"><text x="80" y="258" font-family="{MONO}" font-size="18" fill="{T["gray"]}">{escape(CFG["site"])}</text></g>')
    return svg(1280, 320, body, f'{CFG["name"]} - {CFG["title"]}', ANIM, defs)


def footer():
    body = (f'<rect width="1280" height="110" fill="url(#bg)"/><rect width="1280" height="110" fill="url(#grid)"/>'
            f'<path d="M0 30 H420 L450 60 H830 L860 30 H1280" fill="none" stroke="{T["ice"]}" stroke-opacity=".22" stroke-width="2"/>'
            f'<path class="flow" d="M0 30 H420 L450 60 H830 L860 30 H1280" fill="none" stroke="{T["ice"]}" stroke-width="2.5"/>'
            f'<text x="640" y="92" text-anchor="middle" font-family="{MONO}" font-size="16" fill="{T["gray"]}">{escape(CFG["site"])}</text>')
    return svg(1280, 110, body, "Footer", ANIM, grid_def() + bg_def())


def monogram(portrait):
    body = badge(200, 200, 140, portrait).replace('r="158"', 'r="170"')
    return svg(400, 400, body, f'{CFG["name"]} monogram', ANIM)


def divider():
    body = (f'<path d="M0 12 H560 L580 4 H700 L720 12 H1280" fill="none" stroke="{T["ice"]}" stroke-opacity=".35" stroke-width="2"/>'
            f'<circle class="pulse" cx="640" cy="4" r="4" fill="{T["bright"]}"/>')
    return svg(1280, 24, body, "Section divider", ANIM)


def typing():
    phrases, n_p = CFG["phrases"], len(CFG["phrases"])
    cw, fs, slot, cycle = 12.0, 20, 100.0 / n_p, len(CFG["phrases"]) * 3.4
    css, texts, caret_kf = [], [], []
    for i, ph in enumerate(phrases):
        n, s = len(ph), i * slot
        pts = ["0%{width:0}"] if i == 0 else ["0%{width:0}", f"{s:.3f}%{{width:0}}"]
        pts[-1] = pts[-1][:-1] + f";animation-timing-function:steps({n},end)}}"
        pts += [f"{s+slot*.40:.3f}%{{width:{n*cw}px}}", f"{s+slot*.86:.3f}%{{width:{n*cw}px;animation-timing-function:steps(1,end)}}",
                f"{s+slot*.90:.3f}%{{width:0}}", "100%{width:0}"]
        css.append(f"@keyframes t{i}{{{''.join(pts)}}}.c{i}{{animation:t{i} {cycle}s linear infinite}}")
        caret_kf += [f"{s:.3f}%{{transform:translateX(0);animation-timing-function:steps({n},end)}}",
                     f"{s+slot*.40:.3f}%{{transform:translateX({n*cw}px)}}",
                     f"{s+slot*.86:.3f}%{{transform:translateX({n*cw}px);animation-timing-function:steps(1,end)}}",
                     f"{s+slot*.90:.3f}%{{transform:translateX(0)}}"]
        texts.append(f'<clipPath id="k{i}"><rect class="c{i}" x="0" y="0" width="0" height="40"/></clipPath>'
                     f'<text clip-path="url(#k{i})" x="0" y="28" font-family="{MONO}" font-size="{fs}" fill="{T["ice"]}" '
                     f'textLength="{n*cw}" lengthAdjust="spacing" xml:space="preserve">{escape(ph)}</text>')
    css.append(f"@keyframes caret{{{''.join(caret_kf)}100%{{transform:translateX(0)}}}}"
               f".caret{{animation:caret {cycle}s linear infinite}}"
               "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1s steps(1) infinite}")
    body = (f'<text x="0" y="28" font-family="{MONO}" font-size="{fs}" fill="{T["accent"]}">&gt;</text>'
            f'<g transform="translate(26 0)">{"".join(texts)}<g class="caret"><rect class="blink" x="2" y="9" width="3" height="24" fill="{T["bright"]}"/></g></g>')
    return svg(520, 40, body, "Roles: " + ", ".join(phrases), "".join(css))


def button(b):
    label, primary = b["label"], b.get("primary", False)
    fs = 18 if primary else 15
    w, h = int(len(label) * fs * 0.58 + (56 if primary else 36)), (48 if primary else 36)
    fill, stroke, txt = (T["accent"], T["bright"], T["white"]) if primary else (T["surface"], T["border"], T["ice"])
    glint = (f'<clipPath id="bc"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="{h//2}"/></clipPath>'
             f'<g clip-path="url(#bc)"><rect class="sweep" x="0" y="-10" width="30" height="{h+20}" fill="#fff" fill-opacity=".25" '
             f'transform="rotate(18 15 {h/2})"/></g>') if primary else ""
    css = ANIM.replace("9s", "5s").replace("translateX(1500px)", f"translateX({w+200}px)") if primary else ""
    body = (f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="{h//2}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>{glint}'
            f'<text x="{w/2}" y="{h/2+fs*0.35:.1f}" text-anchor="middle" font-family="{SANS}" font-size="{fs}" '
            f'font-weight="{700 if primary else 600}" fill="{txt}">{escape(label)}</text>')
    return svg(w, h, body, label, css)


# ---------------------------------------------------------------- tech chips with logos
def slug_for(name):
    return CFG["icon_slugs"].get(name)


def brand_color(hexv):
    r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
    return "#FFFFFF" if (0.2126 * r + 0.7152 * g + 0.0722 * b) < 70 else f"#{hexv}"


def chip(name, x, y, fs, h, idx, animate):
    isz = h - 12
    w = int(len(name) * fs * 0.56 + isz + 34)
    slug = slug_for(name)
    cy = y + h / 2
    if slug and slug in ICONS:
        col = T["ice"] if ICON_MODE == "mono" else brand_color(ICONS[slug]["hex"])
        icon = f'<path transform="translate({x+12} {cy-isz/2:.1f}) scale({isz/24:.4f})" d="{ICONS[slug]["path"]}" fill="{col}"/>'
    else:   # no logo available: letter badge in theme colour
        letter = CFG.get("icon_letters", {}).get(name, name[0])
        icon = (f'<circle cx="{x+12+isz/2}" cy="{cy}" r="{isz/2}" fill="{T["accent"]}" fill-opacity=".25"/>'
                f'<text x="{x+12+isz/2}" y="{cy+fs*0.3:.1f}" text-anchor="middle" font-family="{SANS}" font-size="{fs-2 if len(letter) == 1 else fs-6}" '
                f'font-weight="700" fill="{T["ice"]}">{escape(letter)}</text>')
    inner = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h//2}" fill="{T["navy"]}" stroke="{T["border"]}"/>{icon}'
             f'<text x="{x+22+isz}" y="{cy+fs*0.35:.1f}" font-family="{SANS}" font-size="{fs}" fill="{T["white"]}">{escape(name)}</text>')
    if animate:
        d = idx * 0.12
        inner = (f'<g class="fade" style="animation-delay:{d:.2f}s"><g class="bob" style="animation-delay:{-idx*0.5:.1f}s">{inner}</g></g>')
    return inner, w


def chip_flow(items, x0, y0, max_x, fs=15, h=32, gap=8, animate=False, start=0):
    x, y, out = x0, y0, []
    for k, it in enumerate(items):
        w_est = int(len(it) * fs * 0.56 + (h - 12) + 34)
        if x + w_est > max_x:
            x, y = x0, y + h + gap
        svg_chip, w = chip(it, x, y, fs, h, start + k, animate)
        out.append(svg_chip)
        x += w + gap
    return "".join(out), y + h


def project_card(p):
    w, h = 600, 270
    desc = textwrap.wrap(p["description"], 50)[:4]
    dtext = "".join(f'<tspan x="28" dy="{0 if i == 0 else 26}">{escape(t)}</tspan>' for i, t in enumerate(desc))
    status = p["status"]
    sw = int(len(status) * 8.6 + 28)
    live = status.lower().startswith("live")
    dot = f'<circle class="pulse" cx="{w-28-sw+14}" cy="40" r="4" fill="#3FB950"/>' if live else ""
    chips, _ = chip_flow(p["tech"], 28, h - 58, w - 28, fs=14, h=30, animate=True)
    defs = (f'<clipPath id="bar"><rect x="1" y="1" width="{w-2}" height="6" rx="3"/></clipPath>'
            f'<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="{T["accent"]}"/><stop offset="1" stop-color="{T["bright"]}"/></linearGradient>')
    css = ANIM.replace("translateX(1500px)", "translateX(700px)").replace("-500px", "-120px").replace("9s", "4.5s")
    body = (f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
            f'<rect x="1" y="1" width="{w-2}" height="6" rx="3" fill="url(#g)"/>'
            f'<g clip-path="url(#bar)"><rect class="sweep" x="0" y="0" width="90" height="8" fill="#fff" fill-opacity=".55"/></g>'
            f'<text x="28" y="52" font-family="{SANS}" font-size="30" font-weight="700" fill="{T["white"]}">{escape(p["name"])}</text>'
            f'<rect x="{w-28-sw}" y="24" width="{sw}" height="32" rx="16" fill="{T["navy"]}" stroke="{T["border"]}"/>{dot}'
            f'<text x="{w-28-sw/2 + (6 if live else 0)}" y="45" text-anchor="middle" font-family="{SANS}" font-size="15" fill="{T["ice"]}">{escape(status)}</text>'
            f'<text x="28" y="94" font-family="{SANS}" font-size="19" fill="#C9D1D9">{dtext}</text>{chips}'
            f'<text x="{w-28}" y="{h-18}" text-anchor="end" font-family="{MONO}" font-size="14" fill="{T["gray"]}">{escape(p["domain"])} \u2197</text>')
    return svg(w, h, body, f'{p["name"]} - {status}', css, defs)


def stack_map():
    """Projects on the left, technologies on the right, a line for every use (data: profile.json)."""
    projs = CFG["projects"]
    uses: dict[str, int] = {}
    for p in projs:
        for t in p["tech"]:
            uses[t] = uses.get(t, 0) + 1
    techs = sorted(uses, key=lambda t: (-uses[t], t))
    th, ph_ = 40, 92
    H = max(len(techs) * th, len(projs) * ph_) + 40
    ty = {t: 24 + i * th + th / 2 for i, t in enumerate(techs)}
    off = (H - len(projs) * ph_) / 2
    py = {p["id"]: off + i * ph_ + ph_ / 2 for i, p in enumerate(projs)}
    lines, k = [], 0
    for p in projs:
        for t in p["tech"]:
            y1, y2 = py[p["id"]], ty[t]
            d = f"M330 {y1:.1f} C 560 {y1:.1f}, 700 {y2:.1f}, 930 {y2:.1f}"
            lines.append(f'<path d="{d}" fill="none" stroke="{T["ice"]}" stroke-opacity=".18" stroke-width="2"/>'
                         f'<path class="flow" style="animation-delay:-{k*0.37:.2f}s" d="{d}" fill="none" stroke="{T["ice"]}" stroke-width="2" stroke-linecap="round"/>')
            k += 1
    left = "".join(
        f'<rect x="40" y="{py[p["id"]]-30:.1f}" width="290" height="60" rx="12" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
        f'<text x="62" y="{py[p["id"]]-3:.1f}" font-family="{SANS}" font-size="19" font-weight="700" fill="{T["white"]}">{escape(p["name"])}</text>'
        f'<text x="62" y="{py[p["id"]]+20:.1f}" font-family="{MONO}" font-size="13" fill="{T["gray"]}">{escape(p["status"].lower())} \u00b7 {len(p["tech"])} {"tool" if len(p["tech"]) == 1 else "tools"}</text>'
        f'<circle cx="330" cy="{py[p["id"]]:.1f}" r="5" fill="{T["bright"]}"/>' for p in projs)
    right = ""
    for i, t in enumerate(techs):
        chip_svg, w = chip(t, 946, ty[t] - 15, 14, 30, i, False)
        count = f'<text x="{946 + w + 12}" y="{ty[t]+5:.1f}" font-family="{MONO}" font-size="12" fill="{T["gray"]}">x{uses[t]}</text>' if uses[t] > 1 else ""
        right += f'<circle cx="930" cy="{ty[t]:.1f}" r="5" fill="{T["bright"]}"/>{chip_svg}{count}'
    return svg(1280, H, f"{''.join(lines)}{left}{right}", "Which tools each project uses", ANIM)


def link_tile(l):
    w, h = 400, 76
    slug = l.get("slug")
    if slug and slug in ICONS:
        icon = f'<path transform="translate(26 {h/2-13:.0f}) scale({26/24:.4f})" d="{ICONS[slug]["path"]}" fill="{T["ice"]}"/>'
    else:
        icon = (f'<circle cx="39" cy="{h/2}" r="15" fill="{T["accent"]}" fill-opacity=".22"/>'
                f'<text x="39" y="{h/2+6:.0f}" text-anchor="middle" font-family="{SANS}" font-size="16" font-weight="700" fill="{T["ice"]}">{escape(l.get("letter", l["label"][0]))}</text>')
    body = (f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
            f'{icon}<text x="72" y="{h/2-4:.0f}" font-family="{SANS}" font-size="18" font-weight="700" fill="{T["white"]}">{escape(l["label"])}</text>'
            f'<text x="72" y="{h/2+18:.0f}" font-family="{MONO}" font-size="13" fill="{T["gray"]}">{escape(l["handle"])}</text>'
            f'<text x="{w-26}" y="{h/2+6:.0f}" text-anchor="end" font-family="{SANS}" font-size="20" fill="{T["ice"]}">\u2197</text>')
    return svg(w, h, body, f'{l["label"]}: {l["handle"]}')


def availability():
    txt = CFG["availability"]
    w = int(len(txt) * 8.8 + 54)
    body = (f'<rect x="1" y="1" width="{w-2}" height="34" rx="17" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
            f'<circle class="pulse" cx="22" cy="18" r="5" fill="#3FB950"/>'
            f'<text x="38" y="23" font-family="{SANS}" font-size="15" fill="{T["white"]}">{escape(txt)}</text>')
    return svg(w, 36, body, txt, ANIM)


def tech_panel():
    groups, cw, gap = CFG["tech_groups"], 300, 30
    rows, y, parts, idx = [groups[:4], groups[4:]], 0, [], 0
    for row in rows:
        total = len(row) * cw + (len(row) - 1) * gap
        x0, laid, tallest = (1280 - total) // 2, [], 0
        for gi, (title, items) in enumerate(row):
            x = x0 + gi * (cw + gap)
            chips, bottom = chip_flow(items, x + 18, y + 62, x + cw - 14, animate=True, start=idx)
            idx += len(items)
            laid.append((x, title, chips))
            tallest = max(tallest, bottom - y + 22)
        for x, title, chips in laid:
            parts.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{tallest}" rx="14" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
                         f'<text x="{x+22}" y="{y+38}" font-family="{SANS}" font-size="14" font-weight="700" fill="{T["gray"]}" letter-spacing="1.5">{escape(title.upper())}</text>'
                         f'<rect x="{x+22}" y="{y+46}" width="28" height="3" rx="1.5" fill="{T["accent"]}"/>{chips}')
        y += tallest + 24
    return svg(1280, y - 22, f'<g transform="translate(0 1)">{"".join(parts)}</g>', "Technology stack grouped by area", ANIM)


def main():
    global OUT, ICON_MODE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--theme", default=CFG["theme"], choices=list(CFG["themes"]))
    ap.add_argument("--icons", default=CFG["icon_mode"], choices=["mono", "brand"])
    ap.add_argument("--portrait", help="circle/square portrait image to place in the header badge")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    OUT, ICON_MODE = Path(a.out), a.icons
    apply_theme(a.theme)
    portrait = Path(a.portrait) if a.portrait else None
    if portrait and not portrait.is_file():
        raise SystemExit(f"Portrait not found: {portrait}")
    print(f"theme={a.theme} icons={a.icons} portrait={'yes' if portrait else 'monogram'} -> {OUT}")
    write("header.svg", header(portrait))
    write("footer.svg", footer())
    write("monogram.svg", monogram(portrait))
    write("divider.svg", divider())
    write("typing.svg", typing())
    write("tech-stack.svg", tech_panel())
    write("stack-map.svg", stack_map())
    write("availability.svg", availability())
    for l in CFG["links"]:
        write(f'link-{l["id"]}.svg', link_tile(l))
    for b in CFG["buttons"]:
        write(f'btn-{b["id"]}.svg', button(b))
    for p in CFG["projects"]:
        write(f'project-{p["id"]}.svg', project_card(p))


if __name__ == "__main__":
    main()
