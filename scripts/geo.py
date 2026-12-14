#!/usr/bin/env python3
"""Location resolving + dot-matrix world map (standard library only).

Resolution order for a free-text GitHub location ("Alexandria, Egypt"):
  1. cache            (data kept between runs in the stats folder)
  2. small city table (below)
  3. country / capital names from the bundled gazetteer (assets/icons/countries.json)
  4. OpenStreetMap Nominatim, only when allowed (network, 1 request/second, cached)
Anything that can't be resolved is counted as "unplaced" and never guessed.
"""
from __future__ import annotations

import json
import math
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
COUNTRIES = json.loads((ROOT / "assets/icons/countries.json").read_text(encoding="utf-8"))
LAND = json.loads((ROOT / "assets/icons/land-dots.json").read_text(encoding="utf-8"))
SANS = "'Segoe UI', system-ui, -apple-system, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# (lat, lon, country) for common developer hubs; everything else falls through to country/Nominatim.
CITIES = {
    "alexandria": (31.20, 29.92, "Egypt"), "cairo": (30.04, 31.24, "Egypt"), "giza": (30.01, 31.21, "Egypt"),
    "dubai": (25.20, 55.27, "United Arab Emirates"), "abu dhabi": (24.47, 54.37, "United Arab Emirates"),
    "riyadh": (24.71, 46.68, "Saudi Arabia"), "jeddah": (21.54, 39.17, "Saudi Arabia"),
    "london": (51.51, -0.13, "United Kingdom"), "berlin": (52.52, 13.40, "Germany"), "paris": (48.86, 2.35, "France"),
    "amsterdam": (52.37, 4.90, "Netherlands"), "madrid": (40.42, -3.70, "Spain"), "istanbul": (41.01, 28.98, "Turkey"),
    "new york": (40.71, -74.01, "United States"), "san francisco": (37.77, -122.42, "United States"),
    "seattle": (47.61, -122.33, "United States"), "toronto": (43.65, -79.38, "Canada"),
    "bangalore": (12.97, 77.59, "India"), "bengaluru": (12.97, 77.59, "India"), "mumbai": (19.08, 72.88, "India"),
    "delhi": (28.61, 77.21, "India"), "karachi": (24.86, 67.01, "Pakistan"), "lahore": (31.55, 74.34, "Pakistan"),
    "dhaka": (23.81, 90.41, "Bangladesh"), "jakarta": (-6.21, 106.85, "Indonesia"), "singapore": (1.35, 103.82, "Singapore"),
    "tokyo": (35.68, 139.69, "Japan"), "seoul": (37.57, 126.98, "South Korea"), "beijing": (39.90, 116.41, "China"),
    "shanghai": (31.23, 121.47, "China"), "sydney": (-33.87, 151.21, "Australia"), "lagos": (6.52, 3.38, "Nigeria"),
    "nairobi": (-1.29, 36.82, "Kenya"), "casablanca": (33.57, -7.59, "Morocco"), "tunis": (36.81, 10.18, "Tunisia"),
    "amman": (31.95, 35.93, "Jordan"), "beirut": (33.89, 35.50, "Lebanon"), "doha": (25.29, 51.53, "Qatar"),
    "sao paulo": (-23.55, -46.63, "Brazil"), "mexico city": (19.43, -99.13, "Mexico"), "moscow": (55.76, 37.62, "Russia"),
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s,]", " ", s.lower(), flags=re.U)).strip()


def _country_index():
    idx = {}
    for c in COUNTRIES:
        for n in {c["name"], c["official"], *c["alt"]}:
            if len(n) > 3:
                idx[_norm(n)] = c
        idx[c["cca3"].lower()] = c
    idx.update({"usa": next(c for c in COUNTRIES if c["cca2"] == "US"), "uk": next(c for c in COUNTRIES if c["cca2"] == "GB"),
                "uae": next(c for c in COUNTRIES if c["cca2"] == "AE")})
    return idx


_IDX = _country_index()
_CAPS = {_norm(c["capital"]): c for c in COUNTRIES if c["capital"]}


def local_lookup(text: str):
    n = _norm(text)
    parts = [p.strip() for p in n.split(",") if p.strip()]
    for p in parts:
        if p in CITIES:
            lat, lon, country = CITIES[p]
            return {"lat": lat, "lon": lon, "country": country, "label": p.title()}
    for p in reversed(parts):
        c = _IDX.get(p)
        if c:
            lat, lon = c["latlng"]
            return {"lat": lat, "lon": lon, "country": c["name"], "label": c["name"]}
    for p in parts:
        c = _CAPS.get(p)
        if c and c["capLatlng"]:
            return {"lat": c["capLatlng"][0], "lon": c["capLatlng"][1], "country": c["name"], "label": c["capital"]}
    return None


