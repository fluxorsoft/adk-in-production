#!/usr/bin/env bash
# Delete everything the Google Cloud labs (chapters 23 to 26 and 30) create, then list what is left. Every list
# should be empty. Safe to run again.
#   GOOGLE_CLOUD_PROJECT=your-project-id bash scripts/cloud-down.sh
# Cloud Trace spans cannot be deleted; they expire on their own (30 days).
set -uo pipefail
. "$(dirname "$0")/lib.sh"
. "$(dirname "$0")/cloud.sh"
cd "$REPO"
SERVICE=wrenfield-triage

say "Cloud Run service, its source bucket and image repository ($DATA_REGION)"
gc run services delete "$SERVICE" --region="$DATA_REGION" --quiet 2>&1 | tail -1
gc artifacts repositories delete cloud-run-source-deploy --location="$DATA_REGION" --quiet 2>&1 | tail -1
gc storage rm -r "gs://run-sources-$GOOGLE_CLOUD_PROJECT-$DATA_REGION" 2>&1 | tail -1

say "Agent Runtime engines (the deployed agent, the memory engine), RAG corpus, Model Armor and DLP templates"
py - <<'EOF'
from wrenfield import gcp
c = gcp.client()
for e in c.agent_engines.list():
    if e.api_resource.display_name in ("wrenfield-triage", "wrenfield-memory", "wrenfield-e2e"):
        c.agent_engines.delete(name=e.api_resource.name, force=True)
        print(f"  deleted engine {e.api_resource.display_name}")
EOF
py labs/ch25/rag_engine.py drop 2>&1 | grep -v "vertexai.rag\|agentplatform.Client\|warn" || true
if [ -s "$STATE/rag_mode_before.txt" ]; then
  py labs/ch25/rag_engine.py restore 2>&1 | grep -v "vertexai.rag\|agentplatform.Client\|warn" || true
fi
py labs/ch25/model_armor.py drop 2>&1 | grep -v "warn" || true

say "service accounts and their project role bindings"
wrenfield_bindings() {  # "role member" lines for every wrenfield account, including ones already deleted
  gc projects get-iam-policy "$GOOGLE_CLOUD_PROJECT" --format=json | py -c '
import json, sys
for b in json.load(sys.stdin).get("bindings", []):
    for m in b["members"]:
        if "serviceAccount:wrenfield-" in m:
            print(b["role"], m)'
}
for pass in 1 2 3; do   # a policy edit can lose a race with the one before it; go round until none are left
  wrenfield_bindings | while read -r role member; do
    gc projects remove-iam-policy-binding "$GOOGLE_CLOUD_PROJECT" --member="$member" --role="$role" \
      --condition=None --quiet >/dev/null 2>&1 && echo "  removed $role from ${member%%@*}"
  done
  [ -z "$(wrenfield_bindings)" ] && break
  sleep 5
done
for sa in wrenfield-triage-agent wrenfield-run-agent wrenfield-build; do
  email="$sa@$GOOGLE_CLOUD_PROJECT.iam.gserviceaccount.com"
  gc iam service-accounts describe "$email" >/dev/null 2>&1 || continue   # gone already (deleting asks: denied)
  gc iam service-accounts delete "$email" --quiet 2>&1 | tail -1
done

if [ -f "$STATE/vectorsearch-enabled-by-labs" ]; then
  say "the Vector Search API (the labs turned it on)"
  gc services disable vectorsearch.googleapis.com --force --quiet && rm -f "$STATE/vectorsearch-enabled-by-labs"
fi

say "what is left (every list should be empty)"
echo "  Cloud Run services: $(gc run services list --format='value(metadata.name)' | grep -c wrenfield)"
echo "  image repository cloud-run-source-deploy: $(gc artifacts repositories list --format='value(name)' 2>/dev/null | grep -c cloud-run-source-deploy)"
echo "  source bucket: $(gc storage buckets list --format='value(name)' | grep -c "run-sources-$GOOGLE_CLOUD_PROJECT")"
echo "  wrenfield service accounts: $(gc iam service-accounts list --format='value(email)' | grep -c wrenfield)"
echo "  IAM bindings for wrenfield accounts: $(wrenfield_bindings | grep -c .)"
py - <<'EOF'
from wrenfield import gcp
for loc in ("europe-west1", "europe-west2", "us-central1"):
    print(f"  Agent Runtime engines in {loc}: {len(list(gcp.client(loc).agent_engines.list()))}")
EOF
py labs/ch25/rag_engine.py config 2>&1 | grep -v "vertexai.rag\|agentplatform.Client\|warn" || true
echo "  Vector Search API enabled: $(gc services list --enabled --format='value(config.name)' | grep -c vectorsearch)"
