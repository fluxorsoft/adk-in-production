#!/usr/bin/env bash
# Stop the lab.
#   bash scripts/down.sh          stop the containers, keep the data (sessions, policies, the model)
#   bash scripts/down.sh --wipe   also delete the volumes and the lab's local files under out/
set -euo pipefail
. "$(dirname "$0")/lib.sh"
if [ "${1:-}" = --wipe ]; then
  dc down -v --remove-orphans
  rm -rf "$REPO/out"
  echo "containers, volumes and out/ removed"
else
  dc down --remove-orphans
  echo "containers stopped; data kept (bash scripts/down.sh --wipe to remove it)"
fi
