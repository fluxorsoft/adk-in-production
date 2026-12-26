#!/usr/bin/env bash
# Check this machine before the first start. Prints OK / WARN / FAIL per check; exits 1 on any FAIL.
#   bash scripts/preflight.sh
set -uo pipefail
. "$(dirname "$0")/lib.sh"
FAILS=0
ok() { printf 'OK    %s\n' "$*"; }
warn() { printf 'WARN  %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; FAILS=$((FAILS + 1)); }
echo "preflight on $(uname -s) $(uname -m)"

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  ok "docker $(docker version -f '{{.Server.Version}}' 2>/dev/null) is running"
else
  fail "docker is not installed or not running (or your user is not in the docker group: log out and in)"
fi
CV=$(docker compose version --short 2>/dev/null | sed 's/^v//; s/+.*//')
if [ -n "$CV" ] && [ "$(printf '%s\n2.20.0\n' "$CV" | sort -V | head -1)" = 2.20.0 ]; then ok "docker compose $CV"
else fail "docker compose v2.20 or later is needed (found: ${CV:-none})"; fi

MEM=$(docker info -f '{{.MemTotal}}' 2>/dev/null || echo 0)
MEMG=$(awk -v m="$MEM" 'BEGIN{printf "%.1f", m/1073741824}')
if awk -v m="$MEMG" 'BEGIN{exit !(m >= 7.5)}'; then ok "memory Docker can use: $MEMG GiB (need 8 for all four services)"
elif awk -v m="$MEMG" 'BEGIN{exit !(m >= 3.5)}'; then warn "memory Docker can use: $MEMG GiB: run without Ollama (bash scripts/up.sh --no-ollama)"
else fail "memory Docker can use: $MEMG GiB, need 4 GiB at least"; fi
CPUS=$(docker info -f '{{.NCPU}}' 2>/dev/null || echo 0)
if [ "$CPUS" -ge 4 ]; then ok "CPUs for Docker: $CPUS"; else warn "CPUs for Docker: $CPUS (4 or more recommended; Ollama answers will be slow)"; fi
FREE=$(df -Pk "$REPO" | awk 'NR==2{printf "%d", $4/1048576}')
if [ "$FREE" -ge 20 ]; then ok "free disk here: $FREE GB (need 20)"; else warn "free disk here: $FREE GB; images, the model and volumes take about 15 GB"; fi

PYV=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || python -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo none)
case "$PYV" in 3.1[1-4]) ok "python $PYV" ;; *) fail "python 3.11 to 3.14 is needed (found: $PYV)";; esac
python3 -c 'import venv, ensurepip' 2>/dev/null || python -c 'import venv, ensurepip' 2>/dev/null && ok "python venv module" || fail "python venv is missing (Ubuntu: sudo apt-get install python3-venv)"
command -v ffmpeg >/dev/null 2>&1 && ok "ffmpeg (chapter 14, voice)" || warn "ffmpeg is missing: only chapter 14 needs it (sudo apt-get install ffmpeg)"

for p in 5432 8180 11434 16686 4318; do
  if (exec 3<>"/dev/tcp/127.0.0.1/$p") 2>/dev/null; then
    if [ -n "$(docker ps -q --filter "publish=$p" --filter "label=com.docker.compose.project=wrenfield" 2>/dev/null)" ]; then ok "port $p is the lab's own"
    else fail "port $p on 127.0.0.1 is taken by another program"; fi
  else ok "port $p is free"; fi
done

KEYFILE=""
for f in "$REPO/.env" "$HOME/.env.aistudio"; do [ -f "$f" ] && grep -qE '^GEMINI_API_KEY=.+' "$f" && KEYFILE="$f" && break; done
if [ -n "${GEMINI_API_KEY:-}" ] || [ -n "$KEYFILE" ]; then ok "Gemini API key present (${KEYFILE:-environment}; not printed)"
else warn "no Gemini API key: the agents use Ollama only (slow). See README step 4"; fi
for u in https://generativelanguage.googleapis.com/ https://registry.ollama.ai/ https://pypi.org/simple/; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$u" || echo 000)
  if [ "$code" != 000 ]; then ok "internet: $u answers ($code)"; else warn "internet: $u not reachable"; fi
done
if [ "$FAILS" -gt 0 ]; then echo "preflight: $FAILS check(s) failed"; exit 1; fi
echo "preflight: ready"
