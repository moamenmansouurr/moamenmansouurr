#!/usr/bin/env python3
"""Build your own GitHub stats SVGs from the GraphQL API (Python standard library only).

    GITHUB_TOKEN=... python scripts/build_stats.py --user moamenmansouurr --out dist
    python scripts/build_stats.py --fixture scripts/fixtures/sample.json --out /tmp/stats   # offline test

Writes stats-overview.svg, languages.svg, repos.svg and stats.json. Nothing is estimated:
every number comes from the API response. Sample data is stamped "SAMPLE DATA" on every card.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import urllib.request
from collections import defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geo  # noqa: E402
from portrait_to_svg import draw_svg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SANS = "'Segoe UI', system-ui, -apple-system, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
QUERY = """
query($login:String!){ user(login:$login){
  login name bio location websiteUrl avatarUrl company createdAt
  socialAccounts(first:10){nodes{provider displayName url}}
  followers(first:100){totalCount nodes{location}}
  following(first:100){totalCount nodes{location}}
  contributionsCollection{
    totalCommitContributions totalPullRequestContributions totalIssueContributions totalPullRequestReviewContributions
    contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount weekday } } } }
  repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, orderBy:{field:PUSHED_AT, direction:DESC}){
    totalCount
    nodes{ name description stargazerCount forkCount pushedAt isArchived primaryLanguage{name}
           stargazers(first:20){nodes{location}}
           languages(first:8, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } } } } }
