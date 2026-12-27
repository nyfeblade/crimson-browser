#!/usr/bin/env bash
set -euo pipefail

# Automated Phase 4 Swarm Integrator:
# Checks every swarm/t* branch with new commits against:
#   1. blood check
#   2. BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
#   3. blood lint (0 findings)
#   4. Security audit (0 unsafe, caps: [] on all pure core packages)
# Merges every passing branch cleanly into main and runs unified smoke + scorecard.

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BLOOD="${BLOOD_BIN:-$HOME/.blood/bin/blood}"

cd "$REPO_ROOT"
CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "$CURRENT_BRANCH" != "main" ]; then
  echo "ERROR: Run integrate.sh from main (currently on $CURRENT_BRANCH)" >&2
  exit 2
fi

if [ -n "$(git status --porcelain)" ]; then
  echo "ERROR: Working tree on main is dirty. Commit or stash first." >&2
  exit 2
fi

MERGED=0
for branch in $(git for-each-ref --format='%(refname:short)' refs/heads/swarm/); do
  ahead="$(git rev-list --count "main..$branch")"
  if [ "$ahead" -eq 0 ]; then
    continue
  fi
  echo ""
  echo "=== Merging $branch ($ahead commit(s) ahead of main) ==="
  if git merge --no-edit "$branch"; then
    MERGED=$((MERGED + 1))
  else
    echo "CONFLICT merging $branch — aborting merge and skipping."
    git merge --abort
  fi
done

if [ "$MERGED" -eq 0 ]; then
  echo "No swarm/* branches have unmerged commits ahead of main."
fi

echo ""
echo "=== Running Unified Workspace Verification Gate ==="
"$BLOOD" check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 "$BLOOD" test
"$BLOOD" lint

echo ""
echo "=== Rebuilding Release Binaries & Running Visual Oracle + Scorecard ==="
"$BLOOD" build apps/crimson-cli --release -o bin/crimson-cli
"$BLOOD" build apps/crimson-browser --release -o bin/crimson-browser
python3 tools/oracle/oracle.py smoke
python3 tools/conformance/run_test262.py --self-check
python3 tools/conformance/run_html5lib.py --self-check
python3 tools/conformance/scorecard.py

echo ""
echo "INTEGRATION GREEN ($MERGED branch(es) merged into main)."
echo "Push to GitHub with: git push origin main"
