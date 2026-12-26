#!/usr/bin/env bash
# Create a Spot VM for the labs on Google Cloud, reachable only through IAP (no public SSH, no service account).
#
#   PROJECT=your-project-id bash scripts/vm-create.sh
#
# Makes: VPC adk-lab-vpc, subnet adk-lab-ew2 (10.63.0.0/24, europe-west2), firewall adk-lab-iap-ssh (tcp:22 from
# Google's IAP range only), VM adk-lab-vm (e2-standard-8 Spot, Ubuntu 24.04, 50 GB) with an ssh key made for this
# VM only. Cost when this was written (London Spot list prices, 25 Dec 2026): about USD 0.17 an hour for the VM
# plus its 50 GB disk.
# Delete everything with scripts/vm-delete.sh when you finish.
set -euo pipefail
PROJECT="${PROJECT:-YOUR-PROJECT}"
REGION="${REGION:-europe-west2}"
ZONE="${ZONE:-europe-west2-b}"
VM="${VM:-adk-lab-vm}"
KEY="${KEY:-$HOME/.ssh/adk-lab-vm}"
# extra gcloud flags, e.g. GCLOUD_ARGS="--configuration=my-config"
G() { gcloud ${GCLOUD_ARGS:-} --project="$PROJECT" "$@"; }
[ "$PROJECT" = YOUR-PROJECT ] && { echo "set PROJECT=your-project-id first" >&2; exit 2; }

G services enable compute.googleapis.com iap.googleapis.com
G compute networks describe adk-lab-vpc >/dev/null 2>&1 || G compute networks create adk-lab-vpc --subnet-mode=custom
G compute networks subnets describe adk-lab-ew2 --region="$REGION" >/dev/null 2>&1 ||
  G compute networks subnets create adk-lab-ew2 --network=adk-lab-vpc --region="$REGION" --range=10.63.0.0/24
G compute firewall-rules describe adk-lab-iap-ssh >/dev/null 2>&1 ||
  G compute firewall-rules create adk-lab-iap-ssh --network=adk-lab-vpc --direction=INGRESS --action=allow \
    --rules=tcp:22 --source-ranges=35.235.240.0/20 --target-tags=adk-lab

[ -f "$KEY" ] || ssh-keygen -q -t ed25519 -N '' -C lab -f "$KEY"
META="ssh-keys=lab:$(cat "$KEY.pub")"
G compute instances create "$VM" --zone="$ZONE" --machine-type=e2-standard-8 \
  --provisioning-model=SPOT --instance-termination-action=DELETE \
  --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
  --boot-disk-size=50GB --boot-disk-type=pd-balanced \
  --network=adk-lab-vpc --subnet=adk-lab-ew2 --tags=adk-lab \
  --no-service-account --no-scopes --metadata="$META"
cat <<MSG

VM $VM is starting. In another terminal open the tunnel (the first try can fail with 4047; run it again):
  gcloud compute start-iap-tunnel $VM 22 --zone=$ZONE --local-host-port=localhost:2225 --project=$PROJECT
Then:
  ssh -i $KEY -p 2225 -o StrictHostKeyChecking=accept-new lab@localhost
MSG
