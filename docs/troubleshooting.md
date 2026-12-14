# Troubleshooting

- **Broken images in README**: the workflows haven't run yet, or `output` branch paths differ. Check the branch tree.
- **Push to `output` denied**: workflow permissions are read-only (see automation.md step 1).
- **metrics fails**: `METRICS_TOKEN` missing/expired or lacks scopes.
- **Animations don't move**: SVG animation is disabled for users with "reduce motion"; this is intended.
- **`portrait_generator.py` input not found**: place your own photo at `assets/source/profile-original.jpg`.
- **WebP save error**: upgrade Pillow (`pip install -U Pillow`).
