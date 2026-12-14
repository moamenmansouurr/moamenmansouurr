# Installation

Your profile repo must be named exactly like your username: `moamenmansouurr/moamenmansouurr`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/generate_assets.py          # (re)builds assets/svg/*
```

## Portraits
Put YOUR OWN original photo at `assets/source/profile-original.jpg` (it is never modified), then:

```bash
python scripts/portrait_generator.py --input assets/source/profile-original.jpg --style all --gif
python scripts/generate_contact_sheet.py   # -> assets/previews/portrait-contact-sheet.png
python scripts/image_optimizer.py          # size report; --apply re-encodes PNGs
```
Pick a favourite from the sheet, then delete the rest and keep only what the README uses.
