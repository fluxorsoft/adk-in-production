#!/usr/bin/env bash
# Chapter 23, from laptop to Google Cloud: Gemini on Vertex AI (global endpoint, the region trap), the triage graph on
# Cloud Run (scale to zero, its own service account, sessions that die with the instance), then the same graph on
# Agent Runtime. Uses the trial credit: a few cents of model calls; Cloud Run and Agent Runtime idle cost nothing
# here (scale to zero; Agent Runtime bills while it runs a request). Delete it all: bash scripts/cloud-down.sh
# Run from the repo root: GOOGLE_CLOUD_PROJECT=your-project-id bash labs/ch23/run.sh 2>&1 | tee labs/ch23/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
. "$REPO/scripts/cloud.sh"
cd "$REPO"
exec > >(mask) 2>&1
SERVICE=wrenfield-triage

say "1. Gemini on Vertex AI: the global endpoint, then the agent's region and London"
py labs/ch23/models.py

say "2. one service account per agent (least privilege)"
bash scripts/cloud-identity.sh 2>&1 | grep -v "^Updated IAM\|^Created service\|^Service account email"

say "3. the triage graph on Cloud Run, London ($DATA_REGION): adk deploy cloud_run"
t=$(now)
env -u MSYS_NO_PATHCONV "$ADK" deploy cloud_run --project="$GOOGLE_CLOUD_PROJECT" --region="$DATA_REGION" \
  --service_name="$SERVICE" --extra_packages=wrenfield --temp_folder="$STATE/build-run" --log_level=error \
  cloud/triage_app -- --service-account="$RUN_SA" --no-allow-unauthenticated --min-instances=0 --max-instances=1 \
  --build-service-account="projects/$GOOGLE_CLOUD_PROJECT/serviceAccounts/$BUILD_SA" --quiet > "$STATE/deploy-run.log" 2>&1 || { tail -20 "$STATE/deploy-run.log"; exit 1; }
echo "  deployed in $(( $(now) - t )) s"
gc run services describe "$SERVICE" --region="$DATA_REGION" --format="yaml(spec.template.spec.serviceAccountName,
  spec.template.metadata.annotations.'autoscaling.knative.dev/minScale',
  spec.template.metadata.annotations.'autoscaling.knative.dev/maxScale',status.url)" | sed 's/^/  /'
RUN_URL="$(gc run services describe "$SERVICE" --region="$DATA_REGION" --format='value(status.url)')"
RUN_TOKEN="$(gc auth print-identity-token)"   # never printed
export RUN_URL RUN_TOKEN

say "4. without a token: refused"
echo "  HTTP $(curl -s -o /dev/null -w '%{http_code}' "$RUN_URL/list-apps")"

say "5. a gas report (the first request starts an instance), the surveyor approves from a new process"
py labs/ch23/cloud_run.py start "Strong smell of gas by the meter at 14 Example Road." | tee "$STATE/run-a.txt"
A="$(awk '/session /{print $2; exit}' "$STATE/run-a.txt")"
py labs/ch23/cloud_run.py answer "$A" approve
py labs/ch23/cloud_run.py show "$A"
say "   the same again, warm"
py labs/ch23/cloud_run.py start "Black mould spreading in the bedroom at 16 Example Road." | tee "$STATE/run-b.txt"
B="$(awk '/session /{print $2; exit}' "$STATE/run-b.txt")"

say "6. a new revision (any change does it): where did the sessions go?"
gc run services update "$SERVICE" --region="$DATA_REGION" --update-env-vars=WRENFIELD_REVISION=2 --quiet 2>&1 |
  grep -i "revision\|done" | head -3 | sed 's/^/  /' || true
py labs/ch23/cloud_run.py show "$A"
py labs/ch23/cloud_run.py show "$B"
echo "  In-memory sessions live as long as the instance. Scale to zero, a new revision or a crash loses every"
echo "  paused job: the mould job above waits for a surveyor who can no longer answer it. Chapter 24 keeps them."

say "7. the same graph on Agent Runtime ($AGENT_REGION): adk deploy agent_engine, its own service account"
t=$(now)
env -u MSYS_NO_PATHCONV "$ADK" deploy agent_engine --project="$GOOGLE_CLOUD_PROJECT" --region="$AGENT_REGION" \
  --display_name=wrenfield-triage --description="Wrenfield repairs triage graph (labs)" --update_if_exists \
  --service_account="$RUNTIME_SA" --extra_packages=wrenfield --temp_folder="$STATE/build-runtime" \
  cloud/triage_app > "$STATE/deploy-runtime.log" 2>&1 || { tail -20 "$STATE/deploy-runtime.log"; exit 1; }
echo "  deployed in $(( $(now) - t )) s; the CLI's last line: $(grep -v '^\s*$' "$STATE/deploy-runtime.log" | tail -1 | cut -c1-120)"
py labs/ch23/runtime_check.py find wrenfield-triage
py labs/ch23/runtime_check.py try "Water is dripping through the light fitting in the hall at 18 Example Road."