def nominatim(text: str):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": text, "format": "json", "limit": 1, "addressdetails": 1})
    req = urllib.request.Request(url, headers={"User-Agent": "github-profile-stats/1.0 (profile readme generator)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            hit = json.load(r)
    except Exception:
        return None
    time.sleep(1.1)  # Nominatim usage policy: max 1 request per second
    if not hit:
        return None
    h = hit[0]
    return {"lat": float(h["lat"]), "lon": float(h["lon"]), "country": h.get("address", {}).get("country", ""),
            "label": text.split(",")[0].strip()}


def resolve_all(locations: list[str], cache: dict, allow_net: bool, max_net: int = 60):
    """-> (placed, unplaced_count). placed: list[{lat,lon,country,label}] (one entry per input location)."""
    placed, unplaced, used_net = [], 0, 0
    for loc in locations:
        key = _norm(loc)
        if not key:
            continue
        hit = cache.get(key)
        if hit is None and key not in cache:
            hit = local_lookup(loc)
            if hit is None and allow_net and used_net < max_net:
                used_net += 1
                hit = nominatim(loc)
            cache[key] = hit
        if hit:
            placed.append(hit)
        else:
            unplaced += 1
    return placed, unplaced


# ----------------------------------------------------------------------------- drawing
W, H = 1280, 650
X0, Y0, MW = 40, 78, 1200          # map area
MH = MW * 140 / 360                # lat 83 .. -57 => 140 degrees


def proj(lon, lat):
    return X0 + (lon + 180) / 360 * MW, Y0 + (83 - lat) / 140 * MH


def world_map(home, others, unplaced, T, sample=False, title="Where people on GitHub around me are"):
    """home: dict|None, others: list of placed dicts (each = one person)."""
    step = LAND["step"]
    r = max(step / 360 * MW * 0.36, 1.3)
    d = "".join(f"M{x:.1f} {y:.1f}h0" for x, y in (proj(lo, la) for lo, la in LAND["dots"]))
    groups: dict[tuple, dict] = {}
    for p in others:
        k = (round(p["lat"], 1), round(p["lon"], 1))
        g = groups.setdefault(k, {**p, "n": 0})
        g["n"] += 1
    gl = sorted(groups.values(), key=lambda g: -g["n"])
    mx = max([g["n"] for g in gl] or [1])
    hx, hy = proj(home["lon"], home["lat"]) if home else (None, None)
    arcs, dots = [], []
    for i, g in enumerate(gl):
        x, y = proj(g["lon"], g["lat"])
        rad = 4 + 12 * math.sqrt(g["n"] / mx)
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad*1.9:.1f}" fill="{T["accent"]}" fill-opacity=".16"/>'
                    f'<circle class="pulse" style="animation-delay:-{i*.35:.2f}s" cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}" fill="{T["bright"]}" fill-opacity=".85"/>')
        if home and i < 24 and abs(x - hx) + abs(y - hy) > 8:
            cx, cy = (x + hx) / 2, min(y, hy) - 0.22 * math.hypot(x - hx, y - hy) - 10
            arcs.append(f'<path d="M{hx:.1f} {hy:.1f} Q{cx:.1f} {cy:.1f} {x:.1f} {y:.1f}" fill="none" stroke="{T["ice"]}" stroke-opacity=".2" stroke-width="1.5"/>'
                        f'<path class="flow" style="animation-delay:-{i*.5:.2f}s" d="M{hx:.1f} {hy:.1f} Q{cx:.1f} {cy:.1f} {x:.1f} {y:.1f}" fill="none" stroke="{T["ice"]}" stroke-width="1.6" stroke-linecap="round"/>')
    home_svg = ""
    if home:
        home_svg = (f'<circle class="ring" cx="{hx:.1f}" cy="{hy:.1f}" r="10" fill="none" stroke="{T["white"]}" stroke-width="2"/>'
                    f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="6" fill="{T["white"]}"/>'
                    f'<text x="{hx+14:.1f}" y="{hy+5:.1f}" font-family="{SANS}" font-size="14" font-weight="700" fill="{T["white"]}">{escape(home["label"])}</text>')
    countries = Counter(p["country"] for p in others if p["country"])
    top = countries.most_common(6)
    ly = Y0 + MH + 34
    legend = "".join(
        f'<text x="{40 + (i % 3) * 400}" y="{ly + (i // 3) * 24}" font-family="{SANS}" font-size="15" fill="{T["white"]}">{escape(n)}'
        f'<tspan font-family="{MONO}" font-size="13" fill="{T["gray"]}">  {c}</tspan></text>' for i, (n, c) in enumerate(top))
    placed_n = len(others)
    foot = f'{placed_n} placed on the map, {unplaced} without a usable location, {len(countries)} countries'
    css = (".flow{stroke-dasharray:3 11;animation:flow 3s linear infinite}@keyframes flow{to{stroke-dashoffset:-56}}"
           ".pulse{animation:pulse 3.2s ease-in-out infinite}@keyframes pulse{0%,100%{opacity:.55}50%{opacity:1}}"
           ".ring{transform-box:fill-box;transform-origin:center;animation:ring 2.4s ease-out infinite}"
           "@keyframes ring{from{transform:scale(1);opacity:.9}to{transform:scale(3.2);opacity:0}}"
           "@media (prefers-reduced-motion: reduce){*{animation:none!important}}")
    body = (f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
            f'<text x="40" y="44" font-family="{SANS}" font-size="13" font-weight="700" fill="{T["gray"]}" letter-spacing="1.5">{escape(title.upper())}</text>'
            f'<path d="{d}" stroke="{T["border"]}" stroke-width="{r*2:.2f}" stroke-linecap="round" fill="none"/>'
            f'{"".join(arcs)}{"".join(dots)}{home_svg}{legend}'
            f'<text x="{W-40}" y="{H-24}" text-anchor="end" font-family="{MONO}" font-size="12" fill="{T["gray"]}">{escape(foot)}</text>'
            + (f'<text x="{W-40}" y="44" text-anchor="end" font-family="{MONO}" font-size="13" fill="#F85149" letter-spacing="2">SAMPLE DATA</text>' if sample else ""))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
            f'aria-label="World map of locations of people connected to my GitHub account"><title>{escape(title)}</title>'
            f'<defs><style>{css}</style></defs>{body}</svg>\n')
