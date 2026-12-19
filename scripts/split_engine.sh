#!/usr/bin/env bash
# Move the harvesting engine into a private repo; the public repo keeps data and pages only.
# Usage: scripts/split_engine.sh git@github.com:<you>/guideline-engine.git
set -euo pipefail

URL="${1:?usage: scripts/split_engine.sh <engine-repo-url>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

cp -R "$ROOT/harvester" "$TMP/harvester"
cp "$ROOT/run.py" "$TMP/run.py"
cat > "$TMP/README.md" <<'MD'
# guideline-engine

Harvesting engine for `guideline-atlas` (private). Entry point `run.py`, adapters in `harvester/`.
Cloned temporarily by the `guideline-atlas` workflow and deleted after the run.

Local debugging: `python3 run.py --data-dir ../atlas/data --docs-dir ../atlas/docs`
MD

git -C "$TMP" init -q
git -C "$TMP" add -A
git -C "$TMP" -c user.name="atlas-bot" -c user.email="atlas-bot@users.noreply.github.com" \
  commit -qm "init: harvester engine"
git -C "$TMP" branch -M main
git -C "$TMP" remote add origin "$URL"
git -C "$TMP" push -u origin main

echo "engine pushed: $URL"
echo "next: set variable HARVESTER_REPO and secret ENGINE_KEY (deploy key private part) in the atlas repo"
