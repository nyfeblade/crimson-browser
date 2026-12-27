#!/usr/bin/env bash
set -euo pipefail

# Launch up to 12 strictly disjoint Phase 4 git worktrees for Claude Code, Codex, and Antigravity.
# Usage:
#   ./tools/swarm/launch_worktrees.sh            # creates all 12 worktrees
#   ./tools/swarm/launch_worktrees.sh 1 2 3 4    # creates only tracks 1..4

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PARENT_DIR="$(dirname "$REPO_ROOT")"

declare -a TRACK_SLUGS=(
  ""
  "t01-js"
  "t02-html"
  "t03-dom-webapi"
  "t04-css-cssom"
  "t05-layout"
  "t06-paint-canvas"
  "t07-font-woff2-shaper"
  "t08-media"
  "t09-net-http2"
  "t10-ipc-sandbox"
  "t11-browser-devtools"
  "t12-cdp-extract-oracle"
)

if [ "$#" -eq 0 ]; then
  TRACKS=(1 2 3 4 5 6 7 8 9 10 11 12)
else
  TRACKS=("$@")
fi

cd "$REPO_ROOT"
echo "Creating Crimson 12-track swarm worktrees from $(git rev-parse --short HEAD) (main)..."

for idx in "${TRACKS[@]}"; do
  slug="${TRACK_SLUGS[$idx]}"
  wt="$PARENT_DIR/crimson-$slug"
  branch="swarm/$slug"
  if [ -d "$wt" ]; then
    echo "  [exists] $wt ($branch)"
  else
    git worktree add "$wt" -b "$branch" main
    echo "  [ready]  $wt ($branch) | db=/tmp/crimson-$slug"
  fi
done

echo ""
echo "Prompt files are ready in: $REPO_ROOT/tools/swarm/prompts/"
echo "Example launch (Claude Code / Codex / Antigravity):"
echo "  cd $PARENT_DIR/crimson-t01-js && claude -p \"\$(cat $REPO_ROOT/tools/swarm/prompts/track_01_js.md)\""
echo "  cd $PARENT_DIR/crimson-t04-css-cssom && codex \"\$(cat $REPO_ROOT/tools/swarm/prompts/track_04_css_cssom.md)\""
echo ""
echo "Merge & verify all green branches into main anytime:"
echo "  $REPO_ROOT/tools/swarm/integrate.sh"
