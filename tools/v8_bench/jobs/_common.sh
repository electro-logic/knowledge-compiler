# Shared preamble for unattended Phase-1 bench jobs launched by hub-runner.
# Each job: run its arm, score, emit one greppable result line, drop a done marker.
set -uo pipefail
REPO="$HOME/knowledge-compiler"
PY="$REPO/.venv/bin/python"
cd "$REPO" || exit 1
export CACHE_ENABLED=false
mark_done() { touch "$REPO/logs/v8/phase1/$1"; }
