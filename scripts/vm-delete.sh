#!/usr/bin/env bash
# Delete everything scripts/vm-create.sh made, then list what is left (every list should be empty).
#
#   PROJECT=your-project-id bash scripts/vm-delete.sh
set -euo pipefail
PROJECT="${PROJECT:-YOUR-PROJECT}"
REGION="${REGION:-europe-west2}"
ZONE="${ZONE:-europe-west2-b}"
VM="${VM:-adk-lab-vm}"
KEY="${KEY:-$HOME/.ssh/adk-lab-vm}"
G() { gcloud ${GCLOUD_ARGS:-} --project="$PROJECT" "$@"; }
[ "$PROJECT" = YOUR-PROJECT ] && { echo "set PROJECT=your-project-id first" >&2; exit 2; }

G compute instances delete "$VM" --zone="$ZONE" --quiet 2>/dev/null || echo "no VM $VM"
G compute firewall-rules delete adk-lab-iap-ssh --quiet 2>/dev/null || echo "no firewall rule"
G compute networks subnets delete adk-lab-ew2 --region="$REGION" --quiet 2>/dev/null || echo "no subnet"
G compute networks delete adk-lab-vpc --quiet 2>/dev/null || echo "no network"
rm -f "$KEY" "$KEY.pub"
echo "--- what is left (each list should be empty)"
echo "instances:"; G compute instances list --filter="name=$VM" --format="value(name)"
echo "disks:";     G compute disks list --filter="name=$VM" --format="value(name)"
echo "firewall:";  G compute firewall-rules list --filter="name=adk-lab-iap-ssh" --format="value(name)"
echo "subnets:";   G compute networks subnets list --filter="name=adk-lab-ew2" --format="value(name)"
echo "networks:";  G compute networks list --filter="name=adk-lab-vpc" --format="value(name)"
