# Customization

Everything visual comes from `profile.json` + `python scripts/generate_assets.py`.

## Colours (themes)
Five palettes ship in `profile.json -> themes` (none purple): `electric-blue` (default), `ocean-teal`, `emerald`, `amber`, `graphite`.
Compare them in `assets/previews/theme-comparison.png`.
```bash
python scripts/generate_assets.py --theme ocean-teal
python scripts/portrait_generator.py --input assets/source/profile-original.jpg --style all --theme ocean-teal   # portraits match
```
To make your own, copy a theme block in `profile.json` and change the hex values; set `"theme"` to its name for a new default.
`navy/surface/border` = backgrounds, `accent/bright/ice` = highlights, `deep/mid` = gradient ends.

## Tech icons
Logos are embedded as vector paths (`assets/icons/icons.json`, from the CC0 `simple-icons` set), so no external requests.
- `--icons mono` (default): logos in your theme colour. `--icons brand`: official brand colours (very dark ones switched to white).
- Add a tech: put it in `tech_groups` and map it in `icon_slugs` (`"Svelte": "svelte"`). Slug must exist in `icons.json`; to add more, run
  `npm i simple-icons` and export the extra slugs into that file. `null` = letter badge (used for Motion, NoSQL, QR Codes).
- Logos are trademarks of their owners; they are used here only to identify technologies.

## Animations (all pure SVG/CSS, no JS)
Header circuit flow + light sweep + orbiting ring, typing text with caret, tech chips fade-in and gentle float, project-card top-bar glint, "live" pulse, button glint.
Users with "reduce motion" enabled see a static version. Speeds are the `ANIM` constants at the top of `scripts/generate_assets.py`.

## Your picture
1. Put your own photo at `assets/source/profile-original.jpg` (never modified).
2. **Styled portraits:** `python scripts/portrait_generator.py --input assets/source/profile-original.jpg --style all --theme electric-blue`
   then `python scripts/generate_contact_sheet.py` and choose one.
3. **Self-drawing line art (SVG):** `python scripts/portrait_to_svg.py --input assets/source/profile-original.jpg --circle`
   -> `assets/svg/portrait-drawing.svg`. Fewer/more lines: `--detail 0.3` / `0.8`. Keep it under ~300 KB.
4. **Put it in the header badge:** `python scripts/generate_assets.py --portrait assets/portraits/duotone-navy-blue-circle.webp`
5. **Put the drawing in About:** replace `assets/svg/monogram.svg` in `README.md` with `assets/svg/portrait-drawing.svg`.
Tip: use a front-facing, evenly lit photo with a plain background; busy backgrounds turn into noisy lines.
