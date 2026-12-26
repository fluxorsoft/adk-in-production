#!/usr/bin/env bash
# Chapter 4, the lab: check the machine, the services, their memory, and the models your key can use.
# Run from the repo root: bash labs/ch04/run.sh 2>&1 | tee labs/ch04/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"

say "1. preflight (the lab is up, so its ports are its own)"
bash scripts/preflight.sh

say "2. the four services"
dc ps --format 'table {{.Service}}\t{{.Image}}\t{{.Status}}'

say "3. memory at rest"
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $(docker ps -q --filter label=com.docker.compose.project=wrenfield)

say "4. memory at work: a local-model answer, a pgvector query and a Keycloak token page, sampled once a second"
work() {
  py labs/ch04/ollama_ask.py
  dc exec -T postgres psql -U wrenfield -d repairs -tAc "SELECT '[1,2,3]'::vector <=> '[1,2,4]'::vector AS cosine_distance;"
  curl -s -o /dev/null -w "  keycloak openid configuration: HTTP %{http_code}\n" http://127.0.0.1:8180/realms/master/.well-known/openid-configuration
}
bash scripts/mem_peak.sh bash -c "$(declare -f py dc work); REPO=$REPO; work"

say "5. the key and the models (the key is never printed)"
py labs/ch04/models.py
