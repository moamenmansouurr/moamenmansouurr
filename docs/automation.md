# Automation

Four workflows (`.github/workflows/`) write to **sub-folders of the `output` branch** via `scripts/publish_output.sh`,
so they never overwrite each other. They share one `concurrency` group, so pushes are serialised.

| Workflow | Output path on `output` | Needs |
|---|---|---|
| snake.yml | `snake/snake.svg`, `snake/snake-dark.svg` | nothing |
| profile-3d.yml | `profile-3d/profile-night-view.svg` (+ other variants) | nothing (built-in `GITHUB_TOKEN`) |
| stats.yml | `stats/stats-overview.svg`, `languages.svg`, `repos.svg`, `stats.json` | nothing (built-in `GITHUB_TOKEN`) |
| metrics.yml (optional, manual only) | `metrics/metrics.svg` | secret `METRICS_TOKEN`; overlaps with stats.yml, not used by the README |

## One-time setup
1. Settings -> Actions -> General -> Workflow permissions: **Read and write**.
2. Only if you want the optional metrics card: create a classic PAT (scopes `read:org`, `read:user`, `repo`; see lowlighter/metrics docs) and save it as the repo secret `METRICS_TOKEN`.
3. Commit the workflows **first**, run each once from the Actions tab (Run workflow), confirm the `output` branch contains the files, **then** commit the README (it references those files).

## Notes
- Actions are referenced by tag (`@v3`, `@0.7.1`, `@latest`). For stricter supply-chain safety pin each to a commit SHA.
- The 3D graph and metrics card use the tools' own themes; they are not recoloured to the site palette.

## Stats generator
`scripts/build_stats.py` uses only the Python standard library and one GraphQL call. Test layout offline with sample data:
`python scripts/build_stats.py --fixture scripts/fixtures/sample.json --out /tmp/stats` (every card is stamped SAMPLE DATA).
It counts public, non-fork repos you own; private work appears in the contribution totals only if you enabled private contributions on your profile.
