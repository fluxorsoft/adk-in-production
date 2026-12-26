# Shared by the scripts and the labs: source it, do not run it.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export MSYS_NO_PATHCONV=1   # Git Bash on Windows: do not rewrite container paths given to docker
dc() { docker compose -f "$REPO/local/compose.yaml" "$@"; }
say() { printf '\n=== %s\n' "$*"; }
now() { date +%s; }
# the lab's Python (the venv up.sh made); Windows venvs keep it in Scripts/
# On a fresh clone neither exists yet (up.sh makes the venv after sourcing this): default to the Linux/macOS path and
# take Scripts/ only if it is really there, or a new Linux machine's first up.sh fails (build log, chapter 30).
PYBIN="$REPO/.venv/bin/python"; [ -x "$REPO/.venv/Scripts/python" ] && [ ! -x "$PYBIN" ] && PYBIN="$REPO/.venv/Scripts/python"
py() { "$PYBIN" "$@"; }
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1
