#!/usr/bin/env bash
# Sample the lab's containers' memory (docker stats, about once a second) while a command runs; print the peak per
# service and for all of them together.
#   bash scripts/mem_peak.sh <command...>
set -uo pipefail
. "$(dirname "$0")/lib.sh"
OUT=$(mktemp)
docker stats --format '{{.Name}} {{.MemUsage}}' $(docker ps -q --filter label=com.docker.compose.project=wrenfield) > "$OUT" 2>/dev/null &
SAMPLER=$!
"$@"; RC=$?
sleep 2; kill $SAMPLER 2>/dev/null; wait $SAMPLER 2>/dev/null
bash "$(dirname "$0")/mem_report.sh" "$OUT"
rm -f "$OUT"
exit $RC
