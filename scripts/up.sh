#!/usr/bin/env bash
# Start the lab: the Python venv, the four services, the local model. Safe to run again.
#   bash scripts/up.sh               everything
#   bash scripts/up.sh --no-ollama   no local model (a machine with 4 to 6 GB for Docker)
# First run on a cloud VM: about 3 minutes. Later runs: seconds.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
OLLAMA=1
for a in "$@"; do case "$a" in --no-ollama) OLLAMA=0 ;; -h|--help) sed -n '2,5p' "$0"; exit 0 ;; *) echo "unknown option $a" >&2; exit 2 ;; esac; done
cd "$REPO"
T0=$(now)

t=$(now)
if [ ! -d .venv ]; then python3 -m venv .venv 2>/dev/null || python -m venv .venv; fi
py -m pip install -q --upgrade pip
# requirements.lock was made on Linux; if it does not install here (Windows, macOS), install from pyproject.toml
if ! py -m pip install -q -r requirements.lock; then py -m pip install -q -e ".[dev]"; fi
py -m pip install -q -e . --no-deps 2>/dev/null
echo "python packages ready in $(( $(now) - t )) s ($(py -c 'import google.adk; print("google-adk", google.adk.__version__)'))"

t=$(now)
SERVICES="postgres jaeger keycloak"; [ "$OLLAMA" = 1 ] && SERVICES="$SERVICES ollama"
dc pull -q $SERVICES
echo "images pulled in $(( $(now) - t )) s"
t=$(now)
dc up -d $SERVICES >/dev/null 2>&1 || dc up -d $SERVICES
for _ in $(seq 1 60); do [ "$(docker inspect -f '{{.State.Health.Status}}' wrenfield-postgres-1 2>/dev/null)" = healthy ] && break; sleep 2; done
echo "postgres ready in $(( $(now) - t )) s"
for _ in $(seq 1 90); do curl -sf -o /dev/null http://127.0.0.1:8180/realms/master && break; sleep 2; done
echo "keycloak ready in $(( $(now) - t )) s"
if [ "$OLLAMA" = 1 ]; then
  t=$(now)
  dc exec -T ollama ollama pull "${WRENFIELD_OLLAMA_MODEL:-qwen2.5:3b}" >/dev/null 2>&1
  echo "ollama model ready in $(( $(now) - t )) s"
fi
echo "lab up in $(( $(now) - T0 )) s"
dc ps --format 'table {{.Service}}\t{{.Status}}\t{{.Ports}}'
