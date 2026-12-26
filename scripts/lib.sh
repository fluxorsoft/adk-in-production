# Shared by the scripts and the labs: source it, do not run it.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export MSYS_NO_PATHCONV=1   # Git Bash on Windows: do not rewrite container paths given to docker
dc() { docker compose -f "$REPO/local/compose.yaml" "$@"; }
say() { printf '\n=== %s\n' "$*"; }
now() { date +%s; }
# the lab's Python (the venv up.sh made); Windows venvs keep it in Scripts/
PYBIN="$REPO/.venv/bin/python"; [ -x "$PYBIN" ] || PYBIN="$REPO/.venv/Scripts/python"
py() { "$PYBIN" "$@"; }
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1
