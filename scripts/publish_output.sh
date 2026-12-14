#!/usr/bin/env bash
# Publish generated files into a sub-folder of the `output` branch without touching other
# workflows' files.   usage: publish_output.sh <src_dir> <dest_subdir> "<commit message>"
set -euo pipefail
SRC="$1"; DEST="$2"; MSG="$3"; BRANCH="${OUTPUT_BRANCH:-output}"
[ -d "$SRC" ] && [ -n "$(ls -A "$SRC")" ] || { echo "::error::nothing generated in $SRC"; exit 1; }
WT="$(mktemp -d)"
trap 'git worktree remove --force "$WT" >/dev/null 2>&1 || true' EXIT
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
if git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then
  git fetch --depth=1 origin "$BRANCH"
  git worktree add -B "$BRANCH" "$WT" "origin/$BRANCH"
else
  git worktree add --orphan -b "$BRANCH" "$WT"
fi
mkdir -p "$WT/$DEST"
rm -rf "$WT/$DEST"; mkdir -p "$WT/$DEST"; cp -a "$SRC"/. "$WT/$DEST"/
cd "$WT"
git add -A
if git diff --cached --quiet; then echo "no changes"; exit 0; fi
git commit -m "$MSG"
git push origin "HEAD:$BRANCH"
