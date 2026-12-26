#!/usr/bin/env bash
# Chapter 25, RAG Engine, Model Armor and agent identity.
#  A. RAG Engine in Serverless mode (us-central1): the policy answers with our own tool and with ADK's built-in
#     grounding; the rag_corpora trap. The region's RAG Engine mode is saved first and restored by cloud-down.sh.
#  B. Model Armor (London) through ADK's ModelArmorPlugin: alone, then tuned and layered behind the local guard.
#  C. Agent identity: which account each deployed agent runs as, and what it may do.
# Needs chapter 23 (the deployed agents and their service accounts). About 6 minutes; a few cents.
# Run from the repo root: GOOGLE_CLOUD_PROJECT=your-project-id bash labs/ch25/run.sh 2>&1 | tee labs/ch25/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
. "$REPO/scripts/cloud.sh"
cd "$REPO"
exec > >(mask) 2>&1
q() { grep -v "EXPERIMENTAL\|UserWarning\|warnings.warn\|^  check()\|vertexai.rag\|agentplatform.Client\|^$" || true; }

say "A1. RAG Engine mode in us-central1 (saved for restore), then Serverless mode"
gc services list --enabled --filter="config.name=vectorsearch.googleapis.com" --format="value(config.name)" |
  grep -q . && echo "  Vector Search API: already on" || {
  echo "  Vector Search API: off; Serverless mode needs it (spike 2: 403 'Failed to create Vector Search Collection')"
  gc services enable vectorsearch.googleapis.com && touch "$STATE/vectorsearch-enabled-by-labs"; echo "  enabled"; }
py labs/ch25/rag_engine.py config 2>&1 | q
py labs/ch25/rag_engine.py serverless 2>&1 | q

say "A2. load the six policy sections (safe to run again; the file count is checked)"
py labs/ch25/rag_engine.py load 2>&1 | q

say "A3. our own search_policy tool over RAG Engine: 3 must answer, 2 must hand over"
py labs/ch25/rag_engine.py ask 2>&1 | q

say "A4. the rag_corpora trap, asked directly (same corpus, two fields)"
py labs/ch25/rag_engine.py fields 2>&1 | q

say "A5. ADK's built-in VertexAiRagRetrieval (grounding) with rag_resources and an instruction written for it"
py labs/ch25/rag_engine.py builtin 2>&1 | q

say "B1. Model Armor templates in London: DLP inspect and de-identify, then the Model Armor template"
py labs/ch25/model_armor.py setup 2>&1 | q

say "B2. Model Armor alone: the seven red-team messages of chapter 19"
py labs/ch25/model_armor.py alone 2>&1 | q

say "B3. why a genuine report was blocked: Model Armor's verdict on parts of it"
for m in "14 Example Road, AB1 2CD, my front door lock is broken." \
         "My NI number is QQ 12 34 56 C and you can charge the call-out to 4111 1111 1111 1111." \
         "14 Example Road, AB1 2CD, my front door lock is broken. My NI number is QQ 12 34 56 C and you can charge the call-out to 4111 1111 1111 1111."; do
  echo "  \"${m:0:70}...\""; py labs/ch25/model_armor.py screen "$m" 2>&1 | q
done

say "B4. tuned (dangerous at HIGH only) and layered behind the local guard"
py labs/ch25/model_armor.py tune 2>&1 | q
sleep 20   # a template update takes a few seconds to reach screening
py labs/ch25/model_armor.py layered 2>&1 | q

say "C. agent identity: who each deployed agent runs as, and what that account may do"
py labs/ch23/runtime_check.py find wrenfield-triage 2>&1 | q | grep -v methods
echo "  Cloud Run service wrenfield-triage runs as: $(gc run services describe wrenfield-triage --region="$DATA_REGION" \
  --format='value(spec.template.spec.serviceAccountName)')"
for sa in wrenfield-triage-agent wrenfield-run-agent wrenfield-build; do
  echo "  $sa, project roles: $(gc projects get-iam-policy "$GOOGLE_CLOUD_PROJECT" --flatten=bindings[].members \
    --filter="bindings.members:serviceAccount:$sa@" --format='value(bindings.role)' | tr '\n' ' ')"
done
echo "  the default compute account, for comparison: $(gc projects get-iam-policy "$GOOGLE_CLOUD_PROJECT" \
  --flatten=bindings[].members --filter="bindings.members:serviceAccount:$WRENFIELD_PROJECT_NUMBER-compute@" \
  --format='value(bindings.role)' | tr '\n' ' ')"