"""


def fetch(login: str, token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload or not payload.get("data", {}).get("user"):
        raise SystemExit(f"GitHub API error: {payload.get('errors') or 'user not found'}")
    return payload["data"]["user"]


# ----------------------------------------------------------------------------- numbers
def compute(u: dict, today: dt.date) -> dict:
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = sorted((d for w in cal["weeks"] for d in w["contributionDays"]), key=lambda d: d["date"])
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current, seq = 0, counts[:]
    if seq and seq[-1] == 0:      # today may simply not have happened yet
        seq = seq[:-1]
    for c in reversed(seq):
        if not c:
            break
        current += 1
    weekday = [0] * 7             # 0 = Sunday, as the API reports it
    for d in days:
        weekday[d["weekday"]] += d["contributionCount"]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]]
    langs: dict[str, int] = defaultdict(int)
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] += e["size"]
    total_b = sum(langs.values()) or 1
    ranked = sorted(langs.items(), key=lambda kv: -kv[1])
    top = [(n, b / total_b * 100) for n, b in ranked[:6]]
    other = 100 - sum(p for _, p in top)
    if other > 0.5:
        top.append(("Other", other))
    repos = [r for r in u["repositories"]["nodes"] if not r["isArchived"] and r["name"].lower() != u["login"].lower()][:5]
    cc = u["contributionsCollection"]
    return {
        "login": u["login"], "year_total": cal["totalContributions"], "current_streak": current, "longest_streak": longest,
        "public_repos": u["repositories"]["totalCount"], "weekday": weekday, "weekly": weekly,
        "busiest": max(range(7), key=lambda i: weekday[i]), "languages": top,
        "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"], "reviews": cc["totalPullRequestReviewContributions"],
        "repos": [{"name": r["name"], "description": r["description"] or "", "stars": r["stargazerCount"],
                   "forks": r["forkCount"], "language": (r["primaryLanguage"] or {}).get("name", ""),
                   "pushed": r["pushedAt"]} for r in repos],
        "generated": today.isoformat(),
        "profile": {"name": u.get("name"), "bio": u.get("bio"), "location": u.get("location"), "website": u.get("websiteUrl"),
                    "company": u.get("company"), "created": (u.get("createdAt") or "")[:10],
                    "socials": [{"provider": a["provider"], "name": a["displayName"], "url": a["url"]}
                                for a in (u.get("socialAccounts") or {}).get("nodes", [])],
                    "followers": u["followers"]["totalCount"], "following": u["following"]["totalCount"]},
        "people": {
            "followers": [n["location"] for n in u["followers"]["nodes"] if n.get("location")],
            "following": [n["location"] for n in u["following"]["nodes"] if n.get("location")],
            "stargazers": [n["location"] for r in u["repositories"]["nodes"] for n in r.get("stargazers", {}).get("nodes", []) if n.get("location")],
            "sampled": len(u["followers"]["nodes"]) + len(u["following"]["nodes"]),
        },
    }


def ago(iso: str, today: dt.date) -> str:
    d = (today - dt.date.fromisoformat(iso[:10])).days
    return "today" if d <= 0 else f"{d}d ago" if d < 60 else f"{d // 30}mo ago" if d < 700 else f"{d // 365}y ago"


# ----------------------------------------------------------------------------- drawing
def svg(w, h, body, title, css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{escape(title)}"><title>{escape(title)}</title><defs><style>{css}{REDUCED}</style></defs>{body}</svg>\n')


def stamp(w, h, sample):
    return (f'<text x="{w-16}" y="{h-12}" text-anchor="end" font-family="{MONO}" font-size="13" fill="#F85149" '
            f'letter-spacing="2">SAMPLE DATA</text>') if sample else ""


CSS = (".fade{animation:fade .7s ease both}@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
       ".draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 2.4s ease forwards}@keyframes draw{to{stroke-dashoffset:0}}"
       ".grow{transform-box:fill-box;transform-origin:bottom;animation:grow .9s cubic-bezier(.2,.8,.2,1) both}"
       "@keyframes grow{from{transform:scaleY(0)}to{transform:none}}"
       ".gw{transform-box:fill-box;transform-origin:left;animation:gw 1s cubic-bezier(.2,.8,.2,1) both}@keyframes gw{from{transform:scaleX(0)}to{transform:none}}")


def panel(x, y, w, h, T, label):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
            f'<text x="{x+22}" y="{y+32}" font-family="{SANS}" font-size="13" font-weight="700" fill="{T["gray"]}" '
            f'letter-spacing="1.5">{escape(label.upper())}</text>')


def overview(s, T, sample):
    W, H = 1280, 376
    tiles = [(s["year_total"], "contributions, last 12 months"), (s["current_streak"], "day current streak"),
             (s["longest_streak"], "day longest streak"), (s["public_repos"], "public repositories")]
    parts = []
    for i, (n, label) in enumerate(tiles):
        x = i * 320
        parts.append(f'<g class="fade" style="animation-delay:{i*.12:.2f}s">'
                     f'<rect x="{x}" y="0" width="300" height="108" rx="14" fill="{T["surface"]}" stroke="{T["border"]}" stroke-width="2"/>'
                     f'<text x="{x+24}" y="62" font-family="{SANS}" font-size="46" font-weight="700" fill="{T["white"]}">{n:,}</text>'
                     f'<text x="{x+24}" y="90" font-family="{SANS}" font-size="14" fill="{T["gray"]}">{escape(label)}</text>'
                     f'<rect x="{x+24}" y="14" width="24" height="3" rx="1.5" fill="{T["accent"]}"/></g>')
    # weekly sparkline
    wk, px, py, pw, ph = s["weekly"], 22, 168, 740, 150
    mx = max(wk) or 1
    pts = [(px + i * pw / max(len(wk) - 1, 1), py + ph - c / mx * ph) for i, c in enumerate(wk)]
    line = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    area = line + f" L{pts[-1][0]:.1f} {py+ph} L{pts[0][0]:.1f} {py+ph} Z"
    parts.append(panel(0, 124, 800, 248, T, "Weekly contributions, last 52 weeks"))
    parts.append(f'<defs><linearGradient id="ar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{T["accent"]}" stop-opacity=".45"/>'
                 f'<stop offset="1" stop-color="{T["accent"]}" stop-opacity="0"/></linearGradient></defs>'
                 f'<path d="{area}" fill="url(#ar)" class="fade" style="animation-delay:.8s"/>'
                 f'<path d="{line}" pathLength="1" class="draw" fill="none" stroke="{T["ice"]}" stroke-width="2.5" stroke-linejoin="round"/>')
    parts.append(f'<text x="{px}" y="{py+ph+22}" font-family="{MONO}" font-size="12" fill="{T["gray"]}">peak week: {mx}</text>')
    # weekday bars
    names, wd = "SMTWTFS", s["weekday"]
    m2, bx, bw, bh = max(wd) or 1, 840, 36, 130
    parts.append(panel(820, 124, 460, 248, T, "By weekday"))
    for i, v in enumerate(wd):
        x, h = bx + i * 58, max(v / m2 * bh, 3)
        hot = i == s["busiest"]
        parts.append(f'<rect class="grow" style="animation-delay:{.3+i*.07:.2f}s" x="{x}" y="{190+bh-h:.1f}" width="{bw}" height="{h:.1f}" rx="6" '
                     f'fill="{T["bright"] if hot else T["deep"]}"/>'
                     f'<text x="{x+bw/2}" y="{190+bh+22}" text-anchor="middle" font-family="{SANS}" font-size="13" fill="{T["white"] if hot else T["gray"]}">{names[i]}</text>')
    mix = f'{s["commits"]:,} commits, {s["prs"]:,} PRs, {s["issues"]:,} issues, {s["reviews"]:,} reviews'
    parts.append(f'<text x="22" y="{H-12}" font-family="{MONO}" font-size="12" fill="{T["gray"]}">{mix}</text>')
    parts.append(stamp(W, H, sample))
    return svg(W, H, "".join(parts), "GitHub contribution overview", CSS)


def ramp(c1, c2, n):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return ["#%02x%02x%02x" % tuple(round(a[k] + (b[k] - a[k]) * (i / max(n - 1, 1))) for k in range(3)) for i in range(n)]


def languages(s, T, sample):
    W, H, items = 1280, 170, s["languages"]
    cols = ramp(T["accent"], T["ice"], max(len(items), 2))
    parts = [panel(0, 0, W, H, T, "Languages, by bytes in public repositories")]
    x, bw = 22, W - 44
    parts.append(f'<clipPath id="lc"><rect x="{x}" y="52" width="{bw}" height="18" rx="9"/></clipPath><g clip-path="url(#lc)">')
    cx = x
    for i, (n, p) in enumerate(items):
        w = bw * p / 100
        color = T["border"] if n == "Other" else cols[i]
        parts.append(f'<rect class="gw" style="animation-delay:{i*.12:.2f}s" x="{cx:.1f}" y="52" width="{max(w-2,1):.1f}" height="18" fill="{color}"/>')
        cx += w
    parts.append("</g>")
    for i, (n, p) in enumerate(items):
        lx, ly = 22 + (i % 4) * 300, 106 + (i // 4) * 26
        color = T["border"] if n == "Other" else cols[i]
        parts.append(f'<circle cx="{lx+6}" cy="{ly-4}" r="6" fill="{color}"/><text x="{lx+20}" y="{ly}" font-family="{SANS}" font-size="15" '
                     f'fill="{T["white"]}">{escape(n)}</text><text x="{lx+20+len(n)*8.6+8:.0f}" y="{ly}" font-family="{MONO}" font-size="13" fill="{T["gray"]}">{p:.1f}%</text>')
    parts.append(stamp(W, H, sample))
    return svg(W, H, "".join(parts), "Languages used", CSS)


def repos(s, T, sample, today):
    rows = s["repos"]
    W, H = 1280, 64 + max(len(rows), 1) * 64
    parts = [panel(0, 0, W, H, T, "Recently pushed repositories")]
    if not rows:
        parts.append(f'<text x="22" y="86" font-family="{SANS}" font-size="16" fill="{T["gray"]}">No public repositories yet.</text>')
    for i, r in enumerate(rows):
        y = 52 + i * 64
        desc = (r["description"][:92] + "...") if len(r["description"]) > 95 else r["description"]
        meta = [m for m in (r["language"], f'\u2605 {r["stars"]}' if r["stars"] else "", f'forks {r["forks"]}' if r["forks"] else "",
                            ago(r["pushed"], today)) if m]
        parts.append(f'<g class="fade" style="animation-delay:{i*.1:.2f}s"><path d="M22 {y} H{W-22}" stroke="{T["border"]}"/>'
                     f'<text x="22" y="{y+26}" font-family="{MONO}" font-size="17" font-weight="700" fill="{T["ice"]}">{escape(r["name"])}</text>'
                     f'<text x="22" y="{y+47}" font-family="{SANS}" font-size="14" fill="{T["gray"]}">{escape(desc) or "No description"}</text>'
                     f'<text x="{W-22}" y="{y+36}" text-anchor="end" font-family="{MONO}" font-size="13" fill="{T["gray"]}">{escape("  \u00b7  ".join(meta))}</text></g>')
    parts.append(stamp(W, H, sample))
    return svg(W, H, "".join(parts), "Recent repositories", CSS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "moamenmansouurr"))
    ap.add_argument("--out", default="dist")
    ap.add_argument("--theme", default=None)
    ap.add_argument("--avatar", action="store_true", help="download the GitHub avatar and redraw it as an animated line drawing")
    ap.add_argument("--avatar-file", help="use this local image instead of downloading (offline test)")
    ap.add_argument("--no-net-geocode", action="store_true", help="resolve locations only from the bundled gazetteer")
    ap.add_argument("--cache-url", help="URL of a previous geocache.json (saves OpenStreetMap lookups)")
    ap.add_argument("--fixture", help="JSON file shaped like the API 'user' object (offline test)")
    a = ap.parse_args()
    cfg = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
    T = cfg["themes"][a.theme or cfg["theme"]]
    sample = bool(a.fixture)
    if sample:
        u = json.loads(Path(a.fixture).read_text(encoding="utf-8"))
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("Set GITHUB_TOKEN (Actions provides it automatically).")
        u = fetch(a.user, token)
    today = dt.date.today()
    s = compute(u, today)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "stats-overview.svg").write_text(overview(s, T, sample), encoding="utf-8")
    (out / "languages.svg").write_text(languages(s, T, sample), encoding="utf-8")
    (out / "repos.svg").write_text(repos(s, T, sample, today), encoding="utf-8")
    # ---- world map from GitHub locations (profile + followers + following + stargazers)
    cache = {}
    cache_file = out / "geocache.json"
    if a.cache_url:
        try:
            with urllib.request.urlopen(a.cache_url, timeout=15) as r:
                cache = json.load(r)
        except Exception:
            pass
    allow_net = not sample and not a.no_net_geocode
    prof = s["profile"]
    home = None
    if prof["location"]:
        h, _ = geo.resolve_all([prof["location"]], cache, allow_net)
        home = h[0] if h else None
    people = s["people"]["followers"] + s["people"]["following"] + s["people"]["stargazers"]
    placed, unplaced = geo.resolve_all(people, cache, allow_net)
    (out / "world-map.svg").write_text(geo.world_map(home, placed, unplaced, T, sample), encoding="utf-8")
    cache_file.write_text(json.dumps(cache), encoding="utf-8")
    s["map"] = {"home": home, "placed": len(placed), "unplaced": unplaced}
    s["people"] = {"sampled": s["people"]["sampled"]}   # raw location strings are not published
    # ---- avatar -> line drawing
    avatar_src = a.avatar_file
    if not avatar_src and a.avatar and u.get("avatarUrl"):
        import tempfile
        avatar_src = str(Path(tempfile.mkdtemp()) / "avatar.jpg")
        urllib.request.urlretrieve(u["avatarUrl"] + ("&" if "?" in u["avatarUrl"] else "?") + "s=600", avatar_src)
    if avatar_src:
        svg_text, n_strokes = draw_svg(avatar_src, T, circle=True, label="Line drawing of my GitHub avatar")
        if sample:
            svg_text = svg_text.replace("</svg>", '<text x="300" y="590" text-anchor="middle" font-family="monospace" font-size="16" fill="#F85149" letter-spacing="2">SAMPLE IMAGE</text></svg>')
        (out / "avatar-drawing.svg").write_text(svg_text, encoding="utf-8")
        print(f"avatar drawing: {n_strokes} strokes")
    (out / "stats.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(f"{s['login']}: {s['year_total']} contributions, streak {s['current_streak']}/{s['longest_streak']}, "
          f"{len(s['languages'])} languages, {len(s['repos'])} repos -> {out}/")


if __name__ == "__main__":
    main()
